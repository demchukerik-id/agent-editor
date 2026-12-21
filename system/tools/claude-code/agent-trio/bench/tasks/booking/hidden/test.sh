#!/usr/bin/env bash
# Hidden acceptance tests for the booking task. Usage: test.sh <work folder>. Last line: SCORE <passed>/<total>
D="$(cd "$(dirname "$0")" && pwd)"
exec python3 -I "$D/checks.py" "${1:?usage: test.sh <work folder>}"
