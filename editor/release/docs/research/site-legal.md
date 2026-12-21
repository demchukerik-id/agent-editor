# Agent Editor beta: download site, release data, legal checklist

Researched 2026-11-09. "Verified" = read on the cited page or in a local file today. "Inference" = my reasoning. "Not verified" = could not confirm.

## Recommendation

- D1 Host the page on **GitHub Pages**, the installer on **GitHub Releases**, both in one public repo. Not Apps Script.
- D2 One `releases.json` in that repo feeds the updater, the in-app patch notes and the page. The page is plain static HTML that fetches it.
- D3 Do not bundle Claude Code. Bundle nothing from Microsoft's Marketplace. First-run setup downloads Claude Code and Codex from their vendors on the user's machine.
- D4 Open download, labelled beta, feedback through GitHub Issues, no telemetry, a "Copy diagnostics" command.

Why not Apps Script (details in section 1): the Google banner above the page, the `script.google.com/macros/s/.../exec` address, no link previews, and an open October 2026 report of Workspace-owned web apps returning HTTP 400 to anonymous visitors. Erik's clasp account is a Workspace account (`~/agent-editor/tools/skills/explainer-figure/SKILL.md`). For a page that asks strangers to run an unsigned `.exe`, those cost trust. GitHub Pages costs one `git push` per release, which the release script does anyway.

Migration cost if he starts on Apps Script and moves later: the HTML moves as is (about 1 hour), but the public URL changes and every link already shared, plus any URL compiled into shipped builds, points at the old page. Starting on the final URL avoids that.

## 1. Apps Script as a public download page

| # | Point | Finding | Status |
| --- | --- | --- | --- |
| F1 | URL | `https://script.google.com/macros/s/<id>/exec`. No custom domain without a proxy or an outer page that iframes it. | Verified: https://developers.google.com/apps-script/guides/web |
| F2 | Banner | Visitors outside the owner's domain see "This application was created by a Google Apps Script user" with report links, above the page. Page code cannot remove it (it is outside the iframe). It disappears only when the app is iframed into another site with `XFrameOptionsMode.ALLOWALL`, which needs that other site. | Secondary sources: https://github.com/luanpotter/apps-script-remove-warning , https://www.onescript.work/2024/08/a-complete-guide-to-deploy-gas-as-web.html |
| F3 | Mobile | The banner is wide and made pages zoom out on phones (Google issue 298287665). Current state not verified. `addMetaTag('viewport', ...)` is needed and Erik's deploy script already sets it. | https://groups.google.com/g/google-apps-script-community/c/rs-Kwi_Rof0 |
| F4 | Anonymous access | Works by design with access `ANYONE_ANONYMOUS` + execute as owner. But a Workspace admin can block it, and a 2026-10-15 forum report shows new Workspace deployments returning HTTP 400 "Unable to open file" to anonymous users with all admin settings open, no Google answer. Visitors signed into several Google accounts also hit this error. | https://discuss.google.dev/t/apps-script-web-app-execute-as-me-anyone-returns-http-400-unable-to-open-file-for-anonymous-users-owner-access-works/404934 |
| F5 | Sandbox | Page runs in a sandboxed iframe on a googleusercontent domain. Links must use `target="_top"` or `_blank` (or `<base target="_top">`). Automatic top redirects are blocked: navigation needs a user click. A download button linking to a GitHub Releases asset works with either target. | Verified: https://developers.google.com/apps-script/guides/html/restrictions |
| F6 | Hosting the file | Cannot host or stream 200 MB. UrlFetch responses cap at 50 MB and an execution at 6 min. It can only link out. | Verified: https://developers.google.com/apps-script/guides/services/quotas |
| F7 | SEO / previews | Only 4 meta names are allowed (`viewport`, `google-site-verification`, two web-app-capable). `<meta>` and favicon tags in the HTML are ignored. So no `og:` tags: a link pasted in Discord, Slack or X shows no card (inference from the allowed list). Title comes from `setTitle`. | Verified: https://developers.google.com/apps-script/reference/html/html-output |
| F8 | Live patch notes | Works: `UrlFetchApp.fetch()` of `releases.json` or the GitHub Releases API in `doGet`, cached with `CacheService` (max 6 h, 100 KB per value). Quota 20,000 fetches/day consumer, 100,000 Workspace, so a 10-minute cache uses ~144/day. Each page view still costs one script execution (1,000 simultaneous per script). | Quotas verified, cache limits from memory of the CacheService docs |
| F9 | Ownership | "Web apps deployed in one domain cease to function if their ownership changes." The page lives under his business Google account. | Verified: guides/web |

