# WSL bootstrap for Agent Editor: first-run setup design

Researched 2026-11-09. Labels: **[doc]** stated by the linked vendor page, **[observed]** read-only command run on desktop-fpco25a (Windows 10 Home 19045.6466, WSL 2.5.9, Ubuntu 24.04.3, Claude Code 2.1.322, codex-cli 0.167.0), **[inference]** my reasoning, not tested. Nothing in this design was run end to end on a clean PC.

## 0. Recommendation: the first-run flow

The Inno Setup installer only copies the app (per-user, no admin). All WSL work happens in a first-run wizard inside the editor, re-runnable as "Repair setup". Every step is check-then-act, so resume and repair are the same code path as first run.

| # | Step | What the user sees | Automated? |
|---|---|---|---|
| S1 | Preflight, no wsl.exe call yet: Windows build >= 19045, x64, free disk >= 6 GB, WSL policy key, hypervisor state | Checklist with green/red rows, about 2 s | Yes |
| S2 | Detect WSL and distros (registry first, then `wsl.exe --version`, `wsl.exe -l -v`) | "WSL: not installed / installed 2.x / too old" | Yes |
| S3 | If WSL is missing or < 2.4.4: run `wsl.exe --install --no-distribution` (or `wsl.exe --update`) elevated | One Windows UAC prompt. Text before it: "Windows will ask for administrator permission once." | One click + UAC |
| S4 | If the Virtual Machine Platform feature was just enabled: reboot | "Restart needed. Setup continues by itself after you sign in." Buttons: Restart now / Later | User must restart |
| S5 | Choose environment. Default: create a dedicated distro `AgentEditor`. If a WSL2 Ubuntu 22.04+ exists, a second option "Use my existing Ubuntu-24.04" is offered | One radio choice, default preselected | One click |
| S6 | Download the unmodified Ubuntu 24.04 WSL image (371 MB) from releases.ubuntu.com, verify SHA256, `wsl --install --from-file ... --name AgentEditor --no-launch` | Progress bar with MB and speed | Yes |
| S7 | Provision as root: create the Linux user, write `/etc/wsl.conf`, apt install tmux git curl jq python3 ca-certificates | Step list with live log behind a "Details" toggle | Yes |
| S8 | As the user: install Claude Code (vendor script), optionally Codex (checkbox), then our payload | Same step list. Text: "Downloaded from Anthropic / OpenAI, not bundled." | Yes |
| S9 | Sign in. The wizard opens a terminal panel running `claude auth login`, then `codex login` if selected | The vendor's own prompt and the browser. Fallback text: "Browser did not open? Press c to copy the link." | User must sign in |
| S10 | Verify: `claude auth status` exit 0, `codex login status` exit 0, `tmux -V`, payload version | "Ready" page, or the failed row with a Retry button and a "Copy diagnostics" button | Yes |

What cannot be automated, to state in the UI: the UAC approval (S3), the restart on PCs that never had Virtual Machine Platform (S4), turning on virtualization in BIOS/UEFI, a corporate policy that disables WSL, and the two vendor sign-ins (S9), which need a paid Claude plan or API key.

Best case (WSL present, fast link): about 5 to 8 minutes and zero prompts before sign-in. Worst normal case (no WSL): one UAC prompt, one restart, about 15 to 20 minutes. Both figures are [inference], see section 3.

## 1. Installing and detecting WSL

