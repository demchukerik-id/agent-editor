# Argus round 2 review of the agent-panel plan (2026-11-06)

All 12 round-1 findings are in and read correctly. Round 2 found 8 new items: B1, B3, B4 and B5 can break the design if left to the build, the rest are small. A round 3 is needed only to confirm these.

B1 (blocker, verify in step 2) A9 says "transcript under its own config dir". A separate `CLAUDE_CONFIG_DIR` has no OAuth login, so the agent would start logged out. Either keep the default config dir, which still isolates by cwd under `~/.local/state/agent-panel/agents/<id>` and `--setting-sources ""`, or prove that login carries over. Make it the first spike test: a headless agent started exactly as planned answers one message.

B2 (verify) `--tools ""` lists the built-in tools only. Prove in the same spike that the agent-panel MCP tools still load, and that Bash, Edit, Write, Read and WebFetch are absent: ask the agent to list its tools, and run the injection test.

B3 A high-risk action waits for Erik inside an MCP tool call. Claude Code times MCP calls out (`MCP_TOOL_TIMEOUT`). Set it above the longest wait you allow, say 10 min, and say what the agent does on a timeout: it reports "waiting for Erik's OK", never retries the action.

B4 The stop button and Erik's typing mid-task: in stream-json mode a new stdin line queues behind the running turn. Find the interrupt path (the SDK's control_request interrupt over stdin, if this CLI version supports it). If it doesn't, the fallback is kill plus `--resume`. Add a T9 case: stop mid-task leaves no half-done action and the next message works.

B5 (design) "Process owned by the bridge server" ties every browser agent to `server.py`, which the fixer restarts often, so each restart kills running tasks. Run the agents under their own small supervisor (one process, its own lock), with the server only routing messages, or have the server re-adopt agents after a restart (`--resume`, with an in-flight message replayed once and deduplicated by id). Add a T9 case: restart the server mid-task.

B6 Cap of 3 open agents: say what the 4th `open-panel` does. My suggestion: close the oldest idle agent (its transcript stays and resumes on its next message), refuse only when all 3 are busy, and say so in the caller's pane.

B7 Parity gap in E2: `bridge-image` and other tasks download files (full-resolution images, CSV exports). E2 lists upload but not download. Add a download tool (`chrome.downloads`, with a path the caller gets back) and put an image task and a CSV export in the 10-task suite.

B8 Small items:
- V2: today's Answer / Actions / Images sections come from `reply_format.py` reading Claude for Chrome's text. The new agent must produce the same shape: a prompt rule plus a formatter test on 5 replies.
- Tell Oliver v5.1 (Agent Files and Sessions) that browser-agent transcripts will live under their own cwd, so his indexer can skip them on purpose rather than by luck.
- R2: with the 3-agent cap, the worst case is about 1 GB. Write that number down.

Agree as is: A1 to A12 as written, lazy start (A6), the `BB_BACKEND` switch and the `/apN` aliases.
