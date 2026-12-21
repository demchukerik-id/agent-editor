(() => {
  // FedEx Billing Online, Invoices page. Plain <table class="fdx-c-table"> inside a
  // cdk-virtual-scroll-viewport; header cells name the columns, the first five
  // cells of each row are controls (menu, checkbox, expander). Verified 2026-09-19.
  const txt = e => (e && e.innerText || '').replace(/\s+/g, ' ').trim();
  const table = document.querySelector('table.fdx-c-table') || document.querySelector('table');
  if (!table) return JSON.stringify({error: 'no invoices table on the page', url: location.href});
  const heads = [...table.querySelectorAll('thead th')].map(txt);
  const key = h => h.toLowerCase().replace(/[^a-z0-9]+(.)/g, (m, c) => c.toUpperCase());
  const rows = [...table.querySelectorAll('tbody tr')].map(tr => {
    const tds = [...tr.querySelectorAll('td')].map(txt);
    const o = {};
    heads.forEach((h, i) => { if (h && i < tds.length) o[key(h)] = tds[i]; });
    return o;
  }).filter(o => o.invoiceNumber);
  const n = parseInt('{n}', 10) || 10;
  const chips = [...document.querySelectorAll('[class*="chip"], [class*="filter"] [class*="tag"]')].map(txt).filter(Boolean).slice(0, 8);
  return JSON.stringify({url: location.href, title: document.title, columns: heads.filter(Boolean),
                         total_rows_in_dom: rows.length, filters: chips, rows: rows.slice(0, n)});
})()
