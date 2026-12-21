// Real extension code, stubbed VS Code/WSL/CDP. No editor, installation or user state.
const assert = require('assert/strict');
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const { EventEmitter } = require('events');
const { PassThrough, Writable } = require('stream');
const extension = fs.readFileSync(path.join(__dirname, '../extension/extension.js'), 'utf8');
const manifest = JSON.parse(fs.readFileSync(path.join(__dirname, '../extension/package.json'), 'utf8'));
const tick = () => new Promise(resolve => setImmediate(resolve));
const plain = value => JSON.parse(JSON.stringify(value));
let passed = 0;
function check(name, fn) { fn(); passed++; console.log('PASS ' + name); }
function event() {
  const listeners = new Set();
  return { on(fn) { listeners.add(fn); return { dispose() { listeners.delete(fn); } }; },
    fire(value) { for (const fn of [...listeners]) fn(value); } };
}

function host(settings = {}) {
  let now = 0, timerId = 0, requestId = 0, uuid = 0;
  const timers = new Map(), children = [], calls = [], starts = [], logs = [], replies = new Map(), operations = [];
  const onOpen = event(), onClose = event(), visible = event();
  const commands = new Map();
  const h = { timers, children, calls, starts, logs, operations, core: false, spawnError: false };
  const vscode = {
    Uri: { from: plain },
    workspace: { getConfiguration(section) { return { get(key, fallback) { return settings[section + '.' + key] ?? fallback; } }; } },
    commands: {
      registerCommand(id, fn) { commands.set(id, fn); return { dispose() { commands.delete(id); } }; },
      async getCommands() { if(h.delayCommands) await new Promise(resolve=>{h.resolveCommands=resolve}); return [...(h.core ? ['agentEditor.browser.open'] : []), ...(h.showCommand ? ['agentEditor.browser.showTab'] : []), ...(h.profiles ? ['agentEditor.browser.profiles'] : [])]; },
      async executeCommand(...args) {
        calls.push(plain(args));operations.push(args[0]);
        if (args[0] === 'agentEditor.browser.profiles') {
          if(h.profilesError) throw Error('profile registry failed');
          if(h.delayProfiles) await new Promise(resolve=>{h.resolveProfiles=resolve});
          return h.profileEntries || [{id:'work-id',name:'Work'},{id:'personal-id',name:'Personal'}];
        }
        if (args[0] === 'agentEditor.browser.showTab') {
          if (h.showError) throw Error('browser page failed');
          const tab=vscode.window.browserTabs.find(t=>t.uuid===args[1]);
          assert(tab);tab.browserPage=true;vscode.window.activeBrowserTab=tab;
        }
        if (args[0] === 'vscode.open') vscode.window.activeBrowserTab = vscode.window.browserTabs.find(t => '/' + t.uuid === args[1].path);
      }
    },
    window: {
      browserTabs: [], activeBrowserTab: undefined,
      createOutputChannel() { return { appendLine(line) { logs.push(line); }, dispose() {} }; },
      createTreeView(id) { assert.equal(id, 'agentBrowser.launcher'); return { onDidChangeVisibility: visible.on, dispose() {} }; },
      onDidOpenBrowserTab: onOpen.on, onDidCloseBrowserTab: onClose.on,
      async openBrowserTab(url, options) {
        h.lastOpen = plain(options);
        const tab = h.addTab(url);
        if (!options.background) vscode.window.activeBrowserTab = tab;
        if (h.delayOpen) await new Promise(resolve => { h.resolveOpen = resolve; });
        return tab;
      }
    }
  };
  h.addTab = (url = 'https://fixture.invalid') => {
    const tab = { uuid: 'view-' + ++uuid, url, title: 'Page ' + uuid, sessions: [], starts: 0,
      async close() { vscode.window.browserTabs = vscode.window.browserTabs.filter(t => t !== tab); onClose.fire(tab); },
      startCDPSession() {
        tab.starts++;
        if (tab.failStart) return Promise.reject(Error('wake failed'));
        const received = event(), closed = event();
        const session = { messages: [], closes: 0,
          onDidReceiveMessage: received.on, onDidClose: closed.on,
          receive: received.fire, sleep: () => closed.fire(),
          async close() { session.closes++; closed.fire(); },
          async sendMessage(message) {
            session.messages.push(plain(message));operations.push(message.method);
            if (message.method === 'Fixture.hang') return;
            if (message.method === tab.sleepOnceMethod && !tab.sleptOnce) { tab.sleptOnce = true; closed.fire(); return; }
            if (message.method === tab.sleepAlwaysMethod) { closed.fire(); return; }
            if (message.method === 'Fixture.sendFailure') throw Error('send failed');
            let result;
            if (message.method === 'Target.getTargets') result = { targetInfos: [{ targetId: tab.uuid + '-target', type: 'page', vscodeBrowserViewId: tab.uuid }] };
            else if (message.method === 'Target.attachToTarget') {
              assert.equal(message.params.flatten, true); assert.equal(message.sessionId, undefined);
              result = { sessionId: tab.uuid + '-attached' };
            } else if (message.method === 'AgentEditor.setLiteMode') {
              assert.equal(message.sessionId, tab.uuid + '-attached');   // the root session has no such method in the editor
              if (tab.sleepDuringLite) { tab.sleepDuringLite = false; closed.fire(); return; }
              if (h.hangLiteOff && message.params.enabled === false) return;
              if (h.noLite) { queueMicrotask(() => received.fire({id:message.id,error:{message:'Method not found'}})); return; }
              tab.lite = message.params.enabled; result = {};
            } else {
              if (message.method === 'Page.navigate') tab.url = message.params.url;
              assert.equal(message.sessionId, tab.uuid + '-attached');
              result = { value: 42, echo: message.params };
            }
            if(tab.delayRead && message.params?.expression?.includes('/* agent-browser:read */')) { tab.resolveRead=()=>received.fire({id:message.id,result});return; }
            if(tab.delayReload && message.method==='Page.reload') { tab.resolveReload=()=>received.fire({id:message.id,result});return; }
            queueMicrotask(() => {
              received.fire(message.method === 'Fixture.protocolError' ? { id: message.id, error: { message: 'CDP rejected method' } } : { id: message.id, result });
              if (tab.sleepAfterRead && message.params?.expression?.includes('/* agent-browser:read */')) { tab.sleepAfterRead = false; closed.fire(); }
            });
          }
        };
        tab.sessions.push(session);
        if (tab.delayStart) return new Promise(resolve => { tab.resolveStart = () => resolve(session); });
        return Promise.resolve(session);
      }
    };
    vscode.window.browserTabs.push(tab); onOpen.fire(tab);
    return tab;
  };
  const cp = { spawn(exe, args, options) {
    starts.push({ exe, args: plain(args), options: plain(options), at: now });
    if (h.spawnError) throw Error('WSL missing');
    const child = new EventEmitter();
    child.exitCode = null; child.signalCode = null; child.kills = 0;
    child.stdout = new PassThrough(); child.stderr = new PassThrough();
    let input = '';
    child.stdin = new Writable({ write(chunk, _encoding, done) {
      input += chunk;
      while (input.includes('\n')) {
        const at = input.indexOf('\n'), message = JSON.parse(input.slice(0, at)); input = input.slice(at + 1);
        const resolve = replies.get(message.id); replies.delete(message.id);
        if (resolve) resolve(message);
      }
      done();
    } });
    child.crash = (code = 1) => { child.exitCode = code; child.emit('exit', code, null); child.emit('close', code, null); };
    child.kill = () => { child.kills++; child.signalCode = 'SIGTERM'; queueMicrotask(() => child.crash(null)); return true; };
    children.push(child); return child;
  } };
  const exported = { exports: {} };
  vm.runInNewContext(extension, { module: exported, console, Promise, Date: { now: () => now },
    require: name => name === 'vscode' ? vscode : name === 'child_process' ? cp : require(name),
    setTimeout(fn, ms) { const id = ++timerId; timers.set(id, { fn, at: now + ms, ms }); return id; },
    clearTimeout(id) { timers.delete(id); }
  }, { filename: 'extension.js' });
  const subscriptions = [];
  h.activate = () => exported.exports.activate({ subscriptions });
  h.stop = () => { exported.exports.deactivate(); for (const s of subscriptions) s.dispose(); };
  h.advance = async ms => {
    now += ms;
    for (const [id, timer] of [...timers]) if (timer.at <= now) { timers.delete(id); timer.fn(); }
    await tick(); await tick();
  };
  h.send = message => {
    const id = ++requestId;
    const reply = new Promise(resolve => replies.set(id, resolve));
    children.at(-1).stdout.write(JSON.stringify({ id, ...message }) + '\n');
    return reply;
  };
  h.request = async message => { const reply = await h.send(message); assert.equal(reply.ok, true, reply.error); return reply; };
  h.visible = flag => visible.fire({ visible: flag });
  h.commands = commands; h.vscode = vscode;
  return h;
}

