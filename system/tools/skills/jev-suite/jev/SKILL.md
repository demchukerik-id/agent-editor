---
name: jev
description: "Use Jev for typed decisions in browser automation or classification. Use when Erik requests /jev, Jev browser driving, or ChatGPT image creation through Jev. Includes private-page, login, live-state and result-verification rules."
---

# jev

Jev is TypeSafe's System One model. It answers a fixed question about text and
returns a **typed value with probabilities**. It does not generate text.

Use it when you need a decision a program can branch on. Do not use it to write,
summarize, or explain — that is what you are for.

## Where Jev runs

The verified deployment is `MMH-012`, Windows with WSL Ubuntu, using the
`chrome-debug` Chrome and profile `erik@mymagichealer.com` (WSL CDP port 9334).
On another PC, discover its paths and confirm the account/profile before running.
The bot requires that host, WSL and Chrome to be running, with 1Password unlocked. A weekly job that finds one of those
missing shows Erik the Windows popup (`jev-notify`), then retries.

## Live state and completion

Before a run, check the actual host, CDP endpoint, account/profile and installed
playbook. Use `JEV_HOME` (normally `~/agent-editor/tools/skills/jev-suite/jev-engine`), `JEV_TRACES`
(normally `~/projects/mmh/jev-traces`) and `JEV_DOWNLOADS`; discover Windows paths with the
bridge's `scripts/_winenv.sh`, not a copied username. Tab/context IDs change
when Chrome restarts. Dated examples below are evidence of past runs only.

Use the runner's bounded DOM checks or download events to wait for a result.
Do not add an unbounded poll loop or infer completion after a fixed sleep.
After any uncertain submit, inspect the existing page/result before retrying.
For a download, inspect the file contents and expected account/IDs/counts.
For a write, read the stored result back. Report the evidence and any omissions.

## Setup on this machine

- Key: `~/.config/api-keys/typesafe.env`, exported with
  `source ~/.config/api-keys/load.sh typesafe` (sets `TYPESAFE_API_KEY`).
- Endpoint: `POST https://api.typesafe.ai/v1/systemone`, `Authorization: Bearer $TYPESAFE_API_KEY`.
- Model: `jev-1.13.0` (alias `jev-latest`).
- Browser: the chrome-debug Chrome, CDP at `<default-route gateway>:9334`. That is
  the only Chrome reachable from WSL. Erik's everyday profile is not.
- Check it works before blaming your prompt:

```bash
source ~/.config/api-keys/load.sh typesafe
curl -s https://api.typesafe.ai/v1/systemone \
  -H "Authorization: Bearer $TYPESAFE_API_KEY" -H "Content-Type: application/json" \
  -d '{"model":"jev-1.13.0","state":"The cart is empty and checkout is greyed out.",
       "questions":{"blocked":{"type":"noul","instructions":"The user cannot buy anything right now"}}}'
```

## Driving a browser

`scripts/jev_browse.py` is the working loop. Run it from the skill directory.

```bash
source ~/.config/api-keys/load.sh typesafe
python3 scripts/jev_browse.py \
  --url https://dota2protracker.com/ \
  --goal "open the hero page for Phantom Lancer" \
  --steps 4 --act
```

Dry run without `--act`: it prints the decision and stops before clicking.
Always dry run first on a site you have not driven before.

Each step it:
1. waits for `document.readyState === "complete"`,
2. collects visible interactive elements (`a[href]`, `button`, `input`, `select`,
   `textarea`, `[role=button]`, `[role=link]`, `[onclick]`), tagging each with
   `data-jev-idx`,
3. sends title, page text, and the numbered labels as `state`,
4. asks one `choice` (`click_<i>` per element, plus `scroll_down` and `done`) and
   one `noul` ("goal already satisfied") in a single request,
5. clicks the winner, waits 2.5 s, repeats. Stops on `done` or `goal_complete > 0.8`.

It imports the bridge's stdlib CDP client from `$BRIDGE_REPO/daemon/cdp.py`,
defaulting to `~/agent-editor/tools/bridge`. No playwright, no pip installs. If the
bridge is missing or stale the script exits naming the path it looked in.

**Element labels are the whole game.** Jev sees only the label string you build.
If the goal says "top story" and your labels carry no rank, it will match on
something else that looks relevant. Put the discriminating fact in the label.

## The three question types

| Type | Returns | Use for |
| --- | --- | --- |
| `choice` | one key from `criteria`, plus `confidence` | which element, which route, which category |
| `noul` | a probability 0-1 | is this done, is this safe, does this hold |
| `score` | a number on a rubric you supply as an ordered list | how severe, how relevant, how urgent |

Ask several in one request. They are answered independently and billed as one call.

```json
{"model":"jev-1.13.0",
 "state": {"goal":"...","url":"...","page_text":"...","clickable_elements":["[0] a: Login"]},
 "questions":{
   "next_action":{"type":"choice","instructions":"Pick the best next action",
                  "criteria":{"click_0":"a: Login","done":"goal already met"}},
   "goal_complete":{"type":"noul","instructions":"The page already satisfies the goal"}}}
```

