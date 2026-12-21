#!/usr/bin/env python3
"""Rows for the weekly ledger tab, read from FedEx's own records. Read-only.

  fedex-ledger-source.py '["2-750-51823","2-750-20289"]' <yyyy-mm-dd> <out.json> [--tab <32-hex tab id>]

Runs inside the logged-in jev tab (default: the one in ~/.cache/jev/jev-window.json)
with the page's own session token, never printed: invoices/summaries/retrieve
(invoiceId), invoices/activities/retrieve DISPUTE_ACTIVITY (dispute id, date,
the exact comment FedEx saved), invoices/shipments/retrieve (ship date, amount),
shipments/summaries/retrieve (recipient country). Keeps only disputes filed on
<yyyy-mm-dd>. Output feeds fedex-ledger-tab.py:
  [[invoice, tracking, ship date, amount, country, dispute id, filed, comment], ...]
Measured 2026-10-05: 4 invoices, 218 disputes, under a minute.
"""
import json, os, sys, urllib.request
sys.path.insert(0, os.path.expanduser("~/agent-editor/tools/bridge/daemon"))
from cdp import CDPClient
INVS, DAY, OUT = json.loads(sys.argv[1]), sys.argv[2], sys.argv[3]
TAB = sys.argv[sys.argv.index("--tab") + 1] if "--tab" in sys.argv else json.load(open(os.path.expanduser("~/.cache/jev/jev-window.json")))["target"]
JS = r"""(async (INVS, DAY) => {
 const auth = JSON.parse(sessionStorage.getItem('cbs_apif_token')).value;
 const post = (path, body) => fetch('https://api.fedex.com/bill/v1/' + path, {method: 'POST', credentials: 'include', signal: AbortSignal.timeout(30000),
   headers: {'Content-Type': 'application/json', 'Accept': 'application/json', 'x-clientid': 'CBS', 'Authorization': auth, 'X-client-transaction-id': crypto.randomUUID()},
   body: JSON.stringify(body)}).then(r => { if (!r.ok) throw new Error(path + ' HTTP ' + r.status); return r.json(); });
 const A = '202744967'; const out = []; const dates = new Set();
 for (const n of INVS) {
  const digits = n.replace(/-/g, '');
  const sum = await post('invoices/summaries/retrieve', {accountNumber: A, invoice: {invoiceNumber: digits}, payerAccountNumber: A, countryCode: 'CA'});
  const inv = {invoiceNumber: digits, invoiceId: ((sum.invoiceSummary || {}).invoice || {}).invoiceId};
  const act = await post('invoices/activities/retrieve', {accountNumber: A, invoice: inv, payerAccountNumber: A, activityTypes: ['DISPUTE_ACTIVITY']});
  let disputes = []; (function walk(o) { if (Array.isArray(o)) return o.forEach(walk); if (o && typeof o === 'object') { if ('disputeId' in o && 'comments' in o) disputes.push({id: o.disputeId, date: o.disputeDate, comment: o.comments, tid: (o.shipment || {}).trackingNumber}); else Object.values(o).forEach(walk); } })(act);
  disputes.forEach(d => dates.add(String(d.date)));
  disputes = disputes.filter(d => String(d.date).startsWith(DAY));
  const l = await post('invoices/shipments/retrieve', {accountNumber: A, invoice: inv, payerAccountNumber: A});
  const ships = {}; (l.shipments || []).forEach(s => ships[s.shipment.trackingNumber] = s);
  const country = {}; const tids = [...new Set(disputes.map(d => d.tid))];
  for (let k = 0; k < tids.length; k += 6) await Promise.all(tids.slice(k, k + 6).map(async t => { const s = ships[t]; if (!s) return;
    for (let a = 1; a <= 2; a++) { try { const r = await post('shipments/summaries/retrieve', {accountNumber: A, invoice: inv, payerAccountNumber: A, shipment: {trackingNumber: t, revItemId: s.shipment.revItemId, offeringId: null}, processingOptions: ['BILLING_INFO']});
      const b = r.billingInformation || {}; if ((b.shipment || {}).trackingNumber === t) { country[t] = ((b.recipientAddress || {}).address || {}).countryCode || ''; return; } } catch (e) {} } }));
  disputes.forEach(d => { const s = ships[d.tid] || {}; out.push([n, d.tid, (s.shipmentDate || {}).raw || '', (s.originalAmount || {}).amount, country[d.tid] || '', d.id, d.date, d.comment]); });
 }
 return JSON.stringify({rows: out, sampleDates: [...dates].slice(0, 3)});
})"""
gw = os.popen("ip route show default").read().split()[2]
pages = [t for t in json.loads(urllib.request.urlopen(f"http://{gw}:9334/json", timeout=10).read()) if t["type"] == "page"]
t = next((t for t in pages if t["id"] == TAB), None) or next((t for t in pages if "fedex.com/online/billing" in t["url"]), None)
if not t:
    sys.exit("no logged-in FedEx Billing tab: run any fedex-* jev playbook first (it opens the jev tab), then rerun")
c = CDPClient(t["webSocketDebuggerUrl"]); c.connect()
r = c.send_command("Runtime.evaluate", {"expression": f"{JS}({json.dumps(INVS)}, {json.dumps(DAY)})", "returnByValue": True, "awaitPromise": True}, timeout=600)
c.close()
res = r["result"]
if res.get("exceptionDetails"): sys.exit("error: " + json.dumps(res["exceptionDetails"])[:500])
v = json.loads(res["result"]["value"]); json.dump(v["rows"], open(OUT, "w"))
print(len(v["rows"]), "rows; dispute date format sample:", v["sampleDates"])
