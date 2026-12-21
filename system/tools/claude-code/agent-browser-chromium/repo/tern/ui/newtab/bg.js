// The first tab of a start (or one restored from the last session) opens before this extension is loaded, so it
// shows the built-in new-tab page. The worker is woken by that tab's updates: a new-tab tab whose title is not
// Tern's ("New tab", newtab.html) is opened again, which now gives Tern's page. Once per tab, so a failure never loops.
const NEWTAB = /^chrome:\/\/(newtab|new-tab-page)\/?$/, OURS = 'New tab';
const tried = new Set();
const check = (tab) => {
  if (tab.id === undefined || tried.has(tab.id) || tab.status !== 'complete' || !NEWTAB.test(tab.url || '') || tab.title === OURS) return;
  tried.add(tab.id);
  chrome.tabs.update(tab.id, { url: 'chrome://newtab/' }).catch(() => chrome.tabs.update(tab.id, { url: chrome.runtime.getURL('newtab.html') }));
};
chrome.tabs.onUpdated.addListener((_id, _change, tab) => check(tab));
chrome.tabs.onActivated.addListener(({ tabId }) => chrome.tabs.get(tabId).then(check, () => {}));
chrome.runtime.onStartup.addListener(() => chrome.tabs.query({}).then((tabs) => tabs.forEach(check)));