Response: `answers.<id>.choice | .noul | .score`, plus `.probabilities` and, for
choice and score, `.confidence`.

**Read the probabilities, not just the pick.** A choice at 0.34 against a runner-up
at 0.31 is a coin flip — scroll, re-collect, or ask Erik. A pick at 1.000 is safe
to act on.

## What Jev cannot do

- **No images.** Text only. It never sees a screenshot. Canvas apps, icon-only
  toolbars and image-labelled buttons are invisible to it.
- **No free text.** It picks from your options. It can choose the search box; it
  cannot tell you what to type. Supply the string yourself or use an LLM for that
  half, as `chatgpt_send.py` in `jev-browser/` does.
- **32k tokens of `state`** per request. Truncate page text (the script caps at
  6000 chars) and cap the element list (40).

## Private pages

Everything you put in `state` goes to TypeSafe's servers. Page text from a logged-in
Gmail, bank, CRM or internal dashboard means sender names, subject lines and
record contents leave the machine.

Do not run the loop against a private page unless Erik says so in that session. The
permission classifier will stop you, and it is right to. Say what you were about to
send and let him decide. Public sites need no ceremony.

## ChatGPT image creation (playbook, verified)

Erik asks for an image made or edited in ChatGPT: run the playbook, do not
rebuild it. One turn from request to dispatch: read the references, write
`prompt.txt`, launch `jev_run.py <playbook>` in the background, watch
`run.log`. Covered and verified (15 runs, three chains, 2026-09-19): with
or without references, several references, the thinking-effort pill,
opening an existing chat by title, chaining runs, recovery playbooks.
Two rules: the run's tab must be visible (another active tab in that
Chrome hides it and menus stop closing), and never assume a tab id (Erik
closes tabs; take the id from the run's own `tab <id>` line). Full
procedure, playbook table, DOM facts, prompt rules, gates, timings and
every failure hit so far: `references/chatgpt-image-creation.md`. The dated
log of what broke in real runs and what fixed it:
`references/patch-notes.md` — read it before a run with three or more
reference images, or when a prompt fails to land in the composer.

## Login rule: the Windows popup

**Erik's rule (2026-09-30): any Jev run that needs him to log in, or to unlock 1Password,
must send him the Windows popup. Never fail silently.**

- It is a Windows notification, "Jev needs you", with one button, **Open 1Password**, which
  opens the 1Password app so he can unlock it. Sent by `jev-notify`
  (`jev-engine/scripts/jev-notify`, linked at `~/.local/bin/jev-notify`).
- `jev_run.py` does it for every playbook: when a run STOPs and the page is a sign-in page
  (or the STOP mentions 1Password), it sends the popup, at most once per 10 minutes per site.
  New playbooks get this for free. Do not add per-playbook code for it.
- **The bot that asked sees the unlock and carries on by itself.** After the popup, the runner
  waits (up to `JEV_LOGIN_WAIT`, 15 min by default): for a 1Password stop it polls
  `op-unlocked`, for a sign-in page it waits until the page is no longer a login page. Then it
  repeats the same step. Nobody has to re-run it.
- **Any agent or script can check 1Password**: `op-unlocked` prints `unlocked` or `locked`
  (exit 0 or 1), and `op-unlocked --wait 600` waits for the unlock. It reads a hidden
  1Password extension page, never vault text. While 1Password is locked, that check makes the
  1Password app show its "trying to unlock the browser extension" prompt, which is the
  prompt Erik types his password into.
- A wrapper that retries (like `fedex-weekly.py`) sets `JEV_NOTIFY_BY_CALLER=1`, so the runner
  stays quiet, and calls `jev-notify` itself with the retry time. While it waits for a
  1Password unlock it uses `op-unlocked --wait`, so it
  resumes the moment Erik unlocks.
- Never put a password or secret in the popup text. Jev still never types a password.
- Test: `jev-notify --test`. See `jev-engine/scripts/jev-notify` for the options. Also test it the way
  a timer runs it: `systemd-run --user --wait --pipe jev-notify --source test --problem hi`. A
  terminal has the Windows tools on PATH and a systemd service does not; that hid a broken popup
  on 2026-09-30. The weekly scripts log `popup <key> sent` or `FAILED` in their `runs.log`.

## Failure modes already hit

| Symptom | Cause | Fix |
| --- | --- | --- |
| `no interactive elements found` | evaluated before the page rendered | `wait_for_load` (already in the script); SPAs may need another poll on a known selector |
| `Jev HTTP 401` | key not exported | `source ~/.config/api-keys/load.sh typesafe` |
| picks a plausible wrong element | label lacks the discriminating fact | put rank, date, or position into the label string |
| `Jev HTTP 422` | a `criteria` key or `instructions` field is empty | every element needs a non-empty label; the script drops unlabelled ones |

## Verified runs

Dotabuff heroes index to Phantom Lancer: step 1 `click_31` at 1.000, step 2 `done`
at 0.98. Dota2ProTracker front page to the same hero: step 1 `click_18` at 1.000,
step 2 `done` at 0.98. Four API calls, about 3k input tokens total.

The runs above are historical measurements, not current price or latency guarantees.
