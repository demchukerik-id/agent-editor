#!/usr/bin/env bash
# Install these skills for both Claude Code and Codex.
#
# One real copy on disk (this repo). ~/.claude/skills (Claude Code) and
# ~/.agents/skills (Codex) hold only symlinks into it, so both agents read the
# same files and a `git pull` updates both. ~/.codex/skills keeps only Codex's
# own .system skills: Codex also reads ~/.agents/skills, so linking a skill in
# both would show it twice.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Every folder here with a SKILL.md is a skill; no list to keep in sync.
# Claude Code only: memory-used reads Claude transcripts by $CLAUDE_CODE_SESSION_ID.
CLAUDE_ONLY=(memory-used)
# Skills that live in their own repo, cloned here when missing (ignored by this repo's git).
EXTERNAL_REPOS=("explainer-figure https://github.com/demchukerik-id/explainer-figure.git")
# The jev loop imports the bridge's stdlib CDP client and drives the
# chrome-debug Chrome the bridge launches. Without the bridge, every jev skill
# fails on import, so check for it here rather than at the first dispatch.
BRIDGE_REPO="${BRIDGE_REPO:-$HOME/browser-claude-bridge}"
BRIDGE_MIN=7733f3d   # first commit whose daemon/cdp.py has the API jev uses

warn() { printf '  [WARN] %s\n' "$*" >&2; }
ok()   { printf '  [OK  ] %s\n' "$*"; }

check_bridge() {
  if [ ! -f "$BRIDGE_REPO/daemon/cdp.py" ]; then
    warn "no browser-claude-bridge at $BRIDGE_REPO"
    warn "  clone github.com/demchukerik-id/browser-claude-bridge and run its"
    warn "  install.sh first, or set BRIDGE_REPO to where it lives."
    return 1
  fi
  # An old clone is the failure mode Erik hit: the bridge is present but
  # predates the CDP client jev needs, so the import succeeds and the run
  # dies later with a confusing attribute error.
  if git -C "$BRIDGE_REPO" merge-base --is-ancestor "$BRIDGE_MIN" HEAD 2>/dev/null; then
    ok "bridge at $BRIDGE_REPO includes $BRIDGE_MIN"
  else
    warn "bridge at $BRIDGE_REPO is older than $BRIDGE_MIN — run: git -C $BRIDGE_REPO pull"
    return 1
  fi
}

# link TARGET SOURCE: create or refresh one symlink. Refuses to replace a real
# directory (ln -sfn would silently put the link inside it). Reports a link as
# installed only when it resolves.
link() {
  local tgt="$1" src="$2"
  if [ -e "$tgt" ] && [ ! -L "$tgt" ]; then warn "real directory at $tgt, not replacing it"; return 1; fi
  [ -e "$src" ] || { warn "source missing: $src, no link made"; return 1; }
  ln -sfn "$src" "$tgt"
  [ -f "$tgt/SKILL.md" ] || { warn "$tgt does not resolve to a skill"; return 1; }
}

fetch_external() {
  local name url
  for entry in "${EXTERNAL_REPOS[@]}"; do
    read -r name url <<<"$entry"
    [ -f "$REPO_DIR/$name/SKILL.md" ] && continue
    if git clone -q "$url" "$REPO_DIR/$name" 2>/dev/null; then ok "cloned $name"
    else warn "$name missing and clone failed ($url), skipping it"; fi
  done
}

link_skills() {
  local claude="$HOME/.claude/skills" codex="$HOME/.agents/skills" nc=0 nx=0 bad=0 s
  mkdir -p "$claude" "$codex"
  # A skill is a top-level folder, or a folder inside a group folder (jev-suite/jev).
  for d in "$REPO_DIR"/*/ "$REPO_DIR"/*/*/; do
    [ -f "$d/SKILL.md" ] || continue
    # A SKILL.md under another skill's folder belongs to that skill.
    [ "$(dirname "$d")" != "$REPO_DIR" ] && [ -f "$(dirname "$d")/SKILL.md" ] && continue
    s=$(basename "$d")
    if link "$claude/$s" "${d%/}"; then nc=$((nc+1)); else bad=$((bad+1)); fi
    [[ " ${CLAUDE_ONLY[*]} " == *" $s "* ]] && continue
    if link "$codex/$s" "${d%/}"; then nx=$((nx+1)); else bad=$((bad+1)); fi
  done
  # browser-claude-bridge ships its skill in its own repo
  local bridge_skill="$BRIDGE_REPO/skills/browser-claude-bridge"
  if [ -f "$bridge_skill/SKILL.md" ]; then
    if link "$claude/browser-claude-bridge" "$bridge_skill"; then nc=$((nc+1)); else bad=$((bad+1)); fi
    if link "$codex/browser-claude-bridge" "$bridge_skill"; then nx=$((nx+1)); else bad=$((bad+1)); fi
  else warn "no bridge skill at $bridge_skill, skipping"; fi
  mkdir -p "$HOME/.claude/scripts" && ln -sfn "$REPO_DIR/memory-used/scripts/memory-used.py" "$HOME/.claude/scripts/memory-used.py"
  # agent-dispatch is a command any agent runs (Claude or Codex), so it goes on PATH.
  mkdir -p "$HOME/.local/bin" && ln -sfn "$REPO_DIR/agent-dispatch/scripts/agent-dispatch" "$HOME/.local/bin/agent-dispatch"
  ok "Claude Code: $nc skills linked in $claude"
  ok "Codex: $nx skills linked in $codex (memory-used is Claude only)"
  [ "$bad" = 0 ] || warn "$bad link(s) not installed, see above"
}

check_key() {
  if [ -f "$HOME/.config/api-keys/typesafe.env" ]; then
    ok "TYPESAFE_API_KEY file present"
  else
    warn "no ~/.config/api-keys/typesafe.env — copy typesafe.env.example there"
    warn "  and paste the real key. It is never committed."
  fi
}

check_engine() {
  # The skills are documentation. jev_run.py and playbooks/ under jev-suite/jev-engine/ are
  # what actually drives the browser, and the skills' commands cd into it.
  if [ -f "$REPO_DIR/jev-suite/jev-engine/jev_run.py" ]; then
    ok "engine at $REPO_DIR/jev-suite/jev-engine"
    printf '         export JEV_HOME="%s/jev-suite/jev-engine" in any shell that runs it\n' "$REPO_DIR"
  else
    warn "jev-suite/jev-engine/jev_run.py missing — the playbook skills cannot run"
  fi
}

echo "agent-skills install"
echo "---"
check_bridge || true
check_engine
fetch_external
link_skills
check_key
echo "---"
echo "Load a skill by name (/jev) in a fresh session. Existing sessions need a restart."
