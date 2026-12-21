// The slider sets how solid the browser window over the agents is. ChromeHost.exe, started as this extension's
// native messaging host, passes each level to the running host, which makes the page area see-through and keeps the
// tab strip and toolbar solid. The host keeps the level, so it is asked for it when the popup opens.
const s = document.getElementById('s'), v = document.getElementById('v');
const show = (n) => { s.value = n; v.textContent = n >= 100 ? 'solid' : n + ' %'; };
const port = chrome.runtime.connectNative('com.agenteditor.tern');
port.onMessage.addListener((m) => { if (typeof m?.opacity === 'number') show(m.opacity); });
port.postMessage({ opacity: 0 });   // 0: only tell the current level
s.addEventListener('input', () => { show(+s.value); port.postMessage({ opacity: +s.value }); });
