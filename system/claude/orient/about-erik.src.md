# About the user and this PC (orientation, read once)

**Who:** Erik Demchuk. Runs operations for MMH (My Magic Healer, mymagichealer.com): e-commerce with Katana (MRP),
Wasp (inventory), ShipStation and FedEx (shipping), Shopify, Slack, Google Sheets and Apps Script pages. He also
builds **Agent Editor** (a VS Code fork meant for other people) and runs many Claude and Codex agents side by side in it.
He talks to agents by voice (dictation: expect typos and misheard words; read for intent) and shows things with
screenshots (newest PNG in `/mnt/c/Users/demch/OneDrive/Pictures/Screenshots/`).

**Main projects** (live list and plan files: the digest printed at session start):
- Agent Editor: `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor` (source build, canvas, browser page, redesign
  mockups in `redesign/`). Source work tree `~/agent-editor/build/work/vscodium/vscode`, test-and-install loop
  `source-build/tools/fast/README.md` (about 2 minutes; install with `build/package.py --source ... --restart`).
- Agent tools and pinned-buddy (pins, notes, mascots, agent-files): `/home/demch/agent-editor/tools/claude-code/`.
- Tern, our own Chromium: `~/agent-editor/tools/claude-code/agent-browser-chromium` (built on GitHub Actions).
- MMH automations: the `jev-*` skills (FedEx disputes and invoices, Canada Post, inventory).

**How he works:** an HTML page or mockup first (html-file skill, his MMH design; review-page shows options),
then build; he approves by default, so decide yourself and report D#; every visual change is checked on a fresh
screenshot of the live app before "done"; he reads the last line first and hears the VOICE line.

**Agents:** each has a random character name, a pin (mascot, subline `<goal> · <project>`, a note = current step),
and belongs to a project outline. One agent per editor window, helpers under their parent.
