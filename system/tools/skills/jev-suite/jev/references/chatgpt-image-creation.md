# ChatGPT image creation with Jev

Recorded 2026-09-19 and verified over 15 runs and three chains that day.
Jev picks the elements, the runner types, uploads, waits and saves. Wall
time is 36 to 60 s per image, of which ChatGPT's own generation is 38 s.
Jev's share is 4 to 11 calls at about 200 ms each. Every Jev pick so far
scored 0.99 or 1.000; every failure was the runner looking too early or at
the wrong root.

Two rules before anything else:

1. The run's tab must be visible. Another tab active in the same Chrome
   window hides it, Chrome throttles it, and menus stop closing. The log's
   first line after attach says `tab is visible` or `tab is hidden`.
2. Never assume a tab id. Erik closes tabs between requests. Let the run
   open its own tab, or take the id from a previous run's `tab <id>` line.

## References are mandatory for product images (Erik, 2026-10-03)

A product or listing image is never generated from text alone. Before Send, the
composer must hold every reference image (`form img` count equals the number of
`ref` paths). The upload step can report success while ChatGPT shows 0
thumbnails (seen 7 times on 2026-10-03, mostly while ChatGPT showed "Unable to
load history"), so check the count, re-attach through
`DOM.setFileInputFiles` on `form input[type="file"]` once, and refuse to send if
it is still short. Recovery saves (`chatgpt-image-wait-save`) only for prompts
that went out with their references. Reference runner with this guard:
`jev-traces/2026-10-03-jev-chatgpt-listing-photos/gen.sh`.

Composer label changed on 2026-10-03 from "Ask ChatGPT" to "Work with ChatGPT".
Jev scores the new label 0.40 to 0.49, so the type step stops; gen.sh types the
prompt over CDP (`Input.insertText`) and then runs `chatgpt-image-send-wait-save`.

## The fast path (one round from request to dispatch)

Do all of this in one turn. No probing, no dry run: the playbook is verified.

1. Read every reference image Erik gave (the Read tool shows it). A `.jfif`
   does not render; copy it to `.jpg` first (`cp x.jfif x.jpg`).
2. Write the image prompt to `<trace dir>/prompt.txt` (prompt rules below).
   Trace dir: `${JEV_TRACES:-$HOME/jev-traces}/<YYYY-MM-DD>-jev-chatgpt-<slug>/`
3. Launch in the background and watch the log:

```bash
cd "${JEV_HOME:-$HOME/agent-editor/tools/skills/jev-suite/jev-engine}"
D="${JEV_TRACES:-$HOME/jev-traces}/$(date +%F)-jev-chatgpt-<slug>"
source ~/.config/api-keys/load.sh typesafe
python3 jev_run.py chatgpt-image-ref \
  --param "ref=C:\\Users\\demch\\Downloads\\style.jpg|C:\\Users\\demch\\Downloads\\subject.jpg" \
  --param "prompt=$(cat "$D/prompt.txt")" \
  --param "out=$D/<name>.png" 2>&1 | tee "$D/run.log"
```

   Bash tool: `run_in_background: true`, timeout 600000. Then a Monitor on
   `tail -F "$D/run.log" | grep --line-buffered -E '^=== |tab is|ready_when|settled|^--- step|target |re-look|reopened|empty |expected |saved |STOP|DONE|wall |Traceback|Error'`.
   The log is line-buffered, so steps appear as they happen. One Monitor per
   log: two on the same file deliver every event twice.

4. When `DONE` lands, Read the png to check it against the prompt, then report
   the path (both `/mnt/c/...` and `C:\...` forms) and the timing table from
   `run.log`.

## Parameters

| param | rule |
| --- | --- |
| `ref` | Windows paths, the file lives on the Chrome host. Several: join with `\|`. `/mnt/c/...` is converted automatically. |
| `prompt` | the full image prompt, one paragraph. Pass with `$(cat prompt.txt)`. |
| `out` | absolute WSL path for the saved PNG. Original bytes via same-origin fetch, not a canvas re-encode. |
| `--attach <tab id or url substring>` | run inside an open tab instead of a new chat. A tab id (32 hex chars from a previous run's `tab <id>` line) is exact. A URL substring like `chatgpt.com/c/6aaf690e` works when only one tab matches. Bare `chatgpt.com` is ambiguous once several ChatGPT tabs are open. Without `--attach` a new tab opens `https://chatgpt.com/`, which is a new chat. |

Playbooks in `jev-browser/playbooks/` (all `private`, image ones scoped to
the composer `form`):

| playbook | params | steps |
| --- | --- | --- |
| `chatgpt-image-ref` | `ref`, `prompt`, `out` | upload refs, type, Send, wait for the new image, save |
| `chatgpt-image-noref` | `prompt`, `out` | type, Send, wait, save |
| `chatgpt-image-ref-effort` | + `effort_from` | pill one notch down (`ArrowLeft`), then as `chatgpt-image-ref` |
| `chatgpt-image-noref-effort` | `prompt`, `out`, `effort_from`, `effort_key`, `effort_to` | pill to any notch, then as `chatgpt-image-noref` |
| `chatgpt-open-chat` | `chat_title` | close the image viewer, open the sidebar, click the chat |
| `chatgpt-image-wait-save` | `out` | recovery: the prompt already went out |
| `chatgpt-image-send-wait-save` | `out` | recovery: the prompt sits in the composer |

Effort params: `effort_from` is the pill's label now (High, Medium or
Low), `effort_key` is `ArrowRight` to raise or `ArrowLeft` to lower one
notch, `effort_to` is the label Jev must see afterwards. Medium generated
in 37.8 s, same as High.

The effort setting persists across chats, so a new chat inherits whatever
the last run left. Either force it with `jev-traces/reset-effort-high.py`
(throwaway tab, presses ArrowRight until the pill says High, hard-fails
otherwise) or read it first: the pill is the `form button[aria-haspopup="menu"]`
whose text is High, Medium or Low. "Add files and more" carries the same
attribute, so match the text, not the attribute.

## Going to an existing chat by title

Playbook `chatgpt-open-chat`, param `chat_title`. Run it with `--attach` on
the tab you want to move, or without it to get a fresh tab, then run an
image playbook with `--attach <that tab id>`. Verified 2026-09-19 from the worst starting state (fullscreen
image viewer open, sidebar collapsed): 3 steps, 7.5 s wall, 6 Jev calls.

| step | who decides | how |
| --- | --- | --- |
| close the viewer | Jev picks "Close fullscreen view" | the viewer is a `[role="dialog"]`; skipped via `skip_if` when no dialog is open |
| expand the sidebar | Jev picks "Open sidebar" (scope `#stage-slideover-sidebar`) | skipped when `button[aria-label="Close sidebar"][aria-expanded="true"]` exists. Chat links appear only after the sidebar expands, about 1.8 s later, as `a[href*="/c/"]` inside `div#history`, labelled with the chat titles. |
| pick the chat | Jev picks the title (scope `#history`, `include_lists`) | verified by the page title and the `/c/` url |

Titles in the history list are what Jev matches on, so use the exact title
ChatGPT gave the chat (it is the tab title). The first entry may carry an
", unread" suffix.

Runner features these steps use: `optional` (skip when Jev cannot find the
target), `skip_if` (a JS precondition evaluated before the step), a
per-step `scope`, and `include_lists` (private mode otherwise drops list
rows). The snapshot now also carries `expanded_controls` and
`visible_links_in_nav`, because the 35-element cap hid the history links
behind the sidebar's own buttons and Jev scored the expansion 0.46 until
those facts were added.

## Chaining runs and recovering

Chain runs in one shell script, one explicit failure exit per run (pattern
below): open a chat, make an image there, then a plain image run for a new
chat. Verified 2026-09-19 (armored ant in an existing chat, kaiju in a new
one, then the stability chains). Recovery playbooks:

- `chatgpt-image-wait-save` (`out`): the prompt already went out; wait for
  a generated image (`assistant_image_any`, so an image already on the page
  counts) and save it.
- `chatgpt-image-send-wait-save` (`out`): the prompt sits in the composer
  (ChatGPT restores an unsent draft into the next new chat after a tab is
  closed); Jev clicks Send, then wait and save.

Step fields added for this: `done_if` (a DOM fact that settles a step; the
Send step uses composer empty plus a Stop button or "generating" text,
because Jev scores that state 0.54 to 0.65 whatever the wording), and the
retry re-verifies before acting again so a click that already worked is
not repeated. Text boxes are now labelled by aria-label before content, so
a composer holding a draft still matches "Chat with ChatGPT", and the
draft is cleared before typing so the prompt replaces it. A typing step is
settled by the runner reading the field back, not by Jev: over nine runs
Jev scored that state 0.53 to 0.79, four of them under the 0.60 gate.

Clean chain, 2026-09-19 22:48, code unchanged during the run: open chat
2.6 s, image in that chat 43.9 s, image in a new chat 35.5 s, 101 s wall
with tab loads, 10 Jev calls, 2.6 s of Jev. Every pick 0.99 or 1.000.

Chain script pattern (`jev-traces/2026-09-19-jev-chain-stab2/` is the
reference run):

- Never assume a tab id. Run 1 (`chatgpt-open-chat`) opens its own tab;
  the script captures the id from its output (`grep -oE "tab [0-9A-F]{32}"`)
  and passes it to run 2 with `--attach`. Erik closes tabs between chains.
- `set -e` does nothing inside `( ... ) || ...`. End every run with an
  explicit `|| { echo "=== CHAIN FAILED: run N ==="; exit 0; }` so the log
  says which run died and later runs do not start on a broken page.
- Before a chain that switches the effort pill, run
  `jev-traces/reset-effort-high.py`: it opens a throwaway chatgpt.com tab,
  reads the pill, presses ArrowRight until it says High (up to 3 attempts,
  polling for the slider before each keypress), then closes the tab. The
  setting persists across chats, so the previous chain's Medium would
  otherwise leak into the next.
- Image playbooks use `"scope": "form"`: in a chat with four or more
  generated images the 35-element cap dropped the composer from Jev's list
  (chain stab1, run 2). The composer form holds five elements at most.

Stability, 2026-09-19 (open chat, ant in that chat, fox in a new chat with
High to Medium):

| chain | result |
| --- | --- |
| stab1 | run 2 failed: composer cut by the element cap (fixed by form scope). Run 3 passed, 47.2 s. |
| stab2 | all three passed: 5.2 s, 48.1 s, 51.3 s with the pill switched. |
| stab3 | runs 1 and 2 passed (5.8 s, 39.3 s). Run 3 stopped at step 1: the pill had not rendered when Jev looked. Rerun with the settle and re-look passed, 43.7 s, 9 Jev calls. |
| verify (fox only, new tab) | run 1 stopped at step 4 and run 2 at step 2, both in a hidden tab (YouTube active in the same Chrome): stale closed menu as root, then a menu that closed again. Run 3 with the fixes, tab visible, passed first try: 45.7 s, 8 Jev calls, no re-look. |

Every failure so far was the runner looking too early or at the wrong
root, never a wrong Jev pick.

## Prompt rules for image edits

- Reference first: "Same shot as the reference, same framing, same light,
  same place." Then the one change: "Replace only the sky ..." or "Replace the
  young man with a young woman of about 22 and keep everything else."
- Two references: open with "Two references. The first image is the style,
  the second image is the subject." Then describe the subject's pose in
  words (the model keeps what you name) and describe how the style renders
  its figure.
- Name the aspect: "portrait 2:3", "4:3 landscape", "portrait 9:16".
  ChatGPT returns 1024x1536, 1448x1086 or 941x1672 respectively.
- End with "Photoreal, no text." unless the style says otherwise.
- Real people: describe them as "the man from the second image". Do not
  name them.

## What the runner does per step (verified DOM, 2026-09-19)

| step | who decides | how |
| --- | --- | --- |
| upload | script | `DOM.setFileInputFiles` on `#upload-photos` (hidden input, accepts several). Polls until one thumbnail per file shows in the composer form. |
| type | Jev picks the composer, label "Chat with ChatGPT" (`div#prompt-textarea`) | real mouse click, then `Input.insertText`, then reads the field back. |
| click Send | Jev picks "Send prompt" | the button only exists once the composer has text. DOM click works even when it sits below the fold. |
| wait | script | ChatGPT renders generated images outside any `[data-message-author-role]` wrapper. Marker: `main img[alt^="Generated image"]`. The runner counts them at start and waits for the count to grow, so an existing chat's images do not satisfy the wait. |
| save | script | fetch the image `src` (`chatgpt.com/backend-api/estuary/content?id=...`) inside the page with credentials, base64 back over CDP, write the bytes. Canvas fallback only if the fetch fails. |
| effort pill | Jev picks the pill by its label ("High") | it is `button[aria-haspopup="menu"]` and opens on `pointerdown`, not click. The menu holds a `[role="slider"]` with values 0..2. Focus the slider, `ArrowLeft` once, `Escape`. Jev then verifies a composer setting pill reads "Medium". |

Jev sees only the composer form (`"scope": "form"`, the open-chat playbook
uses `main`, the sidebar and `#history` per step) and no page text
(`"private": true`), so the sidebar's chat titles never reach TypeSafe. It
still sees an open menu, because a visible `[role="menu"]` that holds
something actionable becomes the collection root. A menu with
`data-state="closed"` never does. Erik authorized Jev on his ChatGPT on
2026-09-19.

Before step 1 the runner waits for `document.readyState`, then for the
playbook's `ready_when` (a DOM fact, up to 12 s), then for the element
count in scope to hold still for 1.2 s. The effort playbooks set
`ready_when` to a form button whose text is High, Medium or Low: the pill
hydrates 2 to 4 s after the composer, and "Add files and more" also has
`aria-haspopup="menu"`, so a selector on that attribute alone passes too
early. If Jev still finds no target for a click, the runner settles once
more and lets Jev look again (`re-look` in the log) before it stops.

Hidden tabs. The run's tab is hidden whenever another tab is active in the
same Chrome window (Erik watching YouTube there, 2026-09-19). Chrome then
throttles timers and never runs CSS exit animations, so after Escape the
closed effort menu stays in the DOM for good. Fixed in the runner: closed
menus are ignored as root and in `open_menu_text`, the key step polls up
to 3 s for its focus target and reopens the menu the previous click opened
if it closed again. The log's first line after attach says `tab is
visible` or `hidden`.

## Runner features added for FedEx (2026-09-20, see the jev-fedex-disputes-skill)

- `--account <email>`: open the run tab in that Chrome profile. The
  chrome-debug Chrome runs two profiles in one process and `/json/new` lands
  in whichever window Erik last clicked. The runner maps every browser
  context to its profile through a throwaway chrome://version tab and the
  chrome-debug `Local State`, then `Target.createTarget` in the right
  context. With `--attach` it checks the tab's profile and stops on a
  mismatch. The log's first line is `profile: Profile 3 (erik@mymagichealer.com)`.
- Actions `goto` (url), `extract` (`js` or `js_file` under playbooks/,
  `{param}` placeholders, JSON to `out`, rows printed, nothing sent to Jev),
  `wait_until` with `js` (settled by the runner, never by Jev), and `click`
  with `"real": true` (trusted mouse click at the element's centre).
- Private mode also drops plain `tbody tr` rows from Jev's element list, so
  a business table's contents never reach TypeSafe.
- Only a positioned menu (fixed or absolute) becomes the collection root
  now; static navigation menus (FedEx's left bar is `role="menu"`) never do.
  Radix menus are positioned, so the ChatGPT effort pill still qualifies,
  but no ChatGPT run has been made since this change (2026-09-20 01:05).

- Speed (2026-09-20): the runner no longer sleeps a fixed 2 s after every
  step. It polls the step's `done_if` at 0.2 s (up to `done_wait`, 8 s),
  sleeps `POST_ACTION_SLEEP` (0.5 s) only before a Jev-judged step without
  a fact, and JS waits poll at 0.2 s. A FedEx dispute went from 32 s to
  7.7 s. The ChatGPT playbooks have not been rerun since; their Send and
  image waits have their own facts, the effort-pill steps rely on the
  0.5 s beat before Jev looks.
- Profile tabs: `Target.createTarget` with a `browserContextId` only works
  for Chrome's current default context, which flips with the window Erik
  last used. `--account` now falls back to `window.open` with a user
  gesture from a page in that context, then to a New Tab page, and caches
  the context map in `~/.cache/jev/contexts.json`.

## Gates and typical scores

`TARGET_MIN 0.75`, `EXPECT_MIN 0.60`, `UNEXPECTED_MAX 0.70` in `jev_run.py`.
Observed: target picks 0.99 to 1.000 every time. Verify after upload 0.92
to 0.95, after typing 0.68 to 0.79, after Send 0.62 to 0.65 (the lowest,
close to the gate), after the image 0.92 to 0.94, after save 0.85 to 0.89.
Unexpected stays 0.12 to 0.46.

## Timing (15 runs, 2026-09-19)

| step | seconds |
| --- | --- |
| tab open, ready_when, settle | 1.3 to 3.6 (ready_when only on the effort playbooks) |
| upload (1 or 2 files) | 3.3 to 5.3 |
| type | 3.4 to 7.1 |
| Send | 2.4 to 2.6 |
| ChatGPT generation | 37.8 to 38 |
| save | 2.4 to 2.5 |
| effort switch (3 steps) | 6.9 to 7.5 |
| open an existing chat | 2.6 to 7.5 |
| total per image | 35.5 (no refs, no pill) to 60.2 (two refs) |

The Claude-in-Chrome panel took 22 minutes and 113 actions for the same
task (`jev-traces/2026-09-19-chatgpt-angry-dog/trace.md`). Use the panel to
record a trace for a flow nobody has scripted yet; use Jev to run it.

## Keyframe runs: stalls, stale images, old tabs (2026-09-29)

Learned on the LAST_FETCH keyframes (scripts in `asset-studio/design/character-exploration/`):

1. **Stalled reply.** ChatGPT sometimes accepts the prompt and never starts: no Stop button, no "Thinking", nothing after the user bubble. A reload does not fix it (the server has no reply). "Edit message" on the last prompt, then "Send" with the same text, restarts it. `genwatch.py <tab>` does this: 12 s wait for a start, up to 2 resubmits, exit 3 = still stalled, resend in a new chat. Run it after every send, new chat or same-chat edit.
2. **Stale images in a reused tab.** A tab can still show images from older chats, so a saver started with an empty snapshot saves an old picture. Take `imgwait.py snap <tab> <file>` right after the send, then `imgwait.py wait`. Check the saved file's md5 against earlier outputs.
3. **Old ChatGPT tabs.** `closeold.py` before each new chat closes every ChatGPT tab except those a saver is still waiting on. It reads the saver list with `ps -eo args ww`; plain `ps` cuts lines at 80 columns when piped, hid the tab id, and killed a running generation.
4. **Late images.** Images can land after the saver times out. Read the chat again and save the last `Generated image`.
5. **Edit results are labelled differently.** A new picture is `Generated image N`, an edit is `Edited image`. `imgwait.py` and `genwatch.py` accept both. `genwatch.py` detects a new picture by comparing image addresses, never counts (older pictures lazy-load and raise a count). Alive signals are only the visible Stop button, a "Creating image" line and reply text still growing; after a reply has started it waits 120 s of silence before resubmitting (the Stop button can vanish during a long render), before any start it waits 10 s. Unlabelled images are not a signal: the image editor leaves unlabelled copies on screen.
6. **Upload cap.** After many uploads ChatGPT stops attaching files with no visible error until you look for it: the page then says "You've reached the limit for file attachments. Try again <time>". The runner's attach step reports "0 of N attachment thumbnails appeared". `cdpattach.py` now exits 2 and prints the message. Wait for the time shown or use a no-reference prompt.
7. **Fewer references.** A 7-image, long prompt stalled twice in a row; the same shot with 4 to 5 images and a shorter prompt generated first time.

## Failure modes already hit

| symptom | cause | fix |
| --- | --- | --- |
| stuck in `wait_until`, image visible in the browser | old selector looked inside an assistant turn | runner now keys on the `Generated image` alt text |
| `run.log` empty during the run | Python block-buffered stdout through the pipe | `sys.stdout.reconfigure(line_buffering=True)` is in the runner |
| `pkill -f "python3 jev_run.py ..."` killed the calling shell too | the shell's own command line matched | kill by pid, or `pkill -f` from a pattern that cannot appear in your own command |
| reference shows as text in Read | `.jfif` extension | copy to `.jpg` |
| effort pill does nothing on click | Radix trigger listens for pointerdown | runner dispatches pointerdown for any `aria-haspopup` element |
| Left arrow ignored inside the menu | focus was on the menu, not the slider | the key step has `"focus": "[role=\"menu\"] [role=\"slider\"]"` |
| Send verify near 0.60 | ChatGPT shows a generating state with little text | acceptable; the next step confirms the image |
| click lands on the wrong element after the root changes (dialog opened, scope switched); verify scores identical on every retry | `data-jev-idx` tags from an earlier collection survived outside the new root, and `querySelector` returned the stale one first | the collector now strips every tag before re-tagging |
| a dialog's Close button ignores click() | React handler acts on pointer events | click sends pointerdown, mousedown, pointerup, mouseup, then click |
| composer missing from Jev's list in a chat with several images | 35-element cap reached before the form | image playbooks collect inside `form` |
| step 1 `none_of_these 0.98` for the pill on a fresh tab | pill hydrates after the fixed wait ended | `ready_when` on pill text, element-count settle, one re-look |
| step 4 sees 0 elements after Escape | tab hidden, closed menu still mounted and taken as root | closed menus ignored; `empty` line in the log shows the root diagnosis |
| `could not focus '[role="menu"] [role="slider"]'` | menu closed again before the key step, or slider not rendered yet | focus polls 3 s, then reopens the last-clicked menu once |
| reset script leaves the pill at Medium | ArrowRight sent before the slider existed | poll for the slider, verify the label, 3 attempts, hard fail |

## Files

- source of truth: `~/agent-editor/tools/skills/jev-suite/jev/`; discovery paths are symlinks. Edit the resolved repo source, not an old `jev-browser/skill/` mirror.
- runner: `${JEV_HOME:-$HOME/agent-editor/tools/skills/jev-suite/jev-engine}/jev_run.py`.
- playbooks: `$JEV_HOME/playbooks/chatgpt-image-*.json` and `chatgpt-open-chat.json`; check the actual installed filenames before a run.
- effort reset before a chain: locate the existing `reset-effort-high.py` in the trace/workspace if needed; do not assume a historical PC path exists.
- chain scripts and logs: `jev-traces/2026-09-19-jev-chain-clean/`, `-chain-stab1/`, `-chain-stab2/`, `-chain-stab3/`, hidden-tab verify runs in `-ready-when-verify/`
- runs and prompts: `${JEV_TRACES:-$HOME/jev-traces}/`.
- verified outputs: `2026-09-19-jev-chatgpt-fire`, `-starlight-fighter`, `-lightburst-fighter`, `-girl` (girl was saved by hand before the selector fix), `-ant`, `-ant-armor`, `-kaiju`, the chain folders above
