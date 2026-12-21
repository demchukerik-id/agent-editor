---
name: memory-used
description: Claude Code only. Show the one number for how much context (memory) this session has used in total, across compactions. Use when Erik types /memory-used or asks how much memory or context the chat has used.
---

Run this and reply with the number it prints, followed by the word "tokens". Nothing else.

```
python3 ~/.claude/skills/memory-used/scripts/memory-used.py
```

The number is the peak context before the first compaction plus the growth in every segment after, so nothing is counted twice. It reads this session's own transcript through `$CLAUDE_CODE_SESSION_ID`, never the newest file, which is often another session's. If it reports no transcript, rerun with the session id from `/status` as the argument. In Codex it refuses: Codex sessions are not Claude transcripts. `-v` prints the per-segment table if Erik asks for the breakdown.
