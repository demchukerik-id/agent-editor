// Fit zoom: pages in a narrow browser window are zoomed out so they lay out as if the window were
// FIT_WIDTH css px wide (more fits, text is smaller), and follow the window while it is resized.
// Windows FIT_WIDTH or wider stay at 100%. A tab the user zooms by hand (Ctrl +/-) is left alone; Ctrl 0 fits it again.
// The user's zoom keys come from zoomkeys.js and glide (`glide`).
const FIT_WIDTH = 2100;
const MIN_ZOOM = 0.5;
const ours = new Map();      // tab id -> zoom factor we set last
const manual = new Set();    // tab ids the user zoomed by hand

const want = (width) => Math.max(MIN_ZOOM, Math.min(1, Math.round((width / FIT_WIDTH) * 100) / 100));

// a background tab's width is from when it was last shown, so the window's shown tab gives the width
async function viewWidth(windowId) {
  const [shown] = await chrome.tabs.query({ windowId, active: true });
  return shown?.width || 0;
}

async function fit(tab, width) {
  if (!tab || manual.has(tab.id) || glides.has(tab.id) || !/^(https?|file):/.test(tab.url || tab.pendingUrl || '')) return;
  width ||= await viewWidth(tab.windowId);
  if (!width) return;
  const z = want(width);
  try {
    await chrome.tabs.setZoomSettings(tab.id, { mode: 'automatic', scope: 'per-tab' });
    if (Math.abs((await chrome.tabs.getZoom(tab.id)) - z) < 0.005) { ours.set(tab.id, z); return; }
    ours.set(tab.id, z);
    await chrome.tabs.setZoom(tab.id, z);
  } catch { /* tab closed or a page zoom cannot touch */ }
}

// the user's own zoom: the same stops as the browser's, reached in small eased steps; pressed again on the way, it goes on from there
const STOPS = [.25, .33, .5, .67, .75, .8, .9, 1, 1.1, 1.25, 1.5, 1.75, 2, 2.5, 3, 4, 5], GLIDE_MS = 180;
const glides = new Map();    // tab id -> { from, to, start }
async function glide(tab, what) {
  const id = tab.id, running = glides.get(id), now = await chrome.tabs.getZoom(id), base = running ? running.to : now;
  // from a fitted zoom like 66% the next stop is one that shows a difference, not 67%
  const to = what === 'fit' ? want(await viewWidth(tab.windowId)) : what === 'in' ? STOPS.find((z) => z > base * 1.04) ?? 5 : STOPS.findLast((z) => z < base / 1.04) ?? .25;
  if (what === 'fit') manual.delete(id); else manual.add(id);
  const g = { from: now, to, start: performance.now() };
  glides.set(id, g);
  if (running) return;       // its loop goes on with the new goal
  try {
    await chrome.tabs.setZoomSettings(id, { mode: 'automatic', scope: 'per-tab' });
    for (let done = false; !done;) {
      const a = glides.get(id), t = Math.min(1, (performance.now() - a.start) / GLIDE_MS), z = a.from * (a.to / a.from) ** (1 - (1 - t) ** 3);
      const step = t < 1 ? Math.round(z * 1000) / 1000 : a.to;
      ours.set(id, step);
      await chrome.tabs.setZoom(id, step);
      done = t >= 1 && glides.get(id) === a;
      if (!done) await new Promise((r) => setTimeout(r, 8));
    }
  } catch { /* tab closed */ }
  glides.delete(id);         // at once: a key pressed from here on starts a new glide
}
chrome.runtime.onMessage.addListener((m, sender, answer) => {
  if (!sender.tab || !m?.zoom) return;
  answer(true);
  if (m.zoom !== 'ask') glide(sender.tab, m.zoom).catch(() => {});
});
// After a change here the worker file needs a new name, or the browser runs the old script: see worker-2.js.

const fitWindow = async (windowId) => { const w = await viewWidth(windowId); for (const t of await chrome.tabs.query({ windowId })) fit(t, w); };

// the tab's new width arrives a moment after the window's bounds; during a drag only the last size counts
const waits = new Map();
chrome.windows.onBoundsChanged.addListener((w) => {
  clearTimeout(waits.get(w.id));
  waits.set(w.id, setTimeout(() => { waits.delete(w.id); fitWindow(w.id); }, 150));
});
// per-tab zoom resets on every navigation, so it is set again when a page starts loading
chrome.tabs.onUpdated.addListener((_id, info, tab) => {
  if (info.status === 'loading' || info.url) fit(tab);
});
chrome.tabs.onActivated.addListener(({ tabId }) => chrome.tabs.get(tabId).then(fit, () => {}));
chrome.tabs.onAttached.addListener((tabId) => chrome.tabs.get(tabId).then(fit, () => {}));
chrome.tabs.onZoomChange.addListener(async ({ tabId, newZoomFactor }) => {
  if (glides.has(tabId)) return;   // our own steps on the way
  const mine = ours.get(tabId);
  if (mine !== undefined && Math.abs(mine - newZoomFactor) < 0.005) return;
  const tab = await chrome.tabs.get(tabId).catch(() => null);
  // a new page resets per-tab zoom, a hand zoom included: that is the browser, not the user, so fit again
  if (tab?.status === 'loading') { manual.delete(tabId); return fit(tab); }
  manual.add(tabId);
});
chrome.tabs.onRemoved.addListener((tabId) => { ours.delete(tabId); manual.delete(tabId); });
// pages that were open before the extension started (a restored session) or was updated have no script yet
chrome.tabs.query({}).then((ts) => ts.forEach((t) => { if (/^(https?|file):/.test(t.url || '')) chrome.scripting.executeScript({ target: { tabId: t.id, allFrames: true }, files: ['zoomkeys.js'] }).catch(() => {}); }));
chrome.windows.getAll().then((ws) => ws.forEach((w) => fitWindow(w.id)));
