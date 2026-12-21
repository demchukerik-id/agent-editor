const vscode = require('vscode');
const cp = require('child_process');
const readline = require('readline');

const CDP_TIMEOUT = 30000, RESTART_GAP = 5000;
let stopped = true, relay, restart, lastStart = -Infinity, output;
let nextTab = 0, nextMessage = 0;
const tabs = new Map(), ids = new Map();

const errorText = error => String(error?.message || error).replace(/[\r\n]+/g, ' ');
const log = error => output?.appendLine(errorText(error));

function remember(tab) {
  if (!tabs.has(tab)) {
    const item = { tab, id: `t${++nextTab}`, closed: false, lite: null, readEpoch: 0, channel: undefined };
    tabs.set(tab, item);
    ids.set(item.id, item);
  }
  return tabs.get(tab);
}

function forget(tab) {
  const item = tabs.get(tab);
  if (!item) return;
  item.closed = true;
  tabs.delete(tab);
  ids.delete(item.id);
  item.channel?.dispose(new Error('Browser tab closed'));
}

function syncTabs() {
  const current = new Set(vscode.window.browserTabs);
  for (const tab of current) remember(tab);
  for (const tab of tabs.keys()) if (!current.has(tab)) forget(tab);
}

function bounded(promise, deadline, label) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error(`${label} timed out after 30 s`)), Math.max(1, deadline - Date.now()));
    Promise.resolve(promise).then(resolve, reject).finally(() => clearTimeout(timer));
  });
}

function channelFor(item, deadline) {
  if (item.channel) return bounded(item.channel.ready, deadline, 'CDP session');
  const pending = new Map(), subscriptions = [];
  let session, dead = false, sessionClosed = false, cancelStart;
  const cancelled = new Promise((_, reject) => { cancelStart = reject; });
  const closeSession = () => {
    if (!session || sessionClosed) return;
    sessionClosed = true;
    Promise.resolve().then(() => session.close()).catch(log);
  };
  const channel = {
    ready: undefined, target: undefined, sessionId: undefined,
    get dead() { return dead; },
    dispose(reason = new Error('CDP session closed')) {
      if (dead) return;
      dead = true;
      cancelStart(reason);
      if (item.channel === channel) item.channel = undefined;
      for (const p of pending.values()) { clearTimeout(p.timer); p.reject(reason); }
      pending.clear();
      for (const subscription of subscriptions) subscription.dispose();
      closeSession();
    },
    send(method, params, limit, sessionId) {
      if (dead) return Promise.reject(new Error('CDP session closed'));
      return new Promise((resolve, reject) => {
        const id = ++nextMessage;
        const finish = (error, value) => {
          const entry = pending.get(id);
          if (!entry) return;
          pending.delete(id); clearTimeout(entry.timer);
          error ? reject(error) : resolve(value);
        };
        const timer = setTimeout(() => finish(new Error(`CDP ${method} timed out after 30 s`)), Math.max(1, limit - Date.now()));
        pending.set(id, { resolve, reject, timer, finish });
        const message = { id, method, params };
        if (sessionId) message.sessionId = sessionId;
        Promise.resolve().then(() => {
          if (dead) throw new Error('CDP session closed');
          return session.sendMessage(message);
        }).catch(error => finish(error));
      });
    }
  };
  item.channel = channel;
  channel.ready = (async () => {
    // A late start must be closed too, even if the tab or relay went away while awaiting it.
    const starting = Promise.resolve().then(() => item.tab.startCDPSession());
    starting.then(value => { session = value; if (dead) closeSession(); }, () => {});
    session = await bounded(Promise.race([starting, cancelled]), deadline, 'CDP session');
    if (dead || item.closed) throw new Error('Browser tab or CDP session closed');
    subscriptions.push(session.onDidReceiveMessage(message => {
      const p = pending.get(message?.id);
      if (p) p.finish(message.error ? new Error(message.error.message || JSON.stringify(message.error)) : null, message.result || {});
    }), session.onDidClose(() => { item.needsRead = true; item.readEpoch++; channel.dispose(); }));
    const result = await channel.send('Target.getTargets', {}, deadline);
    const pages = result.targetInfos.filter(target => target.type === 'page');
    if (pages.length !== 1) throw new Error(`Expected one page target for ${item.id}, found ${pages.length}`);
    channel.target = pages[0];
    const attached = await channel.send('Target.attachToTarget', { targetId: channel.target.targetId, flatten: true }, deadline);
    if (!attached.sessionId) throw new Error('CDP attach returned no sessionId');
    channel.sessionId = attached.sessionId;
    return channel;
  })().catch(error => { channel.dispose(error); throw error; });
  return channel.ready;
}

