#!/usr/bin/env python3
"""Tests for speed: exact metrics from known events, the CLI flow, trimming, the page. Run: python3 test_speed.py"""
import json, os, subprocess, sys, tempfile, unittest
from importlib.machinery import SourceFileLoader
HERE = os.path.dirname(os.path.realpath(__file__))
CLI = os.path.join(HERE, "speed")
sp = SourceFileLoader("speed", CLI).load_module()


def run(*args, log):
    env = dict(os.environ, SPEED_LOG=log); env.pop("CLAUDE_CODE_SESSION_ID", None)
    r = subprocess.run([sys.executable, CLI, *args], env=env, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


class Metrics(unittest.TestCase):
    def setUp(self):
        self.log = tempfile.mktemp(suffix=".jsonl")
        evs = [
            {"ev": "start", "id": "A", "project": "p", "name": "feature A", "request": 1000, "ts": 1010},
            {"ev": "run", "project": "p", "total": 60, "result": "pass", "ts": 1100},
            {"ev": "run", "project": "q", "total": 999, "result": "pass", "ts": 1150},      # other project
            {"ev": "run", "project": "p", "total": 120, "result": "fail", "ts": 1300},
            {"ev": "run", "project": "p", "total": 90, "result": "pass", "ts": 1500},
            {"ev": "install", "project": "p", "ts": 1600},
            {"ev": "done", "feature": "A", "project": "p", "ts": 2800},
            {"ev": "bug", "feature": "A", "project": "p", "what": "tabs lost", "ts": 3000},
            {"ev": "run", "project": "p", "total": 30, "result": "pass", "ts": 5000},       # after done
        ]
        with open(self.log, "w") as f:
            f.write("".join(json.dumps(e) + "\n" for e in evs))
        os.environ["SPEED_LOG"] = self.log; sp.LOG = self.log

    def test_feature_numbers(self):
        m = sp.metrics(sp.features(sp.events())[0])
        self.assertEqual(m["lead_min"], 30.0)            # 1000 -> 2800
        self.assertEqual(m["rounds"], 3)                 # project q and the run after done excluded
        self.assertEqual(m["round_s"], 90.0)             # median of 60, 120, 90
        self.assertEqual(m["waiting_pct"], 15.0)         # 270 s of 1800 s
        self.assertEqual((m["installs"], m["bugs_after_install"], m["open"]), (1, 1, False))

    def test_summary(self):
        s = sp.summary(sp.events())
        self.assertEqual((s["features_done"], s["lead_min_median"], s["bugs_after_install"]), (1, 30.0, 1))
        self.assertEqual((s["runs"], s["runs_failed"], s["round_s_median"]), (5, 1, 90.0))   # all runs: 30 60 90 120 999

    def test_cli_flow(self):
        log = tempfile.mktemp(suffix=".jsonl")
        self.assertEqual(run("start", "p", "B", "--at", "2026-11-23T10:00:00", log=log)[0], 0)
        self.assertEqual(run("run", "p", "--total", "100", "--result", "pass", "--steps", "bundle=40,stage=9", log=log)[0], 0)
        self.assertEqual(run("install", "p", "--build", "x1", log=log)[0], 0)
        code, out = run("done", "p", log=log)
        self.assertEqual(code, 0); self.assertEqual(json.loads(out)["rounds"], 1)
        self.assertNotEqual(run("done", "p", log=log)[0], 0)            # nothing open any more
        self.assertEqual(run("bug", "p", "late bug", log=log)[0], 0)    # lands on the latest feature, even when done
        ev = [json.loads(l) for l in open(log)]
        self.assertEqual(ev[1]["steps"], {"bundle": 40.0, "stage": 9.0})
        self.assertEqual(ev[-1]["feature"], ev[0]["id"])
        self.assertNotEqual(run("run", "p", "--total", "5", "--result", "maybe", log=log)[0], 0)   # bad input refused

    def test_project_paths(self):
        self.assertTrue(sp.same("/a/agent-editor", "/a/agent-editor/canvas"))        # a task in a subfolder
        self.assertTrue(sp.same("/a/agent-editor/", "/a/agent-editor"))
        self.assertFalse(sp.same("/a/agent-editor", "/a/agent-editor-old"))           # a prefix of the name is not a folder
        self.assertFalse(sp.same("agent", "agent-editor"))
        self.assertEqual(sp.label("/a/agent-editor/canvas"), "canvas")

    def test_trim(self):
        log = tempfile.mktemp(suffix=".jsonl"); sp.LOG = log; keep = sp.KEEP; sp.KEEP = 50
        try:
            for i in range(300):
                sp.write({"ev": "run", "project": "p", "total": i, "result": "pass", "pad": "x" * 300})
            n = sum(1 for _ in open(log))
            self.assertLessEqual(n, 300); self.assertGreaterEqual(n, 50)
            self.assertEqual(json.loads(open(log).read().splitlines()[-1])["total"], 299)
        finally:
            sp.KEEP = keep; sp.LOG = self.log

    def test_page(self):
        out = tempfile.mktemp(suffix=".html")
        code, txt = run("page", out, log=self.log)
        self.assertEqual(code, 0, txt)
        page = open(out).read()
        self.assertIn("feature A", page); self.assertIn("ask → OK", page); self.assertIn("tabs lost", page); self.assertIn("30.0 min", page)


if __name__ == "__main__":
    unittest.main(verbosity=1)
