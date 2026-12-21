#!/usr/bin/env python3
"""Recipient country per tracking ID, and the dispute comment it gets. Read-only.

  fedex-countries.py --tab <32-hex tab id> --invoice <digits> --ids candidates.txt --out countries.json
      Looks up every ID in candidates.txt, rewrites candidates.txt to the IDs that
      can be filed, appends the rest to skipped-country.txt next to it, prints a tally.
  fedex-countries.py --comment <tracking id> --out countries.json
      Prints the comment text for one ID (empty and exit 1 if it must not be filed).

The tab must be logged in and on the Invoice Details page of --invoice (the
plan run leaves it there). It calls the two FedEx Billing APIs the page itself
uses, from inside the page with the page's own session token, so no page load
per ID: invoices/shipments/retrieve once (every shipment and its revItemId),
then shipments/summaries/retrieve per ID (6 at a time) for
billingInformation.recipientAddress.address.countryCode. Every answer must
echo the tracking ID it was asked for, or the ID is skipped. Measured
2026-10-02: 174 shipments in 30 s.

Do not read the country by building shipment-details URLs: FedEx ignores the
trackingId in the URL and keeps showing the previous shipment.
"""
import argparse, json, os, sys, urllib.request
from pathlib import Path

sys.path.insert(0, os.path.join(os.environ.get("BRIDGE_REPO", os.path.expanduser("~/agent-editor/tools/bridge")), "daemon"))
from cdp import CDPClient  # noqa: E402

MAP = Path(__file__).resolve().parent.parent / "playbooks" / "fedex-dispute-comments.json"

LOOKUP_JS = r"""
(async (want, invDigits, account) => {
  const q = new URLSearchParams(location.search);
  if (!location.pathname.endsWith('/invoice-details') || q.get('invoiceNumber') !== invDigits)
    return { error: 'tab is not on Invoice Details for ' + invDigits + ' (at ' + location.pathname + ')' };
  let auth = '';
  try { auth = JSON.parse(sessionStorage.getItem('cbs_apif_token') || '{}').value || ''; } catch (e) {}
  if (!auth) return { error: 'no FedEx session token in this tab, log in first' };
  // the URL drops accountNo after an in-page move to another invoice
  const acct = q.get('accountNo') || account, payer = q.get('payerAccountNumber') || acct;
  const inv = { invoiceNumber: invDigits, invoiceId: q.get('invoiceId') };
  // Some requests never get an answer and the page ignores AbortSignal (2026-10-13: 5 of 26 hung
  // with no error). Race each one against our own 15 s timer; the caller retries.
  const post = (path, body) => Promise.race([
    fetch('https://api.fedex.com/bill/v1/' + path, {
      method: 'POST', credentials: 'include',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json', 'x-clientid': 'CBS',
                 'Authorization': auth, 'X-client-transaction-id': crypto.randomUUID() },
      body: JSON.stringify(body) }).then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); }),
    new Promise((_, no) => setTimeout(() => no(new Error('no answer in 15 s')), 15000))]);
  const retry = async (f) => { for (let n = 1; ; n++) { try { return await f(); } catch (e) { if (n === 3) throw e; } } };
  if (!inv.invoiceId) {           // a page opened by invoice number alone has no invoiceId in the URL
    const sum = await retry(() => post('invoices/summaries/retrieve', { accountNumber: acct, invoice: { invoiceNumber: invDigits }, payerAccountNumber: payer, countryCode: 'CA' }));
    inv.invoiceId = ((sum.invoiceSummary || {}).invoice || {}).invoiceId;
    if (!inv.invoiceId) return { error: 'could not resolve invoiceId for ' + invDigits };
  }
  const list = await retry(() => post('invoices/shipments/retrieve', { accountNumber: acct, invoice: inv, payerAccountNumber: payer }));
  const byId = {};
  (list.shipments || []).forEach(s => { byId[s.shipment.trackingNumber] = s; });
  const out = {};
  const one = async (tid) => {
    const s = byId[tid];
    if (!s) { out[tid] = { why: 'not on this invoice' }; return; }
    for (let attempt = 1; attempt <= 3; attempt++) {
      try {
        const r = await post('shipments/summaries/retrieve', { accountNumber: acct, invoice: inv, payerAccountNumber: payer,
          shipment: { trackingNumber: tid, revItemId: s.shipment.revItemId, offeringId: null }, processingOptions: ['BILLING_INFO'] });
        const b = r.billingInformation || {};
        if ((b.shipment || {}).trackingNumber !== tid) { out[tid] = { why: 'answer was for ' + (b.shipment || {}).trackingNumber }; return; }
        out[tid] = { country: ((b.recipientAddress || {}).address || {}).countryCode || '' };
        // isShipmentInDipute stayed false on 12 disputed IDs (2-749-48660, 2026-10-02):
        // the dispute check is Dispute activity in the plan run, not this flag.
        if (s.isShipmentInDipute) out[tid].why = 'FedEx already shows it in dispute';
        return;
      } catch (e) { if (attempt === 3) out[tid] = { why: 'lookup failed: ' + e.message }; }
    }
  };
  for (let i = 0; i < want.length; i += 4) await Promise.all(want.slice(i, i + 4).map(one));
  return { shipments: (list.shipments || []).length, out };
})
"""


