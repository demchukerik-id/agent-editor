#!/usr/bin/env python3
"""Plan and confirm FedEx disputes through FedEx Billing's own API. Read-only.

  fedex-api.py plan    --invoice <digits> --out before.json [--tab <id>]
      Every shipment of the invoice (FedEx's order) and every dispute already
      filed, in the shape fedex-plan.py and the batch read-back expect:
      shipments_loaded_ids, shipments_loaded, shipments_total, rows
      [{dispute_id, reason, date, name, tracking_id}], disputes_count, status,
      balance. Replaces the page plan (open Dispute activity + scroll the whole
      Shipments list), which took 1-2 min on a 174-row invoice and was the step
      that failed most (2026-10-05). This takes a few seconds.
  fedex-api.py confirm --invoice <digits> --tid <tracking id> --before before.json --out dispute.json [--tab <id>] [--timeout 90]
      After a submit: polls Dispute activity through the API until a dispute
      for the tracking ID appears that before.json did not have, then writes
      {"tracking_id", "dispute_id", "all_ids_for_tracking"}. Exit 1 if none
      shows up in time (the batch then never retries that ID).

Runs inside a logged-in FedEx Billing tab with the page's own session token
(sessionStorage.cbs_apif_token, never printed or saved). Tab: --tab, else the
jev window (~/.cache/jev/jev-window.json), else any open fedex.com/online/billing tab.
"""
import argparse, json, os, sys, time, urllib.request

sys.path.insert(0, os.path.join(os.environ.get("BRIDGE_REPO", os.path.expanduser("~/agent-editor/tools/bridge")), "daemon"))
from cdp import CDPClient  # noqa: E402

ACCOUNT = "202744967"   # MMH 2027-4496-7

READ_JS = r"""(async (digits, acct) => {
  const auth = JSON.parse(sessionStorage.getItem('cbs_apif_token') || 'null');
  if (!auth || !auth.value) return {error: 'no FedEx session token in this tab (not logged in?)'};
  // Some requests never get an answer and the page ignores AbortSignal (2026-10-13): race each
  // one against our own 15 s timer, three tries.
  const post = (path, body) => Promise.race([
    fetch('https://api.fedex.com/bill/v1/' + path, {method: 'POST', credentials: 'include',
      headers: {'Content-Type': 'application/json', 'Accept': 'application/json', 'x-clientid': 'CBS',
                'Authorization': auth.value, 'X-client-transaction-id': crypto.randomUUID()},
      body: JSON.stringify(body)}).then(r => { if (!r.ok) throw new Error(path + ' HTTP ' + r.status); return r.json(); }),
    new Promise((_, no) => setTimeout(() => no(new Error(path + ': no answer in 15 s')), 15000))]);
  const retry = async (f) => { for (let n = 1; ; n++) { try { return await f(); } catch (e) { if (n === 3) throw e; await new Promise(r => setTimeout(r, 1000)); } } };
  const sum = await retry(() => post('invoices/summaries/retrieve', {accountNumber: acct, invoice: {invoiceNumber: digits}, payerAccountNumber: acct, countryCode: 'CA'}));
  const s = sum.invoiceSummary || {};
  const inv = {invoiceNumber: digits, invoiceId: (s.invoice || {}).invoiceId};
  if (!inv.invoiceId) return {error: 'could not resolve invoiceId for ' + digits};
  const [act, list] = await Promise.all([
    retry(() => post('invoices/activities/retrieve', {accountNumber: acct, invoice: inv, payerAccountNumber: acct, activityTypes: ['DISPUTE_ACTIVITY']})),
    retry(() => post('invoices/shipments/retrieve', {accountNumber: acct, invoice: inv, payerAccountNumber: acct}))]);
  const ids = (list.shipments || []).map(x => x.shipment.trackingNumber);
  const rows = (act.disputeActivity || []).map(d => ({dispute_id: String(d.disputeId),
    reason: d.disputeTypeCd === 'DTX' ? 'Duty/Tax' : (d.disputeTypeCd || ''), date: d.disputeDate || '',
    name: d.requestedUserName || '', tracking_id: (d.shipment || {}).trackingNumber || ''}));
  const bal = s.currentBalance || {};
  return {invoice: digits, invoice_id: inv.invoiceId, status: s.invoiceStatus || '',
    balance: bal.amount !== undefined ? bal.amount : bal, shipments_loaded_ids: ids, shipments_loaded: ids.length,
    shipments_total: ids.length, rows: rows, disputes_count: rows.length, no_records: rows.length === 0, source: 'api'};
})"""


