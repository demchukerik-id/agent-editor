# Act round trip (M1): median round trip of one act (set_value on a test Notepad) from WSL through the daemon. Prints the median ms.
# Usage: python3 -I act_round_trip.py <DesktopAgent.exe> <notepad window_id>
import subprocess, json, sys, time
E, W = sys.argv[1], sys.argv[2]
p = subprocess.Popen([E, 'client'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding='utf-8')
def call(m, params, i=[0]):
    i[0] += 1; p.stdin.write(json.dumps({"id": i[0], "agent": "test", "method": m, "params": params}) + "\n"); p.stdin.flush()
    return json.loads(p.stdout.readline())
s = call("get_window_state", {"window_id": W, "max_elements": 60})["result"]
n = next(int(l.strip()[1:l.strip().index("]")]) for l in s["elements"].split("\n") if "Document" in l)
times, focus = [], False
for k in range(20):
    t = time.time(); r = call("act", {"window_id": W, "snapshot_id": s["snapshot_id"], "actions": [{"op": "set_value", "element": n, "value": "m1-%d" % k}]})
    times.append((time.time() - t) * 1000); s["snapshot_id"] = r["result"]["snapshot_id"]; focus |= r["result"]["focus_changed"]
p.stdin.close(); p.wait(timeout=10)
times.sort(); print(round(times[10]), file=sys.stdout); print("max %d focus_changed %s" % (times[-1], focus), file=sys.stderr)