def lookup(tab, invoice, ids, account):
    gw = os.popen("ip route show default").read().split()[2]
    port = os.environ.get("CDP_PORT", "9334")
    tabs = json.loads(urllib.request.urlopen(f"http://{gw}:{port}/json", timeout=10).read())
    t = next((t for t in tabs if t["id"] == tab), None)
    if not t:
        sys.exit(f"fedex-countries: no tab {tab}")
    c = CDPClient(t["webSocketDebuggerUrl"]); c.connect()
    r = c.send_command("Runtime.evaluate", {
        "expression": f"{LOOKUP_JS}({json.dumps(ids)}, {json.dumps(invoice)}, {json.dumps(account)})",
        "returnByValue": True, "awaitPromise": True}, timeout=150)  # a full lookup takes ~30 s; the first one after a plan has hung (2026-10-05), the retry works
    c.close()
    res = r.get("result", {})
    if res.get("exceptionDetails"):
        sys.exit("fedex-countries: " + res["exceptionDetails"].get("exception", {}).get("description", "page error")[:300])
    v = res.get("result", {}).get("value") or {}
    if v.get("error"):
        sys.exit("fedex-countries: " + v["error"])
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--comment")
    ap.add_argument("--tab"); ap.add_argument("--invoice"); ap.add_argument("--ids")
    ap.add_argument("--account", default="202744967", help="FedEx account, digits (MMH 2027-4496-7)")
    a = ap.parse_args()
    cfg = json.loads(MAP.read_text())
    out = Path(a.out)
    known = json.loads(out.read_text()) if out.exists() else {}

    if a.comment:
        rule = (known.get(a.comment) or {}).get("rule")
        if not rule or rule in cfg.get("paused", {}) or rule not in cfg["comments"]:
            sys.exit(1)
        print(cfg["comments"][rule], end="")
        return

    ids = [l.strip() for l in Path(a.ids).read_text().splitlines() if l.strip()]
    todo = [t for t in ids if t not in known]
    if todo:
        v = lookup(a.tab, a.invoice, todo, a.account)
        for tid, r in v["out"].items():
            c = r.get("country", "")
            rule = cfg["countries"].get(c) if c and not r.get("why") else None
            why = r.get("why") or (None if rule else f"no dispute comment for {c or 'unknown country'}")
            if rule in cfg.get("paused", {}):
                rule, why = None, cfg["paused"][rule]
            known[tid] = {"country": c, "rule": rule, "why": why}
        out.write_text(json.dumps(known, indent=1))

    keep = [t for t in ids if known.get(t, {}).get("rule")]
    skip = [t for t in ids if t not in keep]
    Path(a.ids).write_text("".join(t + "\n" for t in keep))
    if skip:
        with open(Path(a.ids).with_name("skipped-country.txt"), "a") as f:
            for t in skip:
                f.write(f"{t}\t{known.get(t, {}).get('country', '')}\t{known.get(t, {}).get('why')}\n")
    tally = {}
    for t in ids:
        k = known.get(t, {}).get("rule") or "skip"
        tally[k] = tally.get(k, 0) + 1
    print(f"countries: {len(ids)} looked at, {len(keep)} to file, {len(skip)} skipped  " +
          "  ".join(f"{k} {n}" for k, n in sorted(tally.items())))
    for t in skip:
        print(f"  skip {t}  {known.get(t, {}).get('country') or '--'}  {known.get(t, {}).get('why')}")


if __name__ == "__main__":
    main()
