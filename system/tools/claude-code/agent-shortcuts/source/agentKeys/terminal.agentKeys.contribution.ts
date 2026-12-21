/*---------------------------------------------------------------------------------------------
 *  Copyright (c) Microsoft Corporation. All rights reserved.
 *  Licensed under the MIT License. See License.txt in the project root for license information.
 *--------------------------------------------------------------------------------------------*/

// Agent Editor: the standard Windows editing keys in an agent chat (Claude Code or Codex in a terminal tab). The apps
// cannot select text and take pictures only as files, so the editor does that part: it draws the selection over the draft
// and turns the next key into the app's own keys. Anywhere else in a terminal every key works as before.
//   Ctrl+V text, a picture (saved as a file, attached by the app) or copied files    Ctrl+A select the draft
//   Shift+arrows/Home/End (+Ctrl by word) select    Ctrl+C / Ctrl+X copy / cut the selection    Ctrl+Z, Ctrl+Y undo, redo    Shift+Enter new line

import type { Terminal as RawXtermTerminal } from '@xterm/xterm';
import { $, addDisposableListener } from '../../../../../base/browser/dom.js';
import { raceTimeout, timeout } from '../../../../../base/common/async.js';
import { VSBuffer } from '../../../../../base/common/buffer.js';
import { Disposable, toDisposable } from '../../../../../base/common/lifecycle.js';
import { Schemas } from '../../../../../base/common/network.js';
import { isWindows } from '../../../../../base/common/platform.js';
import { joinPath } from '../../../../../base/common/resources.js';
import { URI } from '../../../../../base/common/uri.js';
import { localize } from '../../../../../nls.js';
import { IClipboardService } from '../../../../../platform/clipboard/common/clipboardService.js';
import { CommandsRegistry } from '../../../../../platform/commands/common/commands.js';
import { IEnvironmentService } from '../../../../../platform/environment/common/environment.js';
import { IFileService } from '../../../../../platform/files/common/files.js';
import { IKeybindingService } from '../../../../../platform/keybinding/common/keybinding.js';
import { INativeHostService } from '../../../../../platform/native/common/native.js';
import { INotificationService } from '../../../../../platform/notification/common/notification.js';
import { ITerminalContribution, type IXtermTerminal } from '../../../terminal/browser/terminal.js';
import { registerTerminalContribution, type ITerminalContributionContext } from '../../../terminal/browser/terminalExtensions.js';
import { AgentApp, clearKeys, IAgentDraft, keyCount, readDraft } from './agentDraft.js';

