// Press one control of Agent Editor by its name through the MCP server. Usage: node press_by_name.mjs <server> <exe> <name>
import { spawn } from 'node:child_process';
const [,, srv, exe, name] = process.argv, p = spawn('node', [srv], { env: { ...process.env, DESKTOP_AGENT_EXE: exe, AGENT_NAME: 'Speed bench' }, stdio: ['pipe', 'pipe', 'inherit'] });
let b = ''; p.stdout.on('data', d => { b += d; for (let i; (i = b.indexOf('\n')) >= 0; b = b.slice(i + 1)) { const m = JSON.parse(b.slice(0, i)); if (m.id === 2) { console.log(m.result.content[0].text.slice(0, 900)); p.stdin.end(); } } });
const send = (id, method, params) => p.stdin.write(JSON.stringify({ jsonrpc: '2.0', id, method, params }) + '\n');
send(1, 'initialize', {}); send(2, 'tools/call', { name: 'act', arguments: { app_name: 'agenteditor', actions: [{ op: 'invoke', name }] } });
