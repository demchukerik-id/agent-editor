#!/usr/bin/env bash
# fedex-dispute-batch.sh <invoice_number> <invoice_digits> <target> <out_dir>
#   invoice_number  as FedEx shows it, e.g. 2-748-05341
#   invoice_digits  the same without dashes, e.g. 274805341
#   target          total Dispute activity rows wanted (22), "+N" for N more, or "all"
#   out_dir         run folder for logs and JSON
# Files real FedEx duty/tax disputes, one per undisputed tracking ID of the
# invoice (the plan reads every shipment from FedEx's API), in one tab. A failed
# dispute never gets retried blind: the script re-reads Dispute activity, drops
# whatever is disputed by now, and continues with the rest, giving up after
# 3 failures in a row. Erik launches this himself (real transactions).
set -o pipefail
INV="$1"; DIG="$2"; TARGET="$3"; B="$4"; ACC=erik@mymagichealer.com
J="${JEV_HOME:-$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)}"   # the engine folder this script lives in
[ -n "$INV" ] && [ -n "$DIG" ] && [ -n "$TARGET" ] && [ -n "$B" ] || { echo "usage: $0 <invoice_number> <invoice_digits> <target|+N|all> <out_dir>"; exit 2; }
mkdir -p "$B"; cd "$J"
# The comment depends on the parcel's recipient country (2026-10-02, approved by
# Harkirat): playbooks/fedex-dispute-comments.json. A country without a comment
# there is skipped and listed in skipped-country.txt, never filed.

TAB=""; FILED=0; STREAK=0; ROUND=0
# Close a tab this script opened. Every plan used to leave its tab behind,
# and six idle FedEx invoice pages in one Chrome went with the list
# stalling at 50 rows (2026-09-21, MMH-012).
close_tab() { [ -n "$1" ] && curl -s -m 3 "http://$(ip route show default | awk '{print $3}'):${CDP_PORT:-9334}/json/close/$1" >/dev/null 2>&1; }

plan() {   # every shipment + the disputes already filed, from FedEx's API; write candidates.txt
  ROUND=$((ROUND+1))
  local want="$TARGET"
  case "$TARGET" in +*) want="+$(( ${TARGET#+} - FILED ))";; esac
  echo "=== PLAN $INV (round $ROUND, want $want) ==="
  # One page load to log in and open the invoice (it also gives the tab every
  # dispute attaches to). The list itself comes from FedEx's API: a few seconds
  # instead of scrolling the whole Shipments list, which took 1-2 min on 174
  # rows and failed most often (2026-10-05).
  if [ -z "$TAB" ]; then
    python3 jev_run.py fedex-open-invoice --account $ACC --param invoice_digits=$DIG 2>&1 | tee "$B/open.log"
    [ "${PIPESTATUS[0]}" -eq 0 ] || return 1
    TAB=$(grep -oE "tab [0-9A-F]{32}" "$B/open.log" | head -1 | cut -d' ' -f2)
  fi
  python3 "$J/scripts/fedex-api.py" plan --tab "$TAB" --invoice "$DIG" --out "$B/before-$ROUND.json" 2>&1 | tee "$B/plan-$ROUND.log"
  [ "${PIPESTATUS[0]}" -eq 0 ] || return 1
  cp "$B/before-$ROUND.json" "$B/before.json"
  python3 "$J/scripts/fedex-plan.py" "$B/before.json" "$want" "$B/candidates.txt" | tee -a "$B/plan-$ROUND.log"
  python3 "$J/scripts/fedex-countries.py" --tab "$TAB" --invoice "$DIG" --ids "$B/candidates.txt" \
    --out "$B/countries.json" 2>&1 | tee -a "$B/plan-$ROUND.log"
  [ "${PIPESTATUS[0]}" -eq 0 ] || return 1
  # A row that failed twice is skipped for the rest of this run and reported,
  # so one stuck row cannot stop the whole invoice (2026-09-21, MMH-012).
  if [ -s "$B/skipped.txt" ]; then
    grep -vxF -f "$B/skipped.txt" "$B/candidates.txt" > "$B/candidates.tmp"; mv "$B/candidates.tmp" "$B/candidates.txt"
  fi
}
# FedEx sometimes stops loading the Shipments list at 50 rows. One more try
# before giving up (2026-09-21: "scrolling stalled at 50 of 121", twice in a row
# 10 s apart, then fine a few minutes later: three tries, 30 s apart).
plan_retry() { plan && return 0; for n in 2 3; do echo "=== PLAN FAILED, try $n of 3 in 30 s ==="; sleep 30; plan && return 0; done; return 1; }