Facts:
- F1.1 `wsl --install` needs Windows 10 2004 (build 19041)+ or Windows 11, and Microsoft's instructions are "open PowerShell in administrator mode ... then restart your machine" [doc] https://learn.microsoft.com/en-us/windows/wsl/install
- F1.2 From a non-elevated shell it prints "The requested operation requires elevation" and raises a UAC prompt, which can open behind other windows. A WSL maintainer confirmed this is normal https://github.com/microsoft/WSL/discussions/11896 . A standard user needs admin credentials at that prompt.
- F1.3 The restart is needed when the Virtual Machine Platform optional feature gets enabled. If the feature is already on, installing or updating the WSL package needs no restart [inference from F1.1 and the transcripts in the discussion above]. Podman Desktop and Docker Desktop docs both say "restart after enabling WSL" https://podman-desktop.io/docs/installation/windows-install
- F1.4 Flags [doc + observed in `wsl --help` 2.5.9]: `--no-distribution` (only the components), `--no-launch`/`-n`, `--web-download` (skip the Microsoft Store, use this when the Store is blocked or the install hangs at 0.0%), `--from-file <path>`, `--name <name>`, `--location <dir>`, `--vhd-size`, `--version`. `--from-file` and the `.wsl` format need WSL 2.4.4+ https://learn.microsoft.com/en-us/windows/wsl/build-custom-distro https://learn.microsoft.com/en-us/windows/wsl/basic-commands
- F1.5 WSL ships as a Store package and as an MSI on GitHub (`wsl.<ver>.x64.msi`, arm64 too). Latest is 3.0.5, 3 Nov 2026 https://github.com/microsoft/WSL/releases . The MSI fails with 1603 when the optional component is missing and tells the user to run `wsl.exe --install --no-distribution` https://github.com/microsoft/WSL/issues/10527 . So `wsl --install --no-distribution` is the single command to use. Do not ship the MSI.
- F1.6 Windows Home runs WSL2 [observed: this PC is `EditionID=Core`]. Podman's docs say the same: any edition for WSL2, Pro/Enterprise only for Hyper-V.
- F1.7 On a PC without WSL, `wsl.exe` is a stub. It prints "Windows Subsystem for Linux is not installed..." and waits at "Press any key to install". Rancher Desktop's installer broke on it (exit status 1) and Cursor produced install popups by calling it in the background https://github.com/rancher-sandbox/rancher-desktop/issues/7975 https://forum.cursor.com/t/cursor-3-19-13-windows-11-repeatedly-invokes-wsl-exe-in-the-background-triggering-install-update-wsl-popups-on-machines-without-wsl-installed/171030 . Rule: detect with the registry and file system first, and always spawn wsl.exe with stdin closed and a timeout.
- F1.8 wsl.exe management output is UTF-16LE without BOM [observed: `20 00 20 00 4e 00 41 00`]. Setting `WSL_UTF8=1` in the environment gives UTF-8 [observed]. Messages are localized, so match exit codes and registry values, never English text.

Detection table (all usable without elevation [observed] unless marked):

| State | Check | Result that means "yes" |
|---|---|---|
| WSL package present | `Test-Path "$env:ProgramFiles\WSL\wsl.exe"`, key `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Lxss\MSI` | both true here. Heuristic, confirm with the next row |
| WSL version | `wsl.exe --version` | exit 0, first line `WSL version: 2.5.9.0`. Inbox-only WSL does not know `--version` [doc, wsl-config page] |
| Feature enabled | `Get-CimInstance Win32_OptionalFeature` for `VirtualMachinePlatform` | `InstallState=1` |
| Distros and WSL1/2 | `HKCU\Software\Microsoft\Windows\CurrentVersion\Lxss\{guid}`: `DistributionName`, `Version` (1 or 2), `BasePath`; or `wsl.exe -l -v` | `Version=2`. Locale-proof |
| No distro | `wsl.exe -l -q` | empty list. Exit code in this state not verified |
| Named distro missing | `wsl.exe -d Name -- true` | exit 255, `Wsl/Service/WSL_E_DISTRO_NOT_FOUND` |
| Distro starts | `wsl.exe -d Name -u root -- true` | exit 0 |
| Virtualization off | `(Get-CimInstance Win32_ComputerSystem).HypervisorPresent` | `True` = fine. Only if `False`, read `Win32_Processor.VirtualizationFirmwareEnabled`. That field reads `False` on this PC while WSL2 is running, so it is wrong once the hypervisor is up |
| Virtualization off, at runtime | distro start fails | `0x80370102` / `HCS_E_HYPERV_NOT_INSTALLED` [doc] https://learn.microsoft.com/en-us/windows/wsl/troubleshooting |
| Old kernel | distro start fails | `0x800701bc`, fix `wsl --update` [doc, same page] |
| Policy block | key `HKLM\SOFTWARE\Policies\Microsoft\Windows\WSL`, value `AllowWSL=0` | setting names are [doc] https://learn.microsoft.com/en-us/windows/wsl/intune . The exact registry path and the user-facing error were not verified |
| ARM64 | `$env:PROCESSOR_ARCHITECTURE` / `PROCESSOR_ARCHITEW6432` | `ARM64`. An x64 process on ARM64 sees a different System32 [doc, troubleshooting]. Recommend: mark ARM64 unsupported for the beta |

