// Renders the real Agent Sessions webview (agent-files sessions.js) outside the editor, with today's real data,
// so its look can be checked headless before an install.
//   node harness.js [sessions.js] [out.html] [day]
const fs = require('fs'), path = require('path');
const src = process.argv[2] || '/mnt/c/Users/demch/OneDrive/Desktop/claude code/pinned-buddy/agent-files/extension/sessions.js';
const out = process.argv[3] || path.join(__dirname, 'sessions-preview.html');
const dir = '/mnt/c/Users/demch/.claude/agent-files/sessions';
const days = fs.readdirSync(dir).filter(n => /^\d{4}-\d{2}-\d{2}\.json$/.test(n)).map(n => n.slice(0, 10)).sort();
const day = process.argv[4] || days.at(-1);
const read = (f, d) => { try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch { return d; } };
const data = read(path.join(dir, day + '.json'), { date: day, sessions: [] });
const mascots = read(path.join(dir, 'mascots.json'), {});
const audits = (read(path.join(dir, '..', 'audits.json'), {}) || {}).agents || {};
delete require.cache[require.resolve(src)];
const { html } = require(src);
let page = html({}, day);
page = page.replace(/<meta http-equiv="Content-Security-Policy"[^>]*>/, '');
// The editor's theme variables (Mayukai Mono, dark) and the webview host's body class.
const theme = `<style>:root{--vscode-foreground:#c9ccd3;--vscode-descriptionForeground:#7f8796;--vscode-font-family:'Segoe UI',system-ui,sans-serif;
--vscode-editor-font-family:Consolas,'Cascadia Mono',monospace;--vscode-focusBorder:#4f8fd6;--vscode-textLink-foreground:#6cb6ff;
--vscode-sideBar-background:#141821;--vscode-list-hoverBackground:#1f2430;--vscode-editorHoverWidget-background:#1b202a;
--vscode-editorHoverWidget-border:#2a3140;--vscode-editorWidget-background:#1b202a;--vscode-button-background:#2f6fb8;--vscode-button-foreground:#fff;
--vscode-charts-green:#6bbf73;--vscode-charts-yellow:#d4b45c;--vscode-charts-red:#d9665c;--vscode-widget-shadow:#0008}
html,body{height:100%} body{width:292px;border-right:1px solid #2a3140}
.picker,.totals,#list{zoom:1 !important}</style>`;
page = page.replace('</head>', theme + '</head>').replace('<body>', '<body class="vscode-dark">');
const stub = `<script>window.acquireVsCodeApi=()=>({postMessage(){},getState(){return null},setState(){}});</script>`;
page = page.replace(/<script nonce=/, stub + '<script nonce=');
const feed = `<script>setTimeout(()=>{postMessage({type:'data',data:${JSON.stringify(data)},days:${JSON.stringify(days)},mascots:${JSON.stringify(mascots)},audits:${JSON.stringify(audits)}},'*');
if(location.hash==='#speak')setTimeout(()=>postMessage({type:'speaking',who:{agent:${JSON.stringify((data.sessions[1] || data.sessions[0] || {}).name || '')},playing:true,t:Date.now()/1000,step:0.04,env:Array.from({length:400},(_, i)=>Math.max(0,Math.sin(i/3))*(i%23<12?1:0.5))}},'*'),300);
if(location.hash==='#cal')postMessage({type:'cal'},'*');},50);</script>`;
page = page.replace('</body>', feed + '</body>');
fs.writeFileSync(out, page);
console.log(out, day, data.sessions.length, 'sessions');
