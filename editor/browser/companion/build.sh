#!/usr/bin/env bash
# Compile the native messaging host with the C# compiler that ships with Windows.
#   build.sh          compile -> out/LinkHost.exe
#   build.sh --test   compile, then run the protocol test (temp outbox, no browser, no registry)
set -eo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
FW=/mnt/c/Windows/Microsoft.NET/Framework64/v4.0.30319
[ -x "$FW/csc.exe" ] || { echo "build: $FW/csc.exe not found" >&2; exit 1; }
mkdir -p "$HERE/out"
cd "$HERE"
"$FW/csc.exe" /nologo /optimize+ /target:exe /platform:x64 /out:out\\LinkHost.exe \
	/r:System.Web.Extensions.dll LinkHost.cs | tr -d '\r'
echo "built $HERE/out/LinkHost.exe"
[ "$1" = --test ] || exit 0

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
export AGENT_EDITOR_LINK_OUTBOX=$(wslpath -w "$TMP/outbox.jsonl")
export WSLENV=AGENT_EDITOR_LINK_OUTBOX
python3 - "$HERE/out/LinkHost.exe" "$TMP/outbox.jsonl" <<'PY'
import json, struct, subprocess, sys
exe, outbox = sys.argv[1], sys.argv[2]
def frame(b): return struct.pack('<I', len(b)) + b
msgs = [
    ('valid',      frame(json.dumps({'type': 'page', 'url': 'https://example.com/a?b=1', 'title': 'Example \u00e9'}).encode()), True),
    ('javascript', frame(json.dumps({'type': 'page', 'url': 'javascript:alert(1)', 'title': 'x'}).encode()), False),
    ('file url',   frame(json.dumps({'type': 'page', 'url': 'file:///C:/x', 'title': 'x'}).encode()), False),
    ('long title', frame(json.dumps({'type': 'page', 'url': 'http://a.test/', 'title': 'x' * 501}).encode()), True),
    ('bad type',   frame(json.dumps({'type': 'cookies', 'url': 'http://a.test/'}).encode()), False),
    ('malformed',  frame(b'{not json'), False),
]
p = subprocess.run([exe], input=b''.join(m[1] for m in msgs), capture_output=True)
out, pos, fails = p.stdout, 0, 0
for name, _, want in msgs:
    n = struct.unpack('<I', out[pos:pos+4])[0]
    r = json.loads(out[pos+4:pos+4+n]); pos += 4 + n
    good = r.get('ok') is want and (want or bool(r.get('error')))
    fails += not good
    print('%-10s %s %s' % (name, 'PASS' if good else 'FAIL', json.dumps(r)))
good = pos == len(out) and p.returncode == 0
fails += not good
print('%-10s %s exit=%d, no extra output' % ('stream', 'PASS' if good else 'FAIL', p.returncode))
lines = open(outbox, encoding='utf-8').read().splitlines()
rec = json.loads(lines[0]) if lines else {}
good = len(lines) == 2 and rec.get('url') == 'https://example.com/a?b=1' and rec.get('title') == 'Example \u00e9' and rec.get('type') == 'page' and 'receivedAt' in rec
fails += not good
print('%-10s %s %d line(s): %s' % ('outbox', 'PASS' if good else 'FAIL', len(lines), lines[0] if lines else ''))
lt = json.loads(lines[1]) if len(lines) > 1 else {}
good = len(lt.get('title', '')) == 500
fails += not good
print('%-10s %s stored title length %d' % ('trunc', 'PASS' if good else 'FAIL', len(lt.get('title', ''))))
sys.exit(1 if fails else 0)
PY
echo "test: all passed"
