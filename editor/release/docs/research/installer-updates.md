# Installer and weekly updates for Agent Editor

Research for Caesar v1.0, 2026-11-09. Read-only: nothing was built, installed or launched.
Path shorthand: `V/` = `/home/demch/agent-editor/build/work/vscodium`, `VS/` = `V/vscode` (vscode 1.143.1 with VSCodium 1.143.17232 patches applied), `AE/` = `/mnt/c/Users/demch/OneDrive/Desktop/agent-editor`.
Statements marked (inference) are my reasoning, not something a source states.

## Recommendation

Use what is already compiled into the app: VS Code's Windows update service as patched by VSCodium. It reads one static `latest.json` from a public GitHub repo, downloads the Inno Setup user installer from GitHub Releases, checks its sha256, installs it in the background and swaps it in on the next restart. No server, no updater code of ours, no cost. Each weekly release becomes: build as today, run Inno Setup's `ISCC.exe` (already in `VS/node_modules/innosetup/bin/`) over the staged folder, upload the exe, commit `latest.json` and one patch-notes markdown file. Patch notes need about 10 changed lines in two files so the built-in Release Notes editor loads our markdown after every update and from the gear menu. Ship the beta unsigned with a one-time "More info > Run anyway" instruction, and move to Azure Artifact Signing ($9.99/month, individuals in the US or Canada only) once the beta has real users. Keep VSCodium's release-age cooldown (set to 24-48 h) as the staged rollout: Erik runs with 0 h, everyone else gets a release only after it has survived that window.

## 1. Update mechanism

**How the built-in service works (as patched by VSCodium, which is what our binary contains)**

- F1 Enabled only if `product.updateUrl` and `product.commit` exist (`VS/src/vs/platform/update/electron-main/abstractUpdateService.ts:203`). Today `AE/build/config.json` removes `updateUrl`, and our patch sets `update.mode` to `none` (`AE/source-build/patches/91-remove-features.patch:79`). Both must be reversed.
- F2 Feed URL: `${updateUrl}/${quality}/${platform}/${arch}/${target}/latest.json` (`abstractUpdateService.ts:34-40`). For us: `<updateUrl>/stable/win32/x64/user/latest.json`. `target` is `user` or `system` and is written into `product.json` by the installer build (`VS/build/gulpfile.vscode.win32.ts:82`). Without `target` the service treats the install as a zip and only opens the download URL in a browser (`VS/src/vs/platform/update/electron-main/win32UpdateType.ts:13-20`, `updateService.win32.ts:283-286, 391-396`).
- F3 JSON fields required: `url`, `version`, `productVersion` (`abstractUpdateService.ts:683`). Optional and used: `sha256hash`, `timestamp`. Live example: https://raw.githubusercontent.com/VSCodium/versions/refs/heads/master/stable/win32/x64/user/latest.json returns `url` (GitHub Releases exe), `name`, `version` (40-hex id), `productVersion` `1.143.17232.0`, `hash` (sha1), `timestamp` (ms), `sha256hash`.
- F4 "Newer" is decided by version number, not commit: `semver.compareBuild(current, fetched) >= 0` means up to date, after stripping a 4th component (`abstractUpdateService.ts:689-704, 778-784`). Microsoft's original compares commits through a server API; VSCodium's `V/patches/11-update-use-github-release.patch` replaced that with the static JSON.
- F5 Cooldown: `update.minReleaseAge` (hours, default 120) hides a release younger than that, using `timestamp`; 0 disables it (`abstractUpdateService.ts:706-729`, `VS/src/vs/platform/update/common/update.config.contribution.ts:66-71`, from `V/patches/12-update-add-cooldown.patch`). It also applies to a manual "Check for Updates".
- F6 Schedule: first check 30 s after start, then hourly (`abstractUpdateService.ts:328-336, 446-456`). `update.mode`: `default` (periodic), `start` (once per start), `manual`, `none` (`update.config.contribution.ts:19-31`). Checks are skipped on metered connections (`abstractUpdateService.ts:472`).
- F7 Download and verify: the exe is fetched to `%TEMP%\<applicationName>-<quality>-<target>-<arch>\<NameShort>-<quality>-<version>.exe`, then `checksum(downloadPath, update.sha256hash)` if the field is present (`updateService.win32.ts:64-66, 306-337, 403-408`). **There is no Authenticode check anywhere in the update path; an unsigned installer updates fine.** Integrity rests on sha256 plus HTTPS to GitHub. The cached exe is reused if a file with the same `version` id exists (`:297-300`), so `version` must be unique per release.
- F8 Apply: with `update.enableWindowsBackgroundUpdates` (default true) and target `user`, it spawns the installer `/verysilent /update=<flag> /nocloseapplications /mergetasks=runcode,!desktopicon,!quicklaunchicon` (`updateService.win32.ts:348-354, 469-492`). Inno extracts into `{app}\_`, creates mutex `<win32MutexName>-ready`, and when the app quits calls `tools\inno_updater.exe` to swap files and relaunch (`VS/build/win32/code.iss:1367-1370, 1661-1667, 1842-1866`). The app polls that mutex and then shows "Restart to Update" (`updateService.win32.ts:508-516`).
- F9 Updates are disabled when a user install runs as Administrator (`updateService.win32.ts:138-142`).