def tab_client(tab):
    gw = os.popen("ip route show default").read().split()[2]
    pages = [t for t in json.loads(urllib.request.urlopen(f"http://{gw}:{os.environ.get('CDP_PORT', '9334')}/json", timeout=10).read())
             if t["type"] == "page"]
    if not tab:
        try:
            tab = json.load(open(os.path.expanduser("~/.cache/jev/jev-window.json")))["target"]
        except (OSError, KeyError, ValueError):
            tab = None
    t = next((t for t in pages if t["id"] == tab), None) or next((t for t in pages if "fedex.com/online/billing" in t["url"]), None)
    if not t:
        sys.exit("fedex-api: no logged-in FedEx Billing tab; run a fedex-* jev playbook first")
    c = CDPClient(t["webSocketDebuggerUrl"]); c.connect()
    return c


def read(c, digits):
    r = c.send_command("Runtime.evaluate", {"expression": f"{READ_JS}({json.dumps(digits)}, {json.dumps(ACCOUNT)})",
                                            "returnByValue": True, "awaitPromise": True}, timeout=90)
    res = r.get("result", {})
    if res.get("exceptionDetails"):
        raise RuntimeError(res["exceptionDetails"].get("exception", {}).get("description", "page error")[:300])
    v = res.get("result", {}).get("value") or {}
    if v.get("error"):
        raise RuntimeError(v["error"])
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["plan", "confirm"])
    ap.add_argument("--invoice", required=True, help="invoice number without dashes")
    ap.add_argument("--out", required=True)
    ap.add_argument("--tab"); ap.add_argument("--tid"); ap.add_argument("--before")
    ap.add_argument("--timeout", type=float, default=90)
    a = ap.parse_args()
    c = tab_client(a.tab)
    try:
        if a.cmd == "plan":
            v = read(c, a.invoice)
            json.dump(v, open(a.out, "w"), indent=1)
            print(f"api plan {a.invoice}: {v['shipments_total']} shipments, {v['disputes_count']} disputes, "
                  f"{len(set(v['shipments_loaded_ids']) - {r['tracking_id'] for r in v['rows']})} undisputed")
            return
        if not (a.tid and a.before):
            sys.exit("confirm needs --tid and --before")
        known = {r["dispute_id"] for r in json.load(open(a.before))["rows"] if r["tracking_id"] == a.tid}
        deadline = time.time() + a.timeout
        while True:
            try:
                v = read(c, a.invoice)
                mine = [r["dispute_id"] for r in v["rows"] if r["tracking_id"] == a.tid]
                new = sorted((d for d in mine if d not in known), key=int)
                if new:
                    out = {"tracking_id": a.tid, "dispute_id": new[-1], "all_ids_for_tracking": sorted(mine, key=int)}
                    json.dump(out, open(a.out, "w"), indent=1)
                    print(json.dumps({"dispute_id": new[-1]}) if len(new) == 1 else
                          f'"dispute_id": "{new[-1]}"  WARNING {len(new)} new disputes for {a.tid}: {new}')
                    return
            except RuntimeError as e:
                print(f"confirm: {e}", file=sys.stderr)
            if time.time() > deadline:
                sys.exit(f"confirm: no new dispute for {a.tid} after {a.timeout:.0f} s")
            time.sleep(3)
    finally:
        c.close()


if __name__ == "__main__":
    main()
