// Agent Files panel look in Agent Editor (Erik, 2026-11-05). Loaded by workbench.html
// (build/config.json renderer_scripts).
// - The file list grows with the panel: zoom = panel width / 310 px (his usual width), in CSS,
//   so it holds from the first frame and through every resize. The list is drawn at that zoom
//   but VS Code lays it out for the panel's unzoomed height: under 310 px the rows stopped
//   short of the bottom (blank space, the rest of the list out of reach), over it the last rows
//   were cut off. VS Code takes the list's height as the panel's minus the measured height of
//   the message element above it, so that element's bottom margin makes up the difference
//   (2026-11-13).
// - The list's scroll bar stays in view while there is more to scroll, in the text color at 45%:
//   the theme's showed only under the pointer and was too faint to find (Erik, 2026-11-13).
// - Names in an agent's color are bold; grey (untouched) ones stay normal. Checked every 500 ms,
//   since rows are redrawn as the list scrolls. The agent colors are theme variables on the
//   workbench element, read through a probe.
(() => {
  const COLORS = ['amber', 'cherry', 'heather', 'olive', 'plum', 'rose', 'sage', 'steel', 'straw', 'flash'];
  const probe = document.createElement('span');
  const VIEW = '[id="workbench.view.extension.agentFiles"]';
  const SESSIONS = '[id="workbench.view.extension.agentFilesSessions"]';
  const sheet = new CSSStyleSheet();
  sheet.replaceSync(`
    ${VIEW} .pane { container-type: size; }
    ${VIEW} .pane-body { --agent-files-zoom: clamp(0.8, calc(100cqw / 310px), 2.5); zoom: var(--agent-files-zoom); }
    ${VIEW} .tree-explorer-viewlet-tree-view > .message { margin-bottom: calc(100cqh * (1 - 1 / var(--agent-files-zoom))); }
    /* The Groups list in Agent Sessions zooms by the same rule; the Sessions webview beside it zooms itself
       (agent-files sessions.js), so only tree panes are matched (Erik, 2026-11-15). */
    ${SESSIONS} .pane:has(.tree-explorer-viewlet-tree-view) { container-type: size; }
    ${SESSIONS} .pane:has(.tree-explorer-viewlet-tree-view) > .pane-body { --agent-files-zoom: clamp(0.8, calc(100cqw / 310px), 2.5); zoom: var(--agent-files-zoom); }
    ${SESSIONS} .tree-explorer-viewlet-tree-view > .message { margin-bottom: calc(100cqh * (1 - 1 / var(--agent-files-zoom))); }
    /* A terminal open as a tab starts at the tab's top, as in a canvas card: VS Code bottom-aligns it, which left
       the part-row that does not fit (0 to 1 row, by window height) above the pin strip, so the gap between the
       tab and the mascot changed from tab to tab (Erik, 2026-11-25). */
    .monaco-workbench .terminal-editor .xterm { top: 0; bottom: auto; }
    /* Agent Sessions in the Bracket look, Overcast palette (Death Stranding's sky grey, white type, one cyan; the
       user, 2026-11-27). Same colors as the Sessions webview (agent-files sessions.js); keep the two in step. */
    .part.sidebar:has(${SESSIONS}), .part.sidebar:has(${SESSIONS}) > .composite.title,
    ${SESSIONS} .pane, ${SESSIONS} .pane-header, ${SESSIONS} .pane-body, ${SESSIONS} .monaco-list, ${SESSIONS} .monaco-list-rows { background-color: #2c3338 !important; }
    .part.sidebar:has(${SESSIONS}) > .composite.title .title-label h2 { color: #eef2f4; font-size: 11px; font-weight: 600; letter-spacing: .24em; }
    ${SESSIONS} .pane-header { position: relative; border-top: 0 !important; }
    ${SESSIONS} .pane-header .title { color: #9aa6ac; font-size: 10.5px; font-weight: 600; letter-spacing: .16em; }
    ${SESSIONS} .pane-header::after { content: ''; position: absolute; left: 8px; right: 8px; bottom: 0; height: 4px; pointer-events: none;
      background: repeating-linear-gradient(90deg, rgba(230, 240, 245, .18) 0 1px, transparent 1px 8px) bottom / 100% 4px no-repeat,
        linear-gradient(rgba(230, 240, 245, .18), rgba(230, 240, 245, .18)) bottom / 100% 1px no-repeat; }
    ${SESSIONS} .pane-header .codicon { color: #7cc8ea; }
    .part.sidebar:has(${SESSIONS}) .actions .action-label { color: #9aa6ac; }
    .part.sidebar:has(${SESSIONS}) .actions .action-label:hover { color: #7cc8ea; background: transparent !important; box-shadow: inset 0 0 0 1px rgba(124, 200, 234, .35); }
    /* Groups: diamonds instead of circles, the showing group in cyan; hover fill in cyan at 9%. */
    ${SESSIONS} .monaco-list-row { color: #cdd5d9; }
    ${SESSIONS} .monaco-list-row:hover { background: rgba(124, 200, 234, .09) !important; color: #eef2f4; }
    ${SESSIONS} .monaco-list-row.selected, ${SESSIONS} .monaco-list-row.focused { background: transparent !important; outline: 0 !important; }
    ${SESSIONS} .codicon-circle-filled::before, ${SESSIONS} .codicon-circle-outline::before { content: '' !important; display: inline-block; width: 7px; height: 7px; transform: rotate(45deg); }
    ${SESSIONS} .codicon-circle-filled::before { background: #7cc8ea; }
    ${SESSIONS} .codicon-circle-outline::before { box-shadow: inset 0 0 0 1px #6b777e; }
    ${SESSIONS} .monaco-list-row:has(.codicon-circle-filled) .label-name { color: #7cc8ea; }
    ${SESSIONS} .monaco-list-row .label-description { font-family: var(--monaco-monospace-font, Consolas, monospace); color: #6b777e; }
    ${VIEW}.agent-files-scrolls .monaco-list > .monaco-scrollable-element > .scrollbar.vertical { opacity: 1 !important; pointer-events: auto !important; }
    ${VIEW}.agent-files-scrolls .monaco-list > .monaco-scrollable-element > .scrollbar.vertical > .slider { background: color-mix(in srgb, var(--vscode-foreground) 45%, transparent) !important; }
  `);
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
  let agent = new Set(), readAt = 0;
  setInterval(() => {
    const view = document.getElementById('workbench.view.extension.agentFiles');
    if (!view || !view.offsetWidth) return;
    const list = view.querySelector('.monaco-list'), rows = list && list.querySelector('.monaco-list-rows');
    view.classList.toggle('agent-files-scrolls', !!rows && parseFloat(rows.style.height) > list.clientHeight);
    if (Date.now() - readAt > 5000) {  // the theme can change
      view.appendChild(probe);
      agent = new Set(COLORS.map((c) => (probe.style.color = `var(--vscode-agentFiles-${c})`, getComputedStyle(probe).color)));
      probe.remove();
      readAt = Date.now();
    }
    for (const row of view.querySelectorAll('.monaco-decoration-itemColor')) {
      row.style.fontWeight = agent.has(getComputedStyle(row).color) ? '600' : '';
    }
  }, 500);
})();