(async () => {
  check('manifest declares the proposed API and startup activation', () => {
    assert.equal(manifest.publisher + '.' + manifest.name, 'local.agent-browser');
    assert.deepEqual(manifest.enabledApiProposals, ['browser']); assert(manifest.activationEvents.includes('onStartupFinished'));
    assert.equal(manifest.contributes.configuration.properties['agentBrowser.wslDistro'].default, '');
  });
  for (const [settings, prefix] of [
    [{ 'agentBrowser.wslDistro': 'Agents', 'agentEditor.wslDistro': 'AgentEditorTest' }, ['-d', 'Agents']],
    [{ 'agentEditor.wslDistro': 'AgentEditorTest' }, ['-d', 'AgentEditorTest']],
    [{}, []],
  ]) {
    const h = host(settings); h.activate();
    check('relay distro precedence: ' + (prefix[1] || 'default'), () => {
      assert.deepEqual(h.starts[0].args, [...prefix, '-e', 'bash', '-lc', 'exec agent-browser relay']);
      assert.equal(h.starts[0].exe, 'wsl.exe'); assert.deepEqual(h.starts[0].options.stdio, ['pipe','pipe','pipe']);
    }); h.stop(); await tick();
  }
  { const h = host({ 'agentBrowser.socket': '/home/u/.local/state/agent-browser-test/sock' }); h.activate();
    check('a test editor with its own socket starts its relay there', () => {
      assert.deepEqual(h.starts[0].args, ['-e', 'bash', '-lc', "AGENT_BROWSER_SOCK='/home/u/.local/state/agent-browser-test/sock' exec agent-browser relay"]);
    }); h.stop(); await tick(); }
  { const h = host({ 'agentBrowser.socket': "/tmp/x'; rm -rf ~" }); h.activate();
    check('a socket path with shell characters starts no relay', () => assert.equal(h.starts.length, 0)); h.stop(); await tick(); }
  const h = host(), existing = h.addTab(); h.activate();
  check('activation starts one relay and no idle timer or CDP session', () => {
    assert.equal(h.children.length, 1); assert.equal(h.timers.size, 0); assert.equal(existing.starts, 0);
  });
  let reply = await h.request({ op: 'tabs' });
  check('existing tabs get stable ids on first sight', () => {
    assert.equal(reply.tabs[0].tab, 't1'); assert.equal(reply.tabs[0].active, false); assert.equal(reply.tabs[0].lite,null); assert.equal(existing.starts, 0);
  });
  reply = await h.request({ op: 'open', url: 'https://two.invalid' });
  check('agent open preserves focus by default', () => { assert.equal(reply.tab, 't2'); assert.deepEqual(h.lastOpen, { background: true, preserveFocus: true }); });
  reply = await h.request({ op: 'open', url: 'https://three.invalid', background: false });
  check('foreground open explicitly takes focus', () => { assert.equal(reply.tab, 't3'); assert.deepEqual(h.lastOpen, { background: true, preserveFocus: true }); });
  reply = await h.request({ op: 'tabs' });
  check('tabs reflects active tab and keeps prior ids', () => { assert.deepEqual(reply.tabs.map(t => t.tab), ['t1','t2','t3']); assert.equal(reply.tabs[2].active, true); });
  const opened = h.vscode.window.browserTabs[1];
  check('lite mode is enabled before initial navigation on the page session',()=>{
    assert.deepEqual(opened.sessions[0].messages.map(m=>m.method),['Target.getTargets','Target.attachToTarget','AgentEditor.setLiteMode','Page.navigate']);
    assert.equal(opened.lite,true);assert.equal(reply.tabs[1].lite,true);
  });
  await h.request({op:'lite',tab:'t2',enabled:false});
  check('lite can be switched off later',()=>assert.equal(opened.lite,false));
  opened.sessions[0].sleep();
  await h.request({op:'cdp',tab:'t2',method:'Runtime.evaluate'});
  check('sleep restarts one session without resending persistent lite mode',()=>{
    assert.equal(opened.starts,2);assert(!opened.sessions[1].messages.some(m=>m.method==='AgentEditor.setLiteMode'));
  });
  const stale = await h.send({op:'cdp',tab:'t2',method:'Runtime.evaluate',params:{expression:'/* agent-browser:locate */'}});
  check('wake rejects stale numbered actions before evaluating the page',()=>{assert.equal(stale.ok,false);assert.match(stale.error,/read the page again/)});
  const staleInput = await h.send({op:'cdp',tab:'t2',method:'Input.insertText',params:{text:'wrong'}});
  check('wake between locating and input rejects the old action',()=>{assert.equal(staleInput.ok,false);assert.match(staleInput.error,/read the page again/)});
  for (const action of ['click','type','key']) {
    const staleAction=await h.send({op:'cdp',tab:'t2',method:'Runtime.evaluate',params:{expression:'/* agent-browser:'+action+' */'}});
    check('sleep guards hidden '+action+' before executing page code',()=>{assert.equal(staleAction.ok,false);assert.match(staleAction.error,/read the page again/)});
  }
  await h.request({op:'cdp',tab:'t2',method:'Runtime.evaluate',retrySafe:true,params:{expression:'/* agent-browser:read */'}});
  await h.request({op:'cdp',tab:'t2',method:'Input.insertText',params:{text:'fresh'}});
  opened.sessions[1].sleep();opened.failStart=true;
  const asleep=await h.send({op:'cdp',tab:'t2',method:'Runtime.evaluate'});
  check('failed wake gives a clear asleep or closed error',()=>{assert.equal(asleep.ok,false);assert.match(asleep.error,/asleep or closed/)});
  opened.failStart=false;
  const recovery=host(),recoverTab=recovery.addTab();recovery.activate();recoverTab.sleepOnceMethod='Page.captureScreenshot';
  await recovery.request({op:'cdp',tab:'t1',method:'Page.captureScreenshot'});
  check('close during an in-flight CDP call retries once on a new session',()=>assert.equal(recoverTab.starts,2));
  recoverTab.sleepAlwaysMethod='Page.captureScreenshot';
  const repeated=await recovery.send({op:'cdp',tab:'t1',method:'Page.captureScreenshot'});
  check('a second closed session fails without a retry loop',()=>{assert.equal(repeated.ok,false);assert.match(repeated.error,/asleep or closed/);assert.equal(recoverTab.starts,3)});
  recoverTab.sleepAlwaysMethod=undefined;recoverTab.sleepOnceMethod='Runtime.evaluate';recoverTab.sleptOnce=false;
  const uncertain=await recovery.send({op:'cdp',tab:'t1',method:'Runtime.evaluate',params:{expression:'submitOrder(); console.log("agent-browser:read")'}});
  check('a lost script response is not replayed with possible duplicate effects',()=>{assert.equal(uncertain.ok,false);assert.match(uncertain.error,/may have run/);assert.equal(recoverTab.starts,4)});
  recovery.stop();
  const liteRace=host(),liteTab=liteRace.addTab();liteRace.activate();liteTab.sleepDuringLite=true;
  await liteRace.request({op:'lite',tab:'t1',enabled:true});
  check('lite toggle retries once if its session closes',()=>{assert.equal(liteTab.starts,2);assert.equal(liteTab.lite,true)});liteRace.stop();
  const readRace=host(),readTab=readRace.addTab();readRace.activate();readTab.sleepAfterRead=true;
  await readRace.request({op:'cdp',tab:'t1',method:'Runtime.evaluate',retrySafe:true,params:{expression:'/* agent-browser:read */'}});
  check('sleep after a read response retries the read on the live page',()=>{
    assert.equal(readTab.starts,2);assert(readTab.sessions[1].messages.some(m=>m.params.expression==='/* agent-browser:read */'));
  });readRace.stop();
  const fullHost=host();fullHost.activate();
  await fullHost.request({op:'open',url:'https://full.invalid',full:true});
  check('full open disables lite mode before navigating',()=>{const tab=fullHost.vscode.window.browserTabs[0];assert.equal(tab.lite,false);assert.equal(tab.url,'https://full.invalid')});fullHost.stop();
  const legacy=host();legacy.noLite=true;legacy.activate();
  await legacy.request({op:'open',url:'https://legacy.invalid',full:true});
  check('unknown lite method is attempted once then navigation continues',()=>{
    const tab=legacy.vscode.window.browserTabs[0];assert.equal(tab.url,'https://legacy.invalid');
    assert.equal(tab.sessions[0].messages.filter(m=>m.method==='AgentEditor.setLiteMode').length,1);
    assert.equal(tab.sessions[0].messages.find(m=>m.method==='AgentEditor.setLiteMode').params.enabled,false);
  });legacy.stop();
  const accounts=host();accounts.profiles=true;accounts.activate();
  let listed=await accounts.request({op:'profiles'});
  check('profiles exposes only stable ids and names from the core command',()=>assert.deepEqual(listed.profiles,[{id:'work-id',name:'Work'},{id:'personal-id',name:'Personal'}]));
  await accounts.request({op:'open',url:'https://work.invalid',profile:'Work'});
  check('named profile resolves to the core id before blank-first open',()=>{assert.deepEqual(accounts.lastOpen,{background:true,preserveFocus:true,profile:'work-id'});assert.equal(accounts.vscode.window.browserTabs[0].url,'https://work.invalid')});
  const unknown=await accounts.send({op:'open',url:'https://unknown.invalid',profile:'Unknown'});
  check('unknown profile never opens a default-account tab',()=>{assert.equal(unknown.ok,false);assert.match(unknown.error,/Unknown browser profile/);assert.equal(accounts.vscode.window.browserTabs.length,1)});
  for(const profile of ['',null,7,'bad\nname']) {
    const invalid=await accounts.send({op:'open',url:'https://invalid.invalid',profile});
    check('invalid profile input is rejected: '+JSON.stringify(profile),()=>{assert.equal(invalid.ok,false);assert.equal(accounts.vscode.window.browserTabs.length,1)});
  }
  accounts.profileEntries=[{id:'one',name:'Duplicate'},{id:'two',name:'Duplicate'}];
  const ambiguous=await accounts.send({op:'profiles'});
  check('ambiguous names in the core registry fail rather than selecting an account',()=>{assert.equal(ambiguous.ok,false);assert.match(ambiguous.error,/ambiguous/)});
  accounts.profileEntries=undefined;accounts.profilesError=true;
  const registryFailure=await accounts.send({op:'open',url:'https://invalid.invalid',profile:'Work'});
  check('registry failures propagate without opening a tab',()=>{assert.equal(registryFailure.ok,false);assert.match(registryFailure.error,/profile registry failed/);assert.equal(accounts.vscode.window.browserTabs.length,1)});accounts.stop();
  const unsupportedProfiles=await h.send({op:'profiles'});
  check('profiles command fails clearly without the account capability',()=>{assert.equal(unsupportedProfiles.ok,false);assert.match(unsupportedProfiles.error,/not supported/)});
  for(const action of ['shutdown','relay close']) {
    const pendingProfile=host();pendingProfile.profiles=true;pendingProfile.delayProfiles=true;pendingProfile.activate();
    pendingProfile.send({op:'open',url:'https://cancelled.invalid',profile:'Work'});await tick();
    if(action==='shutdown')pendingProfile.stop();else pendingProfile.children[0].crash();
    pendingProfile.resolveProfiles();await tick();await tick();
    check('profile resolution after '+action+' never opens a tab',()=>assert.equal(pendingProfile.vscode.window.browserTabs.length,0));
    if(action!=='shutdown')pendingProfile.stop();
  }
  const profileTimeout=host();profileTimeout.profiles=true;profileTimeout.delayProfiles=true;profileTimeout.activate();
  const timedProfile=profileTimeout.send({op:'open',url:'https://late-profile.invalid',profile:'Work'});await tick();await profileTimeout.advance(30000);
  const timedProfileReply=await timedProfile;profileTimeout.resolveProfiles();await tick();
  check('profile listing timeout cannot open a tab when a late list arrives',()=>{assert.equal(timedProfileReply.ok,false);assert.match(timedProfileReply.error,/timed out/);assert.equal(profileTimeout.vscode.window.browserTabs.length,0);assert.equal(profileTimeout.timers.size,0)});profileTimeout.stop();
  for(const list of [null,[{id:'same',name:'One'},{id:'same',name:'Two'}],[{id:'bad',name:'line\nbreak'}]]) {
    const malformed=host();malformed.profiles=true;malformed.profileEntries=list===null?{bad:true}:list;malformed.activate();
    const rejected=await malformed.send({op:'profiles'});
    check('malformed profile registry is rejected: '+JSON.stringify(list),()=>{assert.equal(rejected.ok,false);assert.match(rejected.error,/invalid/)});malformed.stop();
  }
  const rejectedProfile = await h.send({ op: 'open', url: 'https://four.invalid', profile: 'work' });
  check('editor without accounts rejects a profile before opening any tab', () => { assert.equal(rejectedProfile.ok, false); assert.match(rejectedProfile.error, /Profiles/); assert.equal(h.vscode.window.browserTabs.length, 3); });
  reply = await h.request({ op: 'cdp', tab: 't1', method: 'Runtime.evaluate', params: { expression: '42' } });
  const session = existing.sessions[0];
  check('first CDP request creates and attaches exactly one flattened page session', () => {
    assert.equal(existing.starts, 1); assert.deepEqual(session.messages.map(m => m.method), ['Target.getTargets','Target.attachToTarget','Runtime.evaluate']);
    assert.equal(session.messages[0].sessionId, undefined); assert.equal(session.messages[2].sessionId, existing.uuid + '-attached'); assert.equal(reply.result.value, 42);
  });
  await Promise.all([h.request({ op:'cdp',tab:'t1',method:'Runtime.evaluate',params:{n:1} }),h.request({ op:'cdp',tab:'t1',method:'Runtime.evaluate',params:{n:2} })]);
  check('concurrent CDP calls reuse one session and carry page sessionId', () => { assert.equal(existing.starts,1); assert.equal(session.messages.filter(m=>m.method==='Target.attachToTarget').length,1); });
  const two = h.vscode.window.browserTabs[1];
  await Promise.all([h.request({op:'cdp',tab:'t2',method:'Runtime.evaluate'}),h.request({op:'cdp',tab:'t2',method:'Runtime.evaluate'})]);
  check('simultaneous first calls cannot create duplicate CDP sessions', () => assert.equal(two.starts,4));
  reply = await h.send({op:'cdp',tab:'t1',method:'Fixture.protocolError'});
  check('CDP protocol failures return clear errors',()=>{assert.equal(reply.ok,false);assert.match(reply.error,/CDP rejected method/)});
  reply = await h.send({op:'cdp',tab:'t1',method:'Fixture.sendFailure'});
  check('transport send failures return errors and clear request timers',()=>{assert.equal(reply.ok,false);assert.match(reply.error,/send failed/);assert.equal(h.timers.size,0)});
  const hung = h.send({op:'cdp',tab:'t1',method:'Fixture.hang'}); await tick(); await h.advance(30000);
  reply = await hung;
  check('CDP call is bounded to 30 seconds',()=>{assert.equal(reply.ok,false);assert.match(reply.error,/timed out after 30 s/);assert.equal(h.timers.size,0)});
  const late = session.messages.at(-1);session.receive({id:late.id,result:{late:true}});
  await h.request({op:'show',tab:'t1'});
  check('legacy show falls back to vscode.open only when the core command is absent',()=>{
    const call=h.calls.filter(c=>c[0]==='vscode.open').at(-1);assert.deepEqual(call[1],{scheme:'vscode-browser',path:'/'+existing.uuid});assert.equal(h.vscode.window.activeBrowserTab,existing);assert.equal(h.vscode.window.browserTabs.length,3);
  });
  existing.url='https://updated.invalid';existing.title='Updated';reply=await h.request({op:'tabs'});
  check('tabs reads current URL and title without starting more sessions',()=>{assert.equal(reply.tabs[0].url,existing.url);assert.equal(reply.tabs[0].title,'Updated');assert.equal(existing.starts,1)});
  const waiting=h.send({op:'cdp',tab:'t2',method:'Fixture.hang'});await tick();await two.close();reply=await waiting;
  check('closing a tab rejects pending calls and disposes its CDP session',()=>{assert.equal(reply.ok,false);assert.match(reply.error,/tab closed/);assert.equal(two.sessions.at(-1).closes,1);assert.equal(h.timers.size,0)});
  reply=await h.send({op:'cdp',tab:'t2',method:'Runtime.evaluate'});
  check('closed tab ids fail clearly',()=>{assert.equal(reply.ok,false);assert.match(reply.error,/Unknown browser tab/)});
  await h.request({op:'close',tab:'t3'});
  check('close operation removes the tab',()=>assert.equal(h.vscode.window.browserTabs.length,1));
  reply=await h.request({op:'open',url:'about:blank'});
  check('closed tab ids are never reused',()=>assert.equal(reply.tab,'t4'));
  for(const message of [{op:'cdp',tab:'t1',method:''},{op:'cdp',tab:'t1',method:'Runtime.evaluate',params:[]},{op:'bogus',tab:'t1'}]) {
    reply=await h.send(message);check('invalid operation is rejected: '+JSON.stringify(message),()=>assert.equal(reply.ok,false));
  }
  h.core=true;h.visible(true);await tick();await tick();
  check('launcher runs core command and restores Agent Sessions sidebar',()=>{assert(h.calls.some(c=>c[0]==='agentEditor.browser.open'));assert(h.calls.some(c=>c[0]==='workbench.view.extension.agentFilesSessions'))});
  h.core=false;await h.commands.get('agentBrowser.open')();
  check('launcher command falls back to the built-in browser command',()=>assert(h.calls.some(c=>c[0]==='workbench.action.browser.open')));
  const before=h.calls.length;h.visible(false);await tick();
  check('hidden launcher does nothing',()=>assert.equal(h.calls.length,before));
  check('settled requests leave zero timers',()=>assert.equal(h.timers.size,0));
  h.children[0].crash();await tick();
  check('relay exit schedules one restart and releases CDP sessions',()=>{assert.equal(h.timers.size,1);assert.equal(session.closes,1)});
  await h.advance(0);
  check('relay can restart immediately after an uptime over 5 seconds',()=>assert.equal(h.children.length,2));
  h.children[1].crash();await h.advance(4999);
  check('relay restart backoff prevents rapid respawn',()=>assert.equal(h.children.length,2));
  await h.advance(1);
  check('relay restarts once at the 5-second boundary',()=>assert.equal(h.children.length,3));
  h.children[2].crash();h.stop();await h.advance(5000);
  check('deactivate cancels restart and never respawns',()=>{assert.equal(h.children.length,3);assert.equal(h.timers.size,0)});
  const failed=host();failed.spawnError=true;failed.activate();await failed.advance(4999);
  check('synchronous spawn failure also observes backoff',()=>assert.equal(failed.starts.length,1));
  await failed.advance(1);check('spawn failure retries at 5 seconds',()=>assert.equal(failed.starts.length,2));failed.stop();
  const delayed=host();const slow=delayed.addTab();slow.delayStart=true;delayed.activate();
  const pending=delayed.send({op:'cdp',tab:'t1',method:'Runtime.evaluate'});await tick();await delayed.advance(30000);reply=await pending;
  check('starting a CDP session also has a timeout',()=>{assert.equal(reply.ok,false);assert.match(reply.error,/timed out/)});
  slow.resolveStart();await tick();await tick();
  check('late CDP session is closed rather than leaked',()=>assert.equal(slow.sessions[0].closes,1));delayed.stop();
  const shutting=host(),starting=shutting.addTab();starting.delayStart=true;shutting.activate();
  shutting.send({op:'cdp',tab:'t1',method:'Runtime.evaluate'});await tick();shutting.stop();await tick();await tick();
  check('shutdown cancels unresolved CDP startup timers immediately',()=>assert.equal(shutting.timers.size,0));
  starting.resolveStart();await tick();await tick();
  check('CDP startup resolving after shutdown is closed',()=>assert.equal(starting.sessions[0].closes,1));
  const orphan=host();orphan.delayOpen=true;orphan.activate();
  orphan.send({op:'open',url:'https://orphan.invalid'});await tick();orphan.children[0].crash();orphan.resolveOpen();await tick();await tick();
  check('open resolving after relay loss closes its blank tab',()=>assert.equal(orphan.vscode.window.browserTabs.length,0));orphan.stop();
  const lateOpen=host();lateOpen.delayOpen=true;lateOpen.activate();
  const timedOpen=lateOpen.send({op:'open',url:'https://late.invalid'});await tick();await lateOpen.advance(30000);
  assert.equal((await timedOpen).ok,false);lateOpen.resolveOpen();await tick();await tick();
  check('open resolving after timeout closes its late blank tab',()=>assert.equal(lateOpen.vscode.window.browserTabs.length,0));lateOpen.stop();
  const queued=host();queued.activate();await tick();queued.send({op:'open',url:'https://late.invalid'});queued.stop();await tick();await tick();
  check('request queued before shutdown cannot create a tab afterward',()=>assert.equal(queued.vscode.window.browserTabs.length,0));
  const lingering=host();lingering.activate();await lingering.advance(6000);
  const old=lingering.children[0];old.kill=()=>{old.kills++;return true};old.stdin.emit('error',Error('broken pipe'));await lingering.advance(0);
  check('relay replacement waits for actual process close after a pipe error',()=>{assert.equal(lingering.children.length,1);assert.equal(old.kills,1);assert.equal(lingering.timers.size,0)});
  old.crash();await lingering.advance(0);
  check('confirmed old relay exit permits exactly one replacement',()=>assert.equal(lingering.children.length,2));lingering.stop();
  for(const depth of [1,2,3]) {
    const race=host(),tab=race.addTab();tab.delayStart=true;race.activate();race.send({op:'cdp',tab:'t1',method:'Runtime.evaluate'});await tick();
    tab.resolveStart();let stop=()=>race.stop();for(let i=0;i<depth;i++){const next=stop;stop=()=>queueMicrotask(next)}stop();await tick();await tick();
    check('CDP resolving during shutdown closes exactly once, microtask '+depth,()=>{assert.equal(tab.sessions[0].closes,1);assert.equal(race.timers.size,0)});
  }
  for(const op of ['cdp','open']) {
    const gone=host(),tab=gone.addTab();gone.activate();await tick();gone.send({op,tab:'t1',method:'Runtime.evaluate',url:'https://orphan.invalid'});gone.children[0].crash();await tick();await tick();
    check('queued '+op+' is dropped when its requesting relay closes',()=>{assert.equal(tab.starts,0);assert.equal(gone.vscode.window.browserTabs.length,1)});gone.stop();
  }
  for(const action of ['shutdown','tab close','relay close']) {
    const showing=host(),tab=showing.addTab();showing.activate();await showing.request({op:'cdp',tab:'t1',method:'Runtime.evaluate'});
    const response=showing.send({op:'show',tab:'t1'});
    queueMicrotask(()=>{if(action==='shutdown')showing.stop();else if(action==='tab close')tab.close();else showing.children[0].crash()});
    await tick();await tick();
    check('show cannot reopen a browser resource after '+action,()=>assert(!showing.calls.some(c=>c[0]==='vscode.open')));
    if(action==='tab close')assert.equal((await response).ok,false);
    if(action!=='shutdown')showing.stop();
  }
  const background=host(),userTab=background.addTab('https://user.invalid');
  background.vscode.window.activeBrowserTab=userTab;background.activate();
  const agentTab=(await background.request({op:'open',url:'https://agent.invalid'})).tab;
  check('background bridge open requests inactive and preserved focus with no forced column',()=>{
    assert.deepEqual(background.lastOpen,{background:true,preserveFocus:true});
    assert.equal(background.vscode.window.activeBrowserTab,userTab);
    assert.equal(background.calls.length,0);
  });
  for(const method of ['Runtime.evaluate','Page.navigate','Page.captureScreenshot','Input.dispatchMouseEvent','Input.insertText']) {
    await background.request({op:'cdp',tab:agentTab,method,params:{}});
  }
  check('CDP startup, reading, navigation, screenshot and input issue no focus operation',()=>{
    assert.equal(background.vscode.window.activeBrowserTab,userTab);
    assert.equal(background.calls.length,0);
    const messages=background.vscode.window.browserTabs[1].sessions[0].messages;
    assert(!messages.some(m=>['Page.bringToFront','Target.activateTarget'].includes(m.method)));
  });
  await background.request({op:'show',tab:agentTab});
  check('show is the bridge operation that explicitly reveals the background resource',()=>{
    assert.equal(background.vscode.window.activeBrowserTab,background.vscode.window.browserTabs[1]);
    assert.equal(background.calls.filter(c=>c[0]==='vscode.open').length,1);
  });background.stop();

  const modern=host(),modernTab=modern.addTab();modern.showCommand=true;modern.activate();
  await modern.request({op:'show',tab:'t1'});
  check('show uses the core command and view id to reveal the existing browser page tab',()=>{
    assert.deepEqual(modern.calls,[['agentEditor.browser.showTab',modernTab.uuid]]);assert.equal(modernTab.browserPage,true);assert.equal(modern.vscode.window.activeBrowserTab,modernTab);assert.equal(modern.vscode.window.browserTabs.length,1);
  });
  modern.showError=true;
  const failedShow=await modern.send({op:'show',tab:'t1'});
  check('core show failures never fall back into an unrelated editor group',()=>{assert.equal(failedShow.ok,false);assert.match(failedShow.error,/browser page failed/);assert(!modern.calls.some(call=>call[0]==='vscode.open'))});modern.stop();
  const modernOpen=host();modernOpen.showCommand=true;modernOpen.activate();
  await modernOpen.request({op:'open',url:'https://shown.invalid',background:false});
  check('open with show uses the same browser-page command',()=>{assert.equal(modernOpen.calls[0][0],'agentEditor.browser.showTab');assert(!modernOpen.calls.some(call=>call[0]==='vscode.open'))});modernOpen.stop();

  for(const action of ['tab close','shutdown','relay close']) {
    const checking=host(),tab=checking.addTab();checking.showCommand=true;checking.activate();
    await checking.request({op:'cdp',tab:'t1',method:'Runtime.evaluate'});checking.delayCommands=true;
    const response=checking.send({op:'show',tab:'t1'});await tick();
    if(action==='tab close')await tab.close();else if(action==='shutdown')checking.stop();else checking.children[0].crash();
    checking.resolveCommands();await tick();await tick();
    check('command lookup resolving after '+action+' cannot show a tab',()=>{assert(!checking.calls.some(call=>['vscode.open','agentEditor.browser.showTab'].includes(call[0])));assert.equal([...checking.timers.values()].filter(timer=>timer.ms!==5000).length,0)});
    if(action==='tab close')assert.equal((await response).ok,false);
    if(action!=='shutdown')checking.stop();
  }
  const lookup=host();lookup.addTab();lookup.showCommand=true;lookup.activate();lookup.delayCommands=true;
  const showTimeout=lookup.send({op:'show',tab:'t1'});await tick();await lookup.advance(30000);
  const timeoutReply=await showTimeout;lookup.resolveCommands();await tick();
  check('show command discovery is bounded and cannot show after timeout',()=>{assert.equal(timeoutReply.ok,false);assert.match(timeoutReply.error,/timed out/);assert.equal(lookup.calls.length,0);assert.equal(lookup.timers.size,0)});lookup.stop();

  const showLite=host();showLite.showCommand=true;showLite.activate();
  const liteId=(await showLite.request({op:'open',url:'https://images.invalid'})).tab;
  showLite.operations.length=0;
  await showLite.request({op:'show',tab:liteId});
  check('show disables lite then reloads once before revealing the browser page',()=>{assert.deepEqual(showLite.operations,['AgentEditor.setLiteMode','Page.reload','agentEditor.browser.showTab']);assert.equal(showLite.vscode.window.browserTabs[0].lite,false)});
  const shownList=await showLite.request({op:'tabs'});
  check('shown lite tab is reported as full',()=>assert.equal(shownList.tabs[0].lite,false));
  const staleShown=await showLite.send({op:'cdp',tab:liteId,method:'Runtime.evaluate',params:{expression:'/* agent-browser:click */'}});
  check('show reload invalidates old numbered actions until a fresh read',()=>{assert.equal(staleShown.ok,false);assert.match(staleShown.error,/read the page again/)});
  showLite.operations.length=0;await showLite.request({op:'show',tab:liteId});
  check('showing the now-full tab again does not reload',()=>assert.deepEqual(showLite.operations,['agentEditor.browser.showTab']));showLite.stop();
  const showFull=host();showFull.showCommand=true;showFull.activate();
  const fullId=(await showFull.request({op:'open',url:'https://full-images.invalid',full:true})).tab;
  showFull.operations.length=0;await showFull.request({op:'show',tab:fullId});
  check('show of an explicit full tab does not change lite mode or reload',()=>assert.deepEqual(showFull.operations,['agentEditor.browser.showTab']));showFull.stop();
  const failedLite=host();failedLite.showCommand=true;failedLite.activate();
  const failedLiteId=(await failedLite.request({op:'open',url:'https://blocked-images.invalid'})).tab;
  failedLite.noLite=true;failedLite.operations.length=0;await failedLite.request({op:'show',tab:failedLiteId});
  check('failed lite-off still reveals the tab without a pointless reload',()=>{assert.deepEqual(failedLite.operations,['AgentEditor.setLiteMode','agentEditor.browser.showTab']);assert.equal(failedLite.vscode.window.activeBrowserTab,failedLite.vscode.window.browserTabs[0]);assert.equal(failedLite.vscode.window.browserTabs[0].lite,true)});failedLite.stop();

  const hangingLite=host();hangingLite.showCommand=true;hangingLite.activate();
  const hangingId=(await hangingLite.request({op:'open',url:'https://timeout-images.invalid'})).tab;
  hangingLite.hangLiteOff=true;
  const hangingShow=hangingLite.send({op:'show',tab:hangingId});await tick();await hangingLite.advance(5000);
  const hangingReply=await hangingShow;
  check('a lite-off timeout leaves time for the actual show command',()=>{assert.equal(hangingReply.ok,true);assert.equal(hangingLite.vscode.window.activeBrowserTab,hangingLite.vscode.window.browserTabs[0]);assert.equal(hangingLite.timers.size,0)});hangingLite.stop();

  const overlap=host();overlap.showCommand=true;overlap.activate();
  const overlapId=(await overlap.request({op:'open',url:'https://overlap.invalid'})).tab;
  overlap.operations.length=0;
  await Promise.all([overlap.request({op:'show',tab:overlapId}),overlap.request({op:'show',tab:overlapId})]);
  check('overlapping shows share one lite-off and reload preparation',()=>{assert.equal(overlap.operations.filter(op=>op==='AgentEditor.setLiteMode').length,1);assert.equal(overlap.operations.filter(op=>op==='Page.reload').length,1)});overlap.stop();

  const oldRead=host();oldRead.showCommand=true;oldRead.activate();
  const oldReadId=(await oldRead.request({op:'open',url:'https://old-read.invalid'})).tab;
  const oldReadTab=oldRead.vscode.window.browserTabs[0];oldReadTab.delayRead=true;
  const inFlightRead=oldRead.send({op:'cdp',tab:oldReadId,method:'Runtime.evaluate',retrySafe:true,params:{expression:'/* agent-browser:read */'}});await tick();
  await oldRead.request({op:'show',tab:oldReadId});oldReadTab.resolveRead();
  const oldReply=await inFlightRead;
  const stillStale=await oldRead.send({op:'cdp',tab:oldReadId,method:'Runtime.evaluate',params:{expression:'/* agent-browser:click */'}});
  check('an old read completion cannot clear a show-reload invalidation',()=>{assert.equal(oldReply.ok,false);assert.match(oldReply.error,/read the page again/);assert.equal(stillStale.ok,false);assert.match(stillStale.error,/read the page again/)});oldRead.stop();
  const newRead=host();newRead.showCommand=true;newRead.activate();
  const newReadId=(await newRead.request({op:'open',url:'https://pending-reload.invalid'})).tab;
  const newReadTab=newRead.vscode.window.browserTabs[0];newReadTab.delayReload=true;
  const pendingShow=newRead.request({op:'show',tab:newReadId});await tick();
  const readAfterShow=newRead.request({op:'cdp',tab:newReadId,method:'Runtime.evaluate',retrySafe:true,params:{expression:'/* agent-browser:read */'}});await tick();
  check('a new read waits until shared show preparation completes',()=>assert(!newReadTab.sessions[0].messages.some(m=>m.params.expression==='/* agent-browser:read */')));
  newReadTab.resolveReload();await Promise.all([pendingShow,readAfterShow]);newRead.stop();

  // Execute the actual CLI-generated hidden action scripts, not fake protocol replies.
  const generated=JSON.parse(require('child_process').execFileSync('python3',['-c',`
import json,runpy,sys
m=runpy.run_path(sys.argv[1]);g=m['click'].__globals__;captured=[]
g['visible']=lambda tab:False
g['evaluate']=lambda tab,expression,*args,**kwargs:captured.append(expression) or True
m['click']('t1',1)
click=captured[-1]
sys.argv=['agent-browser','wait','t1','Example'];m['main']()
print(json.dumps({'click':click,'type':m['in_page_type'](2,'hello'),'select':m['in_page_key'](m['key_params']('Ctrl+A')),'letter':m['in_page_key'](m['key_params']('z')),'enter':m['in_page_key'](m['key_params']('Enter')),'wait':captured[-1]}))
`,path.join(__dirname,'../bin/agent-browser')],{encoding:'utf8',env:{...process.env,AGENT_BROWSER_SOCK:path.join(require('os').tmpdir(),'agent-browser-smoke-'+process.pid+'-missing.sock')}}));
  const fired=[],nativeSets=[],submits=[];
  class SyntheticEvent {
    constructor(type,options={}) { this.type=type;Object.assign(this,options);this.defaultPrevented=false; }
    preventDefault() { if(this.cancelable)this.defaultPrevented=true; }
  }
  class Field {
    constructor() { this._value='';this.selectionStart=0;this.selectionEnd=0;this.isConnected=true;this.readOnly=false;this.disabled=false; }
    get value() { return this._value; }
    set value(value) { nativeSets.push(value);this._value=value; }
    setSelectionRange(a,b) { this.selectionStart=a;this.selectionEnd=b; }
    select() { this.setSelectionRange(0,this.value.length); }
    getAttribute() { return null; }
    matches() { return false; }
    scrollIntoView(options) { assert.equal(options.behavior,'instant'); }
    focus() { dom.document.activeElement=this; }
    dispatchEvent(event) { fired.push(event.type);return !event.defaultPrevented; }
  }
  class TextArea extends Field {}
  const field=new Field();
  Object.defineProperty(field,'value',{get(){return this._value},set(){throw Error('must use native prototype setter')}});
  field.form={elements:[field],querySelectorAll:()=>[],requestSubmit:()=>{submits.push(field.value);for(const fn of submitListeners)fn();}};
  const link={isConnected:true,disabled:false,getAttribute:()=>null,scrollIntoView:options=>assert.equal(options.behavior,'instant'),getBoundingClientRect:()=>({left:20,top:10,width:40,height:20}),focus(){dom.document.activeElement=this},dispatchEvent(event){fired.push(event.type);assert.equal(event.clientX,40);assert.equal(event.clientY,20);return true},matches:()=>true,click(){fired.push('click');dom.location.href='https://fixture.invalid/next'}};
  const submitListeners=new Set();
  const dom={document:{body:{},activeElement:null,addEventListener:(name,fn)=>submitListeners.add(fn),removeEventListener:(name,fn)=>submitListeners.delete(fn),querySelector:selector=>selector.includes('"1"')?link:field},location:{href:'https://fixture.invalid'},HTMLInputElement:Field,HTMLTextAreaElement:TextArea,PointerEvent:SyntheticEvent,MouseEvent:SyntheticEvent,KeyboardEvent:SyntheticEvent,InputEvent:SyntheticEvent,Event:SyntheticEvent};
  vm.runInNewContext(generated.click,dom);
  check('hidden click sends pointer/mouse prelude and one native activation without a frame',()=>{assert.deepEqual(fired,['pointerover','pointerenter','mouseover','mouseenter','pointerdown','mousedown','pointerup','mouseup','click']);assert.equal(dom.location.href,'https://fixture.invalid/next')});
  fired.length=0;vm.runInNewContext(generated.type,dom);
  check('hidden typing uses the native setter and input/change events',()=>{assert.equal(field.value,'hello');assert.deepEqual(nativeSets,['hello']);assert.deepEqual(fired,['beforeinput','input','change'])});
  vm.runInNewContext(generated.select,dom);vm.runInNewContext(generated.letter,dom);vm.runInNewContext(generated.enter,dom);
  check('hidden select-all and printable key replace selection and Enter submits once',()=>{assert.equal(field.value,'z');assert.deepEqual(submits,['z'])});
  field.dispatchEvent=event=>{if(event.type==='keydown')field.form.requestSubmit();return true};
  vm.runInNewContext(generated.enter,dom);
  check('Enter handler submission is observed so implicit submit is not repeated',()=>assert.deepEqual(submits,['z','z']));
  let buttonClicks=0;field.dispatchEvent=()=>true;field.matches=()=>true;field.click=()=>buttonClicks++;
  vm.runInNewContext(generated.enter,dom);
  check('Enter activates a focused button before implicit form submission',()=>{assert.equal(buttonClicks,1);assert.deepEqual(submits,['z','z'])});
  field.disabled=true;
  check('hidden key refuses a focused control that became disabled',()=>assert.throws(()=>vm.runInNewContext(generated.enter,dom),/disabled/));
  field.disabled=false;
  field.matches=()=>false;field.form.querySelectorAll=()=>[{type:'submit',disabled:true},{type:'submit',disabled:false}];
  vm.runInNewContext(generated.enter,dom);
  check('hidden Enter does not bypass a disabled default submit button',()=>assert.deepEqual(submits,['z','z']));
  field.form.querySelectorAll=()=>[];
  field.dispatchEvent=event=>{if(['input','change'].includes(event.type))field.form.requestSubmit();return true};
  const changeOutcome=vm.runInNewContext(generated.type,dom);
  check('typing does not fire change after an input handler already submitted',()=>{assert.equal(changeOutcome.submitted,true);assert.equal(submits.length,3)});
  check('wait reads hidden-page text synchronously when innerText is empty',()=>assert.equal(vm.runInNewContext(generated.wait,{document:{body:{innerText:'',textContent:'Example Domain'}}}),true));

  // Execute the actual snapshot script in a DOM-shaped fixture, rather than just its fake reply.
  const source=fs.readFileSync(path.join(__dirname,'../bin/agent-browser'),'utf8');
  const snapshot=/SNAPSHOT = r'''([\s\S]*?)'''/.exec(source)[1];
  function element(tag,attrs={},extra={}) {
    return {tagName:tag.toUpperCase(),innerText:'',labels:null,...extra,
      getAttribute:k=>attrs[k]??null,setAttribute:(k,v)=>{attrs[k]=v},removeAttribute:k=>{delete attrs[k]},
      getBoundingClientRect:()=>({width:20,height:10}),checkVisibility:()=>!extra.hidden,attrs};
  }
  const elements=[element('a',{'href':'/docs'},{innerText:'Docs'}),element('input',{'placeholder':'Email'},{type:'text'}),element('button',{'aria-label':'Sign in'}),element('button',{}, {hidden:true,innerText:'Hidden'}),element('div',{'role':'tab','aria-labelledby':'label'}),element('textarea',{}, {labels:[{innerText:'Message'}]})];
  const document={title:'Fixture',body:{innerText:'Visible page text'},getElementById:id=>id==='label'?{textContent:'Details'}:null,querySelectorAll:selector=>selector==='[data-agent-browser-id]'?elements.filter(e=>e.attrs['data-agent-browser-id']):elements};
  const runSnapshot=full=>vm.runInNewContext(snapshot.replace('FULL',full?'true':'false'),{document,location:{href:'https://fixture.invalid'},getComputedStyle:()=>({visibility:'visible',display:'block',opacity:'1'})});
  const text=runSnapshot(false);
  check('actual snapshot numbers visible controls and derives accessible labels',()=>{assert(text.includes('[1] link "Docs"'));assert(text.includes('[2] input text "Email"'));assert(text.includes('[3] button "Sign in"'));assert(text.includes('[4] tab "Details"'));assert(text.includes('[5] textarea "Message"'));assert(!text.includes('Hidden'));assert.equal(elements[3].attrs['data-agent-browser-id'],undefined)});
  elements[0].hidden=true;elements[0].checkVisibility=()=>false;runSnapshot(false);
  check('each read removes stale numbers before assigning new ones',()=>{assert.equal(elements[0].attrs['data-agent-browser-id'],undefined);assert.equal(elements[1].attrs['data-agent-browser-id'],'1')});
  document.body.innerText='x'.repeat(9000);
  check('actual snapshot caps default output and preserves full output on request',()=>{assert(runSnapshot(false).length<6100);assert(runSnapshot(true).length>9000)});
  console.log(`${passed}/${passed} passed`);
})().catch(error=>{console.error(error);process.exitCode=1});
