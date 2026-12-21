d => { const card = d.querySelector('.card.drag'); if (card) card.dispatchEvent(new DragEvent('dragend', { bubbles: true })); return 'drag ended' }
