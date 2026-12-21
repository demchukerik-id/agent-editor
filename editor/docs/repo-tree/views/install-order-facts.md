# Install order: facts for the "what downloads first" views

Source: `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor/release/docs/research/wsl-bootstrap.md` (section 0 table S1-S10,
sections 2-4) plus sizes measured on this PC on 2026-12-03. Every view uses these facts and these numbers, nothing else.
[est] = estimate, not measured. Mark it on the page.

Plan in one line: the installer only copies the app (no admin). A first-run wizard inside the editor does everything else,
step by step, and can be re-run as "Repair setup".

| # | Step | What comes down | From where | Size | Who acts | Time |
|---|---|---|---|---|---|---|
| 1 | Download the installer | Agent Editor: the editor, 10 built-in add-ons, window scripts, our agent-layer package | our release page | app is 560 MB installed; installer smaller [est ~150-200 MB] | user clicks | ~1 min [est] |
| 2 | Install | nothing new: copies the app into AppData\Local\Programs, shortcuts | — | — | automatic, no admin | <1 min |
| 3 | Check the PC | nothing: Windows version, 64-bit, 6 GB free disk, virtualization | — | — | automatic | ~2 s |
| 4 | Turn on WSL (only if missing or too old) | WSL, Windows' built-in Linux support | Microsoft | not stated | user approves 1 admin prompt; may need 1 restart | 1-3 min [est] |
| 5 | Download Ubuntu | Ubuntu Base 24.04: Canonical's official minimal Ubuntu, unmodified (decided 2026-12-03, replaces the 389 MB WSL image) | Canonical (cdimage.ubuntu.com) | 30 MB (92 MB installed) | automatic | under 1 min [est] |
| 6 | Linux basics | tmux, git, curl, jq, python3, sudo, ca-certificates, locales | Ubuntu's package servers | small [est <100 MB] | automatic | 1-2 min [est] |
| 7 | Claude Code | Anthropic's own installer | Anthropic | 426 MB (v2.1.336, measured 2026-12-03; keeps up to 3 versions = ~1.2 GB disk) | automatic | 1-5 min [est] |
| 8 | Codex (optional checkbox) | OpenAI's own installer | OpenAI | 139 MB (codex-package, v0.174.0) | automatic | <1 min [est] |
| 9 | Our agent layer | commands, hooks, services, pins, voice, skills | already inside the installer (step 1), no download | — | automatic | seconds |
| 10 | Sign in | nothing: the user signs in to Claude (paid plan needed) and ChatGPT | Anthropic / OpenAI login page in the browser | — | user signs in | 1-2 min |
| 11 | Check and ready | nothing: checks both logins, tmux and our package | — | — | automatic | seconds |

Later, only when first used (not part of setup):
- Tern browser: 450 MB, from our release page, when the browser page is first opened.
- Dictation: Python environment + speech models, 3.7 GB, when dictation is first turned on.
- Voices: the user's own ElevenLabs account and key, optional.

Totals:
- Best case (WSL already there, fast internet): about 5-8 min, no prompts before sign-in [est].
- Worst normal case (no WSL): 1 admin prompt, 1 restart, about 15-20 min [est].
- Required downloads: about 0.5 GB (0.6 GB with Codex) + installer (Ubuntu Base 30 MB + packages 30 MB + Claude Code 426 MB; Codex +139 MB) [est].

Why it is split this way (one line each, for tips):
- Ubuntu is downloaded clean from Canonical because Canonical only allows sharing unmodified copies, so we may not ship
  our own pre-filled Ubuntu.
- Claude Code and Codex are downloaded from Anthropic and OpenAI by their own installers, never packed into ours
  (Anthropic's terms: unmodified binary, each user signs in with their own account).
- Node.js is not needed: neither Claude Code nor Codex needs it any more.
- What cannot be automated: the admin prompt, the restart, turning on virtualization in the BIOS on some PCs, and the
  two sign-ins.

Decision 2026-12-03 (Erik): optimized Ubuntu. Ubuntu Base (30 MB, 91 packages) instead of the full WSL image (389 MB,
523 packages). Same Ubuntu and same package store; we add only what we need. Cost: our setup does what the WSL image did
itself (user, sudo, locale, wsl.conf), plus a short test list per Ubuntu release. Measured 2026-12-03 from Canonical's servers.
