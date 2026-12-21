// Browser page + Agent Canvas: the browser view (drawn above the page) hides while the canvas is open, and the
// Browser icon closes the canvas before it shows the browser page. Captures the real window (PrintWindow) at each
// step, since the page screenshot does not include a browser view.
import { writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
const D = process.env.TEMP + '\\ae-canvas-test\\fast-rec\\browser-canvas';
const shot = name => execFileSync('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', 'C:\\Users\\demch\\OneDrive\\Desktop\\agent-editor\\source-build\\tools\\canvas-test\\printwin-throwaway.ps1', `${D}-${name}.png`]).toString().trim();
export default async p => {
  const out = [];
  const state = async () => p.eval(`JSON.stringify({ canvas: document.querySelector('.monaco-workbench').classList.contains('agent-canvas-on'), page: !!document.querySelector('.agent-browser-page'), pageShown: (r => r ? Math.round(r.width) + 'x' + Math.round(r.height) : '-')(document.querySelector('.agent-browser-page')?.getBoundingClientRect()) })`);
  const browserIcon = await p.eval(`(() => { const a = [...document.querySelectorAll('.activitybar .action-item .action-label')].find(e => /browser/i.test(e.getAttribute('aria-label') || '')); if (!a) return 'none'; const r = a.getBoundingClientRect(); return JSON.stringify([r.left + r.width / 2, r.top + r.height / 2]); })()`);
  out.push('browser icon ' + browserIcon);
  await p.wait(500);
  await p.mark('open browser'); await p.click(JSON.parse(browserIcon)); await p.wait(3000);
  // load a page so a real browser view exists (the empty page is drawn by the editor itself): a solid red page
  await p.click('.agent-browser-page input'); await p.type('data:text/html,<body style="margin:0;background:%23d22">'); await p.key('Enter', { vk: 13, code: 'Enter' }); await p.wait(2500);
  out.push('A browser page: ' + await state() + ' ' + shot('A-browser'));
  await p.mark('to canvas'); await p.click('.codicon-agent-canvas'); await p.wait(2500);
  out.push('B canvas over browser: ' + await state() + ' ' + shot('B-canvas'));
  await p.mark('to columns'); await p.click('.codicon-agent-canvas'); await p.wait(2500);
  out.push('C back: ' + await state() + ' ' + shot('C-back'));
  await p.mark('canvas again'); await p.click('.codicon-agent-canvas'); await p.wait(2500);
  await p.mark('browser icon from canvas'); await p.click(JSON.parse(browserIcon)); await p.wait(4500);
  out.push('D browser icon while canvas open: ' + await state() + ' ' + shot('D-browser'));
  writeFileSync('browser-canvas-result.txt', out.join('\n') + '\n');
};
