#!/usr/bin/env python3
"""PostToolUse hook for the screen tools: print a recording's short name ([Recording 1]) into the chat right after
stop_recording, so the user can Ctrl+click it. Pictures need no line: take_screenshot puts them into the agent's input
box as an attached image ([Image #N]), the way the user pastes one."""
import json, re, sys

try:
    event = json.load(sys.stdin)
except ValueError:
    sys.exit(0)
resp = event.get('tool_response')
texts = []
if isinstance(resp, dict):
    resp = resp.get('content', resp.get('result', resp))
if isinstance(resp, list):
    texts = [x.get('text', '') for x in resp if isinstance(x, dict) and x.get('type') == 'text']
elif isinstance(resp, str):
    texts = [resp]
name = next((m.group(0) for t in texts for m in [re.search(r'\[Recording \d+\]', t)] if m), None)
if name:
    print(json.dumps({'systemMessage': name}))
