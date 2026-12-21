#!/bin/sh
# End-to-end test: starts a throwaway Claude session in tmux, lets it create, edit and
# shell-edit files, detonates it, and checks what is left. Uses a few cents of Claude usage.
#   tests/e2e.sh          detonate without --all: its files stay, its session files go
#   tests/e2e.sh --all    detonate with --all: its new files go, its Edit is reverted
set -e
MODE=$1
DIR="$HOME/detonate-e2e"
TMUX_NAME=detonate-e2e
BIN="$(cd "$(dirname "$0")/.." && pwd)/bin/detonate-session"
fail() { printf 'FAIL: %s\n' "$*"; exit 1; }
wait_for() { i=0; until eval "$1"; do i=$((i + 1)); [ $i -gt "$2" ] && fail "timed out: $1"; sleep 2; done; }

[ -e "$DIR" ] && fail "$DIR exists, remove it first"
tmux has-session -t "=$TMUX_NAME" 2>/dev/null && fail "tmux session $TMUX_NAME exists"
mkdir -p "$DIR" && printf 'keep\n' > "$DIR/existing.txt" && printf 'old\n' > "$DIR/other.txt"
sleep 2   # files made before the session starts must not look like its own

tmux new-session -d -s "$TMUX_NAME" -c "$DIR" "claude --permission-mode acceptEdits"
sleep 10
if tmux capture-pane -p -t "$TMUX_NAME" | grep -q 'trust this folder'; then
  tmux send-keys -t "$TMUX_NAME" Down; sleep 0.5; tmux send-keys -t "$TMUX_NAME" Enter; sleep 5
fi
tmux send-keys -t "$TMUX_NAME" -l "Do exactly these steps and nothing else: 1) Write tool: create made/a.txt with text hi. 2) Edit tool: change keep to changed in existing.txt. 3) Bash: cat other.txt. 4) Bash: sed -i s/old/new/ other.txt"
sleep 1; tmux send-keys -t "$TMUX_NAME" Enter
wait_for '[ -f "$DIR/made/a.txt" ] && grep -q changed "$DIR/existing.txt" && grep -q new "$DIR/other.txt"' 60
sleep 8   # let the turn finish

KEY=$(printf '%s' "$DIR" | sed 's#[/.]#-#g')
SID=$(basename "$(ls -t "$HOME/.claude/projects/$KEY"/*.jsonl | head -1)" .jsonl)
printf 'session %s\n' "$SID"
"$BIN" plan "$SID" > "$HOME/.local/state/detonate/e2e-plan.txt"
grep -q "^  $DIR/made$" "$HOME/.local/state/detonate/e2e-plan.txt" || fail "plan F does not list made/"
grep -A1 '^E ' "$HOME/.local/state/detonate/e2e-plan.txt" | grep -q "$DIR/existing.txt" || fail "plan E does not list existing.txt"
grep -A1 '^X ' "$HOME/.local/state/detonate/e2e-plan.txt" | grep -q "$DIR/other.txt" || fail "plan X does not list other.txt"
rm "$HOME/.local/state/detonate/e2e-plan.txt"

"$BIN" go "$SID" $MODE
wait_for 'grep -q "done $SID" "$HOME/.local/state/detonate/log"' 90
sleep 3

tmux has-session -t "=$TMUX_NAME" 2>/dev/null && fail "tmux session still open"
[ -e "$HOME/.claude/projects/$KEY/$SID.jsonl" ] && fail "transcript still there"
LEFT=$(find "$HOME/.claude" "$HOME/.local/state" "$HOME/.cache" /tmp/claude-$(id -u) -name "*$SID*" 2>/dev/null | head -3)
[ -n "$LEFT" ] && fail "left behind: $LEFT"
grep -q "\"sessionId\":\"$SID\"" "$HOME/.claude/history.jsonl" && fail "prompt history still has the session"
grep -q new "$DIR/other.txt" || fail "other.txt changed (it has no backup and must stay)"
if [ "$MODE" = "--all" ]; then
  [ -e "$DIR/made" ] && fail "made/ still there"
  grep -q '^keep$' "$DIR/existing.txt" || fail "existing.txt not reverted"
else
  [ -f "$DIR/made/a.txt" ] || fail "made/a.txt removed without --all"
  grep -q changed "$DIR/existing.txt" || fail "existing.txt reverted without --all"
fi

rm -rf "$DIR" "$HOME/.claude/projects/$KEY"
printf 'PASS (%s)\n' "${MODE:-session files only}"
