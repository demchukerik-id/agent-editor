const Module = require('module');
const mk = () => new Proxy(function () {}, {
  get: (t, k) => k === Symbol.toPrimitive ? () => '' : k === 'then' ? undefined : k === Symbol.iterator ? function* () {} : mk(),
  apply: () => mk(), construct: () => mk(),
});
const orig = Module._load;
Module._load = (req, ...a) => (req === 'vscode' ? mk() : orig(req, ...a));
const ext = require(process.argv[2]);
Promise.resolve(ext.activate({ subscriptions: [], extensionUri: mk(), extensionPath: require('path').dirname(process.argv[2]), globalState: mk(), workspaceState: mk() }))
  .then(() => { console.log('activate ok'); process.exit(0); }, e => { console.log('activate FAILED', e && e.stack || e); process.exit(1); });
setTimeout(() => { console.log('activate ok (still running)'); process.exit(0); }, 4000);
process.on('uncaughtException', e => { console.log('uncaught', e.stack); process.exit(1); });
