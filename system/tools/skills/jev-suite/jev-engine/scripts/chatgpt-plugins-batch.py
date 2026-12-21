#!/usr/bin/env python3
"""
Disable every ChatGPT workspace plugin (Admin Console > Plugins > Public) that is not on
the keep list, one Jev run per plugin, in rounds.

  chatgpt-plugins-batch.py                        dry run: read one round, print what would go
  chatgpt-plugins-batch.py --run --limit 1        disable one plugin (test)
  chatgpt-plugins-batch.py --run                  keep going until only keep-list plugins are enabled
  chatgpt-plugins-batch.py --run --only "WPVibe"  one named plugin

Why rounds: the catalog has 1500+ public plugins, and with all of them loaded the page is too
slow to read (CDP evaluate > 30 s at 1500 rows, 2026-10-09). Each round reads only the first
2 pages of the list filtered to Availability = Enabled (URL status=enabled), disables every
plugin there that is not on the keep list, and starts over. Disabled plugins drop out of the
filtered list, so the next round sees the next ones. Done when a round finds nothing to disable.

Keep list: ~/agent-editor/tools/skills/jev-suite/jev-chatgpt-plugins/keep.txt. Runs in the erik@ bridge profile,
attached to the open admin.openai.com tab. A plugin that fails twice is skipped so the batch
cannot loop on it. Every plugin gets a line in results.tsv.
"""
import argparse, json, os, re, subprocess, sys, time

ENGINE = os.path.expanduser("~/agent-editor/tools/skills/jev-suite/jev-engine")
KEEP = os.path.expanduser("~/agent-editor/tools/skills/jev-suite/jev-chatgpt-plugins/keep.txt")
# Plugins OpenAI refused ("Could not update plugin availability"), kept across runs so a
# restart does not spend a run on each of them again.
REFUSED = os.path.expanduser("~/jev-runs/chatgpt-plugins/refused.txt")
ACC = "erik@mymagichealer.com"
ROOT = os.path.expanduser(f"~/jev-runs/chatgpt-plugins/{time.strftime('%Y-%m-%d-%H%M')}")
PAGES = 2   # 60 rows per round: more than the 14 keep-list plugins, so a round always sees the rest
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())


def run_pb(pb, log, *params, timeout=300):
    # No --attach: the playbooks are own_window, so every run reuses one background jev window
    # and never pulls Erik's work window to the front.
    cmd = ["python3", "jev_run.py", pb, "--account", ACC]
    for p in params:
        cmd += ["--param", p]
    with open(log, "w") as f:
        try:
            r = subprocess.run(cmd, cwd=ENGINE, stdout=f, stderr=subprocess.STDOUT, timeout=timeout)
        except subprocess.TimeoutExpired:
            return 124
    return r.returncode


def read_round(n, keep):
    out = f"{ROOT}/round-{n:03d}.json"
    rc = run_pb("chatgpt-plugins-list", f"{ROOT}/round-{n:03d}.log", f"out={out}", f"pages={PAGES}")
    if rc or not os.path.exists(out):
        return None
    data = json.load(open(out))
    enabled = [r["name"] for r in data["rows"] if r["status"] == "enabled"]
    return {"enabled": enabled, "more": data.get("more"),
            "kept": [x for x in enabled if norm(x) in keep],
            "disable": [x for x in enabled if norm(x) not in keep]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--limit", type=int, default=0, help="stop after this many disables")
    ap.add_argument("--only", action="append", default=[])
    a = ap.parse_args()
    os.makedirs(ROOT, exist_ok=True)
    keep = {norm(l) for l in open(KEEP) if l.strip() and not l.startswith("#")}

    if not a.run:
        r = read_round(0, keep)
        if r is None:
            sys.exit(f"listing failed, see {ROOT}/round-000.log")
        print(f"round 0: {len(r['enabled'])} enabled on the first {PAGES} pages, more pages: {r['more']}")
        print(f"kept: {', '.join(r['kept']) or '-'}")
        print(f"would disable {len(r['disable'])}: {', '.join(r['disable'])}")
        print(f"dry run, nothing changed. {ROOT}")
        return

    res = open(f"{ROOT}/results.tsv", "w")
    done = ok = fail = skip = 0
    fails: dict = {}
    if os.path.exists(REFUSED) and not a.only:
        fails.update({l.split("\t")[0].strip(): 2 for l in open(REFUSED) if l.strip()})

    def disable(name):
        nonlocal done, ok, fail, skip
        done += 1
        safe = re.sub(r"[^A-Za-z0-9]+", "_", name)[:40]
        rc = run_pb("chatgpt-plugin-disable", f"{ROOT}/{done:04d}-{safe}.log", f"plugin={name}")
        log = f"{ROOT}/{done:04d}-{safe}.log"
        text = open(log, errors="replace").read() if rc != 0 else ""
        # Two ways OpenAI blocks a disable; both are skipped for good (Erik, 2026-10-09):
        # "Could not update plugin availability", or the confirm dialog stuck on
        # "Loading app configuration..." with Disable greyed out (the 45 s confirm wait times out).
        why = ("could not update" if "SKIP: OpenAI said" in text else
               "app configuration never loaded" if "STOP at step" in text and "timed out after 45s" in text else "")   # only the confirm wait uses 45 s
        refused = bool(why)
        status = "OK" if rc == 0 else (f"SKIP {why}" if refused else f"FAIL rc={rc}")
        if rc == 0:
            ok += 1
        elif refused:
            # Erik, 2026-10-09: "if this happens then we can just skip it". No retry.
            skip += 1; fails[name] = 2
            with open(REFUSED, "a") as f:
                f.write(name + "\t" + why + "\n")
        else:
            fail += 1; fails[name] = fails.get(name, 0) + 1
        res.write(f"{done}\t{time.strftime('%H:%M:%S')}\t{name}\t{status}\n"); res.flush()
        print(f"[{done}] {name}: {status}", flush=True)

    if a.only:
        for name in a.only:
            disable(name)
    else:
        n = 0
        while True:
            n += 1
            r = read_round(n, keep)
            if r is None:
                print(f"round {n}: listing failed, retrying once", flush=True)
                time.sleep(10)
                r = read_round(n, keep)
                if r is None:
                    print(f"round {n}: listing failed twice, stopping. See {ROOT}/round-{n:03d}.log")
                    break
            todo = [x for x in r["disable"] if fails.get(x, 0) < 2]
            print(f"round {n}: {len(r['enabled'])} enabled, {len(todo)} to disable", flush=True)
            if not todo:
                print("only keep-list plugins (or twice-failed ones) are enabled now.")
                break
            for name in todo:
                if a.limit and done >= a.limit:
                    break
                disable(name)
            if a.limit and done >= a.limit:
                break
    skipped = [k for k, v in fails.items() if v >= 2]
    print(f"done: {ok} disabled, {skip} skipped (OpenAI blocked), {fail} failed runs{', gave up on: ' + ', '.join(skipped) if skipped else ''}. {ROOT}/results.tsv")


if __name__ == "__main__":
    main()
