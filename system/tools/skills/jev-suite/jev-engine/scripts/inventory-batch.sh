#!/usr/bin/env bash
# inventory-batch.sh <SKU> [SKU...]
#
# Collects Katana movements and Wasp transaction history for several items in
# one pass, reusing one tab per system instead of opening a pair per item.
# That is where the time goes: each fresh tab is a full SPA load plus a login
# check, while an attached run is a filter change and an export.
#
# Per item it verifies the Wasp CSV actually holds that item, because a
# download picked by timestamp alone once turned out to be the previous
# item's file (2026-09-20).
#
# A failed item does not stop the batch. The tab is reopened once, in case the
# session dropped, and the item retried. Whatever happens, every item gets a
# line in the summary at the end.
set -o pipefail
ACC=erik@mymagichealer.com
J="${JEV_HOME:-/home/demch/agent-editor/tools/claude-code/jev-browser}"
DL="${JEV_DOWNLOADS:-/mnt/c/Users/demch/Downloads}"
LOC="${LOC:-MMH Mayfair}"
ROOT="${ROOT:-${JEV_TRACES:-/home/demch/agent-editor/tools/claude-code/jev-traces}/$(date +%F)-inventory-batch}"
[ $# -ge 1 ] || { echo "usage: $0 <SKU> [SKU...]"; exit 2; }
mkdir -p "$ROOT"; cd "$J"

KAT_TAB=""; WASP_TAB=""
declare -A KSTATUS WSTATUS KROWS WROWS

tab_from() { grep -oE "tab [0-9A-F]{32}" "$1" | head -1 | cut -d' ' -f2; }

# $1 playbook  $2 log  $3 tab (may be empty)  $4.. params
run_pb() {
  local pb="$1" log="$2" tab="$3"; shift 3
  if [ -n "$tab" ]; then
    timeout 300 python3 jev_run.py "$pb" --account $ACC --attach "$tab" "$@" > "$log" 2>&1
  else
    timeout 300 python3 jev_run.py "$pb" --account $ACC "$@" > "$log" 2>&1
  fi
}

katana_item() {
  local sku="$1" out="$2" log="$3"
  local kat="$DL/${sku}_InventoryMovements.csv"
  [ -f "$kat" ] && mv "$kat" "$kat.before-$(date +%H%M%S)"
  run_pb katana-item-movements "$log" "$KAT_TAB" \
    --param "sku=$sku" --param "location=$LOC" --param "out=$out/katana.json" || return 1
  [ -z "$KAT_TAB" ] && KAT_TAB=$(tab_from "$log")
  for _ in $(seq 1 30); do [ -f "$kat" ] && break; sleep 1; done
  [ -f "$kat" ] || return 2
  cp "$kat" "$out/katana-movements.csv"
  KROWS[$sku]=$(($(wc -l < "$out/katana-movements.csv") - 1))
  return 0
}

wasp_item() {
  local sku="$1" out="$2" log="$3"
  local stamp="$out/.requested"; touch "$stamp"
  run_pb wasp-item-history "$log" "$WASP_TAB" \
    --param "item=$sku" --param "out=$out/wasp.json" || { rm -f "$stamp"; return 1; }
  [ -z "$WASP_TAB" ] && WASP_TAB=$(tab_from "$log")
  local w=""
  for _ in $(seq 1 90); do
    local c
    c=$(find "$DL" -maxdepth 1 -name 'History_*.csv' -newer "$stamp" 2>/dev/null | sort | tail -1)
    if [ -n "$c" ] && [ ! -f "$c.crdownload" ]; then w="$c"; break; fi
    sleep 1
  done
  rm -f "$stamp"
  [ -n "$w" ] || return 2
  cp "$w" "$out/wasp-history.csv"
  # the file must hold this item and nothing else
  local other
  other=$(awk -F',' -v want="$sku" 'NR>1 && $3 != want {print $3}' "$out/wasp-history.csv" | sort -u | head -3 | tr '\n' ' ')
  [ -n "$other" ] && { echo "    the export holds other items: $other" >> "$log"; return 3; }
  WROWS[$sku]=$(($(wc -l < "$out/wasp-history.csv") - 1))
  return 0
}

say() { printf '%s\n' "$*"; }

for SKU in "$@"; do
  OUT="$ROOT/$SKU"; mkdir -p "$OUT"
  say "=== $SKU"

  for attempt in 1 2; do
    katana_item "$SKU" "$OUT" "$OUT/katana.log"; rc=$?
    [ $rc -eq 0 ] && break
    if [ $attempt -eq 1 ]; then
      say "    katana failed (rc=$rc), reopening the tab and retrying"
      KAT_TAB=""            # the session may have dropped; a fresh tab logs in again
    fi
  done
  if [ $rc -eq 0 ]; then KSTATUS[$SKU]="ok"; say "    katana ${KROWS[$SKU]} rows"
  else KSTATUS[$SKU]="failed(rc=$rc)"; say "    katana FAILED, see $OUT/katana.log"; fi

  for attempt in 1 2; do
    wasp_item "$SKU" "$OUT" "$OUT/wasp.log"; rc=$?
    [ $rc -eq 0 ] && break
    if [ $attempt -eq 1 ]; then
      say "    wasp failed (rc=$rc), reopening the tab and retrying"
      WASP_TAB=""
    fi
  done
  if [ $rc -eq 0 ]; then WSTATUS[$SKU]="ok"; say "    wasp ${WROWS[$SKU]} rows, all $SKU"
  else WSTATUS[$SKU]="failed(rc=$rc)"; say "    wasp FAILED, see $OUT/wasp.log"; fi
done

say ""
say "=== SUMMARY  ($ROOT)"
printf '%-22s %-14s %-14s\n' ITEM KATANA WASP
for SKU in "$@"; do
  printf '%-22s %-14s %-14s\n' "$SKU" \
    "$([ "${KSTATUS[$SKU]}" = ok ] && echo "${KROWS[$SKU]} rows" || echo "${KSTATUS[$SKU]}")" \
    "$([ "${WSTATUS[$SKU]}" = ok ] && echo "${WROWS[$SKU]} rows" || echo "${WSTATUS[$SKU]}")"
done
say ""
say "rc=1 the playbook stopped, rc=2 no CSV appeared, rc=3 the CSV held another item"
