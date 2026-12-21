# Brief: Codex tabs without pinned-buddy, short tab names

From Sable (pane %1036), relaying Erik's request of 2026-11-26. You tell Erik the result yourself (voice on); Sable will not.

Erik's words: "can we make that this page by default do not take pinned buddy attached to it ... and also it should be just named codex, not this big name, codex or claude that is what we have right now. lets do those 2 changes."

He was looking at a Codex tab spawned with /create-codex: tab title `codex-pane-1038`, tmux session `codex-pane-1038` with two panes, `%1038` codex and `%1039` the pinned-buddy strip (python3, 3 rows) on top.

Change 1: a Codex session opened as an editor tab gets no pinned-buddy strip by default. Find where the strip is attached for Codex (agent-spawn in `~/agent-editor/tools/bridge/scripts`, the pinned-buddy repo `/mnt/c/Users/demch/OneDrive/Desktop/claude code/pinned-buddy`, or a SessionStart hook in `~/.codex/hooks.json`) and make it off by default, with an opt-in if one is cheap. Claude sessions keep their strip.

Change 2: the editor tab title is just `codex` for Codex and `claude` for Claude, not `codex-pane-1038`. Keep the tmux session names, pane ids and tmux-bridge labels as they are: agents address each other by them (agent-rename, tmux-bridge, remote-bridge, setup-restore). Only the visible tab title changes. Check what setup-restore and agent-rename read from the tab title before changing it. Several tabs called `codex` side by side is what Erik asked for.

Rules: read the `agent-spawn-slash-commands` and `agent-editor-is-for-other-people` memories and the `agent-tab-layout` and `agent-rename` skills first. Use the project-run and task-benchmark skills. Test with a throwaway spawn (`--no-tab` for script tests, one real tab to screenshot), and close what you open. Agent Editor installs need no OK (standing rule); commits and pushes do. Both PCs share these tools: plan a co-test for mmh-012, do not run it without Erik.
