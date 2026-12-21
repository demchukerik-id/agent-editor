# Chrome profile group

Two signed-in Chrome profiles that the bridge drives, opened together from one
desktop shortcut, each with a **static window title** so they stay tellable apart in
the Windows taskbar.

```
Default     you@gmail.com     window title: you@ - bridge pfl
Profile 3   you@work.example    window title: work@ - bridge pfl
```

## Why one user-data-dir covers both

Chrome runs **one browser process per `--user-data-dir`**, and that process owns one
CDP endpoint. Both profiles live inside the isolated debug dir:

```
C:\Users\<you>\AppData\Local\chrome-debug
```

So opening both profile windows puts every tab from both accounts on the same debug
port. The bridge sees them all. No second Chrome, no second port, no extra forwarder.

These are separate from the daily browser by necessity, not by choice: Chrome refuses
`--remote-debugging-port` on the default user-data-dir. Local state (cookies, sessions,
open tabs, extensions) is separate. Anything Chrome Sync covers — **bookmarks, history,
passwords** — is shared with the real profiles, and deletions propagate both ways.

## Usage

From WSL:

```bash
bridge-profiles                      # open both profile windows
bridge-profiles --list               # show the group, labels, CDP state
bridge-profiles --only "Profile 3"   # just one
bridge-profiles --url <url>          # open at a specific page
```

From Windows, double-click the **Bridge Profiles** desktop shortcut.

Source of truth for both paths:

| File | Role |
| --- | --- |
| `scripts/bridge-profiles` | WSL launcher, profile verification, CDP check |
| `windows/bridge-profiles.cmd` | Windows launcher behind the desktop shortcut |

The `.cmd` is deployed to `C:\Users\<you>\AppData\Local\bridge\bridge-profiles.cmd`.
Copy it there after editing, the shortcut points at that path.

## Creating the desktop shortcut

Run once per machine, from WSL. Windows Desktop is often redirected to OneDrive, so ask
Windows for the real path instead of assuming `%USERPROFILE%\Desktop`.

```bash
mkdir -p "/mnt/c/Users/$USER/AppData/Local/bridge"
cp windows/bridge-profiles.cmd "/mnt/c/Users/$USER/AppData/Local/bridge/"

cd /mnt/c && powershell.exe -NoProfile -Command "
\$d = [Environment]::GetFolderPath('Desktop')
\$ws = New-Object -ComObject WScript.Shell
\$lnk = \$ws.CreateShortcut((Join-Path \$d 'Bridge Profiles.lnk'))
\$lnk.TargetPath = 'C:\Windows\System32\cmd.exe'
\$lnk.Arguments  = '/c \"C:\Users\<you>\AppData\Local\bridge\bridge-profiles.cmd\"'
\$lnk.WorkingDirectory = 'C:\Users\<you>\AppData\Local\bridge'
\$lnk.IconLocation = 'C:\Program Files\Google\Chrome\Application\chrome.exe,0'
\$lnk.Description = 'Open both bridge Chrome profiles'
\$lnk.WindowStyle = 7
\$lnk.Save()
"
```

`WindowStyle = 7` keeps the cmd window minimized so nothing flashes on screen.

To put it on the taskbar: right-click the shortcut, **Pin to taskbar**. Windows blocks
programmatic pinning, so this one click is manual.

## The static window title

This is the part that took the longest to get right, so it is worth stating exactly.

Chrome's normal window title is `<active tab> - Google Chrome`. It follows whatever tab
is in front, which is useless for telling two bridge windows apart.

**`--window-name="<text>"` fixes it.** It is the command-line form of right-click on the
tab strip → "Name window". A named window shows **only** that name in the title bar and
the taskbar, and it does not change when you switch tabs. Both launchers pass it on
every open, so it is applied fresh each time rather than stored anywhere.

Verified by enumerating every visible `Chrome_WidgetWin*` window after a launch from the
desktop shortcut:

```
work@ - bridge pfl
you@ - bridge pfl
```

### What does not work, do not retry

- **Renaming the Chrome profile does not change the window title.** The profile name
  shows on the profile button inside Chrome and nowhere else. This build does not append
  the profile name to the window title even with two profiles open, and there is no flag
  for it. Both windows read exactly `Google - Google Chrome` before `--window-name`.
- **Distinct avatars do not change the title either.** They do change the profile button
  and the taskbar icon badge, which is still worth having, but it is a different problem.

### Profile names and avatars, for the record

Set while Chrome is **closed**, in two places that must agree:

- `<profile>/Preferences` → `profile.name`, `profile.avatar_index`
- `Local State` → `profile.info_cache[<profile>].name`, `.avatar_icon`

Also set `using_gaia_name: false` and `using_default_name: false` in `Preferences`, and
`is_using_default_name: false` in `Local State`. Without those, Chrome silently rewrites
the profile name from the Google account on the next sign-in refresh, which is how these
two ended up named `Your Chrome` and `yourcompany.com`.

Current values:

| Profile | name | avatar |
| --- | --- | --- |
| `Default` | `you@ - bridge pfl` | `IDR_PROFILE_AVATAR_31` |
| `Profile 3` | `work@ - bridge pfl` | `IDR_PROFILE_AVATAR_44` |

Backups from that edit: `Preferences.bak-rename` per profile, `Local State.bak-rename`.

## Gotchas

- **A URL argument is mandatory.** With no URL, a second `chrome.exe` invocation hands
  its args to the already-running browser process and exits **without opening a window**,
  so the profile never reaches CDP. Both launchers default to `chrome://newtab/`.
- **Profiles are verified against `Local State` before launch.** Chrome silently falls
  back to `Default` when a `--profile-directory` name does not exist, which would hand an
  agent the wrong account with no warning.
- **Nothing pinned the profile before this.** Neither `bridge-ready` nor `bridge-up`
  passes `--profile-directory`, so they open whatever `profile.last_used` says. That had
  already drifted from `Profile 3` to `Default`. `bridge-profiles` always pins explicitly.
- **"Is this profile already open" cannot be answered reliably.** One browser process per
  user-data-dir, and the launcher exits, so `--profile-directory` is not reliably present
  in any surviving command line. `--list` reports it as a weak signal. CDP page targets
  are the real check. Re-running the launcher adds a new tab rather than focusing an
  existing window.
- **Force-killing Chrome triggers "Restore pages?" on next launch.** Expected after
  `Stop-Process`, harmless, dismiss once.