Windows 10 notes: 22H2 (19045) is the floor we should enforce, same as Docker Desktop https://docs.docker.com/desktop/setup/install/windows-install/ . Mirrored networking, `dnsTunneling` and `autoProxy` are Windows 11 22H2+ only [doc] https://learn.microsoft.com/en-us/windows/wsl/wsl-config , so proxy and VPN problems are harder on Windows 10. systemd works on Windows 10 with Store WSL [observed: PID 1 is systemd here] although the doc page still says `[boot]` is Windows 11 only.

## 2. Dedicated distro or the user's existing Ubuntu

| | (a) existing default distro | (b) dedicated `AgentEditor` distro |
|---|---|---|
| Download | none | 371 MB (`ubuntu-24.04.5-wsl-amd64.wsl`) https://releases.ubuntu.com/noble/ |
| Disk | packages only | about 1.5 to 2.5 GB after provisioning [inference] |
| Time | 1 to 3 min | plus 2 to 6 min for download and import [inference] |
| Known base | no: any distro, any version, user-modified | yes: one Ubuntu version, our wsl.conf |
| Uninstall | must remove files one by one | `wsl --unregister AgentEditor` removes everything |
| Risk to user's setup | we run apt and edit dotfiles in their environment | none |
| Projects, git credentials, SSH keys, existing agent logins | already there | not there. Windows-side projects are at `/mnt/c`. Projects inside another distro are only reachable over the slow cross-distro path. Second sign-in needed |

Supporting facts:
- F2.1 Licensing: Canonical allows redistribution "only where there has been no modification". A modified build needs Canonical's approval, or the trademarks removed and the binaries recompiled https://canonical.com/legal/intellectual-property-policy . A pre-provisioned Ubuntu tarball with tmux and our scripts is a modified build. So: download the unmodified image from Canonical at first run and provision locally. Do not ship our own Ubuntu rootfs.
- F2.2 Default user without the prompt: Ubuntu's image has `[oobe] command = /usr/lib/wsl/wsl-setup`, `defaultUid = 1000` [observed in `/etc/wsl-distribution.conf`], and the OOBE runs "the first time the user opens an interactive shell" [doc]. Install with `--no-launch`, then run `wsl -d AgentEditor -u root -- bash provision.sh` (root needs no password [observed]) which creates uid 1000, writes `[user] default=<name>` and `[boot] systemd=true` to `/etc/wsl.conf`, then `wsl --terminate AgentEditor`. `wsl --manage <distro> --set-default-user` also exists [observed]. That a non-interactive root command skips the OOBE is [inference] and is test T1 below.
- F2.3 Cloud-init alternative: Ubuntu WSL 22.04+ reads `%USERPROFILE%\.cloud-init\<InstanceName>.user-data` on first boot, and the instance must be installed with `--no-launch` first https://ubuntu.com/wsl/docs/latest/howto/cloud-init/ . It works, but it puts a file in the user's profile and is harder to observe than our own script. Keep it as the fallback if T1 fails.
- F2.4 Distros are registered per Windows user (HKCU) [observed], default store `%LocalAppData%\wsl` [doc]. An installer elevated under a different admin account would create the distro for the wrong user.

Recommendation: **(b) dedicated distro as the default**, with (a) as an explicit opt-in shown only when a WSL2 Ubuntu 22.04+ or Debian 12+ is found. Reason: a public beta needs one known base and a clean uninstall, and it must not break a stranger's Linux environment. The provisioning script is the same for both, so (a) costs little extra code. For users on (b) who need Git credentials, document Git Credential Manager from Windows.

Open option: a pre-provisioned image built on Debian (no Canonical trademark terms) would cut S6 to S8 to one download. Not checked against Debian's trademark policy.

## 3. Non-interactive provisioning

