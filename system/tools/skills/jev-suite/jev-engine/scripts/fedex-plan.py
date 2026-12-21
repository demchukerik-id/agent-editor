import json, sys

# fedex-plan.py <before.json> <target> <candidates.txt>
#   target: a total row count for Dispute activity (e.g. 22), or "+N" for N more.
# Picks undisputed tracking ids among the loaded shipments, in table order.
before = json.load(open(sys.argv[1]))
arg = sys.argv[2]
disputed = {r["tracking_id"] for r in before["rows"]}
n = len(before["shipments_loaded_ids"]) if arg == "all" else (int(arg[1:]) if arg.startswith("+") else max(0, int(arg) - len(disputed)))
cands = [t for t in before["shipments_loaded_ids"] if t not in disputed][:n]
open(sys.argv[3], "w").write("\n".join(cands) + "\n")
print(f"{before.get('shipments_loaded')} of {before.get('shipments_total')} shipments loaded, "
      f"{len(disputed)} already disputed, {len(cands)} to file:")
for r in before["rows"]:
    print(f"  already: {r['dispute_id']}  {r['reason']}  {r['date']}  {r['name']}  {r['tracking_id']}")
for i, t in enumerate(cands, 1):
    print(f"  {i:2}. {t}")