async function handle(message, alive) {
  const checkAlive = () => { if (stopped || !alive()) throw new Error('Browser relay disconnected or Agent Browser deactivated'); };
  checkAlive();
  if (!message || !Number.isSafeInteger(message.id) || typeof message.op !== 'string') throw new Error('Request needs numeric id and op');
  syncTabs();
  if (message.op === 'tabs') return { tabs: [...ids.values()].map(({ id, tab, lite }) => ({ tab: id, url: tab.url, title: tab.title, lite, active: vscode.window.activeBrowserTab === tab })) };
  if (message.op === 'profiles') return { profiles: await profilesFor(Date.now() + CDP_TIMEOUT, checkAlive) };
  // A terminal agent switches the editor's view for the user (Drift, 2026-12-13): the browser canvas, back to the agents,
  // or a browser window over the agents. Only these commands, nothing else.
  if (message.op === 'view') {
    const VIEWS = { browser: 'agentEditor.browser.open', agents: 'agentEditor.browser.leaveCanvas', window: 'agentEditor.browser.openTile' };
    const command = VIEWS[message.view];
    if (!command) throw new Error('view is browser, agents or window');
    await vscode.commands.executeCommand(command);
    return { view: message.view };
  }
  if (message.op === 'open') {
    if (typeof message.url !== 'string' || !message.url.trim()) throw new Error('open needs a URL');
    const deadline = Date.now() + CDP_TIMEOUT;
    const options = { background: true, preserveFocus: true };
    if (message.profile !== undefined) {
      if (typeof message.profile !== 'string' || !message.profile.trim() || /[\r\n\t\0]/.test(message.profile)) throw new Error('open profile needs a nonempty name');
      const profiles = await profilesFor(deadline, checkAlive);
      const profile = profiles.find(profile => profile.name === message.profile);
      if (!profile) throw new Error(`Unknown browser profile: ${message.profile}`);
      options.profile = profile.id;
    }
    checkAlive();
    let abandoned = false, opened;
    const opening = vscode.window.openBrowserTab('about:blank', options).then(tab => {
      opened = tab;
      if (abandoned) return tab.close().then(() => { forget(tab); return tab; });
      return tab;
    });
    let tab;
    try { tab = await bounded(opening, deadline, 'Opening tab'); }
    catch (error) {
      abandoned = true;
      if (opened) { await opened.close().catch(log); forget(opened); }
      throw error;
    }
    const item = remember(tab);
    try {
      checkAlive();
      const channel = await channelFor(item, deadline);
      checkAlive();
      await setLite(item, channel, message.full !== true, deadline, true);
      checkAlive();
      const result = await channel.send('Page.navigate', { url: message.url }, deadline, channel.sessionId);
      if (result.errorText) throw new Error(result.errorText);
      if (message.background === false) {
        checkAlive();
        await showTab(item, channel, deadline, checkAlive);
      }
      return { tab: item.id };
    } catch (error) {
      await tab.close().catch(log);
      forget(tab);
      throw error;
    }
  }
  const item = ids.get(message.tab);
  if (!item) throw new Error(`Unknown browser tab: ${message.tab}`);
  if (message.op === 'close') {
    await bounded(item.tab.close(), Date.now() + CDP_TIMEOUT, 'Closing tab');
    forget(item.tab);
    return {};
  }
  if (!['cdp', 'show', 'lite'].includes(message.op)) throw new Error(`Unknown bridge operation: ${message.op}`);
  if (message.op === 'cdp' && (typeof message.method !== 'string' || !message.method || (message.params !== undefined && (!message.params || typeof message.params !== 'object' || Array.isArray(message.params))))) throw new Error('cdp needs a method and object params');
  const deadline = Date.now() + CDP_TIMEOUT;
  let channel;
  try { channel = await channelFor(item, deadline); }
  catch (error) { throw new Error(`Browser tab is asleep or closed: ${errorText(error)}`); }
  checkAlive();
  if (item.closed) throw new Error('Browser tab closed');
  if (message.op === 'show') {
    await showTab(item, channel, deadline, checkAlive);
    return {};
  }
  if (message.op === 'lite' && typeof message.enabled !== 'boolean') throw new Error('lite needs boolean enabled');
  const send = async () => {
    if (item.showPreparation) {
      await bounded(item.showPreparation, deadline, 'Preparing shown tab');
      checkAlive();
    }
    if (message.op === 'lite') {
      await setLite(item, channel, message.enabled, deadline);
      return {};
    }
    const expression = message.params?.expression || '';
    if (item.needsRead && (/agent-browser:(locate|focus|click|type|key)/.test(expression) || ['Input.dispatchMouseEvent', 'Input.insertText', 'Input.dispatchKeyEvent'].includes(message.method))) {
      throw new Error(item.needsRead === 'show' ? 'Tab reloaded when shown; read the page again' : 'Tab reloaded after sleep; read the page again');
    }
    const readEpoch = item.readEpoch;
    const result = await channel.send(message.method, message.params || {}, deadline, channel.sessionId);
    if (message.method === 'Runtime.evaluate' && expression.includes('/* agent-browser:read */') && !result.exceptionDetails) {
      if (channel.dead) throw new Error('CDP session closed during read');
      if (readEpoch !== item.readEpoch) throw new Error('Tab reloaded during read; read the page again');
      item.needsRead = false;
    }
    return { result };
  };
  try {
    return await send();
  } catch (error) {
    if (!channel.dead || item.closed || stopped || !alive()) throw error;
    // A lost response does not prove a script or input had no effect.
    const repeatable = message.op === 'lite' || message.method === 'Page.captureScreenshot' ||
      (message.method === 'Runtime.evaluate' && message.retrySafe === true);
    if (!repeatable) throw new Error('Browser tab is asleep or closed; call may have run; read the page again before retrying');
    try {
      channel = await channelFor(item, deadline);
      checkAlive();
      return await send();
    } catch (retryError) {
      throw new Error(`Browser tab is asleep or closed: ${errorText(retryError)}`);
    }
  }
}

