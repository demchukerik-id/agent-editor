d => new Promise(r => {
  // Drag the fake Testy box (terminal "powershell") onto the drop bar's first slot.
  d.querySelector('#views button[data-v="space"]').click();
  const b = [...d.querySelectorAll('#space .box')].find(b => (b.title || '').startsWith('Testy'));
  if (!b) return r('no Testy box');
  const dt = new DataTransfer();
  b.dispatchEvent(new DragEvent('dragstart', { dataTransfer: dt, bubbles: true }));
  setTimeout(() => {
    const slot = d.querySelector('#bar .slot');
    const text = slot.textContent;
    slot.dispatchEvent(new DragEvent('dragover', { dataTransfer: dt, bubbles: true, cancelable: true }));
    slot.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true }));
    b.dispatchEvent(new DragEvent('dragend', { dataTransfer: dt, bubbles: true }));
    r('dropped on: ' + text);
  }, 100);
})
