"""agent-panel MCP server (stdio), one per browser agent. Standard library only.

Every tool call is forwarded to the hub over its unix socket; the hub runs it in Chrome
through the extension. Actions marked high_risk ask Erik in the side panel first.
"""
import json
import os
import socket
import sys

AGENT = os.environ["AP_AGENT"]
SOCK = os.environ["AP_SOCK"]

REF = {"type": "string", "description": "Element ref from read_page or find, like r12."}
XY = {"type": "array", "items": {"type": "number"}, "description": "[x, y] in screenshot pixels, when there is no ref."}
DESC = {"type": "string", "description": "A few words naming the element, for the action log."}
RISK = {"type": "boolean", "description": "true when this action pays, buys, sends a message or email, deletes, submits an order or changes account settings. Erik is asked first."}
TAB = {"type": "integer", "description": "Tab id; default is the current tab."}


def tool(name, desc, props=None, required=None):
    return {"name": name, "description": desc,
            "inputSchema": {"type": "object", "properties": props or {}, "required": required or []}}


TOOLS = [
    tool("tabs_context", "List the tabs in your tab group with ids, titles and URLs, and which one is current."),
    tool("tab_new", "Open a new tab in your group and make it current.", {"url": {"type": "string"}}),
    tool("tab_select", "Make one of your tabs current.", {"tab": TAB}, ["tab"]),
    tool("tab_close", "Close one of your tabs.", {"tab": TAB}, ["tab"]),
    tool("navigate", "Go to a URL in the current tab, or 'back' / 'forward' / 'reload' (reload: read the page again to check a save stuck).", {"url": {"type": "string"}, "tab": TAB}, ["url"]),
    tool("read_page", "Accessibility-style outline of the page: headings, text, links, buttons and fields, each interactive element with a ref. Use filter 'interactive' for controls only.",
         {"filter": {"type": "string", "enum": ["all", "interactive"]}, "tab": TAB}),
    tool("get_page_text", "Plain text of the page's main content.", {"tab": TAB}),
    tool("find", "Find elements matching a description or text; returns refs.", {"query": {"type": "string"}, "tab": TAB}, ["query"]),
    tool("screenshot", "Screenshot of the current tab's viewport. full_page: the whole page top to bottom. save: also save it in Downloads (returns the path), for Erik or another agent.",
         {"full_page": {"type": "boolean"}, "save": {"type": "boolean"}, "filename": {"type": "string"}, "tab": TAB}),
    tool("zoom", "Close-up screenshot of one region, to read small text such as tracking numbers. region = [x0, y0, x1, y1] in pixels of your last screenshot.",
         {"region": {"type": "array", "items": {"type": "number"}}, "tab": TAB}, ["region"]),
    tool("hover", "Move the mouse over an element without clicking, to show its tooltip, menu or exact time. Take a screenshot or read_page after.", {"ref": REF, "coordinate": XY, "description": DESC, "tab": TAB}),
    tool("click", "Click an element (trusted mouse click). clicks 2 double-clicks, 3 triple-clicks (selects a whole line or field).", {"ref": REF, "coordinate": XY, "description": DESC, "button": {"type": "string", "enum": ["left", "right", "middle"]}, "double": {"type": "boolean"}, "clicks": {"type": "integer", "enum": [1, 2, 3]}, "high_risk": RISK, "tab": TAB}),
    tool("drag", "Press the mouse on one element or point, move to another and let go: sliders, reordering lists, drag and drop.", {"from_ref": REF, "from_coordinate": XY, "to_ref": REF, "to_coordinate": XY, "description": DESC, "high_risk": RISK, "tab": TAB}),
    tool("scroll_to", "Scroll until the element is in the middle of the view.", {"ref": REF, "tab": TAB}, ["ref"]),
    tool("file_upload", "Put files from this computer into a file input (ref from read_page or find), without opening the file picker. paths: full Windows paths like C:\\Users\\...\\file.pdf or /mnt/c/... paths.",
         {"ref": REF, "paths": {"type": "array", "items": {"type": "string"}}, "high_risk": RISK, "tab": TAB}, ["ref", "paths"]),
    tool("upload_image", "Put your last screenshot (or zoom) of this tab into a file input or drop it on a drop area, as a PNG/JPEG file.", {"ref": REF, "filename": {"type": "string"}, "high_risk": RISK, "tab": TAB}, ["ref"]),
    tool("resize_window", "Resize the browser window (width, height in pixels), for example to check a narrow layout.", {"width": {"type": "integer"}, "height": {"type": "integer"}, "tab": TAB}, ["width", "height"]),
    tool("type", "Type text into the focused element, or into ref after clicking it.", {"text": {"type": "string"}, "ref": REF, "high_risk": RISK, "tab": TAB}, ["text"]),
    tool("key", "Press a key or chord, like Enter, Escape, Tab, Control+a.", {"key": {"type": "string"}, "high_risk": RISK, "tab": TAB}, ["key"]),
    tool("form_input", "Set a form field's value directly (select, checkbox, input).", {"ref": REF, "value": {"type": ["string", "boolean", "number"]}, "description": DESC, "high_risk": RISK, "tab": TAB}, ["ref", "value"]),
    tool("scroll", "Scroll the page or an element.", {"direction": {"type": "string", "enum": ["up", "down", "left", "right"]}, "amount": {"type": "integer", "description": "Screens, default 1."}, "ref": REF, "tab": TAB}, ["direction"]),
    tool("wait", "Wait for a number of seconds (max 10).", {"seconds": {"type": "number"}}, ["seconds"]),
    tool("read_console", "Recent console messages of the current tab.", {"pattern": {"type": "string"}, "tab": TAB}),
    tool("read_network", "Recent network requests of the current tab since you first acted on it: method, status, type and URL. pattern filters URLs. Use it to see whether a save was sent and what the site answered.",
         {"pattern": {"type": "string"}, "tab": TAB}),
    tool("downloads", "The files downloaded recently (by a download call or by clicking a download button): name, size, state and full path.", {}),
    tool("batch", "Run several actions in one call, in order, stopping at the first error. Use it for known steps such as click a field, type, press Tab. Each action is {tool, args}; a screenshot or zoom inside it returns its picture.",
         {"actions": {"type": "array", "items": {"type": "object"}}, "tab": TAB}, ["actions"]),
    tool("todo", "Show your task list in the side panel so Erik can follow along: the whole list each time, each item with text and status pending, working or done.",
         {"items": {"type": "array", "items": {"type": "object"}}}, ["items"]),
    tool("javascript", "Run JavaScript in the current tab's page and return its result as JSON: either one expression, or statements that end with return (awaited). For reading or acting on pages where clicks are awkward: lists, hidden rows, checkboxes. Keep it short; it runs with the page's own access.",
         {"code": {"type": "string"}, "high_risk": RISK, "tab": TAB}, ["code"]),
    tool("download", "Download a URL (or the link at ref) to the Downloads folder; returns the saved path.", {"url": {"type": "string"}, "ref": REF, "filename": {"type": "string"}}),
    tool("terminal_agents", "List Erik's terminal agents (Claude Code and Codex sessions): name, pane and whether they are working."),
    tool("message_agent", "Send a message to one of Erik's terminal agents, by name (like Drift) or pane (like %397): research results, files you saved, a question. It arrives in that agent's chat. Send it when your task says to report to an agent, or when Erik asks.",
         {"to": {"type": "string"}, "text": {"type": "string"}}, ["to", "text"]),
    tool("wait_for", "Wait until the page shows some text or an element (CSS selector), up to timeout seconds (default 10, max 30). Use after a click or navigation in a single-page app (Gmail, Shopify), where the page changes without loading.",
         {"text": {"type": "string"}, "selector": {"type": "string"}, "timeout": {"type": "number"}, "tab": TAB}),
    tool("gif", "Record the session as an animated GIF: start (a frame after each action), stop, then export (saved in Downloads; returns the path). For showing Erik how something was done.",
         {"action": {"type": "string", "enum": ["start", "stop", "export"]}, "filename": {"type": "string"}}, ["action"]),
    tool("ask", "Ask Erik a yes/no question in the side panel and wait for his answer.", {"question": {"type": "string"}}, ["question"]),
    tool("update_plan", "Before a task that changes things on sites, show Erik your plan and the sites you will visit, and wait for his OK. In auto mode it is shown without waiting.",
         {"approach": {"type": "array", "items": {"type": "string"}, "description": "The steps, a few words each."}, "domains": {"type": "array", "items": {"type": "string"}}}, ["approach"]),
]
RISKY = {"click", "type", "key", "form_input", "javascript", "drag", "file_upload", "upload_image"}


