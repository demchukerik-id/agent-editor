// Drift: the browser button next to the canvas button opens a browser window as a tile among the agents' columns.
// Run with EXTRA_SETTINGS='"agentEditor.browser.humanBrowser":"chromium"' and a test LOCALAPPDATA (FAST_PS_ENV).
export default async p => {
  await p.wait(600);
  await p.mark('open tile'); await p.click('a.action-label[aria-label^="Open Browser Window"]'); await p.wait(7000);
};
