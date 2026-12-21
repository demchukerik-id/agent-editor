// Tern new tab: a search field (the browser's own search engine), the top sites with their own icons, and counts.
const q = document.getElementById('q');
const looksLikeUrl = (s) => /^[a-z][a-z0-9+.-]*:\/\//i.test(s) || /^[^\s]+\.[a-z]{2,}(\/\S*)?$/i.test(s) || /^localhost(:\d+)?(\/|$)/.test(s);
document.getElementById('f').addEventListener('submit', (e) => {
  e.preventDefault();
  const s = q.value.trim();
  if (!s) return;
  if (looksLikeUrl(s)) location.href = /^[a-z][a-z0-9+.-]*:/i.test(s) ? s : 'https://' + s;
  else chrome.search.query({ text: s, disposition: 'CURRENT_TAB' });
});
const icon = (u) => `/_favicon/?pageUrl=${encodeURIComponent(u)}&size=32`;
chrome.topSites.get((sites) => {
  const box = document.getElementById('tiles');
  for (const s of sites.slice(0, 8)) {
    const a = document.createElement('a');
    a.className = 'tile'; a.href = s.url; a.title = s.title || s.url;
    const img = document.createElement('img'); img.src = icon(s.url); img.alt = '';
    const t = document.createElement('span'); t.textContent = new URL(s.url).hostname.replace(/^www\./, '');
    a.append(img, t); box.append(a);
  }
});
const count = () => {
  chrome.tabs.query({}, (t) => { document.getElementById('tabs').textContent = t.length; });
  chrome.windows.getAll((w) => { document.getElementById('wins').textContent = w.length; });
};
count();
chrome.tabs.onCreated.addListener(count); chrome.tabs.onRemoved.addListener(count);
