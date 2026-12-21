#!/usr/bin/env bash
# Real-time click test of a built step explainer in headless Windows Chrome over CDP.
#   test-steps.sh OUT.html [--start "Send a message"] [--hold 10]   (hold = seconds, longer than the longest step)
# Checks: the start button runs step 1; clicking each pip jumps to that step and the step HOLDS
# (state time stops, no timer advance); the current pip is marked; mouse wheel zooms; no JS errors.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; . "$here/winenv.sh"
src="$1"; shift
cp "$src" "$WORK/fig.html"; cp "$here/step_test.py" "$here/cdp.py" "$WORK/"
python.exe "$WORK_WIN\\step_test.py" --url "file:///${WORK_WIN//\\//}/fig.html" --prof "$WORK_WIN\\profcdp" --shots "$WORK_WIN" "$@" || rc=$?
ef_cleanup; exit ${rc:-0}
