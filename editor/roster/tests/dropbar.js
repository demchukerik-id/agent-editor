d => new Promise(r => {
  // Drag the fake "Testy" card onto drop-bar slot SLOT (synthetic DragEvents inside the tab only).
  const card = [...d.querySelectorAll('.card')].find(c => c.querySelector('.nm').textContent === 'Testy');
  if (!card) return r('no card');
  const dt = new DataTransfer();
  card.dispatchEvent(new DragEvent('dragstart', { dataTransfer: dt, bubbles: true }));
  setTimeout(() => {
    const bar = d.getElementById('bar');
    const shown = getComputedStyle(bar).display;
    const slots = [...bar.querySelectorAll('.slot')].map(s => s.textContent);
    const slot = bar.querySelectorAll('.slot')[SLOT];
    slot.dispatchEvent(new DragEvent('dragover', { dataTransfer: dt, bubbles: true, cancelable: true }));
    slot.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true }));
    card.dispatchEvent(new DragEvent('dragend', { dataTransfer: dt, bubbles: true }));
    r(JSON.stringify({ bar: shown, slots, after: getComputedStyle(bar).display }));
  }, 100);
})