- P1 apt, as root: `DEBIAN_FRONTEND=noninteractive apt-get update && apt-get install -y --no-install-recommends tmux git curl ca-certificates jq python3 unzip`. Ubuntu 24.04 gives tmux 3.4 [observed].
- P2 Node.js: neither CLI needs it any more. Claude Code's npm package "downloads a native binary that doesn't use your Node.js at runtime" https://code.claude.com/docs/en/setup , and Codex has a standalone installer. Install Node only if our own scripts need it. If so, use the NodeSource apt repo (`https://deb.nodesource.com/setup_22.x`, reachable today, amd64 and arm64, this PC runs 22.x from it [observed]): system-wide, on PATH for non-interactive `wsl -- cmd`, updated by apt. nvm is per-user and only on PATH after shell init, which breaks commands the editor spawns. Ubuntu's own `nodejs` package is too old.
- P3 Claude Code, as the user: `curl -fsSL https://claude.ai/install.sh | bash`. Installs `~/.local/bin/claude` as a symlink into `~/.local/share/claude/versions/`, updates itself in the background, keeps about 3 versions [doc]. One version is 342 MB [observed]. Requirements: Ubuntu 20.04+, 4 GB RAM, x64 or ARM64. The npm route needs Node 22+ and is the weaker choice. Make sure `~/.local/bin` is on PATH for our spawned commands.
- P4 Codex, as the user: `curl -fsSL https://chatgpt.com/codex/install.sh | sh` [doc] https://learn.chatgpt.com/docs/codex/cli . The script needs curl or wget and checks a SHA256 file [observed in the script]. Alternative `npm install -g @openai/codex`, which needs Node and a user-writable npm prefix. `codex update` exists [observed].
- P5 Licences. Codex is Apache-2.0 https://github.com/openai/codex , so fetching it is fine. Claude Code: Anthropic's page says preinstalling or running Claude Code in a product requires agreeing to the Commercial Terms, the binary "must not be modified", no built-in sign-in method may be removed, each end user signs in with their own credentials, and no reselling. The name may be used in plain text only https://code.claude.com/docs/en/legal-and-compliance . Running Anthropic's installer on the user's PC with their click fits this [inference]. The owner should accept the Commercial Terms and read that section before launch.
- P6 Time on a typical PC [inference, not measured]: WSL components 1 to 3 min, Ubuntu image 1 to 5 min at 50 to 10 Mbit/s plus about 1 min import, apt 1 to 2 min, Claude 1 to 5 min, Codex under 1 min. Total 5 to 10 min on a fast link, 15 to 20 with a restart or a slow link.

## 4. Logins

- L1 Claude: `claude auth login` (flags `--console`, `--sso`, `--email`) opens the browser. If it does not open, "press c to copy the login URL", and paste the code at `Paste code here if prompted` https://code.claude.com/docs/en/authentication . API key alternative: `ANTHROPIC_API_KEY`. Needs Pro, Max, Team, Enterprise or Console. The free plan has no Claude Code access.
- L2 Claude detection: `claude auth status` prints JSON and "exits with code 0 if logged in, 1 if not" https://code.claude.com/docs/en/cli-reference . Observed: exit 0, fields `loggedIn`, `authMethod`, `loginExpiresAt`, `subscriptionType`, plus email and org. Use the exit code and `loggedIn` only, and do not log the rest.
- L3 Rule from Anthropic: third-party developers may not offer Claude.ai login in their own application or "collect, store, or intermediate Claude.ai credentials or session tokens — sign-in to a Claude account must complete through Anthropic's own flow" (legal page above). So the wizard shows a real terminal running the vendor command. No custom OAuth window, and never read `~/.claude/.credentials.json` or `~/.codex/auth.json`.
- L4 Codex: `codex login` (browser, callback `localhost:1455`), `codex login --device-auth` (beta, must first be enabled in ChatGPT security settings or by the workspace admin), `printenv OPENAI_API_KEY | codex login --with-api-key` https://learn.chatgpt.com/docs/auth . Detection: `codex login status` printed `Logged in using ChatGPT`, exit 0 [observed]. The logged-out exit code is not documented and not verified.
- L5 From WSL the browser opens on Windows through interop, and the Codex callback depends on WSL localhost forwarding (default `true`). Both work on this PC, but with a VPN or mirrored mode they are the likely failure point [inference]. The wizard text must always show the copy-link path.

## 5. Failure modes

