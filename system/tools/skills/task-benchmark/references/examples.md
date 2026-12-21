# Where the categories came from

Two sessions were read on 2026-11-04 to find what made Erik send work back. Numbers are re-iteration prompts out of Erik's own typed prompts.

## pc-link (sync the agent setup between two PCs, plus restore and cleanup)

About 33 of 108 prompts were re-iterations (~30%). The co-testers or a restart caught about 8 more bugs.

| Category | Count | Example |
| --- | ---: | --- |
| cleanup | 5 | Test-session cleanup asked for 3-4 times. A second review found 14 more leftovers. |
| edge | 4 | Codex re-auth and fork, a relay typed into an API-key box, an edit landing mid-sync |
| report | 4 | "what is 01 / A1-A5 / d1,d2" |
| env | 3 | Tab routing and cut-off messages only on the other PC |
| persist | 3 | After a reboot, Codex chats crashed and pins were missing |
| visual | 3 | UI changes never looked at |
| perf | 3 | "1.7 s faster" was slower and merged tab columns. It was reverted. |

## VS Code features (project outlines, work groups, tabs that survive close/reopen)

About 28 of 76 prompts were re-iterations (~37%). The first feature, 2 px outlines, took 13 corrective prompts.

| Category | Count | Example |
| --- | ---: | --- |
| deploy + visual | 7 events, ~11 prompts | "Fixed and installed" while VS Code ran a cached script. "still the same" x3 |
| intent | 4 | Boxes inside panes instead of lines on the dividers. Groups built from the mockup's literal text. |
| edge | 4 | Display scaling, zoom, live divider drag, reload race |
| coverage | 2 | One pane without an outline. Erik checked pane by pane. |
| persist | 2 | Mouse codes typed into a Codex chat after reload |
| scope | 1 | An unrequested glow |
| integration | 1 | setup-restore did not know about groups |
| report | 2 | "what should i do?", "do that for me." |

## The two rules that would have saved the most rounds

1. No "done" until you have seen it yourself on the real screen after a real reload, and proven the new code is the code running (deploy + visual).
2. A test on the other PC and a restart test after the last code change (env + persist).

## Retro run: the outlines feature benchmarked as if from the start

An agent wrote the up-front checks from Erik's request, the mockup and this categories file (23 checks), then logged the 16 send-backs against them.
- 15 of 16 send-backs map to a check that existed. The honest estimate without hindsight is 12 of 16.
- The one with no check was "which team is this session in?". It led to the intent "purpose sentence" default.
- The cache check (deploy) failed 3 times and the pixel check twice. The list names the risk, but only verifying before each report prevents the repeat claim.
- Raw score −200 (16 send-backs, 3 checks never verified).