async function profilesFor(deadline, checkAlive) {
  const commands = await bounded(vscode.commands.getCommands(true), deadline, 'Finding profile capability');
  checkAlive();
  if (!commands.includes('agentEditor.browser.profiles')) throw new Error('Profiles are not supported by this editor');
  const profiles = await bounded(vscode.commands.executeCommand('agentEditor.browser.profiles'), deadline, 'Listing profiles');
  checkAlive();
  const names = new Set(), ids = new Set();
  if (!Array.isArray(profiles)) throw new Error('Editor returned an invalid profiles list');
  return profiles.map(profile => {
    if (!profile || typeof profile.id !== 'string' || !profile.id.trim() || /[\r\n\t\0]/.test(profile.id) ||
        typeof profile.name !== 'string' || !profile.name.trim() || /[\r\n\t\0]/.test(profile.name) || names.has(profile.name) || ids.has(profile.id)) {
      throw new Error('Editor returned invalid or ambiguous profiles');
    }
    names.add(profile.name); ids.add(profile.id);
    return { id: profile.id, name: profile.name };
  });
}

async function setLite(item, channel, enabled, deadline, optional = false) {
  try {
    // Editor method on the page session: the root session only answers Browser.* and Target.* methods.
    await channel.send('AgentEditor.setLiteMode', { enabled }, deadline, channel.sessionId);
    item.lite = enabled;
  } catch (error) {
    if (!optional || !/method.*(not found|unknown)|unknown.*method|wasn't found|-32601/i.test(errorText(error))) throw error;
  }
}

async function showTab(item, channel, deadline, checkAlive) {
  const viewId = channel.target.vscodeBrowserViewId;
  if (!viewId) throw new Error('Editor did not expose the browser view id needed to show this tab');
  const commands = await bounded(vscode.commands.getCommands(true), deadline, 'Finding show command');
  checkAlive();
  if (channel.dead) throw new Error('Browser tab or CDP session closed');
  if (item.lite || item.showPreparation) {
    if (!item.showPreparation) {
      item.showPreparation = (async () => {
        try {
          // Leave time to show the page even if this optional preparation fails.
          const prepareDeadline = Math.min(deadline, Date.now() + 5000);
          await setLite(item, channel, false, prepareDeadline);
          checkAlive();
          item.needsRead = 'show';
          item.readEpoch++;
          await channel.send('Page.reload', {}, prepareDeadline, channel.sessionId);
        } catch (error) { log(error); }
      })().finally(() => { item.showPreparation = undefined; });
    }
    await bounded(item.showPreparation, deadline, 'Preparing shown tab');
    checkAlive();
    if (item.closed) throw new Error('Browser tab closed');
  }
  if (commands.includes('agentEditor.browser.showTab')) {
    await bounded(vscode.commands.executeCommand('agentEditor.browser.showTab', viewId), deadline, 'Showing browser page');
  } else {
    await bounded(vscode.commands.executeCommand('vscode.open', vscode.Uri.from({ scheme: 'vscode-browser', path: `/${viewId}` }), { preserveFocus: false, preview: false }), deadline, 'Showing tab');
  }
}

function scheduleRestart() {
  if (stopped || restart) return;
  restart = setTimeout(() => { restart = undefined; startRelay(); }, Math.max(0, RESTART_GAP - (Date.now() - lastStart)));
}

function startRelay() {
  if (stopped || relay) return;
  lastStart = Date.now();
  let child;
  try {
    const distro = vscode.workspace.getConfiguration('agentBrowser').get('wslDistro', '').trim() || vscode.workspace.getConfiguration('agentEditor').get('wslDistro', '').trim();
    // A second editor (a test copy) names its own socket, so it never takes the user's editor's relay.
    const sock = vscode.workspace.getConfiguration('agentBrowser').get('socket', '').trim();
    if (sock && !/^\/[\w./-]+$/.test(sock)) throw new Error(`agentBrowser.socket must be an absolute WSL path: ${sock}`);
    const command = sock ? `AGENT_BROWSER_SOCK='${sock}' exec agent-browser relay` : 'exec agent-browser relay';
    child = cp.spawn('wsl.exe', [...(distro ? ['-d', distro] : []), '-e', 'bash', '-lc', command], { stdio: ['pipe', 'pipe', 'pipe'], windowsHide: true });
  } catch (error) { log(error); scheduleRestart(); return; }
  relay = child;
  let ended = false, closing = false, stderr = '';
  const lines = readline.createInterface({ input: child.stdout, crlfDelay: Infinity });
  function died(error) {
    if (ended) return;
    ended = true;
    lines.close();
    if (relay === child) relay = undefined;
    for (const item of ids.values()) item.channel?.dispose(new Error('Browser relay disconnected'));
    if (!stopped) log(error || stderr || 'Browser relay exited');
    scheduleRestart();
  }
  function fail(error) {
    if (closing || ended) return;
    closing = true;
    log(error);
    for (const item of ids.values()) item.channel?.dispose(new Error('Browser relay disconnected'));
    // An error event does not mean the process exited. Wait for close before replacing it.
    child.kill();
  }
  child.on('error', fail);
  child.on('exit', () => { closing = true; });
  child.on('close', (code, signal) => died(`Browser relay exited (${signal || code})${stderr ? ': ' + stderr : ''}`));
  child.stdin.on('error', fail);
  child.stdout.on('error', fail);
  child.stderr.on('error', fail);
  child.stderr.on('data', chunk => { stderr = (stderr + chunk).slice(-2000); });
  lines.on('line', line => {
    if (stopped || closing || ended || relay !== child) return;
    let message;
    try { message = JSON.parse(line); }
    catch (error) { fail(new Error('Invalid JSON from browser relay')); return; }
    const reply = body => {
      if (!stopped && !closing && !ended && relay === child) child.stdin.write(JSON.stringify({ id: message?.id, ...body }) + '\n');
    };
    Promise.resolve().then(() => {
      if (stopped || closing || ended || relay !== child) throw new Error('Browser relay disconnected');
      return handle(message, () => !closing && !ended && relay === child);
    }).then(result => reply({ ok: true, ...result }), error => reply({ ok: false, error: errorText(error) }));
  });
}

async function openBrowser() {
  if (stopped) return;
  const commands = await vscode.commands.getCommands(true);
  if (stopped) return;
  await vscode.commands.executeCommand(commands.includes('agentEditor.browser.open') ? 'agentEditor.browser.open' : 'workbench.action.browser.open');
}

function activate(context) {
  stopped = false;
  output = vscode.window.createOutputChannel('Agent Browser');
  const launcher = vscode.window.createTreeView('agentBrowser.launcher', { treeDataProvider: { getChildren: () => [], getTreeItem: value => value } });
  context.subscriptions.push(output, launcher,
    launcher.onDidChangeVisibility(event => {
      if (!event.visible) return;
      openBrowser().catch(log);
      Promise.resolve(vscode.commands.executeCommand('workbench.view.extension.agentFilesSessions')).catch(log);
    }),
    vscode.commands.registerCommand('agentBrowser.open', openBrowser),
    vscode.window.onDidOpenBrowserTab(remember), vscode.window.onDidCloseBrowserTab(forget));
  syncTabs();
  startRelay();
}

function deactivate() {
  stopped = true;
  clearTimeout(restart); restart = undefined;
  for (const item of ids.values()) item.channel?.dispose(new Error('Agent Browser deactivated'));
  tabs.clear(); ids.clear();
  const child = relay; relay = undefined;
  if (child) { child.stdin.end(); child.kill(); }
}

module.exports = { activate, deactivate };
