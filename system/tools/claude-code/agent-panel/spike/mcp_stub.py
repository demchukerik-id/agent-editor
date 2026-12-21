"""Minimal stdio MCP server for the spike: one tool, `ping`, standard library only."""
import json, sys

TOOLS = [{"name": "ping", "description": "Return pong and the text given.",
          "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}}}]

def reply(id_, result):
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": id_, "result": result}) + "\n")
    sys.stdout.flush()

for line in sys.stdin:
    msg = json.loads(line)
    m, id_ = msg.get("method"), msg.get("id")
    if m == "initialize":
        reply(id_, {"protocolVersion": msg["params"].get("protocolVersion", "2025-06-18"),
                    "capabilities": {"tools": {}}, "serverInfo": {"name": "agent-panel", "version": "0.0.1"}})
    elif m == "tools/list":
        reply(id_, {"tools": TOOLS})
    elif m == "tools/call":
        reply(id_, {"content": [{"type": "text", "text": "pong " + msg["params"].get("arguments", {}).get("text", "")}]})
    elif id_ is not None:
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": id_, "error": {"code": -32601, "message": "no method"}}) + "\n")
        sys.stdout.flush()
