"""Builds mockup.html from template.html: real sprites (mascot-wheel spec), a real clip and its loudness list."""
import base64, importlib.machinery, importlib.util, json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
clip = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/.cache/agent-voice/last/Kerr.mp3")
l = importlib.machinery.SourceFileLoader("av", os.path.join(here, "..", "..", "bin", "agent-voice"))
av = importlib.util.module_from_spec(importlib.util.spec_from_loader("av", l)); l.exec_module(av)
m = open(os.path.join(here, "..", "..", "..", "mascot-wheel", "docs", "spec", "mascots.js")).read()
t = open(os.path.join(here, "template.html")).read()
t = t.replace("__MASCOTS__", m[m.index("{"):m.rindex("}") + 1]).replace("__ENV__", json.dumps(av.loudness(clip)))
t = t.replace("__CLIP__", "data:audio/mpeg;base64," + base64.b64encode(open(clip, "rb").read()).decode())
open(os.path.join(here, "mockup.html"), "w").write(t)