| # | Failure | Detect | Wizard action |
|---|---|---|---|
| R1 | No internet or proxy | HTTPS HEAD to releases.ubuntu.com, claude.ai, chatgpt.com from Windows, then `curl -sI` inside the distro | Say which side fails. Windows 11: suggest `autoProxy`. Windows 10: field for `HTTPS_PROXY`, exported for the provision run only |
| R2 | apt mirror failure | apt exit code | Retry 3 times with backoff, then run `apt-get update` again. Keep the log |
| R3 | DNS broken inside WSL | `getent hosts archive.ubuntu.com` fails while Windows resolves | Windows 11 22H2+: `dnsTunneling=true` is the documented fix. Windows 10: Microsoft's resolv.conf workaround. Show it, do not edit `.wslconfig` silently, it is global to all the user's distros |
| R4 | VPN | R1 or R3 pattern with a VPN adapter present | Same as R3. AnyConnect and some OpenVPN builds are listed incompatible [doc, troubleshooting] |
| R5 | Antivirus or EDR blocks | spawn error or timeout on wsl.exe, or curl TLS errors from interception | Report the exact command and code, offer "Copy diagnostics". No bypass |
| R6 | Disk space | free space on the `%LocalAppData%` drive < 6 GB before S6. `No space left` in apt output | Stop before download. The VHDX grows and does not shrink by itself |
| R7 | Kernel or WSL too old | `0x800701bc`, or `wsl --version` < 2.4.4 | `wsl --update` (add `--web-download` if the Store is blocked). An update can itself ask for a restart: 2.7.3 users saw MSI exit 1641 https://github.com/microsoft/WSL/discussions/40318 |
| R8 | Restart mid-setup | state file `%LOCALAPPDATA%\AgentEditor\setup-state.json` plus an `HKCU\...\RunOnce` entry that starts the editor with `--resume-setup` | After sign-in the wizard reruns S1 onward. Finished steps pass their check in seconds |
| R9 | User cancels UAC | elevated process fails to start (ShellExecute error 1223) | Stay on S3 with "Permission was not given" and the manual command to copy. Editor still opens, WSL features disabled |
| R10 | Virtualization off in BIOS | `0x80370102` or `HypervisorPresent=False` after the restart | Link to Microsoft's "Enable virtualization on Windows" page. Cannot be automated |
| R11 | WSL disabled by policy | policy key, or wsl.exe error after install | "Your organization has disabled WSL." Stop |
| R12 | Store blocked | `wsl --install` hangs at 0.0% or errors | Retry with `--web-download` [doc] |

## 6. Comparable products

- C1 Docker Desktop: needs WSL 2.1.5+, lists enabling WSL2 as a prerequisite the user does with `wsl --install` from an elevated terminal, per-user install needs no admin, keeps its own `docker-desktop` distro under `%LocalAppData%\Docker\wsl` https://docs.docker.com/desktop/features/wsl/ https://docs.docker.com/desktop/setup/install/windows-install/
- C2 Rancher Desktop: WSL "must be installed prior to running the Rancher Desktop installer". Creates `rancher-desktop` and `rancher-desktop-data`, which stay behind on uninstall https://docs.rancherdesktop.io/getting-started/installation/
- C3 Podman Desktop: the user enables WSL by hand (`wsl --update`, `wsl --install --no-distribution`, restart). The in-app onboarding then installs Podman and creates the machine distro. Podman's own tutorial says its installer stopped installing WSL https://podman-desktop.io/docs/installation/windows-install https://github.com/containers/podman/blob/main/docs/tutorials/podman-for-windows.md
- C4 VS Code Remote-WSL and Cursor: both require WSL and a distro already present and only install their server into it (`~/.vscode-server`, `~/.cursor-server`) on first connect, matched to the client build https://code.visualstudio.com/docs/remote/wsl . Cursor's evidence is forum threads only.
- C5 Warp: native Windows build since 2025, WSL is one shell choice, not a requirement https://docs.warp.dev/changelog/2026/
- C6 **Claude Code runs natively on Windows without WSL**: `irm https://claude.ai/install.ps1 | iex` or `winget install Anthropic.ClaudeCode`, no admin, Git for Windows optional. Only sandboxing needs WSL2 https://code.claude.com/docs/en/setup . **Codex also runs natively on Windows** and OpenAI recommends the native sandbox by default, WSL when the workflow is Linux-based https://learn.chatgpt.com/docs/windows/windows-sandbox . So neither agent CLI makes WSL a hard requirement. Our requirement comes from tmux and our shell scripts.

