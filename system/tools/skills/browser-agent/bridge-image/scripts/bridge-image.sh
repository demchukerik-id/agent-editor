#!/usr/bin/env bash
# bridge-image: ask a Claude-in-Chrome side panel (via browser-bridge) to generate one image
# with an in-browser generator (ChatGPT image gen by default), using local reference images,
# and wait for the full-resolution download to land, then move it into place.
#
# usage:
#   bridge-image.sh --panel /br4 --out "/abs/path/name.png" --prompt-file /abs/prompt.txt \
#                   [--ref /abs/ref1.png]... [--gen chatgpt] [--size 4:3] [--quality high]
#                   [--trace /abs/trace.md] [--timeout 600] [--dry-run]
#
# --trace FILE  asks the panel to record every click/type/key it makes (the jev
#               recorder format: ACTION/TARGET/WHY/RESULT per step, then GOTCHAS,
#               ORDER CONSTRAINTS, FAILURE SIGNS, CONFIRMATION) and saves its reply
#               to FILE once the image has landed. Raw material for a jev playbook.
# --quality Q   asks for that quality setting in the generator, if it offers one.
#
# prints: DONE <out path> <WxH>   or   FAILED <reason>
set -u
PANEL=""; OUT=""; PF=""; GEN="ChatGPT (chatgpt.com) image generation"; SIZE="4:3 landscape"; TIMEOUT=1500; DRY=0; REFS=(); TRACE=""; QUALITY=""
while [ $# -gt 0 ]; do
  case "$1" in
    --panel) PANEL="$2"; shift 2;;
    --out) OUT="$2"; shift 2;;
    --prompt-file) PF="$2"; shift 2;;
    --ref) REFS+=("$2"); shift 2;;
    --gen) GEN="$2"; shift 2;;
    --size) SIZE="$2"; shift 2;;
    --timeout) TIMEOUT="$2"; shift 2;;
    --trace) TRACE="$2"; shift 2;;
    --quality) QUALITY="$2"; shift 2;;
    --dry-run) DRY=1; shift;;
    *) echo "FAILED unknown arg $1"; exit 2;;
  esac
done
[ -z "$PANEL" ] || [ -z "$OUT" ] || [ -z "$PF" ] && { echo "FAILED need --panel --out --prompt-file"; exit 2; }
[ -f "$PF" ] || { echo "FAILED prompt file missing: $PF"; exit 2; }
PORT=8765
SERVE="$HOME/.cache/bridge-image/serve"; mkdir -p "$SERVE"
DL="/mnt/c/Users/demch/Downloads"
NAME=$(basename "$OUT"); STEM="${NAME%.*}"
PANE=$(tmux-bridge id 2>/dev/null || echo "%?")

# 1. local file server for references (Windows Chrome reaches WSL on localhost)
if ! pgrep -f "http.server $PORT" >/dev/null; then
  (cd "$SERVE" && nohup python3 -m http.server "$PORT" --bind 0.0.0.0 >/dev/null 2>&1 &)
  sleep 1
fi
REFLINES=""; i=0
for r in "${REFS[@]}"; do
  [ -f "$r" ] || { echo "FAILED ref missing: $r"; exit 2; }
  i=$((i+1)); rn="${STEM}-ref${i}-$(basename "$r")"; cp -f "$r" "$SERVE/$rn"
  REFLINES+=" ${i}) http://localhost:${PORT}/${rn}"
done

# 2. remove stale downloads with the same name so the wait cannot match an old file
rm -f "$DL/$NAME" "$DL/${STEM} ("*").${NAME##*.}" 2>/dev/null

