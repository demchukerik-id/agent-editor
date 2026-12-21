// Read every plugin row on the OpenAI Admin > Plugins > Public tab with its availability.
// The previous playbook step has already pressed "Next page" until the whole catalog is loaded.
// Must finish well inside the 30 s CDP evaluate limit, so no scrolling here.
(async () => {
  const sleep = (ms) => new Promise(r => setTimeout(r, ms));
  const btns = () => [...document.querySelectorAll('button[aria-label^="Manage availability for "]')];
  const n = () => document.querySelectorAll('tbody tr').length;
  if (!n()) return JSON.stringify({error: 'no plugin rows on the page'});
  for (let i = 0; i < 30 && btns().length < n(); i++) await sleep(500);   // skeleton cells fill in late
  const rows = btns().map(b => {
    const m = b.getAttribute('aria-label').match(/^Manage availability for (.*)\. Currently (enabled|disabled)\.$/);
    return m ? {name: m[1], status: m[2]} : {name: b.getAttribute('aria-label'), status: 'unknown'};
  });
  const more = !![...document.querySelectorAll('button')].find(b => b.innerText.trim() === 'Next page' && b.getAttribute('aria-disabled') !== 'true');
  return JSON.stringify({rows, table_rows: n(), more});
})()