Verdict: technically workable, and fine for an internal page. For a public `.exe` download it hurts trust (F1, F2), is fragile for anonymous visitors (F4) and gives no previews (F7).

Comparison (the installer sits on GitHub Releases in every row):

| Host | Cost | Custom domain | Limits | Fit |
| --- | --- | --- | --- | --- |
| Apps Script | free | no | see above | weakest for strangers |
| **GitHub Pages** | free | yes, with HTTPS | site 1 GB, 100 GB/month soft, 10 builds/h (https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) | same repo as releases and issues, `og:` tags work, URL `<user>.github.io/agent-editor` until he buys a domain |
| Cloudflare Pages | free | yes | 25 MiB per file, so the installer still lives elsewhere (not re-verified today) | good, one more account |
| Netlify | free tier | yes | free-tier limits changed to a credit model in 2025 (not verified) | no advantage here |

GitHub Releases: each file under 2 GiB, no limit on total size or bandwidth (verified: https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases). Release assets of a private repo are not publicly downloadable, and `demchukerik-id/agent-editor` is private today (`source-build/PROJECT.md`). A public repo is needed. It can hold only the site, `releases.json` and Issues. MIT does not require publishing source.

If Erik still wants Apps Script, the minimal build:
- `Code.gs`: `doGet()` reads `releases.json` through `UrlFetchApp` with a 10-minute `CacheService` entry, passes it to a template, `setTitle`, `addMetaTag('viewport', ...)`. On fetch failure it serves the last cached copy.
- `index.html`: `<base target="_top">`, download button `href` = the `url` of the newest entry, version, size, sha256, then the notes list rendered from the same JSON.
- Manifest: `executeAs: USER_DEPLOYING`, `access: ANYONE_ANONYMOUS`. Deploy with the existing `gas-deploy.sh ... ANYONE_ANONYMOUS`. Test in a private window with no Google login before sharing (F4).

## 2. One source of truth: `releases.json`

One file committed to the public repo and served by Pages (`https://<user>.github.io/agent-editor/releases.json`). The release script appends an entry, uploads the installer to a GitHub Release with the same tag, writes the Release body from the same entry, and pushes. Three readers:

- C1 Updater: reads `channels.beta.latest`, compares with its own version, downloads `url`, checks `sha256` and `size` before running it.
- C2 In-app patch notes: renders `releases[]` (newest first), highlights entries newer than the last version the user saw.
- C3 Website: the same fetch from the same origin, so no CORS and no API rate limit.

Use the static file, not the GitHub API, for C1 and C3: the unauthenticated API allows 60 requests per hour per IP (https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api).

```json
{
  "schema": 1,
  "product": "Agent Editor",
  "channels": { "beta": { "latest": "0.3.0-beta.3", "minSupported": "0.2.0-beta.1" } },
  "releases": [
    {
      "version": "0.3.0-beta.3",
      "channel": "beta",
      "date": "2026-11-16",
      "base": { "vscode": "1.143.1", "vscodium": "1.143.17232" },
      "platforms": {
        "win32-x64": {
          "url": "https://github.com/<user>/agent-editor/releases/download/v0.3.0-beta.3/AgentEditorSetup-x64-0.3.0-beta.3.exe",
          "size": 187654321,
          "sha256": "<64 hex>",
          "signed": false
        }
      },
      "summary": "One sentence shown in the update prompt.",
      "notes": {
        "new": ["..."],
        "improved": ["..."],
        "fixed": ["..."],
        "known": ["..."]
      },
      "critical": false
    }
  ]
}
```

Notes: `minSupported` lets a later build force very old betas to update. `critical` marks a release the updater should not let the user skip. The sha256 guards against a corrupt or swapped asset, not against a compromised repo (same owner controls both), which is acceptable for a beta. Keep `schema` so an old client can ignore a file it does not understand.

## 3. Legal and licensing checklist

