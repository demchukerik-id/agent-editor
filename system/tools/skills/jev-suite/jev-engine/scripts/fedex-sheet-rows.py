"""Turn what Jev filed into the rows the weekly FedEx disputes tab expects.

Input: one or more `fedex-invoice-dispute-activity` outputs (they carry both
the Dispute activity rows and every shipment row's columns).
Output: JSON on stdout with the sheet's 14 columns per row, an invoice header
line per invoice, and the row kinds, so the writer can colour them.

Sheet columns: Tracking ID, Ship Date, Service, Charge Type, Payor, Amount,
Ship Status, Match, Dispute ID, Dispute Reason, Dispute Date, Filed By,
Destination, Outcome (M and N added 2026-10-02; Outcome is filled by hand when
FedEx answers a dispute). Destination comes from the countries.json that
fedex-countries.py leaves in the same run folder; IDs it skipped because their
country has no dispute comment get their own "skipped_country" rows.
"""
import json, os, re, sys


def block(path, only_date=None):
    d = json.load(open(path))
    cpath = os.path.join(os.path.dirname(os.path.abspath(path)), "countries.json")
    countries = json.load(open(cpath)) if os.path.exists(cpath) else {}
    dest = lambda t: (countries.get(t) or {}).get("country", "")
    ship = {r["tracking_id"]: r for r in d.get("shipment_rows", [])}
    disputes = d.get("rows", [])
    if only_date:
        disputes = [r for r in disputes if r.get("date") == only_date]
    digits = (re.search(r"invoiceNumber=(\d+)", d.get("url") or "") or [None, ""])[1]
    invoice = f"{digits[0]}-{digits[1:4]}-{digits[4:]}" if len(digits) == 9 else (d.get("invoice") or "").strip()
    rows = []
    for dr in sorted(disputes, key=lambda r: r["tracking_id"]):
        s = ship.get(dr["tracking_id"], {})
        amount = s.get("ORIGINAL CHARGES") or s.get("BALANCE DUE") or ""
        rows.append({
            "kind": "dispute",
            "cells": [dr["tracking_id"], s.get("DATE", ""), s.get("TYPE", ""),
                      s.get("PRODUCT GROUP", ""), s.get("PAYOR", ""), amount,
                      s.get("STATUS", ""), "NEW DISPUTE", dr["dispute_id"],
                      dr.get("reason", ""), dr.get("date", ""), dr.get("name", ""),
                      dest(dr["tracking_id"]), ""],
        })
    no_charge = [t for t, s in ship.items()
                 if t not in {r["tracking_id"] for r in disputes}
                 and not (s.get("ORIGINAL CHARGES") or "").strip()]
    for t in sorted(no_charge):
        s = ship[t]
        rows.append({
            "kind": "no_charge",
            "cells": [t, s.get("DATE", ""), s.get("TYPE", ""), s.get("PRODUCT GROUP", ""),
                      s.get("PAYOR", ""), "", s.get("STATUS", ""), "NO CHARGE", "", "", "", "", dest(t), ""],
        })
    done = {r["tracking_id"] for r in disputes} | set(no_charge)
    skipped = sorted(t for t, c in countries.items() if t in ship and t not in done and not c.get("rule"))
    for t in skipped:
        s = ship[t]
        rows.append({
            "kind": "skipped_country",
            "cells": [t, s.get("DATE", ""), s.get("TYPE", ""), s.get("PRODUCT GROUP", ""),
                      s.get("PAYOR", ""), s.get("ORIGINAL CHARGES") or s.get("BALANCE DUE") or "",
                      s.get("STATUS", ""), f"SKIPPED: no comment for {dest(t) or 'unknown'}",
                      "", "", "", "", dest(t), countries[t].get("why") or ""],
        })
    missed = [t for t in ship if t not in done and t not in set(skipped)]
    header = (f"Invoice {invoice}  —  {d.get('shipments_total')} shipments  ·  "
              f"{len(disputes)} disputed  ·  {len(no_charge)} no charge  ·  "
              + (f"{len(skipped)} skipped (country)  ·  " if skipped else "") + f"{len(missed)} missed")
    return {"invoice": invoice, "header": header, "rows": rows,
            "counts": {"shipments": d.get("shipments_total"), "disputed": len(disputes),
                       "no_charge": len(no_charge), "skipped_country": len(skipped), "missed": len(missed)}}


if __name__ == "__main__":
    args = [a for a in sys.argv[1:]]
    only = None
    if args and args[0].startswith("--date="):
        only = args.pop(0).split("=", 1)[1]
    out = [block(p, only) for p in args]
    print(json.dumps(out, ensure_ascii=False))
