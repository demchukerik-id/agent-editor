var HOST = 'com.agenteditor.link';
var statusEl = document.getElementById('status');
var listEl = document.getElementById('tabs');

function say(text) { statusEl.textContent = text; }

chrome.tabs.query({}, function (tabs) {
  tabs.forEach(function (tab) {
    var li = document.createElement('li');
    var t = document.createElement('div');
    t.className = 't';
    t.textContent = tab.title || '(no title)';
    var u = document.createElement('div');
    u.className = 'u';
    u.textContent = tab.url || '';
    li.appendChild(t);
    li.appendChild(u);
    listEl.appendChild(li);
  });
});

document.getElementById('send').addEventListener('click', function () {
  chrome.tabs.query({ active: true, currentWindow: true }, function (tabs) {
    var tab = tabs && tabs[0];
    if (!tab) { say('No active tab.'); return; }
    var msg = { type: 'page', url: tab.url, title: tab.title || '' };
    chrome.runtime.sendNativeMessage(HOST, msg, function (reply) {
      if (chrome.runtime.lastError) { say('Host not reachable: ' + chrome.runtime.lastError.message); return; }
      say(reply && reply.ok ? 'Sent.' : 'Refused: ' + (reply && reply.error));
    });
  });
});