| # | Item | What to do | Status |
| --- | --- | --- | --- |
| L1 | MIT (VS Code OSS, VSCodium) | Keep `LICENSE.txt` and `ThirdPartyNotices.txt` in the install and link both from the page. The staged app has them in `resources/app/`. VSCodium's licence names VSCodium contributors and Microsoft as copyright holders, so keep the file unchanged and add your own copyright line for the patches. `product.json` `licenseUrl` still points at VSCodium's LICENSE: point it at your own copy. | Verified locally |
| L2 | Electron, Chromium, ffmpeg | Keep `LICENSES.chromium.html` (20 MB, in the app root) in the installer. `ffmpeg.dll` is Electron's LGPL build shipped as a separate DLL, which is how every Electron app meets LGPL (inference). | File verified locally |
| L3 | Microsoft trademarks | No "Visual Studio Code", "VS Code" or "Code" branding in the product name, domain, icon or installer. Microsoft: "Don't use Microsoft's Brand Assets in the name of your business, product, service, app", and logos or icons "can never be used as your app icon". A truthful text reference is allowed: "Built from the open-source Code - OSS project (MIT)". Name and icon are already own. Open item in `source-build/PROJECT.md`: file-type icons are still VSCodium's. | https://www.microsoft.com/en-us/legal/intellectualproperty/trademarks |
| L4 | Extension gallery | Microsoft: "The Marketplace is not a general purpose store designed to support any distribution". Forks must not use it or redistribute its `.vsix` files. The staged `product.json` already uses Open VSX (`serviceUrl https://open-vsx.org/vscode/gallery`), set by VSCodium's `prepare_vscode.sh` line 39. Keep it. | Verified locally + https://github.com/microsoft/vscode/wiki/Differences-between-the-repository-and-Visual-Studio-Code |
| L5 | Open VSX terms | Since April 2026 Eclipse sells a Managed Registry for commercial products that embed Open VSX. Individuals and open-source projects stay on the free public registry with rate limits. A free solo beta fits the free tier (inference). Revisit if the editor is ever sold. | https://managed.open-vsx.org/faqs/ , https://github.com/EclipseFdn/open-vsx.org/wiki/rate-limiting |
| L6 | Microsoft proprietary extensions | Remote-WSL, Remote-SSH, Pylance/Python, C/C++, Live Share are licensed for Microsoft products only and check for it at runtime. Microsoft enforced this against forks in April 2025. Do not bundle, recommend or document workarounds. Open replacements: `jeanp413.open-remote-wsl`, `jeanp413.open-remote-ssh`, BasedPyright, clangd. Agent Editor reaches WSL through terminals, so it needs none of them. | VSCodium `docs/extensions-compatibility.md`, https://www.theregister.com/2025/04/24/microsoft_vs_code_subtracts_cc_extension/ |
| L7 | Claude Code | Proprietary: "© Anthropic PBC. All rights reserved." Preinstalling it in a product "requires agreeing to our Commercial Terms of Service", the binary "must not be modified", and each user signs in with their own account. Do not put it in the installer. First-run setup runs Anthropic's own installer on the user's machine, and the extension comes from Open VSX (`Anthropic.claude-code`, verified namespace, v2.1.322 today). Never collect, store or proxy Claude credentials: "sign-in to a Claude account must complete through Anthropic's own flow". | https://code.claude.com/docs/en/legal-and-compliance , https://github.com/anthropics/claude-code/blob/main/LICENSE.md |
| L8 | Codex CLI | Apache-2.0 (OpenAI, 2025). Bundling is allowed with the licence and notices kept. Downloading from npm at first run is still simpler and stays current. | https://github.com/openai/codex/blob/main/LICENSE |
| L9 | Names "Claude", "Codex" | Plain text only, describing what the editor runs: "runs Claude Code and Codex CLI side by side". Anthropic allows saying a product "runs Claude Code" in plain text, and forbids its names or logos "as part of your own product, feature, or company name" or anything suggesting endorsement. No logos, no Claude orange spark, not in the domain or repo name. Add the not-affiliated line (section 5). OpenAI's brand page returned 403, so the same rule is applied to "Codex" by analogy. | Anthropic verified, OpenAI not verified |
| L10 | Own built-in extensions | Audit what `dictation` (speech server, models, Python venv), `voice-library` (ElevenLabs) and the others pull in, and add their licences to the notices. Themes Erik uses are user-installed and must stay out of the installer (`PROJECT.md` D3). | Not audited |
| L11 | Remote server | `product.commit` matches VSCodium's so the WSL server is downloaded from VSCodium's releases (MIT). The beta then depends on VSCodium keeping that build online. | `source-build/PROJECT.md` D4 |

Minimal Terms / Privacy / beta statement (one short section on the page plus a `TERMS.md`):
- T1 Beta software, provided "as is", no warranty, no liability, may break or lose settings, back up your work. The MIT text already carries the warranty disclaimer for the code.
- T2 Licence: MIT for the editor, third-party notices linked. Claude Code and Codex are separate products under their vendors' terms and need the user's own accounts. The user pays those vendors directly.
- T3 Privacy: no telemetry, no crash reporter, no account, no analytics on the site. `telemetry.telemetryLevel` is `off` in `build/config.json` and VSCodium disables the telemetry settings by default (`docs/telemetry.md`).
- T4 State the network calls that do happen: update check (fetches `releases.json` from GitHub, which sees the IP), extension gallery (Open VSX), and whatever the agents and voice features send to Anthropic, OpenAI or ElevenLabs under those services' terms.
- T5 Trademark and not-affiliated line. Contact address for reports.
- T6 Agents run commands on the user's PC with the permissions the user grants. The user is responsible for what they approve.

