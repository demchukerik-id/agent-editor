---
name: operating-docs-are-reference-not-audit
description: Erik's UniFi/ops reference sheets carry facts only — no open-items blocks, no editorial footnotes, no risk commentary
metadata:
  type: feedback
---

When building operating reference documents (the UniFi Operating System tabs in
the `UniFi Access - Card & Policy Tracker` sheet), Erik strips out anything that
reads as audit rather than reference. Across two rounds of his edits he deleted:
open-items blocks, "why it matters" columns, italic explanatory footnotes,
severity language, and rows describing what is *missing*. He kept: hard tables,
config paths ("Edit at: ..."), real identifiers (phone numbers, IPs), and
counts.

**Why:** these sheets are shared with the GM and read by operators who need to
run the system, not assess it. Risk findings belong in a separate conversation.

**How to apply:** build blocks that answer an operator's question — what exists,
who can do what, when does it fire. State an inert or missing configuration as a
plain fact in the cell (`0 devices selected`, `Backups: OFF`) rather than as a
flagged concern. Surface the risk framing in chat instead. Also verify against
the live console via the browser bridge rather than trusting `unifi-docs`, which
has drifted repeatedly. See [[browser-agent-reply-routing]].
