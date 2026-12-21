---
name: no-artifact-publishing
description: Never publish pages to claude.ai (Artifact tool) unless Erik explicitly says "publish"; make local HTML files instead.
metadata:
  type: feedback
---

Erik almost never wants a page published as a claude.ai artifact ("No, no, no ... I don't like publishing it. Almost never. I might ask you once, maybe, but usually no", 2026-11-06). Argus published a private grading page after reading "Yeah, that's a perfect mockup" as approval; it was not.

**Why:** pages often hold excerpts of his work, and he wants them on his PC, not hosted.

**How to apply:** build pages as local HTML (see [[html-file]] style) and open them with `explorer.exe "$(wslpath -w <file>)"`. Publish only on an explicit "publish it" in his own words; an ambiguous yes is a no. Answers a page must return to an agent go through a copy button or a local file, not a hosted store.
