#!/usr/bin/env bash
# Talk MCP to the screen server the way an agent does, call every read-only tool once, and check the answers.
# Recording is not started here (it shows a REC sign on the user's screen); test it by hand with an agent.
set -eo pipefail
unset TMUX_PANE   # no short names: they would count up in the tab that runs the test
HERE=$(cd "$(dirname "$0")/.." && pwd)
LAD=$(wslpath "$(cmd.exe /c 'echo %LOCALAPPDATA%' 2>/dev/null | tr -d '\r')")
export SCREEN_CAPTURE_EXE="$LAD/AgentEditor/tools/screen/ScreenCapture.exe" SCREEN_CAPTURES_DIR="$LAD/AgentEditor/captures"
{
	echo '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"smoke","version":"0"}}}'
	echo '{"jsonrpc":"2.0","method":"notifications/initialized"}'
	echo '{"jsonrpc":"2.0","id":2,"method":"tools/list"}'
	echo '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"get_active_window","arguments":{}}}'
	echo '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"take_screenshot","arguments":{}}}'
	echo '{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"take_screenshot","arguments":{"target":"active_window"}}}'
	echo '{"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"get_latest_screenshot","arguments":{}}}'
	echo '{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"list_windows","arguments":{}}}'
	echo '{"jsonrpc":"2.0","id":8,"method":"tools/call","params":{"name":"take_screenshot","arguments":{"display_index":9}}}'
	sleep 6
} | node "$HERE/server/index.mjs" | python3 -I -c '
import json, sys, os
want = {1: "init", 2: "list", 3: "focus", 4: "shot", 5: "shot", 6: "latest", 7: "windows", 8: "bad display"}
got, fails = {}, 0
for line in sys.stdin:
    m = json.loads(line); got[m["id"]] = m
for i, what in want.items():
    m = got.get(i); ok = False; note = ""
    if m is None: note = "no answer"
    elif i == 1: ok = m["result"]["serverInfo"]["name"] == "screen"
    elif i == 2: names = [t["name"] for t in m["result"]["tools"]]; ok = len(names) == 6; note = ", ".join(names)
    elif i == 8: ok = m["result"].get("isError") is True; note = m["result"]["content"][0]["text"]
    else:
        c = m["result"]["content"]; ok = not m["result"].get("isError")
        if what in ("shot", "latest"):
            img = [x for x in c if x["type"] == "image"]; t = next(x["text"] for x in c if x["type"] == "text")
            name, _, rest = t.partition("\n"); info = json.loads(rest)
            ok = ok and c[0]["type"] == "text" and name.startswith(("[Image ", "Image: "))
            ok = ok and img and len(img[0]["data"]) > 10000 and os.path.exists(info["path"])
            p, sz, kb = info["path"], info.get("size"), len(img[0]["data"]) * 3 // 4 // 1024
            note = f"{name} {p} {sz} preview {kb} KB" if ok else t[:200]
        else: note = c[0]["text"].replace("\n", "")[:160]
    fails += not ok
    print(("PASS" if ok else "FAIL"), what, "|", note)
print("all passed" if not fails else f"{fails} failed"); sys.exit(1 if fails else 0)
'
