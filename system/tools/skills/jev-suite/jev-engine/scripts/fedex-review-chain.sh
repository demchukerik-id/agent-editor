#!/usr/bin/env bash
# fedex-review-chain.sh <out_dir>
# Read-only review of the whole FedEx flow in one tab: log in through
# 1Password if needed, list the last 10 invoices, then open the first two
# invoices that are Duty/Tax and Open and read their Dispute activity.
# Files nothing.
set -o pipefail
B="$1"; ACC=erik@mymagichealer.com
J="${JEV_HOME:-/home/demch/agent-editor/tools/claude-code/jev-browser}"
[ -n "$B" ] || { echo "usage: $0 <out_dir>"; exit 2; }
mkdir -p "$B"; cd "$J"

echo "=== RUN 1: last 10 invoices (logs in if needed) ==="
python3 jev_run.py fedex-invoices-last-n --account $ACC --param n=10 --param "out=$B/invoices.json" 2>&1 | tee "$B/run1.log" || { echo "=== RUN 1 FAILED ==="; exit 1; }
TAB=$(grep -oE "tab [0-9A-F]{32}" "$B/run1.log" | head -1 | cut -d' ' -f2)
grep -E "^--- step [1-6]/|skipped|held|ready" "$B/run1.log" | head -12 > "$B/login-steps.txt"

mapfile -t PICK < <(python3 - "$B/invoices.json" <<'PY'
import json, sys
rows = json.load(open(sys.argv[1]))["rows"]
avail = [r["invoiceNumber"] for r in rows if r.get("invoiceType") == "Duty/Tax" and r.get("invoiceStatus") == "Open"]
print("\n".join(avail[:2]))
PY
)
echo "available invoices (Duty/Tax, Open): ${PICK[*]}"

i=1
for INV in "${PICK[@]}"; do
  i=$((i+1))
  echo "=== RUN $i: invoice $INV, Dispute activity ==="
  python3 jev_run.py fedex-invoice-dispute-activity --account $ACC --attach "$TAB" --param invoice_number=$INV --param invoice_digits=${INV//-/} \
    --param "out=$B/dispute-activity-$INV.json" 2>&1 | tee "$B/run$i.log" || { echo "=== RUN $i FAILED ==="; exit 1; }
done

echo "=== SUMMARY ==="
python3 - "$B" "${PICK[@]}" <<'PY'
import json, sys, os
b = sys.argv[1]
inv = json.load(open(os.path.join(b, "invoices.json")))
print("last 10 invoices:")
for r in inv["rows"]:
    print(f"  {r['invoiceNumber']}  {r['invoiceDate']}  {r['invoiceStatus']:6}  {r['invoiceType']:14}  {r['originalAmountDue']}")
for n in sys.argv[2:]:
    d = json.load(open(os.path.join(b, f"dispute-activity-{n}.json")))
    print(f"\n{n}: status {d['status']}, balance {d['balance']}, {d['shipments_loaded']} of {d['shipments_total']} shipments loaded, {d['disputes_count']} disputes" + (" (NO RECORDS LOADED)" if d['no_records'] else ""))
    for r in sorted(d["rows"], key=lambda r: r["tracking_id"]):
        print(f"  {r['dispute_id']}  {r['reason']}  {r['date']}  {r['name']}  {r['tracking_id']}")
PY
echo "=== CHAIN DONE ==="
