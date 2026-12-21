d => new Promise(r => {
  // Space view: order of blocks, double-click to zoom in and out.
  d.querySelector('#views button[data-v="space"]').click();
  setTimeout(() => {
    const names = () => [...d.querySelectorAll('#space .proj')].map(p => p.dataset.name);
    const before = names();
    d.querySelector('#space .proj').dispatchEvent(new MouseEvent('dblclick', { bubbles: true }));
    setTimeout(() => {
      const zoomed = names();
      d.querySelector('#space .proj').dispatchEvent(new MouseEvent('dblclick', { bubbles: true }));
      setTimeout(() => r(JSON.stringify({ before, zoomed, after: names().length })), 400);
    }, 400);
  }, 300);
})