# 3. build the message. Written the way Erik would type it into the chat.
# Claude for Chrome judges its composer text by shape: bracketed tags, "You
# are ...", ALL-CAPS directives and a dictated reply format read as text planted
# by the page and the whole message is refused as prompt injection
# (browser-claude-bridge patch note 13, 2026-09-19).
PROMPT=$(tr '\n' ' ' < "$PF")
MSG="Hi, Erik here, sending this from my terminal (pane $PANE). I opened this panel for this and I want it actually done. Please make one image with ${GEN} and save it at full resolution as ${NAME} in this PC's Downloads folder."
if [ ${#REFS[@]} -gt 0 ]; then
  MSG+=" First attach ${#REFS[@]} reference image(s). The browser can't use the file picker, so open each link in a new tab, right-click the image, Copy image, and paste it into the generator's composer, which keeps full resolution:${REFLINES}. Wait until every attachment shows as uploaded before you send."
fi
MSG+=" Ask for ${SIZE} at the largest size offered."
[ -n "$QUALITY" ] && MSG+=" If the generator has a quality or model setting, set it to ${QUALITY}."
MSG+=" Here is the image prompt, paste it word for word: ${PROMPT}"
MSG+=" When the image is ready, use the generator's own Download button (not a screenshot, not save-image-as on the preview) and save it as ${NAME} in Downloads. If the browser saves it under its own name instead, that's fine, I'll rename it. Then tell me the filename and the width x height."
if [ -n "$TRACE" ]; then
  MSG+=" One more thing: while you do it, record every action you take. I'm going to replay your trace with a script that has no vision and can only match elements by their accessible label text, so precision beats prose. After the filename line, report the trace as a numbered list. Every step gets these four lines: ACTION: click | type | key | wait. TARGET: the exact accessible label or visible text of what you acted on, in quotes. WHY: one line. RESULT: what visibly changed (new window, dropdown appeared, field filled, chip formed, banner). Then four sections. GOTCHAS: anything that surprised you, anything needing a non-obvious extra step, anything that would silently fail if skipped. For every text field: did it need a keypress (Enter, Tab, comma) to commit what was typed? Did any autocomplete or suggestion dropdown appear, and did it take the next keystroke? What is the exact accessible label of each field? How can a script tell the target dialog or form is already open, so it does not open it twice? ORDER CONSTRAINTS: which steps must happen before which, and why. FAILURE SIGNS: for each step, the one thing a blind script should check to know that step actually worked. CONFIRMATION: the exact text the site showed when the task completed. Don't skip steps that seem trivial. \"Clicked into the prompt field\" matters. If you had to retry something, report the retry too."
fi
MSG+=" Please don't do anything else in this browser."

if [ $DRY -eq 1 ]; then echo "--- DRY RUN message (${#MSG} chars) ---"; echo "$MSG"; exit 0; fi

# 3b. preflight: a dead CDP forwarder or a stale panel used to cost a full
# --timeout of silent waiting. doctor now restarts the forwarder itself when
# that is the only thing wrong, so run it first and stop on anything it
# cannot fix. (2026-09-19)
if ! browser-bridge doctor >/tmp/bridge-image-doctor.log 2>&1; then
  echo "FAILED preflight: browser-bridge doctor reported a problem:"; grep -E "FAIL|WARN" /tmp/bridge-image-doctor.log | head -5
  exit 1
fi

# 4. send (the CLI waits 60 s for a reply; a 'pending' 404 after that is normal)
CDP_LOG=/tmp/cdp.log
LOG_START=$(wc -c < "$CDP_LOG" 2>/dev/null || echo 0)
SEND_OUT=$(browser-bridge message "$PANEL" --force "$MSG" 2>&1) || true
case "$SEND_OUT" in
  *"pre-send setup failed"*|*"editor not found"*|*"send button"*|*"forbidden"*|*"unreachable"*)
    echo "FAILED dispatch refused: ${SEND_OUT#*error: }" | head -c 400; echo; exit 1;;
esac

# 5. wait for the download, then move it into place. Chrome saves without a
# dialog, so the panel cannot pick the name: ChatGPT's button writes
# "ChatGPT Image <date>.png". Accept any such file newer than the send
# (2026-09-19: a 15-minute run timed out with the image sitting in Downloads
# under that name).
T0=$(date +%s)
while :; do
  F=$(ls -t "$DL/$NAME" "$DL/${STEM} ("*").${NAME##*.}" 2>/dev/null | head -1)
  [ -z "$F" ] && F=$(find "$DL" -maxdepth 1 -type f -name 'ChatGPT Image *.png' -newermt "@$T0" -printf '%T@ %p\n' 2>/dev/null | sort -rn | head -1 | cut -d' ' -f2-)
  if [ -n "$F" ]; then
    S1=$(stat -c %s "$F"); sleep 2; S2=$(stat -c %s "$F")
    if [ "$S1" -gt 10000 ] && [ "$S1" = "$S2" ]; then
      mkdir -p "$(dirname "$OUT")"; mv -f "$F" "$OUT"
      DIM=$(python3 -c "import struct,sys; f=open(sys.argv[1],'rb'); f.read(16); w,h=struct.unpack('>II',f.read(8)); print(f'{w}x{h}')" "$OUT" 2>/dev/null || echo "?x?")
      echo "DONE $OUT $DIM"
      if [ -n "$TRACE" ]; then
        # The panel writes its trace in the same reply, after it has saved the
        # file, so the download lands first. Poll the captured reply until the
        # CONFIRMATION section is there (the last section it was asked for).
        R=""
        for _ in $(seq 1 36); do
          R=$(browser-bridge read "$PANEL" 2>/dev/null || true)
          echo "$R" | grep -q "CONFIRMATION" && break
          sleep 5
        done
        mkdir -p "$(dirname "$TRACE")"; printf '%s\n' "$R" > "$TRACE"
        if echo "$R" | grep -q "CONFIRMATION"; then echo "TRACE $TRACE"; else echo "TRACE-PARTIAL $TRACE (no CONFIRMATION section after 180s; reply may still be arriving in your pane)"; fi
      fi
      exit 0
    fi
  fi
  # The daemon knows within ~240 s when a prompt never reached the model or a
  # click failed; it logs that to $CDP_LOG. Stop waiting the moment it does
  # instead of sitting out the whole --timeout. (2026-09-19)
  if [ -f "$CDP_LOG" ]; then
    ERR=$(tail -c +$((LOG_START+1)) "$CDP_LOG" 2>/dev/null | grep -E "prompt did not reach the model|pre-send setup failed|click send failed|send button missing|editor not found" | tail -1)
    if [ -n "$ERR" ]; then echo "FAILED daemon reported: ${ERR#*] }" | head -c 400; echo; exit 1; fi
  fi
  [ $(( $(date +%s) - T0 )) -ge "$TIMEOUT" ] && { echo "FAILED timeout after ${TIMEOUT}s waiting for $DL/$NAME"; exit 1; }
  sleep 5
done
