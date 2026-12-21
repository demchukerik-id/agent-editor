# How reliable is locate_on_screen? Passive: draws nothing, takes no input.
# Part 1: cuts random crops out of the screen as it is now, asks the daemon code (in-process "call") where each one
# is, and counts exact hits. A crop whose screen area changed in the meantime is not counted. A flat crop that is found
# pixel-identical somewhere else counts as a hit.
# Part 2: the same kind of crops mirrored left-right (so they are not on screen) must come back found=false.
# Since the build of 2026-12-19 11:40 locate blacks out windows agents may not read unless the picture lies in the
# user's Screenshots folder, so the crops go to a subfolder there (removed at the end; a subfolder keeps them out of
# "the newest screenshot").
# Usage: python3 -I locate_accuracy.py <DesktopAgent.exe> <SupProbe.exe> [crops per size] [crops folder]
import subprocess, json, sys, os, statistics, time
E, P = sys.argv[1], sys.argv[2]; N = int(sys.argv[3]) if len(sys.argv) > 3 else 12
D = sys.argv[4] if len(sys.argv) > 4 else os.path.dirname(P) + "/crops"; os.makedirs(D, exist_ok=True)
win = lambda p: subprocess.run(["wslpath", "-w", p], capture_output=True, text=True).stdout.strip()
def run(exe, *a): return subprocess.run([exe, *a], capture_output=True, text=True).stdout.strip()
def locate(path):
    for _ in range(3):   # another test may kill every DesktopAgent.exe; try again
        o = run(E, "call", json.dumps({"id": 1, "method": "locate_image", "params": {"path": path}}))
        if o: return json.loads(o).get("result", {})
        time.sleep(1)
    return {}
SIZES = [(24, 24), (60, 30), (120, 40), (210, 34), (400, 200), (900, 500)]
print("PART 1: crops that ARE on screen")
print("size      | exact / stable | wrong place | ambiguous | not found | median ms | max ms   (crops with contrast under 3 skipped)")
tot = [0, 0]
for (w, h) in SIZES:
    out = run(P, "crops", win(D), str(N), str(w * 7 + h), str(w), str(h)).splitlines()
    exact = wrong = notfound = stable = amb = 0; ms = []; detail = []
    for line in out:
        f, x, y, cw, ch, sd = line.rsplit(" ", 5); x, y = int(x), int(y)
        if float(sd) < 3: continue
        res = locate(f)
        if run(P, "same", f, str(x), str(y)) != "1": continue   # the screen changed under this crop
        stable += 1; ms.append(res.get("ms", 0))
        hit = res.get("rect", [None, None])[:2] == [x, y]
        if res.get("found") and (hit or res.get("mean_difference") == 0): exact += 1
        elif res.get("ambiguous"): amb += 1; detail.append("contrast %s: ambiguous, %s place, diff %s next best %s limit %s" % (sd, "right" if hit else "wrong", res.get("mean_difference"), res.get("next_best_difference"), res.get("limit")))
        elif not res.get("found"): notfound += 1; detail.append("contrast %s: not found, diff %s" % (sd, res.get("mean_difference")))
        else: wrong += 1; detail.append("contrast %s: true %d,%d got %s diff %s" % (sd, x, y, res.get("rect", [])[:2], res.get("mean_difference")))
    tot[0] += exact; tot[1] += stable
    print("%4dx%-4d | %2d / %-2d        | %2d          | %2d        | %2d        | %6.0f    | %5.0f" % (w, h, exact, stable, wrong, amb, notfound, statistics.median(ms) if ms else 0, max(ms) if ms else 0))
    for d in detail: print("            " + d)
print("PART 1 total: %d of %d exact" % tuple(tot))
print("PART 2: crops that are NOT on screen (mirrored, contrast 10 or more)")
fp = n = 0
for (w, h) in SIZES[1:5]:
    for line in run(P, "crops", win(D), str(N), str(w * 3 + h), str(w), str(h), "mirror").splitlines():
        f, x, y, cw, ch, sd = line.rsplit(" ", 5)
        if float(sd) < 10: continue
        res = locate(f); n += 1
        if res.get("found"): fp += 1; print("            %dx%d contrast %s: found=true at %s diff %s" % (w, h, sd, res.get("rect", [])[:2], res.get("mean_difference")))
print("PART 2 total: %d of %d wrongly reported as found" % (fp, n))
import shutil
if len(sys.argv) > 4: shutil.rmtree(D, ignore_errors=True)
