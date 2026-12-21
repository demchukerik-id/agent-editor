---
name: bold-means-must-read
description: "In replies to Erik, bold marks only the text he must read in full; nothing else gets bold"
metadata:
  type: feedback
---

Bold in a reply is reserved for the text Erik has to read 100%: an action he must take, a decision he must make, a risk, or a result that changes what he does next. Keep it to a few phrases per reply, never whole paragraphs or labels.

**Why:** Claude Code cannot color reply text (ANSI and HTML color are not rendered; checked 2026-09-23, GitHub #16668 closed as not planned). Erik asked for highlighting, and bold is the only emphasis that stands out besides `inline code`, which already marks IDs and names.

**How to apply:** Do not bold table labels, step names or summary lead-ins by habit. Bold only the must-read parts. `inline code` stays for IDs, files and commands.
