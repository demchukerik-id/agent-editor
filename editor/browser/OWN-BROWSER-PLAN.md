# Our own browser with working Google sign-in: architecture and plan (2026-11-17)

## The answer

Yes, but only if our browser is a real, full browser program, not a web view inside the editor.

- Google refuses sign-in from browsers that "are embedded in a different application", are automated, or have
  JavaScript off (Google Account Help, GOOGLE-SIGNIN.md G3). Our built-in browser is Electron web views inside the
  editor process: that is the embedded case, and it was refused. Removing our own faults (T44) was required honesty,
  but it does not change what the engine is. No setting or header turns an Electron view into a full browser.
- Browsers Google accepts today are full Chromium (or Firefox/Safari) browser programs: Chrome, Edge, Brave, Vivaldi,
  Opera. Brave and Vivaldi are companies that took Chromium's open source and made their own browser. That is the
  class we must be in. CEF and WebView2 are embedded engines; Google names CEF and Microsoft documents WebView2 as
  blocked, so they are not a way around it.
- Nobody can promise "never blocked": Google can change its checks. A full browser with its own honest name, no
  automation on the user's tabs and current security updates is the strongest position there is.

## Architecture (recommended)

The user's browsing runs in our own Chromium-based browser process. The editor shows it in the browser page and
talks to it only through channels a browser offers every user. Agents keep their own built-in Electron tabs.

| Part | What it is | Why |
|---|---|---|
| A1 Browser engine | An unbranded open-source Chromium build that we ship inside Agent Editor (stage 1), later our own Chromium build named Agent Browser (stage 2) | A full browser: the class Google accepts. Not Google Chrome, not Erik's Chrome profiles |
| A2 Profiles | Its own user-data folder inside Agent Editor's data; one Chromium profile per account (Default, Eren, NICARE, Erik...); Google sign-in happens in it like in any browser | Separate from his installed Chrome; nothing copied from Chrome |
| A3 Shown inside the page | The window helper we already built and proved (T41/T42): the browser window sits exactly over the page, follows moves, hides for menus and page switches, keyboard works | The same docking that made typing, overlays and profile switching work |
| A4 Editor link | Our own browser extension, installed in that profile, talking to the editor through native messaging (a normal extension API): tab list, "send this page to an agent", account name and picture after sign-in | A real browser feature, not remote control. No debugger, no page script injection from the editor |
| A5 Agents | Unchanged: agents use the built-in Electron tabs in the Agents account (lite mode, sleep, bridge) | Automation stays away from the user's signed-in browser |
| A6 Updates | We ship Chromium security releases ourselves (stage 1: replace the build; stage 2: our build pipeline) | Google requires an up-to-date browser, and it is a security duty |

How it works for Erik: he opens the browser page; the editor starts Agent Browser (or shows its window if it
runs), docked in the page. He signs in to Google on accounts.google.com himself, in a real browser, so the normal
sign-in works. The editor's account card lists the profiles; choosing one shows that profile's window. Leaving the
page hides the window; closing the editor hands nothing to anyone and leaves the profiles on disk for next time.

What stage 1 cannot do: change Chromium's own tab row, address bar and menus (they look like Chromium, not like our
top panel). Stage 2 (our own build) is where our name, our top panel and our new-tab page go into the browser itself.

## Options compared

| Option | Google sign-in | Ours | Cost |
|---|---|---|---|
| O1 Built-in Electron views (today) | Refused (embedded) | Fully | none |
| O2 Stage 1: ship open-source Chromium, docked, our extension | Expected to work (full browser); proof test P0 first | Engine stock, profiles/link/docking ours | 1-2 weeks |
| O3 Stage 2: our own Chromium build "Agent Browser" | Same class as Brave/Vivaldi | Fully, own UI | Months; a Chromium build needs about 100 GB disk and 32 GB RAM per build, so a build machine, not this PC |
| O4 CEF "Chrome style" drawn inside the editor | Unproven; CEF's maintainer expects Google to block it | Mostly | 3-6 weeks, risk of ending blocked |
| O5 Real Google Chrome docked (Chrome mode, built) | Works (it is Chrome) | Not ours: his Chrome, its UI | done |

