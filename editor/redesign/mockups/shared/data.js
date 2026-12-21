// Mock data shared by every direction, so the five mockups show the same content.
window.DATA = {
  groups: [
    { name: 'group-01', count: 4, showing: true },
    { name: 'group-02', count: 6 },
    { name: 'group-03', count: 2 },
  ],
  stats: { sessions: 6, worked: '3h 12m', tokens: '412k' },
  sessions: [
    { name: 'Lark', ver: 'v1.0', open: true, main: true, ctx: 0.33, color: '#C98E3A', project: 'agent-editor', model: 'Opus 5.5', worked: '1h 04m' },
    { name: 'Otter', ver: 'v1.0', open: true, speaking: true, ctx: 0.12, color: '#7A7F3A', project: 'redesign', model: 'Opus 5.5', worked: '18m' },
    { name: 'Snapper', ver: 'v2.1', open: true, ctx: 0.88, compactions: 2, color: '#B04A5A', project: 'dictation', model: 'Sonnet 5.5', worked: '52m' },
    { name: 'Forge', ver: 'v3.2', open: false, ctx: 0.71, color: '#6E86A0', project: 'source-build', model: 'Opus 5.5', worked: '41m' },
    { name: 'Cadence', ver: 'v1.4', open: false, ctx: 0.46, voice: 0.6, color: '#9A88A8', project: 'voice-library', model: 'Sonnet 5.5', worked: '12m' },
    { name: 'Tallis', ver: 'v1.0', open: true, ctx: null, color: '#7FA08A', project: 'agent-trio', model: 'Fable 5.2', worked: '5m' },
  ],
  dictations: [
    { day: "Today", items: [
      { t: '7:42pm', text: 'Okay, so for the sessions panel I want the rows to breathe a bit more. Keep the sprite, but give the name and the context bar their own line.', audio: true },
      { t: '7:31pm', text: 'Can you check whether the microphone list refreshes when I plug the headset back in?', audio: true },
      { t: '6:58pm', text: 'Open the voice library and move Cadence onto the warmer voice.', audio: false },
    ]},
    { day: 'Yesterday', items: [
      { t: '11:14pm', text: 'Let us make three variants of the close animation and record each one before I pick.', audio: true },
      { t: '9:02pm', text: 'The black hole background is the one thing I really like, keep that.', audio: true },
    ]},
  ],
  voices: [
    { name: 'Ember', tag: 'Warm, low, unhurried', level: 1 },
    { name: 'Slate', tag: 'Dry and precise', level: 0.8 },
    { name: 'Moss', tag: 'Soft, close to the mic', level: 1 },
    { name: 'Vesper', tag: 'Bright, quick, clear', level: 0.6 },
  ],
  settings: {
    shortcut: ['Right Shift', '/'],
    mic: 'Desktop Microphone (RØDE NT-USB Mini)',
    language: 'English',
  },
};

// Draw an agent's mascot into a canvas. pw/ph = size of one pixel (the real view uses 3x6).
window.drawSprite = function (name, pw = 3, ph = 6, tint) {
  const s = window.SPRITES[name];
  const c = document.createElement('canvas');
  if (!s) return c;
  const px = s.px, h = px.length, w = px[0].length;
  c.width = w; c.height = h;
  c.style.width = w * pw + 'px'; c.style.height = h * ph + 'px';
  c.style.imageRendering = 'pixelated';
  const g = c.getContext('2d');
  px.forEach((row, y) => row.forEach((v, x) => { if (v) { g.fillStyle = tint ? tint(v) : v; g.fillRect(x, y, 1, 1); } }));
  return c;
};

// Fill every [data-sprite] element with its agent's mascot.
window.mountSprites = function (root = document, pw, ph, tint) {
  root.querySelectorAll('[data-sprite]').forEach(el => {
    el.innerHTML = '';
    el.appendChild(window.drawSprite(el.dataset.sprite, +(el.dataset.pw || pw || 3), +(el.dataset.ph || ph || 6), tint));
  });
};
