---
name: agents-choose-language
description: Agents decide which programming language each feature uses; mixing languages is fine
metadata:
  type: feedback
---

Erik wants the agent building a feature to pick its programming language, not to ask him. Default to the project's main language (TypeScript in Agent Editor, JS in Apps Script) and use another (Rust, C#, Python) only for a part where it clearly wins, e.g. speed-critical code. Report the pick as a D# line.

**Why:** 2026-12-20 Erik asked whether Rust beats TypeScript, heard that mixing is normal, and said "my agent should decide on that".

**How to apply:** every build. Don't ask Erik which language to use; state the choice and why in one line.