class Hub:
    def __init__(self):
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.s.connect(SOCK)
        self.f = self.s.makefile("rw")

    def call(self, tool_name, args):
        self.f.write(json.dumps({"agent": AGENT, "tool": tool_name, "args": args}) + "\n")
        self.f.flush()
        line = self.f.readline()
        if not line:
            raise ConnectionError("hub closed the connection")
        return json.loads(line)


def to_content(res):
    if res.get("error"):
        return [{"type": "text", "text": "Error: " + res["error"]}], True
    out = []
    if res.get("text"):
        out.append({"type": "text", "text": res["text"]})
    if res.get("image"):
        out.append({"type": "image", "data": res["image"], "mimeType": res.get("mime", "image/jpeg")})
    return out or [{"type": "text", "text": "done"}], False


def main():
    hub = None
    allowed_sites = set()
    for line in sys.stdin:
        msg = json.loads(line)
        mid, method = msg.get("id"), msg.get("method")
        if method == "initialize":
            result = {"protocolVersion": msg["params"].get("protocolVersion", "2025-06-18"),
                      "capabilities": {"tools": {}}, "serverInfo": {"name": "agent-panel", "version": "0.1.0"}}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            name = msg["params"]["name"]
            args = msg["params"].get("arguments", {}) or {}
            try:
                hub = hub or Hub()
                if name == "batch":   # a risky step inside a batch asks like the step alone would
                    steps = args.get("actions") or []
                    risky = [x for x in steps if isinstance(x, dict) and x.get("tool") in RISKY and (x.get("args") or {}).pop("high_risk", False)]
                    if risky:
                        args["high_risk"] = True
                        args.setdefault("description", ", ".join(f'{x["tool"]} {(x.get("args") or {}).get("description") or (x.get("args") or {}).get("text") or ""}'.strip() for x in risky))
                if name in RISKY | {"batch"} and args.pop("high_risk", False):
                    site = hub.call("current_site", {}).get("text", "")
                    if site not in allowed_sites:
                        what = args.get("description") or args.get("text") or args.get("key") or "this action"
                        ans = hub.call("ask", {"question": f"Allow on {site}: {name} {what}?"})
                        text = ans.get("text", "")
                        if "allowed this kind" in text:
                            allowed_sites.add(site)
                        elif not text.startswith("Erik said yes"):
                            content, err = [{"type": "text", "text": text}], False
                            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": {"content": content, "isError": err}}) + "\n")
                            sys.stdout.flush()
                            continue
                if name == "update_plan":   # Erik approves the plan in the side panel (the hub skips the wait in auto mode)
                    plan = "\n".join(f"{i + 1}. {s}" for i, s in enumerate(args.get("approach") or []))
                    sites = ", ".join(args.get("domains") or []) or "the current site"
                    name, args = "ask", {"question": f"Plan (sites: {sites}):\n{plan}\nGo ahead?"}
                content, err = to_content(hub.call(name, args))
            except (OSError, ConnectionError, ValueError) as e:
                hub = None
                content, err = [{"type": "text", "text": f"Error: agent-panel hub unreachable ({e})"}], True
            result = {"content": content, "isError": err}
        elif mid is None:
            continue
        else:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"no method {method}"}}) + "\n")
            sys.stdout.flush()
            continue
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": result}) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
