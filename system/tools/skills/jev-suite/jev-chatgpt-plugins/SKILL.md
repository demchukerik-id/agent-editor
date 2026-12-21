---
name: jev-chatgpt-plugins
description: Disable every plugin in MMH's ChatGPT workspace (OpenAI Admin Console > Plugins > Public tab) that is not on the approved keep list, with Jev, one plugin per run. Use when Erik asks to disable unapproved ChatGPT plugins, clean up the ChatGPT plugin list, re-run the plugin cleanup after OpenAI adds new public plugins, or check which ChatGPT plugins are still enabled.
---

# jev-chatgpt-plugins

The ChatGPT workspace (MyMagicHealer, admin account ops@mymagichealer.com, shown as
"MMH - OPS Leadership") enables every public plugin by default, and OpenAI adds new ones
all the time. Felippe asked on 2026-10-07 to disable everything not on the approved list.
"Manage access" (a workspace-wide switch) is greyed out for ops@: "Only workspace owners
can manage publishing access". So plugins are disabled one by one.

## Where

- Page: `https://admin.openai.com/workspace/4499c307-0bba-4b92-b088-973307267b15/plugins?scope=GLOBAL&workspace=mymagichealer`
- Browser: the bridge Chrome, profile `erik@mymagichealer.com` (Profile 5), already signed in
  to the admin console as ops@. Open it with the desktop "Bridge Profiles" shortcut if it is closed.
- Keep list: `keep.txt` in this folder. Source is the MCPs & Connectors tab of
  `2026_IT_SoftwareStack` (sheet `1KeCfMGxFicWK2rIJn2CDOOjFXn9t9WLoKwPjVccFjhE`). Erik, 2026-10-09:
  keep every app on that tab, including the ones only ticked for Claude. Disable the rest.
- Never touch the **MyMagicHealer** tab (custom MMH plugins: FedEx Reporting, Canada Post Reporting).

## Run

```bash
python3 ~/agent-editor/tools/skills/jev-suite/jev-engine/scripts/chatgpt-plugins-batch.py                 # dry run: list + plan.json
python3 ~/agent-editor/tools/skills/jev-suite/jev-engine/scripts/chatgpt-plugins-batch.py --run --limit 1 # test on one
python3 ~/agent-editor/tools/skills/jev-suite/jev-engine/scripts/chatgpt-plugins-batch.py --run           # all
python3 ~/agent-editor/tools/skills/jev-suite/jev-engine/scripts/chatgpt-plugins-batch.py --run --only "WPVibe"
```

Start a long batch with `nohup ... --run > batch-<time>.out 2>&1 &` from `~/jev-runs/chatgpt-plugins/`.
Output goes to `~/jev-runs/chatgpt-plugins/<date-time>/`: `round-NNN.json` per round, one log per
plugin, `results.tsv`. About 22 s per plugin.

How the batch works (2026-10-09):
- **Rounds, not a full list.** The catalog has 1500+ public plugins. With all of them loaded the page
  is too slow to read (CDP evaluate > 30 s). Each round reads the first 2 pages of the list filtered
  to Availability = Enabled (`&status=enabled` in the URL), disables every non-keep plugin there, and
  starts over. Done when a round finds nothing left to disable.
- **Background window.** Both playbooks are `own_window`: the runs reuse one jev Chrome window that
  is never activated. Never `--attach` to the admin tab in Erik's work window: when he switched tabs
  the runner called `Page.bringToFront` and pulled the window over his work.
- **Skips (Erik: "if this happens then we can just skip it").** OpenAI blocks some plugins in two ways:
  "Could not update plugin availability." (Firecrawl), or the confirm dialog stuck on "Loading app
  configuration..." with Disable greyed out (Vercel, Klaviyo, SharePoint, Outlook Calendar, GitHub).
  Both are marked SKIP with no retry and written to `~/jev-runs/chatgpt-plugins/refused.txt`, which
  later runs read so they don't spend a run on them again. Report this list to Erik at the end.
- **Stopping it:** `kill $(pgrep -f "[c]hatgpt-plugins-batch")`. A plain `pkill -f chatgpt-plugins-batch`
  inside a longer command matches its own shell and kills it.

## Playbooks (in `~/agent-editor/tools/skills/jev-suite/jev-engine/playbooks/`)

| Playbook | Does |
|---|---|
| `chatgpt-plugins-list` | Read-only. Loads the whole Public list and writes every plugin's name + enabled/disabled (`chatgpt-plugins.extract.js`). |
| `chatgpt-plugin-disable` | One plugin, `--param plugin=<exact name>`. Skips if it is already disabled. |

Both are `private: true`: Jev only sees element labels, never page text.

## The page, as the browser agent recorded it (2026-10-09, WPVibe)

1. Search box: `input[name="plugin-search"]`, label "Search plugins". Filters as you type, across the
   whole catalog, no Enter needed.
2. The Installation policy and Availability columns are grey skeletons for 1-2 s after filtering.
3. The availability dropdown is a button with visible text "Enabled", but its label is
   `Manage availability for <Name>. Currently enabled.` Match on that exact label. Matching "Enabled"
   or the name can hit "Edit installation policy for <Name>" (visible text "Available").
4. The menu has one item, `menuitem` "Disable plugin".
5. A loading dialog "<Name> configuration" ("Loading availability", only a Cancel button) shows
   first. Never click Cancel there. After about 3 s it turns into the confirm dialog.
6. Confirm dialog "Disable app in plugin?", buttons Cancel and **Disable**.
7. Saving takes 5-9 s with both buttons greyed out. Don't click again.
8. Done when the button label reads `Manage availability for <Name>. Currently disabled.` and the row
   shows Unavailable / Disabled.
9. The "x" clear button in the search box is unreliable (a stale click landed on "Add"). Clear by
   setting the value instead.
10. The list shows 30 rows at a time. The "Next page" button is screen-reader-only (sr-only) and loads more.

## History

- 2026-10-09: Flaim Fantasy and WPVibe disabled by the browser agent (recording runs). Supabase was
  found disabled by someone else in the same hour. Outlook Email was already disabled.