const LEFT = '\x1b[D', RIGHT = '\x1b[C', BACKSPACE = '\x7f', DELETE = '\x1b[3~', NEW_LINE = '\x1b\r';
const UNDO = { [AgentApp.Claude]: '\x1f', [AgentApp.Codex]: '\x1bz' };
const REDO = { [AgentApp.Claude]: undefined, [AgentApp.Codex]: '\x1bZ' };
const MOVES: Record<string, string> = {
	ArrowLeft: LEFT, ArrowRight: RIGHT, ArrowUp: '\x1b[A', ArrowDown: '\x1b[B', Home: '\x1b[H', End: '\x1b[F',
	'ctrl+ArrowLeft': '\x1b[1;5D', 'ctrl+ArrowRight': '\x1b[1;5C'
};
const PICTURE = /\.(?:png|jpe?g|gif|webp|bmp)$/i;
// Codex colors its [Image #1]; Claude Code does not. The color before the tag becomes the normal text color.
const TAG_COLOR = /\x1b\[(?:36|38;5;(?:6|147))m(?=(?:\x1b\[[\d;]*[mC])*\[Image #\d+\])/g;

// The file behind each [Image #N] pasted here, by terminal name: the apps show only the number. A click on the tag asks
// for it (the File Popup extension); a number used again means its newest picture.
const pasted = new Map<string, Map<number, string>>();
CommandsRegistry.registerCommand('agentEditor.pastedPicture', (_accessor, terminal: string, n: number) => pasted.get(terminal)?.get(n));

const TASK_MS = 5000;   // no key waits longer than this for the one before it
const KEEP_PICTURES_MS = 7 * 24 * 60 * 60 * 1000;

interface IKey { readonly key: string; readonly ctrlKey: boolean; readonly shiftKey: boolean; readonly altKey: boolean; readonly altGr: boolean }

class AgentKeys extends Disposable implements ITerminalContribution {
	static readonly ID = 'terminal.agentKeys';

	private term!: RawXtermTerminal;
	private readonly layer = $('.agent-keys-selection');
	private anchor: number | 'all' | undefined;   // where the selection starts in the draft; it ends at the cursor
	private selectedText = '';                    // the draft when it was selected: any other change ends the selection
	private removed: { before: string; after: string } | undefined;   // the last selection deleted here, for undo
	private lastSent = 0;
	private lastDrawn = 0;
	private busy: Promise<void> | undefined;      // keys pressed meanwhile wait their turn

	constructor(
		private readonly ctx: ITerminalContributionContext,
		@IClipboardService private readonly clipboard: IClipboardService,
		@IFileService private readonly files: IFileService,
		@IEnvironmentService private readonly environment: IEnvironmentService,
		@INotificationService private readonly notifications: INotificationService,
		@IKeybindingService private readonly keybindings: IKeybindingService,
		@INativeHostService private readonly native: INativeHostService,
	) {
		super();
	}

	xtermOpen(xterm: IXtermTerminal & { raw: RawXtermTerminal }): void {
		if (!isWindows || this.term || !xterm.raw.element) {
			return;
		}
		this.term = xterm.raw;
		this._register(this.ctx.processManager.onBeforeProcessData(e => {
			if (e.data.includes('[Image #')) {
				e.data = e.data.replace(TAG_COLOR, '\x1b[39m');
			}
		}));
		this._register(toDisposable(() => pasted.delete(this.name)));
		this.layer.style.cssText = 'position:absolute;inset:0;pointer-events:none;z-index:5';
		xterm.raw.element.querySelector('.xterm-screen')?.appendChild(this.layer);
		this._register(toDisposable(() => this.layer.remove()));
		// Before the terminal and the editor's own keybindings see the key.
		this._register(addDisposableListener(xterm.raw.element, 'keydown', (e: KeyboardEvent) => {
			if (this.onKey(e)) {
				e.preventDefault();
				e.stopImmediatePropagation();
			}
		}, true));
		this._register(addDisposableListener(xterm.raw.element, 'mousedown', () => this.select(undefined), true));
		this._register(xterm.raw.onData(() => { this.lastSent = Date.now(); }));
		this._register(xterm.raw.onWriteParsed(() => { this.lastDrawn = Date.now(); }));
		this._register(xterm.raw.onRender(() => this.anchor !== undefined && this.draw()));
		this._register(xterm.raw.onResize(() => this.select(undefined)));
	}

	private read(): IAgentDraft | undefined {
		return readDraft(this.term.buffer.active, this.term.cols, this.term.rows);
	}

	private send(keys: string): void {
		this.term.input(keys, true);
	}

	/** Returns whether the key was handled here. */
	private onKey(e: KeyboardEvent): boolean {
		if (['Control', 'Shift', 'Alt', 'Meta', 'CapsLock'].includes(e.key) || e.isComposing || e.keyCode === 229 || e.metaKey || this.keybindings.inChordMode) {
			return false;
		}
		if (e.key === 'AltGraph' && this.anchor !== undefined) {
			return true;   // the character it types comes next
		}
		// With a selection up to the cursor, the app first has to draw where the last key put the cursor.
		if (this.busy || typeof this.anchor === 'number') {
			const keys = this.plain(e), { key, ctrlKey, shiftKey, altKey } = e, altGr = e.getModifierState('AltGraph');
			if (keys === undefined) {
				return false;   // an editor shortcut, a function key
			}
			this.run(async () => {
				const draft = typeof this.anchor === 'number' && !(shiftKey && key in MOVES) ? await this.settled() : this.read();
				const task = draft && this.handle({ key, ctrlKey, shiftKey, altKey, altGr }, draft);
				if (task) {
					await task();
				} else if (key.toLowerCase() === 'c' && ctrlKey && this.term.hasSelection()) {
					await this.clipboard.writeText(this.term.getSelection());
				} else {
					this.send(keys);
				}
			});
			return true;
		}
		const draft = this.read();
		if (!draft) {
			this.select(undefined);
			return false;
		}
		const task = this.handle({ key: e.key, ctrlKey: e.ctrlKey, shiftKey: e.shiftKey, altKey: e.altKey, altGr: e.getModifierState('AltGraph') }, draft);
		if (task) {
			this.run(task);
		}
		return !!task;
	}

	/** What a terminal sends for a key that had to wait; undefined for keys that must not wait. */
	private plain(e: KeyboardEvent): string | undefined {
		if (e.key.length === 1 && (e.getModifierState('AltGraph') || (!e.ctrlKey && !e.altKey))) {
			return e.key;
		}
		if (e.altKey) {
			return undefined;
		}
		if (e.ctrlKey) {
			const keys: Record<string, string> = { a: '\x01', c: '\x03', v: '', x: '\x18', y: '\x19', z: '', Backspace: '\x17', Delete: '\x1bd' };
			return MOVES['ctrl+' + e.key] ?? keys[e.key.length === 1 ? e.key.toLowerCase() : e.key];
		}
		const keys: Record<string, string> = { ...MOVES, Enter: e.shiftKey ? NEW_LINE : '\r', Tab: e.shiftKey ? '\x1b[Z' : '\t', Escape: '\x1b', Backspace: BACKSPACE, Delete: DELETE };
		return keys[e.key];
	}

	/** What to do for a key in the draft; undefined leaves it to the terminal. */
	private handle(e: IKey, draft: IAgentDraft): (() => Promise<void>) | undefined {
		const [start, end] = this.range(draft);
		const selected = end > start;
		const ctrl = e.ctrlKey && !e.altKey, plain = !e.ctrlKey && !e.altKey;
		const move = e.altKey ? undefined : MOVES[(ctrl ? 'ctrl+' : '') + e.key];

		if (e.shiftKey && move) {
			return () => this.extend(e.key, move);
		}
		if (plain && e.shiftKey && e.key === 'Enter') {
			return async () => { await this.remove(); this.send(NEW_LINE); };
		}
		if (ctrl) {
			switch (e.key.toLowerCase()) {
				case 'a':
					return e.shiftKey ? undefined : async () => {
						const drawn = await this.settled();
						this.select(drawn?.text ? 'all' : undefined, drawn);
					};
				case 'v':
					return () => this.paste();
				case 'c':   // without a selection: the terminal's own selection, or interrupt
					return selected ? async () => { await this.copy(); } : undefined;
				case 'x':
					return selected && !e.shiftKey ? async () => { if (await this.copy()) { await this.remove(); } } : undefined;
				case 'z':   // never through to the terminal: it suspends the agent
					return async () => {
						this.select(undefined);
						if (e.shiftKey) {
							this.send(REDO[draft.app] ?? '');
						} else {
							await this.undo();
						}
					};
				case 'y': {
					const redo = REDO[draft.app];
					return redo ? async () => { this.select(undefined); this.send(redo); } : undefined;
				}
			}
		}
		if (selected) {
			if (e.key === 'Escape') {
				return async () => this.select(undefined);
			}
			if (e.key === 'Backspace' || e.key === 'Delete') {
				return () => this.remove();
			}
			if (e.key.length === 1 && (plain || e.altGr)) {
				return async () => { await this.remove(); this.send(e.key); };
			}
			if (plain && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) {
				return () => this.collapse(e.key === 'ArrowLeft');
			}
		}
		this.select(undefined);
		return undefined;
	}

	/** Runs after the keys before it, one at a time. */
	private run(task: () => Promise<void>): void {
		const mine = this.busy = (this.busy ?? Promise.resolve()).then(() => raceTimeout(task(), TASK_MS)).catch(() => { }).finally(() => {
			if (this.busy === mine) {
				this.busy = undefined;
			}
		});
	}

	/** Waits until the app has drawn the keys sent so far. */
	private async settled(): Promise<IAgentDraft | undefined> {
		for (const start = Date.now(); Date.now() - start < 600;) {
			const sent = Date.now() - this.lastSent, drawn = Date.now() - this.lastDrawn;
			// drawn after the last key and quiet since; a key that changes nothing draws nothing
			if (sent >= 80 && (drawn < sent ? drawn >= 40 : sent >= 300)) {
				break;
			}
			await timeout(10);
		}
		return this.read();
	}

	private async extend(key: string, move: string): Promise<void> {
		const starts = typeof this.anchor !== 'number';
		const draft = starts || key === 'ArrowUp' || key === 'ArrowDown' ? await this.settled() : this.read();
		if (!draft) {
			return;
		}
		if (starts) {
			this.select(draft.cursor, draft);
		}
		// Up on the first row and Down on the last would bring an old message into the draft
		const y = this.term.buffer.active.cursorY;
		if (key === 'ArrowUp' && y === draft.rows[0].y) {
			move = MOVES.Home;
		} else if (key === 'ArrowDown' && y === draft.rows[draft.rows.length - 1].y) {
			move = MOVES.End;
		}
		this.send(move);
	}

	private range(draft: IAgentDraft): [number, number] {
		return this.anchor === undefined ? [0, 0] : this.anchor === 'all' ? [0, draft.text.length]
			: [Math.min(this.anchor, draft.cursor), Math.max(this.anchor, draft.cursor)];
	}

	/** The draft once drawn, when the selection still belongs to its text. */
	private async selection(): Promise<IAgentDraft | undefined> {
		if (this.anchor === undefined) {
			return undefined;
		}
		const draft = await this.settled();
		if (draft && this.anchor !== undefined && draft.text.trimEnd() === this.selectedText.trimEnd()) {
			return draft;
		}
		this.select(undefined);
		return undefined;
	}

	/** Returns whether all of the selection is on the clipboard. */
	private async copy(): Promise<boolean> {
		const draft = await this.selection();
		if (!draft) {
			return false;
		}
		await this.clipboard.writeText(draft.text.slice(...this.range(draft)));
		if (this.anchor === 'all' && draft.partial) {
			this.notifications.info(localize('agentKeys.partial', "This message is longer than its box: only the visible part was copied."));
			return false;
		}
		return true;
	}

	private async remove(): Promise<void> {
		const draft = await this.selection();
		if (!draft) {
			return;
		}
		const [start, end] = this.range(draft);
		this.removed = { before: draft.text, after: draft.text.slice(0, start) + draft.text.slice(end) };
		this.send(this.anchor === 'all' ? clearKeys(draft) : (draft.cursor === end ? BACKSPACE : DELETE).repeat(keyCount(draft.text.slice(start, end))));
		this.select(undefined);
	}

	/** One undo of the app; a deleted selection comes back whole (Codex takes it back piece by piece). */
	private async undo(): Promise<void> {
		let draft = await this.settled();
		const removed = draft?.text.trimEnd() === this.removed?.after.trimEnd() ? this.removed : undefined;
		this.removed = undefined;
		if (!draft) {
			return;
		}
		if (!removed || draft.app !== AgentApp.Codex) {
			this.send(UNDO[draft.app]);
			return;
		}
		// Some steps change nothing that shows (a delete on an empty row): only several in a row mean there is no more to undo.
		const until = Date.now() + TASK_MS - 1000;
		for (let same = 0; draft && same < 3 && Date.now() < until;) {
			const text: string = draft.text;
			this.send(UNDO[draft.app]);
			draft = await this.settled();
			if (draft?.text === text) {
				await timeout(100);   // or it was only slow to draw
				draft = this.read();
			}
			if (draft?.text.trimEnd() === removed.before.trimEnd()) {
				return;
			}
			same = draft?.text === text ? same + 1 : 0;
		}
	}

	/** Left and Right with a selection go to its start and its end. */
	private async collapse(toStart: boolean): Promise<void> {
		const draft = await this.selection();
		if (draft) {
			const to = this.range(draft)[toStart ? 0 : 1];
			this.send((to < draft.cursor ? LEFT : RIGHT).repeat(keyCount(draft.text.slice(Math.min(to, draft.cursor), Math.max(to, draft.cursor)))));
		}
		this.select(undefined);
	}

	private async paste(): Promise<void> {
		const until = Date.now() + TASK_MS;
		const text = await this.clipboard.readText();
		const paths = text ? [] : await this.copiedFiles();
		if (!text && !paths.length) {
			const picture = await this.clipboard.readImage();
			if (!picture.length) {
				return;
			}
			try {
				paths.push((await this.savePicture(picture)).fsPath);
			} catch (error) {
				this.notifications.error(localize('agentKeys.picture', "The picture could not be pasted: {0}", String(error)));
				return;
			}
		}
		const tags = this.tags().length, replaces = this.anchor !== undefined;
		const shellPaths = await Promise.all(paths.map(path => this.shellPath(path)));
		await this.remove();
		if (Date.now() > until) {
			return;   // later keys went ahead: a paste now would land between them
		}
		if (text) {
			this.term.paste(text);
		}
		shellPaths.forEach((path, i) => {
			if (i) {
				this.send(' ');
			}
			this.term.paste(/^[\w./:\\-]+$/.test(path) ? path : `"${path}"`);   // each on its own: only a paste that is just a path is attached
		});
		this.remember(paths.filter(path => PICTURE.test(path)), replaces ? 0 : tags);   // the next key need not wait for it
	}

	private get name(): string {
		return this.ctx.instance.shellLaunchConfig.name ?? this.ctx.instance.title;
	}

	/** The picture numbers in the draft, up to the cursor. */
	private tags(): number[] {
		const draft = this.read();
		return draft ? Array.from(draft.text.slice(0, draft.cursor).matchAll(/\[Image #(\d+)\]/g), m => Number(m[1])) : [];
	}

	/** Notes which numbers the app gave the pictures, once it shows them. */
	private async remember(pictures: string[], before: number): Promise<void> {
		for (let i = 0; pictures.length && i < 30; i++) {
			await timeout(100);
			const tags = this._store.isDisposed ? [] : this.tags();
			if (tags.length >= before + pictures.length) {
				const files = pasted.get(this.name) ?? new Map<number, string>();
				tags.slice(-pictures.length).forEach((n, k) => files.set(n, pictures[k]));
				pasted.set(this.name, files);
				return;
			}
		}
	}

	/** Files copied in the editor, or the file copied in Windows Explorer (it names only the first of several). */
	private async copiedFiles(): Promise<string[]> {
		const files = (await this.clipboard.readResources()).filter(r => r.scheme === Schemas.file).map(r => r.fsPath);
		if (files.length) {
			return files;
		}
		const name = (await this.native.readClipboardBuffer('FileNameW')).buffer;
		const path = new TextDecoder('utf-16le').decode(name).split('\0')[0];
		return path ? [path] : [];
	}

	/** The path as the shell in this terminal sees it. */
	private async shellPath(path: string): Promise<string> {
		if (!/wsl/i.test(this.ctx.instance.shellLaunchConfig.executable ?? '')) {
			return path;
		}
		const inWsl = /^\\\\wsl(?:\$|\.localhost)\\[^\\]+(\\.*)$/i.exec(path);
		if (inWsl) {
			return inWsl[1].replace(/\\/g, '/');
		}
		if (!/^[a-z]:\\/i.test(path)) {
			return path;
		}
		// Only the drive is asked for: the editor's conversion drops characters like & from names.
		const drive = path.slice(0, 3);
		const root = await raceTimeout(Promise.resolve(this.ctx.processManager.backend?.getWslPath(drive, 'win-to-unix')), 2000);
		const mount = root?.replace(/^'|'$/g, '');
		return (mount?.startsWith('/') ? mount.replace(/\/?$/, '/') : `/mnt/${drive[0].toLowerCase()}/`) + path.slice(3).replace(/\\/g, '/');
	}

	private async savePicture(picture: Uint8Array): Promise<URI> {
		const folder = joinPath(this.environment.cacheHome, 'pasted-pictures');
		const file = joinPath(folder, `picture-${Date.now()}.png`);
		await this.files.writeFile(file, VSBuffer.wrap(picture));
		// Pictures older than a week go; the chats keep their own copy.
		this.files.resolve(folder, { resolveMetadata: true }).then(stat => Promise.all((stat.children ?? [])
			.filter(child => /^picture-\d+\.png$/.test(child.name) && child.mtime < Date.now() - KEEP_PICTURES_MS)
			.map(child => this.files.del(child.resource)))).catch(() => { });
		return file;
	}

	private select(anchor: number | 'all' | undefined, draft?: IAgentDraft): void {
		this.anchor = anchor;
		this.selectedText = draft?.text ?? '';
		if (anchor !== undefined) {
			this.term.clearSelection();
		}
		this.draw();
	}

	private draw(): void {
		const draft = this.anchor === undefined ? undefined : this.read();
		if (!draft || draft.text.trimEnd() !== this.selectedText.trimEnd()) {
			// half a redraw can look like another text: give the app a moment before giving the selection up
			if (this.anchor !== undefined && Date.now() - this.lastSent < 150) {
				timeout(160).then(() => !this._store.isDisposed && this.draw());
				return;
			}
			this.anchor = undefined;
			this.layer.replaceChildren();
			return;
		}
		const [start, end] = this.range(draft);
		const screen = this.layer.parentElement;
		const width = (screen?.clientWidth ?? 0) / this.term.cols, height = (screen?.clientHeight ?? 0) / this.term.rows;
		this.layer.replaceChildren(...draft.rows.flatMap(row => {
			const xs = row.xs.slice(Math.max(0, start - row.start), Math.max(0, end - row.start));
			if (!xs.length) {
				return [];
			}
			const bar = $('div');
			bar.style.cssText = `position:absolute;left:${xs[0] * width}px;top:${row.y * height}px;width:${(xs[xs.length - 1] - xs[0] + 1) * width}px;height:${height}px;background:color-mix(in srgb, var(--vscode-terminal-foreground, var(--vscode-editor-foreground)) 32%, transparent)`;
			return [bar];
		}));
	}
}

registerTerminalContribution(AgentKeys.ID, AgentKeys);
