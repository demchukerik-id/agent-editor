#!/usr/bin/env bash
# The clipboard part of keys-e2e: only while the user is away, and the clipboard is put back whatever happens.
#   clipboard-test.sh <windows temp folder of the throwaway editor>
cd "$(wslpath -u "$1")/keys" || exit 2
clip() { powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File clip.ps1 "$@" | tr -d '\r'; }
for _ in $(seq "${WAIT_IDLE:-1}"); do idle=$(clip idle); [ "${idle:-0}" -ge 30 ] && break; sleep 5; done   # WAIT_IDLE: tries, 5 s apart
[ "${idle:-0}" -ge 30 ] || { echo "SKIPPED: the user is active (idle ${idle}s)"; exit 3; }
clip save || exit 2
trap 'clip restore' EXIT
timeout 90 cmd.exe /c "node keys-e2e.mjs $1\\fast-queue clipboard $1\\keys"