plan_retry || { echo "=== PLAN FAILED ==="; exit 1; }
N=$(grep -c . "$B/candidates.txt")

while [ "$N" -gt 0 ]; do
  i=0; FAILED=""
  while read -r TID; do
    [ -z "$TID" ] && continue
    i=$((i+1))
    COMMENT=$(python3 "$J/scripts/fedex-countries.py" --comment "$TID" --out "$B/countries.json") \
      || { echo "=== NO COMMENT for $TID, not filed ==="; continue; }
    echo "=== DISPUTE $((FILED+1)) (round $ROUND: $i/$N): $TID  [$(python3 -c "import json,sys; r=json.load(open(sys.argv[1]))[sys.argv[2]]; print(r['country'], r['rule'])" "$B/countries.json" "$TID")] ==="
    if python3 jev_run.py fedex-dispute-one --account $ACC --attach "$TAB" \
         --param invoice_digits=$DIG --param tracking_id=$TID \
         --param "comment=$COMMENT" --param "out=$B/dispute-$TID.json" --param confirm=api < /dev/null 2>&1 | tee "$B/dispute-$TID.log"; then
      FILED=$((FILED+1)); STREAK=0
      # The new dispute ID from FedEx's API (the page's Dispute activity was slow
      # to list new disputes). Submitted either way, so never retried.
      if ! python3 "$J/scripts/fedex-api.py" confirm --tab "$TAB" --invoice "$DIG" --tid "$TID" --before "$B/before.json" \
           --out "$B/dispute-$TID.json" < /dev/null 2>&1; then
        echo "$TID" >> "$B/skipped.txt"; echo "$TID" >> "$B/submitted-unconfirmed.txt"
        echo "=== SUBMITTED, no dispute ID from FedEx yet: $TID is not retried, check it in the final read-back ==="
      fi
    else
      STREAK=$((STREAK+1)); FAILED="$TID"
      cp "$B/dispute-$TID.log" "$B/dispute-$TID.fail$STREAK.log" 2>/dev/null
      echo "=== DISPUTE FAILED ($STREAK in a row): $TID, see $B/dispute-$TID.fail$STREAK.log ==="
      echo "$TID" >> "$B/failed.txt"
      # Once the SUBMIT step was reached, a failure is most likely a missed
      # read-back: FedEx can be slow to list the new dispute, so a re-plan still
      # shows the ID undisputed and the retry files it twice (2-750-04563,
      # 2026-10-05). Never retry it; the final read-back shows whether it landed.
      if grep -q "click 'SUBMIT DISPUTE'" "$B/dispute-$TID.log"; then
        echo "$TID" >> "$B/skipped.txt"; echo "$TID" >> "$B/submitted-unconfirmed.txt"
        echo "=== SUBMITTED, read-back missed: $TID is not retried, check it in the final read-back ==="
      elif [ "$(grep -cxF "$TID" "$B/failed.txt")" -ge 2 ]; then
        echo "$TID" >> "$B/skipped.txt"; echo "=== SKIPPING $TID for this run: failed twice ==="
      fi
      break
    fi
  done < "$B/candidates.txt"
  [ -z "$FAILED" ] && break
  [ "$STREAK" -ge 3 ] && { echo "=== BATCH STOPPED: 3 failures in a row, last $FAILED ==="; break; }
  echo "=== RE-PLAN after a failure (nothing is retried blind) ==="
  plan_retry || { echo "=== RE-PLAN FAILED twice, batch stopped ==="; break; }
  N=$(grep -c . "$B/candidates.txt")
done

echo "=== READ BACK ==="
python3 "$J/scripts/fedex-api.py" plan --tab "$TAB" --invoice "$DIG" --out "$B/after.json" 2>&1 | tee "$B/after.log"
python3 - "$B/after.json" "$INV" "$FILED" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
print(f"\n=== {d['disputes_count']} disputes on {sys.argv[2]} ({sys.argv[3]} filed this run, {len(set(d['shipments_loaded_ids']))} of {d['shipments_total']} shipments seen) ===")
for r in sorted(d["rows"], key=lambda r: r["tracking_id"]):
    print(f"{r['dispute_id']}  {r['reason']}  {r['date']}  {r['name']}  {r['tracking_id']}")
PY
# The working tab is the reused jev window (own_window), so it stays open.
[ -s "$B/skipped.txt" ] && echo "=== SKIPPED, still undisputed, rerun or check by hand: $(sort -u "$B/skipped.txt" | tr '\n' ' ')==="
[ -s "$B/skipped-country.txt" ] && { echo "=== NOT FILED, no dispute comment for the destination (see $B/skipped-country.txt) ==="; sort -u "$B/skipped-country.txt"; }