Decision: O2 now, O3 later only if O2's look is not enough. O4 is a gamble against Google's written policy.

## Plan

| Step | Work | Proof before moving on |
|---|---|---|
| P0 | Download one official open-source Chromium build, start it with a new empty profile folder, Erik signs in to Google himself, opens Gmail and Drive, restarts it, still signed in | Signed in after restart. If refused: stop, O2 is dead, report |
| P1 | Same Chromium docked in the test editor's page by our helper; Erik signs in again there | Same result docked as undocked |
| P2 | Ship Chromium in the Agent Editor package; editor starts it with our profile folder, one window per profile; setting "Agent Browser" next to Built-in and Chrome | Starts, docks, switches profiles, gives windows back on close |
| P3 | Our extension + native messaging host: tab list and "send page to agent" in the editor, account name and picture read by the extension after sign-in | Works with no debugger attached and no editor script in pages |
| P4 | Update path: check Chromium releases, replace the build, keep profiles | A newer build starts on old profiles |
| P5 (later, optional) | Our own Chromium build with our name and UI, on a build machine | Same P0 sign-in proof on our build |

## Status (2026-11-17)

| Step | State | Evidence |
|---|---|---|
| P0 | Done | Chromium 160.0.8169.0 snapshot, fresh profile: Erik signed in to Google himself; account page and Gmail open (shot read) |
| P1-P2 | Done, installed in the working editor | Setting `agentEditor.browser.humanBrowser = chromium`; docked New Tab page signed in (Erik's screenshot). Chromium is not in the package: `tools/chromium-install.ps1` puts it in `%LOCALAPPDATA%\AgentBrowser\chromium\<version>`, profiles in `...\AgentBrowser\User Data` |
| P3 | Done | `companion/`: extension "Agent Editor Link" + `LinkHost.exe` registered for Chromium; a page sent from Chromium arrived (`agent-browser sent`) |
| P4 | Done | Scheduled task "Agent Browser update" registered (weekly + at logon); prune keeps the newest 2 versions |
| P5 | Open | Own branded build (our name and top bar) needs a build machine |

How it behaves: the page opens the last chosen profile ("Open Browser Profile..." in the palette switches; one window per profile).
Chromium's own minimize, maximize and tab-strip drag are undone; a new browser window it opens itself (profile menu, Ctrl+N)
joins the page; its small popups hide with it. The Agent Sessions icon shows the agents' page and hides the browser; the
Browser icon brings it back with its tabs. Closing the last window closes the page's tab; the next start restores the last
session when Chromium was not running. Patch 98 is regenerated with `~/agent-editor/build/regen98.sh` (base files in
`~/agent-editor/build/base98`, taken before patch 98 is applied; refresh them when an earlier patch changes).

## Updates

- Updates run as the per-user task "Agent Browser update" (`tools/chromium-update-task.ps1`): weekly and 10 minutes after logon it runs `chromium-install.ps1 -Update` (install, then prune, one process; skips the download when the newest revision is already installed or the last check is under 6 days old) (keeps the newest 2 version folders, never one that is running). Log: `%LOCALAPPDATA%\AgentBrowser\update.log`.
- The snapshots come from the Chromium project's bucket (`chromium-browser-snapshots`) and are builds of arbitrary trunk revisions, not Chrome's stable branch. The project offers them "on a best-effort basis" and recommends them for checking fixes, not everyday use. They get new security fixes as soon as they land on trunk, but also new unfinished features and regressions that stable Chrome has not shipped yet, so expect more crashes than Chrome Stable. Source: https://www.chromium.org/getting-involved/download-chromium/
- A better official source: Chrome for Testing (https://googlechromelabs.github.io/chrome-for-testing/) publishes Stable-channel Windows x64 zips (`chrome-win64.zip`) with a JSON API, from Google's own servers. Caveat: these are Chrome-branded builds, not the open-source Chromium build, and are meant for testing. Whether that fits "our own open-source Chromium" is a product decision for Erik; no switch made. There is no official stable open-source Chromium Windows binary.
