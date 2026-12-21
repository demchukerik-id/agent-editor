#!/usr/bin/env node
// screen: an MCP server that lets an agent see what the user sees. It takes screenshots, reads the user's own newest
// screenshot, tells which window is in front, and starts or stops a screen recording.
// Stdio JSON-RPC (MCP 2025-06-18), no dependencies. Pictures come from helper/ScreenCapture.exe on Windows. Recordings
// go through the `rec` command of Agent Editor.
import { execFile } from 'node:child_process';
import { mkdirSync, readdirSync, rmSync, statSync, readFileSync, writeFileSync, renameSync, existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { homedir } from 'node:os';
import { createInterface } from 'node:readline';

const EXE = process.env.SCREEN_CAPTURE_EXE;           // WSL path of ScreenCapture.exe (set by install.sh)
const CAPTURES = process.env.SCREEN_CAPTURES_DIR;     // WSL path where pictures are kept
const KEEP_DAYS = 7;
const PREVIEW_PX = 1568;                              // the long side Claude reads without shrinking again

const winPath = p => p.replace(/^\/mnt\/([a-z])\//, (_, d) => `${d.toUpperCase()}:\\`).replaceAll('/', '\\');
const wslPath = p => p.replace(/^([A-Za-z]):\\/, (_, d) => `/mnt/${d.toLowerCase()}/`).replaceAll('\\', '/');
const run = (file, args, timeout = 15000) => new Promise(resolve =>
	execFile(file, args, { timeout, maxBuffer: 8 << 20 }, (err, stdout, stderr) =>
		resolve({ code: err ? (err.code ?? 1) : 0, out: String(stdout).replace(/\r/g, ''), err: String(stderr).replace(/\r/g, '') })));

async function helper(args) {
	if (!EXE || !existsSync(EXE)) throw new Error('ScreenCapture.exe is missing: run screen/install.sh');
	const r = await run(EXE, args);
	let j; try { j = JSON.parse(r.out); } catch { throw new Error(r.out || r.err || `ScreenCapture.exe exit ${r.code}`); }
	if (j.error) throw new Error(j.error);
	return j;
}

function newShot(kind) {
	const now = new Date(), day = now.toISOString().slice(0, 10);
	const stamp = now.toTimeString().slice(0, 8).replaceAll(':', '') + '-' + String(now.getMilliseconds()).padStart(3, '0');
	const dir = `${CAPTURES}/${day}`; mkdirSync(dir, { recursive: true });
	return { png: `${dir}/${stamp}-${kind}.png`, jpg: `${dir}/${stamp}-${kind}.preview.jpg` };
}

function prune() {
	if (!CAPTURES || !existsSync(CAPTURES)) return;
	const cut = Date.now() - KEEP_DAYS * 86400e3;
	for (const d of readdirSync(CAPTURES)) {
		try { if (/^\d{4}-\d\d-\d\d$/.test(d) && statSync(`${CAPTURES}/${d}`).mtimeMs < cut) rmSync(`${CAPTURES}/${d}`, { recursive: true }); } catch {}
	}
}

// Short names in the chat: the agent writes "[Image 2]" or "[Recording 1]" instead of a long path, and a Ctrl+click on it
// opens the file (the file-popup extension looks the name up here). Numbered per tmux session, so each agent's tab
// counts from 1 and two agents never share a name.
const REFS = `${homedir()}/.local/state/screen/refs`;
const tmuxSession = (() => {
	try { return process.env.TMUX_PANE ? execFileSync('tmux', ['display', '-p', '-t', process.env.TMUX_PANE, '#S'], { encoding: 'utf8', timeout: 3000 }).trim() : ''; }
	catch { return ''; }
})();
function addRef(kind, path) {
	if (!tmuxSession) return null;
	const file = `${REFS}/${tmuxSession}.json`;
	let refs = {}; try { refs = JSON.parse(readFileSync(file, 'utf8')); } catch {}
	const n = Object.keys(refs).filter(k => k.startsWith(kind + ' ')).length + 1;
	const name = `${kind} ${n}`;
	refs[name] = { path, at: new Date().toISOString() };
	mkdirSync(REFS, { recursive: true });
	writeFileSync(file + '.tmp', JSON.stringify(refs, null, 1)); renameSync(file + '.tmp', file);
	return `[${name}]`;
}
const showUser = (kind, path) => addRef(kind, path) ?? `${kind}: ${path}`;

// Put the picture into this agent's own input box, as if the user had pasted it (Claude Code shows "[Image #N]"),
// without sending anything. Through the clipboard: the helper copies the PNG, tmux presses Ctrl+V in the agent's pane,
// and the text the user had copied goes back on the clipboard once the picture is in.
const tmuxRun = args => new Promise(done => execFile('tmux', args, { timeout: 3000 }, (e, out) => done(e ? '' : String(out))));
const chips = text => (text.match(/\[Image #\d+\]/g) || []).length;
// Claude Code saves a pasted picture at once as /tmp/claude-<uid>/<project>/<chat id>/images/<n>.png, sent or not; a
// new file there is the proof the paste landed (the pane's screen can redraw seconds late, e.g. after an editor restart).
function claudeImagesCount(pane) {
	let sid = '';
	try {
		const dir = `${homedir()}/.claude/sessions`;
		for (const f of readdirSync(dir)) {
			const pid = f.replace(/\.json$/, '');
			if (!/^\d+$/.test(pid) || !existsSync(`/proc/${pid}`)) continue;
			try { const d = JSON.parse(readFileSync(`${dir}/${f}`, 'utf8')); if (String(d.tmux || '').endsWith('.' + pane)) sid = d.sessionId || sid; } catch {}
		}
	} catch {}
	if (!sid) return null;
	const root = `/tmp/claude-${process.getuid()}`;
	let n = 0;
	try { for (const proj of readdirSync(root)) { try { n += readdirSync(`${root}/${proj}/${sid}/images`).length; } catch {} } } catch {}
	return n;
}
async function pasteToInput(pngWsl, text) {
	const pane = process.env.TMUX_PANE;
	if (!pane) return false;
	const filesBefore = claudeImagesCount(pane);
	const before = chips(await tmuxRun(['capture-pane', '-p', '-t', pane]));
	const clip = await helper(['clip', '--in', winPath(pngWsl)]);
	if (text) await tmuxRun(['send-keys', '-t', pane, '-l', text.endsWith(' ') ? text : text + ' ']);
	await tmuxRun(['send-keys', '-t', pane, 'C-v']);
	let ok = false;
	for (let i = 0; i < 60 && !ok; i++) {   // up to 6 s for the terminal to read the clipboard
		await new Promise(r => setTimeout(r, 100));
		ok = filesBefore !== null ? claudeImagesCount(pane) > filesBefore : chips(await tmuxRun(['capture-pane', '-p', '-t', pane])) > before;
	}
	if (clip.previous_text) await helper(['clip', '--text', clip.previous_text]).catch(() => {});
	return ok;
}

// The name comes first: Claude Code shows the first lines of a tool result in the chat, right where the call is.
const image = (previewWin, info) => [
	{ type: 'text', text: `${info.show_user}\n${JSON.stringify(info, null, 1)}` },
	{ type: 'image', data: readFileSync(wslPath(previewWin)).toString('base64'), mimeType: 'image/jpeg' },
];
const windowInfo = w => w && { app: w.program, window_title: w.title, rect: w.rect, minimized: w.minimized };

async function rec(args) {
	const r = await run('rec', args, 30000);
	if (r.code) throw new Error((r.err || r.out).trim() || `rec exit ${r.code}`);
	return r.out.trim();
}

const TOOLS = [
	{
		name: 'take_screenshot',
		description: 'Take a screenshot of what the user sees right now and look at it. Use it when the user says "look at my screen", '
			+ '"what am I looking at", "see this", or when you need to check something on their screen. By default it captures the display '
			+ 'the user works on (the one with the window in front). It does not activate, move or click any window. '
			+ 'It returns the picture, the absolute path of the full-size PNG, and the window in front. Pictures are kept 7 days.'
			+ ' The picture also goes into your own chat input box as an attached image ([Image #N], not sent), so the user sees it there; set input_text to type words in front of it.',
		inputSchema: {
			type: 'object', additionalProperties: false,
			properties: {
				target: { type: 'string', enum: ['display', 'active_window', 'all_displays'], description: 'display (default): the whole display the user works on. active_window: only the window in front. all_displays: every display in one picture.' },
				display_index: { type: 'integer', minimum: 1, description: 'With target display: this display instead (1 = primary, then left to right; see get_active_window).' },
				window_title: { type: 'string', description: 'Capture this window instead, even if it is covered: part of its title or its program name (see list_windows).' },
				paste_to_input: { type: 'boolean', description: 'Also put the picture into your own chat input box as an attached image (not sent), the way the user pastes one (default true). Do not paste it again yourself: in_input_box false means it could not be confirmed, not that it is missing.' },
				input_text: { type: 'string', description: 'With paste_to_input: text to type in front of the picture in the input box, e.g. "ready".' },
			},
		},
		async run({ target = 'display', display_index, window_title, paste_to_input = true, input_text }) {
			const shot = newShot(window_title ? 'window' : target.replace('_', '-'));
			const args = ['capture', '--out', winPath(shot.png), '--preview', winPath(shot.jpg), '--max', String(PREVIEW_PX)];
			if (window_title) args.push('--target', window_title);
			else args.push('--target', { display: 'screen', active_window: 'window', all_displays: 'all' }[target] ?? 'screen');
			if (display_index && !window_title) args.push('--display', String(display_index));
			const j = await helper(args);
			const pasted = paste_to_input ? await pasteToInput(shot.png, input_text).catch(() => false) : false;
			return image(j.preview.path, {
				path: shot.png, show_user: showUser('Image', shot.png), in_input_box: pasted, size: j.size, captured: window_title ? windowInfo(j.shown) : target,
				active_window: windowInfo(j.foreground), display_index: j.monitor?.index, displays: j.monitors,
			});
		},
	},
	{
		name: 'get_latest_screenshot',
		description: 'Look at the newest screenshot the user took themselves (Win+Shift+S, PrtScn, Snipping Tool): the newest picture in '
			+ 'their Windows Screenshots folder. Use it when the user says "I took a screenshot", "look at my screenshot". '
			+ 'It does not take a new one (that is take_screenshot). Returns the picture, its absolute path, when it was taken and how old it is.'
			+ ' The picture also goes into your own chat input box as an attached image ([Image #N], not sent), so the user sees it there; set input_text to type words in front of it.',
		inputSchema: { type: 'object', additionalProperties: false, properties: {
			paste_to_input: { type: 'boolean', description: 'Also put the picture into your own chat input box as an attached image (not sent), the way the user pastes one (default true).' },
			input_text: { type: 'string', description: 'With paste_to_input: text to type in front of the picture in the input box.' },
		} },
		async run({ paste_to_input = true, input_text } = {}) {
			const shot = newShot('latest');
			const j = await helper(['latest', '--preview', winPath(shot.jpg), '--max', String(PREVIEW_PX)]);
			const pasted = paste_to_input ? await pasteToInput(wslPath(j.path), input_text).catch(() => false) : false;
			return image(j.preview.path, { path: wslPath(j.path), show_user: showUser('Image', wslPath(j.path)), in_input_box: pasted, windows_path: j.path, taken: j.taken, age_seconds: j.age_seconds, size: j.size });
		},
	},
	{
		name: 'get_active_window',
		description: 'Where the user is right now, without a picture: the app and window title in front, its place, which display it is on, '
			+ 'how many displays there are, and the mouse position. Fast and small; use take_screenshot to see the content.',
		inputSchema: { type: 'object', additionalProperties: false, properties: {} },
		async run() {
			const j = await helper(['focus']);
			return [{ type: 'text', text: JSON.stringify({ active_window: windowInfo(j.foreground), display_index: j.monitor?.index, display_rect: j.monitor?.rect, displays: j.monitors, cursor: j.cursor }, null, 1) }];
		},
	},
	{
		name: 'list_windows',
		description: 'The windows open on the user\'s screen (app and title), the one in front first. Use a name from here as window_title '
			+ 'in take_screenshot or start_recording.',
		inputSchema: { type: 'object', additionalProperties: false, properties: {} },
		async run() {
			const j = await helper(['windows']);
			return [{ type: 'text', text: JSON.stringify(j.windows.map(windowInfo), null, 1) }];
		},
	},
	{
		name: 'start_recording',
		description: 'Start a screen recording when the user wants to show you something ("start recording", "record my screen"). '
			+ 'By default it records the whole screen with the recorder\'s outline and its island at the top (the user stops it there or you call stop_recording). '
			+ 'target records one editor window (an agent\'s name or a tab name), tab one browser tab, browser the whole editor browser, window_title another app\'s window. The user speaks while showing; '
			+ 'after stop_recording the recording gets a written note (what happened on screen and what was said). Returns a recording_id.',
		inputSchema: {
			type: 'object', additionalProperties: false,
			properties: {
				target: { type: 'string', description: 'Record only this editor window: an agent\'s name (Drift) or a tab\'s name.' },
				tab: { type: 'string', description: 'Record only this browser tab (part of its title or address); it must be the tab in front.' },
				browser: { type: 'boolean', description: 'Record the editor\'s whole browser (tabs and toolbar too).' },
				window_title: { type: 'string', description: 'Record another app\'s window: part of its title or its program name (see list_windows).' },
				reason: { type: 'string', description: 'What the recording is for, in a few words (shown to the user and kept with the note).' },
				max_minutes: { type: 'integer', minimum: 1, description: 'Stop by itself after this many minutes (the recorder\'s default otherwise).' },
				microphone: { type: 'boolean', description: 'Also record the microphone (default false; the note uses dictation speech either way).' },
			},
		},
		async run({ target, tab, browser, window_title, reason, max_minutes, microphone }) {
			const args = ['start'];
			if (target) args.push('--target', target);
			else if (tab) args.push('--tab', tab);
			else if (browser) args.push('--browser');
			else if (window_title) args.push('--window', window_title);
			else args.push('--screen');   // the user shows something: the whole screen, in the recorder's own look
			if (reason) args.push('--reason', reason);
			if (max_minutes) args.push('--max', String(max_minutes));
			if (microphone) args.push('--mic');
			const out = await rec(args);
			const id = out.match(/^recording ([\w-]+)/)?.[1];
			return [{ type: 'text', text: JSON.stringify({ recording_id: id, status: out }, null, 1) }];
		},
	},
	{
		name: 'stop_recording',
		description: 'Stop the screen recording you started. Returns the recording_id, the video path, a show_user name ([Recording 1]) to write in your reply so the user can open the video, and how to read its note (ready about a minute later).',
		inputSchema: { type: 'object', additionalProperties: false, properties: { recording_id: { type: 'string', description: 'The id start_recording returned (optional: your own running recording).' } } },
		async run({ recording_id }) {
			const out = await rec(['stop']);
			const id = out.match(/^stopped ([\w-]+)/)?.[1] ?? recording_id;   // the id only: "stopped <id>; the note follows"
			// its folder from the recorder itself (recordings live per agent: agents/<agent>/YYYY-MM/<id>, saved/<agent>/<id>)
			const dir = id ? (await run('rec', ['dir', id], 15000).catch(() => null)) : null;
			const video = dir && !dir.code && dir.out.trim() ? `${dir.out.trim()}/video.mp4` : null;
			return [{ type: 'text', text: JSON.stringify({ recording_id: id, path: video, show_user: video ? showUser('Recording', video) : undefined, status: out, note: `run \`rec wait ${id}\` for the note's path, \`rec show ${id}\` to read it` }, null, 1) }];
		},
	},
];

// ---- MCP over stdio ----------------------------------------------------------------------------------------------
const send = msg => process.stdout.write(JSON.stringify({ jsonrpc: '2.0', ...msg }) + '\n');
const rl = createInterface({ input: process.stdin });
rl.on('line', async line => {
	let m; try { m = JSON.parse(line); } catch { return; }
	if (m.id === undefined) return; // notifications (initialized, cancelled)
	try {
		if (m.method === 'initialize') {
			prune();
			return send({ id: m.id, result: {
				protocolVersion: m.params?.protocolVersion ?? '2025-06-18',
				capabilities: { tools: {} },
				serverInfo: { name: 'screen', version: '1.0.0' },
				instructions: 'See what the user sees: take_screenshot (now), get_latest_screenshot (the one they took), get_active_window (where they are), start_recording / stop_recording (when they want to show you something).'
					+ ' A screenshot also lands in your chat input box as an attached image (not sent). After a recording, write its show_user name ([Recording 1]) in your reply so the user can open it with Ctrl+click.',
			} });
		}
		if (m.method === 'ping') return send({ id: m.id, result: {} });
		if (m.method === 'tools/list') return send({ id: m.id, result: { tools: TOOLS.map(({ run, ...t }) => t) } });
		if (m.method === 'tools/call') {
			const tool = TOOLS.find(t => t.name === m.params?.name);
			if (!tool) return send({ id: m.id, error: { code: -32602, message: `unknown tool ${m.params?.name}` } });
			try { return send({ id: m.id, result: { content: await tool.run(m.params.arguments ?? {}) } }); }
			catch (e) { return send({ id: m.id, result: { isError: true, content: [{ type: 'text', text: String(e.message ?? e) }] } }); }
		}
		send({ id: m.id, error: { code: -32601, message: `method not found: ${m.method}` } });
	} catch (e) { send({ id: m.id, error: { code: -32603, message: String(e.message ?? e) } }); }
});