Pattern: all three container tools own a dedicated distro, and none of them installs WSL silently. Doing S3 from inside the app with one UAC prompt goes further than they do. It is feasible but it is the least-travelled step, so it needs the most testing.

## 7. Where the setup lives

Recommend the **first-run wizard inside the editor** (extension webview plus a Node step runner), also exposed as the command "Repair setup".
- D1 Distros are per Windows user (F2.4). An elevated installer can run as a different account. The editor always runs as the real user and elevates only the one `wsl --install` command.
- D2 The steps need network, take minutes and fail in recoverable ways. Inno Setup has no good retry, log or resume UI, and a failed step there reads as "install failed".
- D3 Sign-in needs a terminal and a browser, which the editor already has.
- D4 The same runner serves repair, the weekly payload update (section 8) and a status page. A separate bootstrapper exe would be a second program to sign and update for no gain.
- D5 The editor must open and edit Windows files even if every WSL step fails.

Inno Setup's part: per-user install, no admin, no WSL calls, launch the editor at the end.

## 8. Updating the WSL side

- U1 Ship the payload inside the app as one `payload-<version>.tgz` with a `manifest.json` (version, sha256). A tar keeps LF endings and exec bits. Files copied from NTFS lose both.
- U2 On every editor start: `wsl -d <distro> -- cat ~/.local/share/agent-editor/current/VERSION`. If it differs from the app version, in either direction, install the app's payload. A rollback of the app then rolls the payload back too.
- U3 Install: extract to `~/.local/share/agent-editor/versions/<version>.tmp`, verify, rename to `<version>`, then switch the `current` symlink with `ln -sfn` and `mv -T`. This is the layout Claude Code's own installer uses (P3). Files are never overwritten in place, so a running script is not changed mid-read.
- U4 Pipe the tar through stdin (`wsl -d X -- tar -xzf - -C <dir>` from Node `spawn`) so it also works when the user disabled `/mnt/c` automount. `wsl --import` documents `-` for stdin. Binary stdin for arbitrary commands is [inference], test T3.
- U5 Guard with `flock` so two editor windows do not install at once. Keep the previous version directory for one release, delete older ones.
- U6 Do not kill tmux sessions on update. New sessions use `current`, and running agents keep working. Use our own tmux socket and config (`tmux -L agent-editor -f <current>/tmux.conf`) so the user's `~/.tmux.conf` is never edited.
- U7 Never overwrite user config. Dotfile edits go in one marked block (`# >>> agent-editor >>>`) that is replaced as a whole.
- U8 Root-level changes (new apt package) get their own integer "provision level" in `/etc/agent-editor/level`. The root step runs only when the level rises. The payload update itself needs no network and no root.
- U9 Claude Code and Codex update themselves. Do not pin or update them from the editor.

## 9. Open risks and tests to run before beta

- T1 Does `wsl -d AgentEditor -u root -- cmd` on a fresh `--no-launch` Ubuntu skip the OOBE prompt, and does the first interactive shell stay quiet once uid 1000 exists? If not, use cloud-init (F2.3).
- T2 Clean Windows 11 Home and Windows 10 22H2 VMs with no WSL: the exact sequence UAC, feature enable, restart, RunOnce resume. Exit codes of `wsl --install --no-distribution` (success, restart needed, UAC cancelled) are not documented.
- T3 Binary tar over wsl.exe stdin from Node.
- T4 `wsl -l -q` exit code with zero distros, and `codex login status` exit code when logged out.
- T5 The policy registry path and the error text on a managed PC.
- T6 Standard (non-admin) Windows user: UAC asks for another account's password. Confirm the components install machine-wide and the distro still lands under the real user.
- R13 Windows 10 left support in October 2025. WSL still installs there, but the Windows 11 networking fixes do not exist on it.
- R14 The Ubuntu point-release file name changes (24.04.4 to 24.04.5 in Sept 2026). Resolve the name from `SHA256SUMS` at runtime, do not hard-code the URL.
- R15 WSL 3.x is new (3.0.5). All local observations are from 2.5.9.
- R16 The Claude Code product terms (P5, L3) are a legal reading by an engineer. Have the owner confirm with Anthropic before public launch.
- R17 ARM64 PCs: unsupported in this design.
- R18 RAM: WSL2 takes up to 50% of host memory by default [doc]. An 8 GB PC running the editor plus several agents will be tight.
