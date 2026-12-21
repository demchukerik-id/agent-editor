---
name: fast-look-changes
description: Agent Editor look changes: preview live in the throwaway with live-css.mjs first, check every layer that draws the part, then one loop that tests and promotes, then one install
metadata:
  type: feedback
---

For a change to how Agent Editor looks, try it live first. `source-build/tools/fast/live-css.mjs` puts CSS into the running throwaway in about 1 s, with no rebuild, and saves a screenshot. Before editing, find every layer that draws that part; the fast README lists them under "who draws what". Then write the rules into the source and run fast-loop once without FAST_NO_PROMOTE, so it tests and promotes in one run. Then do one install.

**Why:** Erik, 2026-12-06: "make our implementation process more efficient while doing the same or higher quality, and eliminate anything that is slow or inefficient". Measured that day: each look change took 2-3 loops of about 3 min (a separate test run, then a promote run, plus reruns of the restart-test flake) plus an install. The tab-outline fix needed 3 rounds because three files drew the same outline and only one was checked at first.

**How to apply:** preview with live-css → pixel-check on the screenshot → one fast-loop (it retries the restart flake itself) → `editor-restart --ask-only` and `package.py --restart`. Batch several small look requests into one build when Erik gives them together.