**How VSCodium serves it**

- F10 `updateUrl` = `https://raw.githubusercontent.com/VSCodium/versions/refs/heads/master` (`V/prepare_vscode.sh:53-61`). Binaries are assets of a GitHub release; `V/update_version.sh` clones the versions repo, writes `stable/win32/x64/{system,user,archive,msi}/latest.json` and pushes (`update_version.sh:57-95, 116-138, 155-168, 200-212`). `V/release.sh` creates the release and uploads each asset with `.sha1` and `.sha256`.
- F11 raw.githubusercontent.com answers with `cache-control: max-age=300` (measured with curl 2026-11-09), so a changed `latest.json` reaches clients within about 5 minutes.

**Can we reuse it exactly: yes.** One public repo is enough (inference from F2, F3: `updateUrl` is only a base URL and `url` is absolute, so the JSON, the notes and the releases can live in the same repo; VSCodium's two-repo split is a choice).

**What our pipeline must produce each release**

- A1 `AgentEditorUserSetup-x64-<version>.exe` as a release asset (tag = version).
- A2 `stable/win32/x64/user/latest.json` with: `url` (asset URL), `name` (version), `version` (unique id; VSCodium uses `sha1(version)`, `V/version.sh:5`), `productVersion` (`<version>.0`, `update_version.sh:97-114`), `timestamp` (`Date.now()`), `sha256hash`. `update_version.sh` itself is not reusable as-is (it needs their env and four targets); 15 lines of Python in `package.py` do the same.
- A3 `notes/<version>.md` (section 4).
- A4 In the installed `product.json`: `updateUrl`, `target: "user"`, `quality: "stable"` (present), `commit` (present), our own `win32x64UserAppId`, optional `downloadUrl` and `releaseNotesUrl`.

## 2. Installer

- F12 The user installer is one `ISCC.exe` run of `VS/build/win32/code.iss` with about 25 `/d` definitions; the gulp task `vscode-win32-x64-user-setup` only assembles them (`VS/build/gulpfile.vscode.win32.ts:28-59, 61-137`). Inputs: `SourceDir` (any app folder), `RepoDir` (for `resources\win32\inno-*.bmp`, `code.ico`, `build\win32\i18n`, licence file), a `product.json` copy with `target` set, `AppId`, names, mutex, version. Output `VSCodeSetup.exe`, lzma solid (`code.iss:17-20`). User target installs to `{userpf}\<win32DirName>` without elevation (`code.iss:47-49`).
- F13 `ISCC.exe` is already on disk: `VS/node_modules/innosetup/bin/ISCC.exe`. It is a Windows program, so WSL can start it directly the way `package.py` already starts `rcedit.exe`; no Wine needed (inference, not run).
- F14 The installer needs `tools\inno_updater.exe` in the source folder (`code.iss:109, 1864`). VSCodium's zip leaves `tools` out (`V/build/windows/prepare_assets.sh:10`; the staged app has no `tools` folder). VSCodium ships its own fork, `VSCodium/inno-updater` v0.26.1 (`V/build/windows/install_inno_update.sh:4-13`); the gulp task also copies `vcruntime140.dll` (`gulpfile.vscode.win32.ts:149-154`).
- F15 `code.iss` carries Microsoft's publisher name and URLs; VSCodium rewrites them with two `sed` lines (`V/prepare_vscode.sh:287-288`). `AE/source-build/tools/prepare-local.sh` does not run `prepare_vscode.sh`, so we need the same two replacements.
- F16 **The staged `product.json` still carries VSCodium's installer ids** (`win32x64UserAppId {{2E1F05D1-...}`, read from `~/agent-editor/build/stage-source/resources/app/product.json`; set at `V/prepare_vscode.sh:112-117`). Inno keys installs on `AppId` (`code.iss:8`), so an installer built with these would be treated as VSCodium's own install on a PC that has VSCodium (inference). Generate our own GUIDs once and never change them.
- F17 Exe name: `code.iss` uses `ExeBasename = product.nameShort` (`gulpfile.vscode.win32.ts:92`), which would be `Agent Editor.exe`; our staged exe is `AgentEditor.exe`. Pass `ExeBasename=AgentEditor` ourselves.

**Simplest path from today's flow (recommended)**: keep the swap build. Add one step to `AE/build/package.py` after staging: fetch `inno_updater.exe`, write the product copy with `target=user`, run `ISCC.exe` with the definitions from `gulpfile.vscode.win32.ts:84-114`, rename the output, compute sha256, write `latest.json`. Publish with `gh release upload` and one `git push`. Erik's own PC then installs through the same exe (install folder becomes `%LOCALAPPDATA%\Programs\Agent Editor`; today's is `...\AgentEditor`).

**GitHub Actions instead**: possible. `AE/source-build/.github/workflows/build.yml` already runs VSCodium's `build.sh` on `windows-2022`; adding `build/windows/package.sh` + `prepare_assets.sh` yields the exe (VSCodium's own chain: `V/.github/workflows/publish-stable-windows.yml:45-219`). Time measured from VSCodium's runs: about 31 min for an unsigned x64 build (`AE/source-build/docs/research/pipeline.md`). Cost: free on a public repo; on a private repo the Free plan includes $12/month and Windows 2-core costs $0.010/min, so about $0.35 per build and roughly 35 builds/month free (https://docs.github.com/en/billing/concepts/product-billing/github-actions; the older "2x multiplier" wording in `pipeline.md` is superseded). It loses for now on upkeep: `package.py`'s work (built-in extensions, renderer scripts, checksums) would have to move into CI, and three extension sources live in other repos.

**Version scheme**

- F18 Constraints: `major.minor.patch` only (F4); the first digit of the patch must stay the Microsoft patch number because VSCodium trims the extension-facing `vscode.version` with `/^([0-9]+\.[0-9]+\.[0-5]).*$/` (`V/patches/10-version-add-release.patch`, line 25) and `V/get_repo.sh:47` enforces `^[0-9]+\.[0-9]+\.[0-5][0-9]+$`. VSCodium appends a 4-digit `day_of_year*24 + hour` (`get_repo.sh:30-36`), e.g. `1.143.1` + `7232`.
- D1 Use the same shape with our own build time: `<MS tag><4-digit time patch>` written into the staged `package.json` (the app version comes from there; staged value today is `1.143.17232`). Weekly builds on one base then always increase. It wraps on 1 January if the base tag has not changed since December; in that case bump the base first or the January build is "older" (inference from the formula).
- F19 `product.commit` in VSCodium builds is `sha1(release version)`, not a git commit (`V/version.sh:5`; `echo 1.143.17232 | sha1sum` equals the staged commit `c072cf64...`). Keeping it unchanged keeps VSCodium's remote server matching (decision D4 in `AE/source-build/PROJECT.md`); the server URL is a baked literal in `product.json` (`serverDownloadUrlTemplate ... 1.143.17232`), so changing only `package.json` version does not touch it. The update JSON's `version` id is separate and must be unique per release (F7).

## 3. Alternatives

| Option | Verdict | Why |
| --- | --- | --- |
| O1 Built-in service + Inno + static JSON | **Pick** | Already in the binary, proven by VSCodium (53,139 downloads of the 1.143.17232 user setup), zero servers, about 60 lines of pipeline code |
| O2 Squirrel.Windows / electron-updater | Lose | Needs electron-builder/Forge packaging that VS Code does not use, and replaces the update service; electron-builder marks its Squirrel target deprecated (https://www.electron.build/docs/squirrel-windows/) |
| O3 Velopack | Lose now | Real gain is delta updates (ours are a full ~165 MB exe weekly), but it means our own installer, our own update code in the main process and conflicts with VSCodium's update patches each release |
| O4 WinGet | Later, as an extra channel | Free, but `winget upgrade` is user-run, not automatic, and every release is a manifest PR to microsoft/winget-pkgs. VSCodium does it as a last job (`publish-stable-windows.yml:222-245`) |
| O5 MSIX / Microsoft Store | Lose now | Store registration is free for individuals since 2025-09 and Store-signed MSIX shows no SmartScreen warning (https://blogs.windows.com/windowsdeveloper/2025/09/10/free-developer-registration-for-individual-developers-on-microsoft-store/), but VS Code as MSIX is unproven (VSCodium's appx build is commented out, `prepare_assets.sh:7`), weekly certification, and the EXE route in the Store requires a CA-signed installer |
| O6 Own updater extension (download + run installer) | Lose | Re-implements F6-F8 without background apply or restart handoff; more code than enabling what exists |

## 4. Patch notes in the app

**What exists**

- F20 After start, `ProductContribution` opens the Release Notes editor only if `update.showReleaseNotes` is on, `product.releaseNotesUrl` is set, and the major or minor number changed (`VS/src/vs/workbench/contrib/update/browser/update.ts:160-162, 186-212`). A weekly patch-level bump never triggers it.
- F21 The editor fetches `https://code.visualstudio.com/raw/v<major>_<minor>.md`, hardcoded, and requires the text to start with `# ` (`VS/src/vs/workbench/contrib/update/browser/releaseNotesEditor.ts:254-262, 320-327`). On failure the caller falls back to opening `releaseNotesUrl` in the browser (`update.ts:62-72`). Unpatched, users would see Microsoft's 1.143 notes.
- F22 Command `update.showCurrentReleaseNotes` ("Show Release Notes") is registered only when `releaseNotesUrl` exists and sits in the Help menu (`update.contribution.ts:45-62`); our menu bar is hidden.
- F23 While an update is pending, the gear menu gets a badge and "Restart to Update"; "Show Update Release Notes" appears only for major/minor updates (`update.ts:332-354`). A title-bar update indicator with a "Release Notes" button exists too (`update.titleBar`, `updateTooltip.ts:121-126`).

**Least code for our own notes (about 10 lines, one new patch)**

- N1 `product.json`: set `releaseNotesUrl` to the notes folder of the public repo (enables F22 and the browser fallback).
- N2 `releaseNotesEditor.ts:255-262`: build the URL from the full version, `<updateUrl>/notes/<version>.md` (3 lines). The editor already renders markdown with images over https.
- N3 `update.ts:194`: replace `isMajorMinorUpdate(...)` with "stored version differs from current" (1 line), so notes open once after every update. First install shows nothing because `lastVersion` is empty.
- N4 `update.ts:353`: drop `MAJOR_MINOR_UPDATE_AVAILABLE` from the `when`, so "Show Update Release Notes" shows next to "Restart to Update" for every weekly build (1 line).
- N5 Gear menu "What's New": one `MenuRegistry.appendMenuItem(MenuId.GlobalActivity, { command: { id: 'update.showCurrentReleaseNotes', ... } })` in `contrib/agentEditor/browser/agentEditor.contribution.ts`, same pattern as the Voice Library item.
- Weekly work: write `notes/<version>.md` starting with `# Agent Editor <version>`.

## 5. Code signing and SmartScreen

- F24 Unsigned: "Windows protected your PC", user must click More info > Run anyway; enterprise policy can block it. Reputation is per file hash and restarts at zero for every unsigned release (https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation, updated 2026-08).
- F25 Signed with any certificate: still a warning at first, with the publisher name shown; reputation then attaches to the certificate and can carry to new releases. "EV certificates no longer bypass SmartScreen" (same page). So paying for EV buys nothing here.
- F26 Windows 11 Smart App Control "will block execution of unsigned files unless the file has a positive reputation", for all executables, not only downloads (same page). On PCs with it enforced an unsigned beta may not run at all.
- F27 (inference) The in-app updater should not hit the SmartScreen prompt each week: the exe is written by the app's own process (no browser download mark) and started with `spawn` (F7, F8). The prompt then applies to the first manual download only. Not tested; F26 still applies.
- Options and prices:

| Option | Price | Who qualifies | Note |
| --- | --- | --- | --- |
| S1 Unsigned | $0 | anyone | F24, F26 |
| S2 Azure Artifact Signing (ex Trusted Signing) | from $9.99/month (MS page above); third-party pages say 5,000 signatures included, paid subscription required | Organizations in US, Canada, EU, UK, AU, NZ, JP, KR, SG, CH, NO, IL; **individuals only in US or Canada**, validated against the Azure billing account and a government ID, 1-20 business days (https://learn.microsoft.com/en-us/azure/artifact-signing/quickstart) | Works from CI or a local `signtool`; certificate shows Erik's legal name |
| S3 OV certificate | commonly $200-400/year (not re-priced in this research) | individuals and companies | Key on a hardware token or cloud HSM; same SmartScreen behaviour as S2 |
| S4 EV certificate | higher than OV | registered businesses | No SmartScreen advantage any more (F25) |
| S5 SignPath Foundation | free | open-source only: OSI licence, public repo, no proprietary parts by the maintainer, builds verifiable from the repo (https://signpath.org/terms.html) | Publisher shown is "SignPath Foundation". Our private repo and local build do not qualify today |
| S6 Certum Open Source cert | about EUR 25-49 (card vs cloud), validity capped at 459 days (https://shop.certum.eu/open-source-code-signing.html) | individuals with an open-source project | Subject reads "Open Source Developer, <name>" |

- D2 Beta: ship S1 with the SHA-256 and the two clicks documented on the download page. Start S2 identity validation in parallel if Erik's billing address is in the US or Canada (unknown to me); it can take weeks and is the cheapest route that makes reputation carry between weekly builds. Sign `AgentEditor.exe`, `inno_updater.exe` and the setup exe (ISCC has a `SignTool` hook, `code.iss:43-45`).

## 6. Hosting

- F28 GitHub Releases: each asset under 2 GiB, up to 1000 assets per release, "no limit on the total size of a release, nor bandwidth usage" (https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases). Our installer will be about 165 MB (VSCodium's user setup is 164.4 MB; its zip is 231.4 MB).
- F29 The release repo must be public: private release assets need authentication, and raw.githubusercontent.com serves only public repos anonymously. The source repo can stay private (already noted in `pipeline.md`).
- F30 Fallback: Cloudflare R2 free tier is 10 GB storage, 1M writes and 10M reads a month, no egress fee (third-party summaries; official page https://developers.cloudflare.com/r2/pricing not opened). 10 GB holds about 60 installers. Switching later is one changed base URL in `latest.json`; `updateUrl` itself is baked into installed apps, so pick a URL we control long-term (a custom domain redirecting to GitHub would allow moving hosts; plain raw.githubusercontent.com does not).

## 7. Rollback and safety

- F31 The updater only moves forward (F4). Pulling a bad release: revert `latest.json` to the previous entry (5 min cache, F11) and delete the release asset. Users who already installed it stay on it until a higher version exists, so the real fix is to rebuild the last good source under a new, higher version.
- D3 Staged rollout without a server: ship with `update.minReleaseAge` default 24-48 h (VSCodium's is 120 h, F5). Erik and volunteer testers set it to 0 and get the build at once; if it is bad, revert `latest.json` inside the window and no default user ever downloads it. A second ring by `quality` is possible (F2) but needs a second build, so not now.
- F32 User data survives: the installer only writes the app folder and deletes `resources\app\{out,extensions,node_modules,...}` there (`code.iss:69-76`); built-in extensions are replaced, which is intended. Settings (`%APPDATA%\Agent Editor`) and user extensions (`%USERPROFILE%\.agent-editor\extensions`) are outside it. `package.py`'s `seed_user_data()` writes three settings into the user's file; for public users those belong in product defaults (the source patch), not in an install step.
- F33 Keep previous installers on Releases for manual downgrade; Inno installs over a newer version without a version check that I found (inference, `code.iss` not read in full).
- F34 The update can only be applied when the app can quit; `/nocloseapplications` plus the ready-mutex handoff means running agents are not killed mid-session, the swap happens at the next restart (F8).

## Open risks

- R1 Nothing here was run. First test must be a throwaway: build two installers with different versions, install the older, point `updateUrl` at a test repo, watch `update#` lines in the main log.
- R2 `AppId` collision with VSCodium until we set our own GUIDs (F16).
- R3 Weekly builds share one `product.commit` (F19). Works on Erik's PC today with repeated installs, untested through the updater; caches keyed by commit could go stale (inference).
- R4 Why VSCodium forks `inno-updater` was not verified (the fork exists, the diff was not readable). Use their binary, not Microsoft's, to match their `code.iss` behaviour.
- R5 Smart App Control and corporate SmartScreen policies can block an unsigned beta outright (F26); F27 is untested.
- R6 `updateUrl` is permanent for every installed copy. Choosing raw.githubusercontent.com ties us to that repo name and branch forever.
- R7 `code.iss` registers about 150 file associations (task `associatewithfiles`, checked by default) and offers "add to PATH"; decide whether a beta of an agent tool should claim file types.
- R8 Year wrap in the time-based patch number (D1).
- R9 Local builds are not reproducible and come from one PC; if that PC is compromised every user gets the build. CI (section 2) is the later answer and also the precondition for SignPath.
- R10 Price and eligibility facts for S3, S6 and R2 come from search summaries, not opened vendor pages.
