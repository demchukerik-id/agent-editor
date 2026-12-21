#!/usr/bin/env bash
# End-to-end click test of the floating file window in the fast-loop throwaway Agent Editor (port 9399).
# Run only after source-build/tools/fast/fast-loop.sh has started the throwaway with patch 97 in it.
#   tests/click-test.sh            set up a fake agent, run the clicks, clean up
# The fake agent is a tmux session zz-filepopup whose pane runs a copy of `sleep` named `claude`, so the
# resolver treats it as an agent pane; its folder holds the files the test opens. Nothing real is touched.
set -eo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); EXT=$(cd "$HERE/../extension" && pwd)
WT=$(cmd.exe /c 'echo %TEMP%' 2>/dev/null | tr -d '\r')\\ae-canvas-test; W=$(wslpath -u "$WT")
T=$(mktemp -d /tmp/filepopup-test.XXXX)
THROWAWAY=/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/source-build/tools/fast/throwaway.sh
cleanup() {   # everything the test made, and the extension it registered in the throwaway
  tmux kill-session -t =zz-filepopup 2>/dev/null || true; rm -f "$W/fast-queue/zz-filepopup.json"; rm -rf "$T" "$W/fp-win"
  [ -z "$INSTALLED" ] || { rm -rf "$DEST"; python3 -c 'import json,sys; f=sys.argv[1]; json.dump([e for e in json.load(open(f)) if e["identifier"]["id"]!="local.file-popup"], open(f,"w"))' "$W/fast-ext/extensions.json"; }
}
trap cleanup EXIT

# Files: a relative path, a bare name, an image, and a Windows path the editor's own links handle.
mkdir -p "$T/sub" "$W/fp-win"
printf 'export const rel = 1;\n' > "$T/sub/rel.ts"
printf '# notes\nline two\n' > "$T/notes.md"
python3 - "$T/pic.png" <<'PY'   # 320x200 orange/teal stripes, easy to see in a screenshot
import struct, sys, zlib
w, h = 320, 200
rows = b''.join(b'\0' + b''.join(bytes((240, 140, 40) if (x // 40) % 2 else (30, 160, 170)) for x in range(w)) for _ in range(h))
chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
open(sys.argv[1], 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))
PY
printf 'windows file\n' > "$W/fp-win/win.txt"; printf 'wsl form\n' > "$W/fp-win/wsl.txt"
cp /bin/sleep "$T/claude"

# The fake agent prints its lines at fixed rows, then sleeps as "claude".
WINF="$WT\\fp-win\\win.txt"
tmux kill-session -t =zz-filepopup 2>/dev/null || true
tmux new-session -d -s zz-filepopup -c "$T" -x 120 -y 30 \
  "printf '\\033[2J\\033[H● Read(sub/rel.ts)\\nsee notes.md for more\\n  ⎿  pic.png\\n%s\\n%s\\n' '$WINF' '$W/fp-win/wsl.txt'; exec ./claude 100000"

# Install the extension into the throwaway's extension folder as a user extension (registered in its
# extensions.json), unless the build already ships it built in; restart the throwaway so it loads.
DEST="$W/fast-ext/local.file-popup-0.0.1"
if [ ! -d "$(wslpath -u "$WT")/fast-app/resources/app/extensions/local.file-popup" ]; then
  rm -rf "$DEST"; mkdir -p "$DEST"; cp "$EXT"/{package.json,extension.js,resolve.py} "$DEST/"
  for f in package.json extension.js resolve.py; do cmp "$EXT/$f" "$DEST/$f"; done
  python3 - "$W/fast-ext/extensions.json" "$(wslpath -w "$DEST")" <<'PY'
import json, sys
f, win = sys.argv[1], sys.argv[2]
path = '/' + win[0].lower() + ':' + win[2:].replace('\\', '/')
entry = {"identifier": {"id": "local.file-popup"}, "version": "0.0.1", "relativeLocation": "local.file-popup-0.0.1",
         "location": {"$mid": 1, "path": path, "scheme": "file"}, "metadata": {"installedTimestamp": 0, "source": "vsix"}}
d = [e for e in json.load(open(f)) if e["identifier"]["id"] != "local.file-popup"] + [entry]
json.dump(d, open(f, "w"))
PY
  INSTALLED=1
  "$THROWAWAY" restart
fi

# Open the session as an agent tab through the agent-tabs queue, the way agent-spawn does.
printf '{"session":"zz-filepopup"}' > "$W/fast-queue/zz-filepopup.json"
cd "$HERE" && cmd.exe /c node click-test.mjs "$WINF" "$WT\\fp-shot" | tr -d '\r'
