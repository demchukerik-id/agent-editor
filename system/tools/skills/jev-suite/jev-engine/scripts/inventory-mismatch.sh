#!/usr/bin/env bash
# inventory-mismatch.sh <SKU> [out_dir] [location]
#
# Pulls one item's action history out of both systems for a mismatch
# investigation: Katana's Inventory Intel movements and Wasp's transaction
# history, each exported to CSV and collected next to the run's JSON.
#
# Read-only in both systems, apart from the grid filters it sets. Verified end
# to end on UFC-4OZ, 2026-09-20.
set -o pipefail
SKU="$1"
B="${2:-${JEV_TRACES:-/home/demch/agent-editor/tools/claude-code/jev-traces}/$(date +%F)-inventory-$1}"
LOC="${3:-MMH Mayfair}"
ACC=erik@mymagichealer.com
J="${JEV_HOME:-/home/demch/agent-editor/tools/claude-code/jev-browser}"
DL="${JEV_DOWNLOADS:-/mnt/c/Users/demch/Downloads}"

[ -n "$SKU" ] || { echo "usage: $0 <SKU> [out_dir] [location]"; exit 2; }
mkdir -p "$B"; cd "$J"

# Katana names its file after the SKU, so an older copy would look like this
# run's. Move any stale one aside first.
KAT="$DL/${SKU}_InventoryMovements.csv"
[ -f "$KAT" ] && mv "$KAT" "$KAT.before-$(date +%H%M%S)"
STAMP="$B/.started"; touch "$STAMP"

echo "=== KATANA $SKU at $LOC ==="
python3 jev_run.py katana-item-movements --account $ACC \
  --param "sku=$SKU" --param "location=$LOC" --param "out=$B/katana.json" 2>&1 | tee "$B/katana.log" \
  || { echo "=== KATANA FAILED, see $B/katana.log ==="; exit 1; }

for _ in $(seq 1 30); do [ -f "$KAT" ] && break; sleep 1; done
if [ -f "$KAT" ]; then
  cp "$KAT" "$B/katana-movements.csv"
  echo "katana csv: $(($(wc -l < "$B/katana-movements.csv") - 1)) rows"
else
  echo "WARNING: $KAT never appeared"
fi

echo "=== WASP $SKU (all sites, filter by the Site column after export) ==="
python3 jev_run.py wasp-item-history --account $ACC \
  --param "item=$SKU" --param "out=$B/wasp.json" 2>&1 | tee "$B/wasp.log" \
  || { echo "=== WASP FAILED, see $B/wasp.log ==="; exit 1; }

# Wasp names its export History_<yyyymmdd>_<hhmmss>.csv and it arrives in
# seconds. Take the newest one that appeared after the export was requested,
# then CHECK IT HOLDS THIS ITEM: a run once copied the previous item's file
# and reported it as this one's (2026-09-20).
touch "$B/.wasp-requested"
W=""
for _ in $(seq 1 90); do
  C=$(find "$DL" -maxdepth 1 -name 'History_*.csv' -newer "$B/.wasp-requested" 2>/dev/null | sort | tail -1)
  if [ -n "$C" ] && [ ! -f "$C.crdownload" ]; then W="$C"; break; fi
  sleep 1
done
rm -f "$B/.wasp-requested"
if [ -n "$W" ]; then
  cp "$W" "$B/wasp-history.csv"
  ROWS=$(($(wc -l < "$B/wasp-history.csv") - 1))
  OTHER=$(awk -F',' 'NR>1 && $3 != "'"$SKU"'" {print $3}' "$B/wasp-history.csv" | sort -u | head -3)
  if [ -n "$OTHER" ]; then
    echo "WARNING: $(basename "$W") holds other items too: $(echo $OTHER | tr '\n' ' ')"
  else
    echo "wasp csv: $(basename "$W"), $ROWS rows, all $SKU"
  fi
else
  echo "WARNING: no Wasp CSV appeared. Check Downloads by hand."
fi

rm -f "$STAMP"
echo "=== RUN FOLDER: $B ==="
ls -1 "$B"
