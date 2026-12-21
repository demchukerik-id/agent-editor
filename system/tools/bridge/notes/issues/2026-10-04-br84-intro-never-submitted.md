# /br84 intro message typed but never reaches the model

Status: fixed 2026-10-04, patch-notes #19
Reported: 2026-10-04 07:42 PDT by pane %1 (claude)

## Symptom

In pane %1, once, right after the connect line:

```
[browser-bridge /br84 → %1] connected
[browser-bridge /br84 → %1] error: reply text never changed from baseline (2 chars) after 240.2s — prompt did not reach the model (stale chat? rate-limit? input not accepted?)
```

## Where seen

Pane %1, 2026-10-04 ~07:38-07:42 PDT. Pane %1 sent nothing itself. The send was the automatic connect intro.

## Evidence

Panel tab 1635170980 (/br84, agent=fedbot). The last three dispatches to it all failed the same way, each one the auto intro from a different pane:

```
START id=b769e644c07ed9b7 from=%22 ... DONE ok=True  (reply 2 chars, suspicious)
START id=8ea0d1c27c81d6fc from=%18 ... DONE ok=False (155 chars = error text)
START id=848a6a0d4d90945c from=%18 ... DONE ok=False
START id=d54ad3b0d4a79d2b from=%1  ... DONE ok=False
```

Daemon trace for d54ad3b0d4a79d2b (/tmp/cdp.log line ~20518):

```
dispatch: using chat iframe https://claude.ai/cic/task/cse_01KSCEYnrNLCJkdJsUee6hzx inside panel tab 1635170980
pre-send: baseline reply len = 2, count = 4, editor empty = True
typed 141 chars, composer holds 141 chars
iter#1..#2841: len=2 differs=False final=True  (240 s, nothing changed)
```

So text lands in the composer but submit never fires, or the chat refuses it. Baseline reply len 2 suggests the chat's last reply was already broken (the earlier ok=True with 2 chars).

bridge-doctor: 0 failures, 1 warning (no relay override points at %1). browser-bridge list: /br84 1635170980, /br85 1635171152. CDP json shows one side panel: sidepanel.html?tabId=1635170980. /tmp/bridge.log shows steady 401s on /poll?mode=tab and mode=control and one 401 on POST /tabs + /panels/discovered alongside 200s (a profile with a stale token, likely unrelated).

## Expected behavior

The intro is submitted and the model replies, or the daemon detects an unsent composer and reports that specifically instead of waiting 240 s.

## Related

- notes/issues/2026-09-18-dispatch-never-reaches-model.md (fixed for daemon path)
- patch-notes #14 (`keys Enter` deleted the text)

## Resolution

The intro WAS submitted and the panel answered `ok` every time. The watch loop
compared the last assistant turn's text against the pre-send baseline, which
was also `ok` from the previous intro, so an identical reply read as no
reply and the 240 s wedge detector fired. Fixed by counting assistant turns
from the pre-send snapshot and treating a new turn as a change.