## 4. Beta distribution practice

- B1 Access: open download. A waitlist adds work and gives nothing while there is no server cost and no account system. Limit exposure by labelling, not gating.
- B2 Feedback: GitHub Issues on the public repo with two templates (bug, idea). It is free, searchable, and the page links straight to "New issue". Add Discord only when people ask for chat. A form hides duplicates and known issues from other users.
- B3 Diagnostics without telemetry: a command "Agent Editor: Copy diagnostics" that puts version, commit, Windows build, WSL distro and version, tmux, Claude Code and Codex versions, and the last errors from the log on the clipboard, with home paths and user names stripped. The bug template asks the user to paste it. The user sees everything before it leaves the PC.
- B4 Versions: semver with a prerelease tag, `0.3.0-beta.3`, channel `beta`. Keep the VS Code base version as a separate field (section 2). Git tag `v0.3.0-beta.3`. Later a `stable` channel is one more key under `channels`.
- B5 Weekly notes: write them once in `releases.json`. The page and the in-app "What's new" tab render them. GitHub gives a free feed at `https://github.com/<user>/agent-editor/releases.atom`, and "Watch > Releases" emails subscribers. A Discord webhook post from the release script is one `curl` when a server exists.
- B6 Signing: an unsigned installer shows SmartScreen "Windows protected your PC" on every download. Options: Azure Artifact Signing, $9.99/month, individuals only in the US and Canada, reputation still builds over releases. SignPath Foundation is free but needs an OSI licence and a public source repo. Ship the beta unsigned with a clear note, decide on signing before leaving beta. Sources: https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options , https://melatonin.dev/blog/code-signing-on-windows-with-azure-trusted-signing/

## 5. The one page

| # | Section | Content |
| --- | --- | --- |
| S1 | What it is | Name, one sentence, "Beta" tag. "A Windows editor for running Claude Code and Codex agents side by side." |
| S2 | Demo | One 20-second muted looping video or GIF of the agent grid. |
| S3 | Download | One button. Under it: version, date, size, sha256, "Windows 10/11 x64". |
| S4 | Requirements | Windows 10/11 x64, WSL2 (setup installs it), your own Claude and/or ChatGPT account, disk space. |
| S5 | SmartScreen note | "The beta is not code-signed yet. Windows shows 'Windows protected your PC': click More info, then Run anyway. Compare the sha256 above first." |
| S6 | Patch notes | Newest release open, older ones collapsed, from `releases.json`. |
| S7 | Known issues | The `known` list of the newest release plus a link to open issues. |
| S8 | Feedback | "Report a bug" (GitHub Issues) and how to run Copy diagnostics. |
| S9 | Footer | "Free beta, no warranty. No telemetry. MIT licence · third-party notices · terms. Built from the open-source Code - OSS project. Not affiliated with or endorsed by Microsoft, Anthropic or OpenAI. Claude is a trademark of Anthropic, Codex of OpenAI, Visual Studio Code of Microsoft." |

Add `og:title`, `og:description` and `og:image` so shared links show a card (possible on Pages, not on Apps Script).

## Open risks

- R1 Claude Code terms: whether a first-run script that downloads Claude Code counts as "preinstalling" is my reading, not Anthropic's statement. Show the step to the user and let them confirm. If the editor ever becomes a paid or company product, ask Anthropic.
- R2 Agent Editor drives Claude Code through tmux panes and adds voice and automation on top. Anthropic's plan limits "assume ordinary, individual usage". Heavy multi-agent use on a subscription is the user's account risk. Say so in the terms.
- R3 OpenAI brand rules for "Codex" were not readable (403). Check https://openai.com/brand before launch.
- R4 Built-in extension dependencies and any bundled speech model are not licence-audited (L10).
- R5 Personal data in the build: `build/config.json` has `open_folder` set to Erik's OneDrive Desktop and source paths under his user. Check the installer for personal paths, keys and account names before the first public build.
- R6 Unsigned installer: some users and most company PCs will not get past SmartScreen or antivirus. Expect false-positive reports. VirusTotal link per release helps.
- R7 The beta depends on GitHub (site, downloads, updates), Open VSX (extensions) and VSCodium's release assets (WSL server, L11). An outage at any of them breaks that part.
- R8 Apps Script banner behaviour for same-domain users and the current state of the mobile banner bug were not verified. Neither changes the recommendation.
- R9 Not legal advice. A paid product, a company owner or EU consumer sales would need a real terms review.
