#!/bin/sh
# Regression tests for pinned-buddy-pin's pane finding and the strip's ♛: sh plugin/bin/test-pin.sh
# Each case runs in its own tmux window with a stand-in `codex` process and a throwaway
# HOME, so no real pin or chat is touched. Needs tmux and Bun.
set -eu
unset CODEX_THREAD_ID CLAUDE_CODE_SESSION_ID
PIN="$(cd "$(dirname "$0")" && pwd)/pinned-buddy-pin"
T=$(mktemp -d)
P=
Q=
cleanup() {
  for pane in "$P" "$Q"; do
    if [ -n "$pane" ]; then tmux kill-window -t "$pane" 2>/dev/null || :; fi
  done
  rm -rf "$T"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
mkdir -p "$T/bin" "$T/.codex/sessions/2026/11/01"
cp "$(command -v sleep)" "$T/bin/codex"
export PATH="$HOME/.bun/bin:$PATH"
fail=0
check() { if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1: got [$2] expected [$3]"; fail=1; fi; }
window() { tmux new-window -d -P -F '#{pane_id}' -n pin-test "$1"; }
chat() { tmux show -w -t "$1" -v @chat 2>/dev/null; }

# 1. Run inside another live codex pane with TMUX_PANE pointing at it (Codex's shared server
#    sits in the pane that started it): no pin there, exit 1.
P=$(window "bash -c '$T/bin/codex 600 & HOME=$T CODEX_THREAD_ID=t-other \"$PIN\" --name X </dev/null >/dev/null 2>&1; echo \$? > $T/rc; sleep 600'")
sleep 3
check "TMUX_PANE of another codex pane is not used" "$(cat "$T/rc") $(chat "$P")" "1 "
tmux kill-window -t "$P"
P=

# 2. `codex resume OLD` started thread NEW (forked_from_id OLD): the pin lands on that pane.
printf '{"type":"session_meta","payload":{"id":"t-new","forked_from_id":"t-old"}}\n' > "$T/.codex/sessions/2026/11/01/rollout-x-t-new.jsonl"
P=$(window "bash -c 'exec -a \"codex resume t-old\" $T/bin/codex 600'")
sleep 0.5
HOME=$T CODEX_THREAD_ID=t-new TMUX_PANE=%0 "$PIN" --name Fork </dev/null >/dev/null
check "a forked thread finds its TUI's pane" "$? $(chat "$P")" "0 t-new"

# 3. --detach closes that strip and clears @chat; the pin stays for --attach.
HOME=$T CODEX_THREAD_ID=t-new "$PIN" --detach </dev/null
sleep 0.5
check "--detach clears the window, keeps the pin" "$(chat "$P") $(tmux list-panes -t "$P" | wc -l) $(test -f "$T/.local/state/pinned-buddy/t-new.json" && echo kept)" " 1 kept"
check "--detach drops the mascot frames" "$(grep -c '"idle"' "$T/.local/state/pinned-buddy/t-new.json")" "0"
tmux kill-window -t "$P"
P=

# 4. A dead --pane is refused.
rc=0
HOME=$T CODEX_THREAD_ID=t-new "$PIN" --pane %999999 --attach </dev/null 2>/dev/null || rc=$?
check "a dead --pane exits 1" "$rc" "1"

# 5. A fresh `codex` (no thread id anywhere in its arguments) started in the thread's folder:
#    the only link to its thread, used when exactly one such TUI is there.
mkdir -p "$T/work"
printf '{"type":"session_meta","payload":{"id":"t-fresh","cwd":"%s"}}\n' "$T/work" > "$T/.codex/sessions/2026/11/01/rollout-x-t-fresh.jsonl"
P=$(window "bash -c 'cd $T/work && exec $T/bin/codex 600'")
sleep 0.5
rc=0
HOME=$T CODEX_THREAD_ID=t-fresh "$PIN" --name Fresh --mascot morel </dev/null >/dev/null || rc=$?
check "a fresh codex in the thread's folder is found" "$rc $(chat "$P")" "0 t-fresh"

# 6. Another new thread from that folder while two fresh ones sit there: no guess, exit 1.
printf '{"type":"session_meta","payload":{"id":"t-fresh2","cwd":"%s"}}\n' "$T/work" > "$T/.codex/sessions/2026/11/01/rollout-x-t-fresh2.jsonl"
tmux set -w -u -t "$P" @chat
Q=$(window "bash -c 'cd $T/work && exec $T/bin/codex 600'")
sleep 0.5
rc=0
HOME=$T CODEX_THREAD_ID=t-fresh2 "$PIN" --name Fresh </dev/null >/dev/null 2>&1 || rc=$?
check "two fresh codex in one folder: exit 1" "$rc $(chat "$P")$(chat "$Q")" "1 "
tmux kill-window -t "$Q" 2>/dev/null || :
Q=

# 7. One fresh TUI in the folder, but its window already names another chat: refused.
tmux set -w -t "$P" @chat t-someone-else
rc=0
HOME=$T CODEX_THREAD_ID=t-fresh2 "$PIN" --name Fresh </dev/null >/dev/null 2>&1 || rc=$?
check "a fresh codex in a claimed pane is refused" "$rc $(chat "$P")" "1 t-someone-else"

# 8. --pane still wins: the claimed pane is taken when named explicitly.
rc=0
HOME=$T CODEX_THREAD_ID=t-fresh2 "$PIN" --name Fresh --mascot morel --pane "$P" </dev/null >/dev/null 2>&1 || rc=$?
check "--pane overrides" "$rc $(chat "$P")" "0 t-fresh2"

# 9. The ♛: the strip reads a throwaway agent-projects.json (never the real one) and shows the
#    crown before the name while this pane is a project's main, and drops it after.
PROJ="$T/agent-projects.json"
S=$(tmux list-panes -t "$P" -F '#{pane_id} #{@pinned-buddy-for}' | awk -v p="$P" '$2 == p {print $1}')
tmux respawn-pane -k -t "$S" "env HOME=$T AGENT_PROJECTS_FILE=$PROJ python3 '$(dirname "$PIN")/../strip/strip.py' $T/.local/state/pinned-buddy/t-fresh2.json $P"
# The name is on the strip's first row (no empty row above the mascot since 2026-11-05).
title() { tmux capture-pane -p -t "$S" | sed -n 1p | sed 's/^ *[^ ]* *//; s/ *$//'; }
wait_for() { for _ in $(seq 40); do [ "$(title)" = "$1" ] && break; sleep 0.25; done; title; }
sleep 1
printf '{"projects":{"t":{"main":"%s","members":[]}}}' "$P" > "$PROJ"
check "a main pane gets the crown before its name" "$(wait_for '♛ Fresh')" "♛ Fresh"
printf '{"projects":{"t":{"main":"%%0","members":[]}}}' > "$PROJ"
check "the crown goes when main moves away" "$(wait_for 'Fresh')" "Fresh"
# A layout key that stands the strip beside the chat: it goes back above it, full width.
tmux select-layout -t "$P" even-horizontal
for _ in $(seq 20); do [ "$(tmux display -p -t "$S" '#{pane_top} #{pane_width}')" = "0 $(tmux display -p -t "$S" '#{window_width}')" ] && [ "$(tmux display -p -t "$P" '#{pane_left}')" = 0 ] && break; sleep 0.25; done
check "a strip stood beside its chat goes back above it" "$(tmux display -p -t "$S" '#{pane_left} #{pane_top}') $(tmux display -p -t "$P" '#{pane_left}')" "0 0 0"

# 10. An open strip restarts on its changed code (a copy here), and ignores a broken edit.
mkdir -p "$T/strip"
cp "$(dirname "$PIN")/../strip/strip.py" "$T/strip/"
printf '{"projects":{"t":{"main":"%s","members":[]}}}' "$P" > "$PROJ"
tmux respawn-pane -k -t "$S" "env HOME=$T AGENT_PROJECTS_FILE=$PROJ python3 $T/strip/strip.py $T/.local/state/pinned-buddy/t-fresh2.json $P"
wait_for '♛ Fresh' >/dev/null
sed -i "s/crown = '♛ ' if MAIN/crown = '♕ ' if MAIN/" "$T/strip/strip.py"
check "a strip restarts on its changed code" "$(wait_for '♕ Fresh')" "♕ Fresh"
echo 'not python (' >> "$T/strip/strip.py"
sleep 6
check "a broken edit is ignored, the strip keeps running" "$(title) $(tmux display -p -t "$S" '#{pane_dead}')" "♕ Fresh 0"
tmux kill-window -t "$P"
P=

# 11. A new chat (no pin, no rollout yet): the SessionStart hook's --attach pins mascot and
#     color only, finding the fresh codex by the folder in the hook's input.
mkdir -p "$T/new"
P=$(window "bash -c 'cd $T/new && exec $T/bin/codex 600'")
sleep 0.5
F="$T/.local/state/pinned-buddy/t-bare.json"
printf '{"session_id":"t-bare","cwd":"%s"}' "$T/new" | HOME=$T "$PIN" --attach >/dev/null
fields() { python3 -c "import json,sys; r=json.load(open(sys.argv[1])); print(r['mascot'], r['colorName'], repr(r['name']+r['version']+r['subline']+r['link']))" "$F"; }
bare=$(fields)
check "--attach pins a new chat bare, with its strip" "$(chat "$P") $(tmux list-panes -t "$P" | wc -l) ${bare#* * }" "t-bare 2 ''"

# 12. Naming it later fills that pin: mascot and color stay, still one strip.
HOME=$T CODEX_THREAD_ID=t-bare "$PIN" --name Ada --version v1.0 </dev/null >/dev/null
check "a name fills the bare pin, mascot and color kept" "$(fields) $(tmux list-panes -t "$P" | wc -l)" "${bare% *} 'Adav1.0' 2"
tmux kill-window -t "$P"
P=

# 13. A chat with no pane (codex exec) gets no pin.
printf '{"session_id":"t-exec","cwd":"%s"}' "$T/nowhere" | HOME=$T "$PIN" --attach >/dev/null
check "--attach with no pane makes no pin" "$(test -f "$T/.local/state/pinned-buddy/t-exec.json" && echo made)" ""

# 14. pinned-buddy-prune deletes only unnamed pins untouched for days whose chat no window shows.
D="$T/.local/state/pinned-buddy"
for f in old-bare old-named old-live new-bare; do printf '{"name":"%s"}' "$(test $f = old-named && echo Ada)" > "$D/$f.json"; done
touch -d '8 days ago' "$D/old-bare.json" "$D/old-named.json" "$D/old-live.json"
P=$(window "sleep 600")
tmux set -w -t "$P" @chat old-live
HOME=$T "$(dirname "$PIN")/pinned-buddy-prune"
check "prune keeps named, shown and recent pins" "$(cd "$D" && ls old-* new-* | tr '\n' ' ')" "new-bare.json old-live.json old-named.json "
tmux kill-window -t "$P"
P=

# 15. A chat whose tmux window is killed (no end hook runs): its strip drops the mascot frames.
P=$(window "sleep 600")
HOME=$T CODEX_THREAD_ID=t-killed "$PIN" --pane "$P" </dev/null >/dev/null
sleep 1
tmux kill-window -t "$P"
P=
sleep 1
check "a killed chat's pin drops the mascot frames" "$(grep -c '"idle"' "$T/.local/state/pinned-buddy/t-killed.json")" "0"

# 16. A `codex exec` run in a plain pane (no thread id in its arguments, in the thread's folder): no pin.
mkdir -p "$T/ex" "$T/bin2"
cp "$(command -v cat)" "$T/bin2/codex"   # `cat exec -` stays up reading the pane, as an exec run does
P=$(window "bash -c 'cd $T/ex && exec $T/bin2/codex exec -'")
sleep 0.5
printf '{"session_id":"t-exec2","cwd":"%s"}' "$T/ex" | HOME=$T "$PIN" --attach >/dev/null
check "a codex exec in a pane gets no pin" "$(chat "$P")$(test -f "$T/.local/state/pinned-buddy/t-exec2.json" && echo made)" ""
tmux kill-window -t "$P"
P=

# 17. Updates use a separate HOME, repo and fake CLI. Even concurrent hook starts update
#     once, and a legacy cache strip (with no restart watcher) moves to the new copy.
U="$T/update"
REPO_TEST="$U/repo with spaces"
BASE="$U/.claude/plugins"
OLD="$BASE/cache/pinned-buddy/pinned-buddy/1.0.9"
NEW="$BASE/cache/pinned-buddy/pinned-buddy/1.0.10"
mkdir -p "$U/bin" "$REPO_TEST/plugin/bin" "$REPO_TEST/plugin/hooks" "$REPO_TEST/plugin/.claude-plugin" "$OLD/strip" "$OLD/.claude-plugin"
cp "$PIN" "$(dirname "$PIN")/pinned-buddy-note" "$REPO_TEST/plugin/bin/"
cp "$(dirname "$PIN")/../hooks/sprites.ts" "$REPO_TEST/plugin/hooks/"
printf '{"version":"1.0.10"}' > "$REPO_TEST/plugin/.claude-plugin/plugin.json"
printf '{"version":"1.0.9"}' > "$OLD/.claude-plugin/plugin.json"
cp "$(dirname "$PIN")/../strip/strip.py" "$OLD/strip/strip.py"
# Disable the watch to represent pre-0.3.22 code, without relying on a historical checkout.
sed -i '/def new_code():/a\    return None' "$OLD/strip/strip.py"
python3 - "$BASE" "$REPO_TEST" "$OLD" <<'PYTEST'
import json,sys
base,repo,old=sys.argv[1:]
json.dump({'pinned-buddy':{'source':{'source':'directory','path':repo}}},open(base+'/known_marketplaces.json','w'))
json.dump({'plugins':{'pinned-buddy@pinned-buddy':[{'scope':'user','version':'1.0.9','installPath':old}]}},open(base+'/installed_plugins.json','w'))
PYTEST
cat > "$U/bin/claude" <<'CLITEST'
#!/usr/bin/env python3
import json,os,pathlib,sys,time
home=pathlib.Path(os.environ['HOME'])
with open(home/'calls','a') as f: f.write(' '.join(sys.argv[1:])+'\n')
time.sleep(float(os.environ.get("CLI_DELAY", ".2")))
if os.environ.get('FAIL_UPDATE'): sys.exit(1)
if sys.argv[1:3]==['plugin','update']:
    base=home/'.claude/plugins'
    repo=json.load(open(base/'known_marketplaces.json'))['pinned-buddy']['source']['path']
    target=base/'cache/pinned-buddy/pinned-buddy/1.0.10'
    (target/'strip').mkdir(parents=True,exist_ok=True)
    (target/'.claude-plugin').mkdir(exist_ok=True)
    (target/'strip/strip.py').write_text(pathlib.Path(os.environ['STRIP_SOURCE']).read_text().replace("crown = '♛ ' if MAIN", "crown = '♕ ' if MAIN"))
    (target/'.claude-plugin/plugin.json').write_text('{"version":"1.0.10"}')
    json.dump({'plugins':{'pinned-buddy@pinned-buddy':[{'scope':'user','version':'1.0.10','installPath':str(target)}]}},open(base/'installed_plugins.json','w'))
CLITEST
chmod +x "$U/bin/claude"
P=$(window "sleep 600")
HOME=$U CODEX_THREAD_ID=t-update "$PIN" --name Fresh --mascot morel --pane "$P" </dev/null >/dev/null
S=$(tmux list-panes -t "$P" -F '#{pane_id} #{@pinned-buddy-for}' | awk -v p="$P" '$2 == p {print $1}')
printf '{"projects":{"t":{"main":"%s"}}}' "$P" > "$PROJ"
tmux respawn-pane -k -t "$S" "env HOME=$U AGENT_PROJECTS_FILE=$PROJ python3 '$OLD/strip/strip.py' $U/.local/state/pinned-buddy/t-update.json $P"
wait_for '♛ Fresh' >/dev/null
UPIN="$REPO_TEST/plugin/bin/pinned-buddy-pin"
# --attach is the Codex startup path. A second start races it through the same lock.
HOME=$U PATH="$U/bin:$PATH" CLI_DELAY=1 STRIP_SOURCE="$(dirname "$PIN")/../strip/strip.py" CODEX_THREAD_ID=t-update "$UPIN" --attach </dev/null >/dev/null
HOME=$U PATH="$U/bin:$PATH" CLI_DELAY=1 STRIP_SOURCE="$(dirname "$PIN")/../strip/strip.py" python3 - "$UPIN" <<'PYTEST'
import subprocess,sys,time
start=time.monotonic()
r=subprocess.run([sys.argv[1],'--check-update'],stdin=subprocess.DEVNULL,capture_output=True)
elapsed=time.monotonic()-start
print(f'METRIC background startup {elapsed*1000:.0f} ms (CLI needs 2000 ms)')
assert r.returncode==0 and not r.stdout and not r.stderr and elapsed<1, (r,elapsed)
PYTEST
check "an old installed strip moves to the updated copy" "$(wait_for '♕ Fresh')" "♕ Fresh"
check "repo newer updates only once across concurrent starts" "$(cat "$U/calls")" "plugin marketplace update pinned-buddy
plugin update pinned-buddy@pinned-buddy --scope user"
check "update adds the reload note to the pin" "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["notes"][0]["text"])' "$U/.local/state/pinned-buddy/t-update.json")" "Pinned-buddy updated to 1.0.10. Run /reload-plugins in open Claude chats."
HOME=$U PATH="$U/bin:$PATH" "$UPIN" --update-plugin </dev/null
check "same version starts no CLI" "$(wc -l < "$U/calls")" "2"

# 18. A newer installation arriving independently is followed by the strip's own watch.
python3 - "$BASE" "$NEW" <<'PYTEST'
import json,pathlib,sys
base,old=map(pathlib.Path,sys.argv[1:]); new=old.parent/'1.0.11'
(new/'strip').mkdir(parents=True); (new/'.claude-plugin').mkdir()
(new/'strip/strip.py').write_text((old/'strip/strip.py').read_text().replace("crown = '♕ ' if MAIN", "crown = '♔ ' if MAIN"))
(new/'.claude-plugin/plugin.json').write_text('{"version":"1.0.11"}')
json.dump({'plugins':{'pinned-buddy@pinned-buddy':[{'scope':'user','version':'1.0.11','installPath':str(new)}]}},open(base/'installed_plugins.json','w'))
PYTEST
check "a running strip follows a newer installed version" "$(wait_for '♔ Fresh')" "♔ Fresh"
HOME=$U PATH="$U/bin:$PATH" "$UPIN" --update-plugin </dev/null
check "newer installed version never downgrades" "$(wc -l < "$U/calls")" "2"
# Recreate a legacy process after installation already finished: migration must recover
# without invoking Claude again, preserving its isolated HOME and project override.
tmux respawn-pane -k -t "$S" "env HOME=$U AGENT_PROJECTS_FILE=$PROJ python3 '$OLD/strip/strip.py' $U/.local/state/pinned-buddy/t-update.json $P"
wait_for '♛ Fresh' >/dev/null
HOME=$U PATH="$U/bin:$PATH" "$UPIN" --update-plugin </dev/null
check "legacy migration recovers with no pending update" "$(wait_for '♔ Fresh') $(wc -l < "$U/calls")" "♔ Fresh 2"
# A broken target never replaces that working legacy strip.
tmux respawn-pane -k -t "$S" "env HOME=$U AGENT_PROJECTS_FILE=$PROJ python3 '$OLD/strip/strip.py' $U/.local/state/pinned-buddy/t-update.json $P"
wait_for '♛ Fresh' >/dev/null
echo 'not python (' >> "$BASE/cache/pinned-buddy/pinned-buddy/1.0.11/strip/strip.py"
HOME=$U PATH="$U/bin:$PATH" "$UPIN" --update-plugin </dev/null
check "a broken installed strip never replaces a working strip" "$(title) $(tmux display -p -t "$S" '#{pane_dead}')" "♛ Fresh 0"
tmux kill-window -t "$P"
P=

# 19. Missing dependencies and failed commands are quiet, nonfatal and logged once.
printf '{"version":"2.0.0"}' > "$REPO_TEST/plugin/.claude-plugin/plugin.json"
HOME=$U PATH="$U/bin:$PATH" FAIL_UPDATE=1 "$UPIN" --update-plugin </dev/null
check "failed CLI is logged without failing the hook" "$(tail -1 "$U/.local/state/pinned-buddy/plugin-update.log" | sed 's/^[^ ]* //')" "failed: update to 2.0.0"
# A PATH with Bun's interpreter dependencies, but no claude executable.
mkdir "$U/no-cli"
ln -s "$(command -v bun)" "$U/no-cli/bun"
HOME=$U PATH="$U/no-cli" "$UPIN" --update-plugin </dev/null
check "missing claude is logged without failing the hook" "$(tail -1 "$U/.local/state/pinned-buddy/plugin-update.log" | sed 's/^[^ ]* //')" "skipped: claude missing"
mv "$REPO_TEST/plugin/.claude-plugin/plugin.json" "$REPO_TEST/plugin/.claude-plugin/hidden.json"
HOME=$U PATH="$U/bin:$PATH" "$UPIN" --update-plugin </dev/null
check "missing repo is logged without failing the hook" "$(tail -1 "$U/.local/state/pinned-buddy/plugin-update.log" | sed 's/^[^ ]* //')" "skipped: repository missing"
check "update lock is released after failures" "$(test -d "$U/.local/state/pinned-buddy/plugin-update.lock" && echo locked || echo clear)" "clear"

# 20. Exercise the installed Claude hook itself, including a removed repository. All
#     installer writes go to a fixture HOME, with a no-op CLI and a copied installer.
I="$T/install"
IR="$I/repo"
mkdir -p "$I/.claude" "$I/bin" "$IR/plugin/bin" "$IR/agent-files/extension"
cp "$(dirname "$PIN")/../../install.sh" "$IR/install.sh"
printf '{"version":"1.0.0"}' > "$IR/agent-files/extension/package.json"
printf '#!/bin/sh\nexit 0\n' > "$I/bin/claude"
printf '#!/bin/sh\nexit 0\n' > "$IR/plugin/bin/pinned-buddy-pin"
chmod +x "$I/bin/claude" "$IR/plugin/bin/pinned-buddy-pin"
printf '{"hooks":{"SessionStart":[{"hooks":[{"type":"command","command":"echo unrelated"}]}]}}' > "$I/.claude/settings.json"
HOME=$I PATH="$I/bin:$PATH" sh "$IR/install.sh" --plugin >/dev/null
HOME=$I PATH="$I/bin:$PATH" sh "$IR/install.sh" --plugin >/dev/null
check "plugin install keeps one startup check and unrelated hooks" "$(python3 -c 'import json,sys; h=json.load(open(sys.argv[1]))["hooks"]["SessionStart"]; print(len(h),h[0]["hooks"][0]["command"])' "$I/.claude/settings.json")" "2 echo unrelated"
CMD=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["hooks"]["SessionStart"][-1]["hooks"][0]["command"])' "$I/.claude/settings.json")
mv "$IR" "$I/removed-repo"
check "installed hook skips a removed repo with no output" "$(HOME=$I sh -c "$CMD" 2>&1)" ""
check "installed hook logs the missing repo once" "$(cat "$I/.local/state/pinned-buddy/plugin-update.log")" "skipped: repository or bun missing"

# A random pin is always a mushroom: the cherry tree is never in the random list, and no
# code path picks at random from the full mascot list.
check "the random mascot list has no cherry tree" "$(PATH="$HOME/.bun/bin:$PATH" bun -e 'import { MASCOTS, RANDOM_MASCOTS } from "'"$(dirname "$PIN")"'/../hooks/sprites.ts"; console.log(RANDOM_MASCOTS.includes("sakura"), RANDOM_MASCOTS.length === Object.keys(MASCOTS).length - 1)')" "false true"
check "no random pick from the full mascot list" "$(grep -c 'pick(Object.keys(MASCOTS)' "$(dirname "$PIN")/pinned-buddy-pin" "$(dirname "$PIN")/../hooks/register.tsx" | cut -d: -f2 | paste -sd+ | bc)" "0"

exit $fail
