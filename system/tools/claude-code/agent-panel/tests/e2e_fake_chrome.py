"""End-to-end through the real hub and a real browser agent, with a stand-in for Chrome.

The stand-in connects as the extension and answers tool calls with canned pages, so the
hub, the MCP server, the claude process, reply format and timing are tested without Chrome.
Prints one line per check and exits 1 on the first failure.
"""
import base64, json, os, socket, sys, threading, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "hub"))
import ws

HUB = ("127.0.0.1", 7778)
TOKEN = open(os.path.expanduser("~/.config/claude-web-bridge/token")).read().strip()
EXT_ID = open(os.path.join(os.path.dirname(__file__), "..", "extension", "EXTENSION_ID")).read().strip()
calls = []

PAGES = {
    "navigate": {"text": "Example Domain — https://example.com/"},
    "read_page": {"text": "Example Domain — https://example.com/\nheading \"Example Domain\"\ntext \"This domain is for use in illustrative examples.\"\nlink \"More information...\" [r1]"},
    "get_page_text": {"text": "Example Domain\nThis domain is for use in illustrative examples."},
    "find": {"text": "a \"More information...\" [r1]"},
    "tabs_context": {"text": "* 100  Example Domain  https://example.com/"},
    "current_site": {"text": "example.com"},
    "screenshot": {"text": "1280x800", "image": base64.b64encode(bytes.fromhex(
        "ffd8ffe000104a46494600010100000100010000ffdb004300080606070605080707070909080a0c140d0c0b0b0c1912130f141d1a1f1e1d1a1c1c20242e2720222c231c1c2837292c30313434341f27393d38323c2e333432ffc0000b080001000101011100ffc4001f0000010501010101010100000000000000000102030405060708090a0bffc400b5100002010303020403050504040000017d01020300041105122131410613516107227114328191a1082342b1c11552d1f02433627282090a161718191a25262728292a3435363738393a434445464748494a535455565758595a636465666768696a737475767778797a838485868788898a92939495969798999aa2a3a4a5a6a7a8a9aab2b3b4b5b6b7b8b9bac2c3c4c5c6c7c8c9cad2d3d4d5d6d7d8d9dae1e2e3e4e5e6e7e8e9eaf1f2f3f4f5f6f7f8f9faffda0008010100003f00fbd3ffd9")).decode(), "mime": "image/jpeg"},
}

def fake_chrome():
    s = socket.create_connection(HUB)
    s.sendall(("GET / HTTP/1.1\r\nHost: 127.0.0.1:7778\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
               f"Origin: chrome-extension://{EXT_ID}\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
    f = s.makefile("rb")
    while f.readline() not in (b"\r\n", b""):
        pass
    def send(o):
        data = json.dumps(o).encode(); mask = b"\x01\x02\x03\x04"
        n = len(data); head = bytes([0x81]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + n.to_bytes(2, "big"))
        s.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))
    send({"type": "hello", "role": "ext", "token": TOKEN, "profile": "Default", "version": "test"})
    while True:
        op, data = ws.read_message(f)
        m = json.loads(data)
        if m.get("type") != "tool":
            continue
        calls.append((time.time(), m["tool"], m.get("args")))
        if m["tool"] == "open_group":
            res = {"group": 7, "tab_id": 100}
        else:
            res = PAGES.get(m["tool"], {"text": "done"})
        send({"type": "tool_result", "id": m["id"], "result": res})

def http(method, path, body=None):
    req = urllib.request.Request(f"http://127.0.0.1:7778{path}", method=method,
                                 data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=320).read())

def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail else ""), flush=True)
    if not ok:
        sys.exit(1)

threading.Thread(target=fake_chrome, daemon=True).start()
time.sleep(0.5)
check("hub sees the extension", http("GET", "/health")["chrome"] >= 1)
t0 = time.time()
o = http("POST", "/open", {"from_pane": "virtual:e2e", "url": "https://example.com"})
check("open-panel makes an agent", o.get("agent", "").startswith("ap"), f"{o} in {time.time()-t0:.2f}s")
aid = o["agent"]
t1 = time.time()
r = http("POST", "/send", {"agent": aid, "text": "Open example.com and tell me the page title.", "from_pane": "virtual:e2e"})
first_tool = None
rep = http("GET", f"/reply?id={r['id']}&wait=300")
dt = time.time() - t1
tools_used = [c[1] for c in calls if c[1] != "open_group"]
first_tool = next((c[0] for c in calls if c[1] != "open_group"), None)
check("reply came back", "text" in rep, f"{dt:.1f}s total")
check("first browser action", first_tool is not None, f"{first_tool - t1:.1f}s after send (cold start)" if first_tool else "")
check("reply shape Answer/Actions", rep["text"].startswith("Answer\n") and "Example Domain" in rep["text"], rep["text"].replace("\n", " | ")[:200])
check("used browser tools", bool(tools_used), ",".join(tools_used))
calls.clear()
t2 = time.time()
r = http("POST", "/send", {"agent": aid, "text": "Take a screenshot of the page and say what size it was.", "from_pane": "virtual:e2e"})
rep = http("GET", f"/reply?id={r['id']}&wait=300")
first = next((c[0] for c in calls), None)
check("warm second message", "text" in rep, f"first action {first - t2:.1f}s, total {time.time()-t2:.1f}s" if first else f"total {time.time()-t2:.1f}s")
check("screenshot tool used", any(c[1] == "screenshot" for c in calls), ",".join(c[1] for c in calls))
info = http("GET", "/agents")["agents"][0]
print("agent:", info)
print(http("POST", "/close", {"agent": aid, "close_tabs": True}))
