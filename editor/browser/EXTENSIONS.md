# T21 — stored Chrome extension inventory

Inspected 2026-11-14. This is a static manifest inventory, not a runtime test or an enabled-extension list. All 30 stored manifest files across 17 unique IDs are included. No extension was loaded or executed. Stored version directories can coexist and do not establish which version is active. Everything from `Default.old-20260829-073425` is archived, not verified enabled; the other profiles' enabled state is also unknown.

Read scope: only `Extensions/*/*/manifest.json` and localized name entries in `_locales/*/messages.json` inside the three authorized profiles under `/mnt/c/Users/demch/AppData/Local/chrome-debug`. The separately authorized `/home/demch/agent-editor/build/work/vscodium/vscode/.npmrc` declares `target="43.7.7"` and `runtime="electron"`. No cookies, login data, preferences, extension JavaScript, native-host registrations, or other profile data were inspected. Only this report was written.

## Electron support baseline

The exact [Electron v43.7.7 extension support documentation](https://github.com/electron/electron/blob/v43.7.7/docs/api/extensions.md) is available ([raw source](https://raw.githubusercontent.com/electron/electron/v43.7.7/docs/api/extensions.md)); current documentation was not used for compatibility decisions.

The tagged support list covers DevTools APIs, selected `extension`, `management`, `runtime`, and `tabs` methods, plus `scripting`, `webRequest`, and local storage. `tabs.query` and `tabs.update` are restricted; `tabs.captureVisibleTab`, tab creation/removal and most tab events are not listed. `storage.sync` and `storage.managed` are explicitly unsupported. The manifest list includes `content_scripts`, MV3 `host_permissions`, and **MV2** `background`; it does not document MV3 service-worker support. APIs outside its list have provisional, non-guaranteed support, so absence is a documentation gap, not proof that every call fails. [Source: v43.7.7](https://github.com/electron/electron/blob/v43.7.7/docs/api/extensions.md#supported-extensions-apis).

Extension loading requires unpacked files, a persistent Electron session, and loading again at app startup. Existing Chrome profile storage does not establish Electron installation. [Loading rules](https://github.com/electron/electron/blob/v43.7.7/docs/api/extensions.md#loading-extensions).

## Compact inventory

D = `Default`; P3 = `Profile 3`; A = `Default.old-20260829-073425` (archived, not verified enabled). All enabled states are unknown. Stored directory suffixes are preserved.

Permission lists are declarations, not proof of API calls. URL permissions retain their original fields. “Gaps” lists requested API permissions without a documented guarantee in the tagged support list, not proven runtime failures. `tabs` is partial and `storage` guarantees local storage only. Every MV3 entry below declares a service worker; the tagged docs only list MV2 background support. Action/popups and side-panel UI also lack documented manifest support. Native host identity, registration and availability are not inspectable in this scope. Content-script declarations do not prove full support.

### `aeblfdkhhhdcdjpifhhbdiojplfjncoa` — 1Password – Password Manager
Stored: `8.12.44.33` (`8.12.44.33_0`), MV3: D, P3; `8.12.34.34` (`8.12.34.34_1`), MV3: A.
Code: 8.12.44.33_0: service worker; 6 content-script entries; side-panel manifest no; action popup; DevTools no; nativeMessaging yes (host not inspectable) / 8.12.34.34_1: service worker; 8 content-script entries; side-panel manifest no; action popup; DevTools no; nativeMessaging yes (host not inspectable).
Permissions [8.12.44.33_0]: API: `alarms`, `contextMenus`, `downloads`, `idle`, `management`, `nativeMessaging`, `notifications`, `privacy`, `scripting`, `storage`, `tabs`, `webNavigation`, `webRequest`, `webRequestAuthProvider`, `declarativeNetRequestWithHostAccess`; optional: none; host: `<all_urls>`; optional host: none.
Permissions [8.12.34.34_1]: API: `alarms`, `contextMenus`, `downloads`, `idle`, `management`, `nativeMessaging`, `notifications`, `offscreen`, `privacy`, `scripting`, `storage`, `tabs`, `webNavigation`, `webRequest`, `webRequestAuthProvider`, `declarativeNetRequestWithHostAccess`; optional: none; host: `<all_urls>`; optional host: none.
Gaps: `alarms`, `contextMenus`, `downloads`, `idle`, `nativeMessaging`, `notifications`, `privacy`, `webNavigation`, `webRequestAuthProvider`, `declarativeNetRequestWithHostAccess`, `offscreen`. Worker/action caveats above also apply where declared.

### `ajopnjidmegmdimjlfnijceegpefgped` — BetterTTV
Stored: `7.7.25` (`7.7.25_0`), MV3: A.
Code: service worker; 1 content-script entries; side-panel manifest no; action without popup; DevTools no; nativeMessaging no.
Permissions: API: `scripting`, `activeTab`; optional: `*://*.youtube.com/*`; host: `*://*.twitch.tv/*`; optional host: `*://*.youtube.com/*`.
Gaps: `activeTab`. Worker/action caveats above also apply where declared.

### `apldhonppojnaadpeoghllcjealkkmem` — Color Picker & Eyedropper – GoPickColors
Stored: `2.4` (`2.4_0`), MV3: A.
Code: service worker; 1 content-script entries; side-panel manifest no; action popup; DevTools no; nativeMessaging no.
Permissions: API: `storage`, `activeTab`, `scripting`; optional: none; host: `<all_urls>`; optional host: none.
Gaps: `activeTab`. Worker/action caveats above also apply where declared.

### `bhlhnicpbhignbdhedgjhgdocnmhomnp` — ColorZilla
Stored: `4.1` (`4.1_0`), MV3: A.
Code: service worker; 0 content-script entries; side-panel manifest no; action popup; DevTools no; nativeMessaging no.
Permissions: API: `tabs`, `scripting`, `storage`, `offscreen`; optional: none; host: `<all_urls>`; optional host: none.
Gaps: `offscreen`. Worker/action caveats above also apply where declared.

### `cclelndahbckbenkjhflpdbgdldlbecc` — Get cookies.txt LOCALLY
Stored: `0.7.2` (`0.7.2_0`), MV3: A.
Code: service worker; 0 content-script entries; side-panel manifest no; action popup; DevTools no; nativeMessaging no.
Permissions: API: `activeTab`, `cookies`, `downloads`, `notifications`; optional: none; host: `<all_urls>`; optional host: none.
Gaps: `activeTab`, `cookies`, `downloads`, `notifications`. Worker/action caveats above also apply where declared.

### `ekobnhinclimmneheimhlokgmafjndog` — Screenshot with URL - Full Page Screenshot
Stored: `1.6.4` (`1.6.4_0`), MV3: A.
Code: service worker; 2 content-script entries; side-panel manifest no; action without popup; DevTools no; nativeMessaging no.
Permissions: API: `activeTab`, `tabs`, `downloads`, `storage`, `unlimitedStorage`, `scripting`, `clipboardWrite`; optional: none; host: `<all_urls>`; optional host: none.
Gaps: `activeTab`, `downloads`, `unlimitedStorage`, `clipboardWrite`. Worker/action caveats above also apply where declared.

### `fcoeoabgfenejglbffodgkkbkcdhcgfn` — Claude
Stored: `1.0.105` (`1.0.105_0`), MV3: D, P3; `1.0.107` (`1.0.107_0`), MV3: D; `1.0.85` (`1.0.85_0`), MV3: A.
Code: 1.0.105_0, 1.0.107_0: service worker; 4 content-script entries; side-panel manifest no; action without popup; DevTools no; nativeMessaging yes (host not inspectable) / 1.0.85_0: service worker; 3 content-script entries; side-panel manifest no; action without popup; DevTools no; nativeMessaging yes (host not inspectable).
Permissions [1.0.105_0, 1.0.107_0]: API: `sidePanel`, `storage`, `activeTab`, `scripting`, `debugger`, `tabGroups`, `tabs`, `alarms`, `notifications`, `webNavigation`, `declarativeNetRequestWithHostAccess`, `offscreen`, `nativeMessaging`, `unlimitedStorage`, `downloads`, `identity`, `favicon`; optional: none; host: `<all_urls>`; optional host: none.
Permissions [1.0.85_0]: API: `sidePanel`, `storage`, `activeTab`, `scripting`, `debugger`, `tabGroups`, `tabs`, `alarms`, `notifications`, `webNavigation`, `declarativeNetRequestWithHostAccess`, `offscreen`, `nativeMessaging`, `unlimitedStorage`, `downloads`, `identity`; optional: none; host: `<all_urls>`; optional host: none.
Gaps: `sidePanel`, `activeTab`, `debugger`, `tabGroups`, `alarms`, `notifications`, `webNavigation`, `declarativeNetRequestWithHostAccess`, `offscreen`, `nativeMessaging`, `unlimitedStorage`, `downloads`, `identity`, `favicon`. Worker/action caveats above also apply where declared.

### `fdpohaocaechififmbbbbbknoalclacl` — GoFullPage - Full Page Screen Capture
Stored: `8.11` (`8.11_0`), MV3: D; `8.10` (`8.10_0`), MV3: P3; `8.6` (`8.6_0`), MV3: A.
Code: service worker; 0 content-script entries; side-panel manifest no; action popup; DevTools no; nativeMessaging no.
Permissions [8.11_0, 8.10_0]: API: `activeTab`, `scripting`, `storage`, `unlimitedStorage`; optional: `downloads`, `tabs`, `webNavigation`; host: none; optional host: `<all_urls>`, `file://*/*`.
Permissions [8.6_0]: API: `activeTab`, `scripting`, `storage`, `unlimitedStorage`; optional: `downloads`, `webNavigation`; host: none; optional host: `<all_urls>`, `file://*/*`.
Gaps: `activeTab`, `unlimitedStorage`, `downloads`, `webNavigation`. Worker/action caveats above also apply where declared.

### `ghbmnnjooekpmoecnnnilnnbdlolhkhi` — Google Docs Offline
Stored: `1.109.1` (`1.109.1_0`), MV3: A.
Code: service worker; 0 content-script entries; side-panel manifest no; no action; DevTools no; nativeMessaging no.
Permissions: API: `alarms`, `storage`, `unlimitedStorage`, `offscreen`; optional: none; host: `https://docs.google.com/*`, `https://drive.google.com/*`; optional host: none.
Gaps: `alarms`, `unlimitedStorage`, `offscreen`. Worker/action caveats above also apply where declared.

### `gighmmpiobklfepjocnamgkkbiglidom` — AdBlock — block ads across the web
Stored: `6.52.0` (`6.52.0_0`), MV3: D, P3; `6.53.0` (`6.53.0_0`), MV3: D; `6.45.3` (`6.45.3_0`), MV3: A; `6.45.3` (`6.45.3_1`), MV3: A.
Code: service worker; 11 content-script entries; side-panel manifest no; action popup; DevTools yes; nativeMessaging no.
Permissions: API: `alarms`, `contextMenus`, `declarativeNetRequestWithHostAccess`, `idle`, `notifications`, `scripting`, `storage`, `tabs`, `unlimitedStorage`, `webNavigation`, `webRequest`; optional: `management`; host: `<all_urls>`; optional host: none.
Gaps: `alarms`, `contextMenus`, `declarativeNetRequestWithHostAccess`, `idle`, `notifications`, `unlimitedStorage`, `webNavigation`. Worker/action caveats above also apply where declared.

### `hehggadaopoacecdllhhajmbjkdcmajg` — ChatGPT
Stored: `1.2.27268.51612` (`1.2.27268.51612_0`), MV3: A.
Code: service worker; 1 content-script entries; side-panel manifest yes; action without popup; DevTools no; nativeMessaging yes (host not inspectable).
Permissions: API: `alarms`, `bookmarks`, `debugger`, `downloads`, `favicon`, `history`, `nativeMessaging`, `notifications`, `scripting`, `sessions`, `storage`, `tabGroups`, `tabs`, `topSites`, `webNavigation`, `contextMenus`, `sidePanel`; optional: `downloads.open`; host: `<all_urls>`; optional host: none.
Gaps: `alarms`, `bookmarks`, `debugger`, `downloads`, `favicon`, `history`, `nativeMessaging`, `notifications`, `sessions`, `tabGroups`, `topSites`, `webNavigation`, `contextMenus`, `sidePanel`, `downloads.open`. Worker/action caveats above also apply where declared.

### `hnfanknocfeofbddgcijnmhnfnkdnaad` — Coinbase Wallet extension
Stored: `3.145.0` (`3.145.0_0`), MV3: A.
Code: service worker; 0 content-script entries; side-panel manifest no; action popup; DevTools no; nativeMessaging no.
Permissions: API: `activeTab`, `alarms`, `scripting`, `storage`; optional: none; host: `https://*/*`, `http://localhost/*`, `http://127.0.0.1/*`, `http://0.0.0.0/*`; optional host: none.
Gaps: `activeTab`, `alarms`. Worker/action caveats above also apply where declared.

### `inomeogfingihgjfjlpeplalcfajhgai` — Chrome Remote Desktop
Stored: `2.1` (`2.1_0`), MV3: A.
Code: service worker; 0 content-script entries; side-panel manifest no; action without popup; DevTools no; nativeMessaging yes (host not inspectable).
Permissions: API: `nativeMessaging`, `downloads`; optional: none; host: none; optional host: none.
Gaps: `nativeMessaging`, `downloads`. Worker/action caveats above also apply where declared.

### `jeoeplaeienbiolajhbpjojcjpjljode` — boost. Task management made simple
Stored: `1.4.4` (`1.4.4_0`), MV3: A.
Code: service worker; 0 content-script entries; side-panel manifest no; action popup; DevTools no; nativeMessaging no.
Permissions: API: `storage`, `unlimitedStorage`, `identity`, `identity.email`, `notifications`, `alarms`; optional: none; host: none; optional host: none.
Gaps: `unlimitedStorage`, `identity`, `identity.email`, `notifications`, `alarms`. Worker/action caveats above also apply where declared.

### `nlipoenfbbikpbjkfpfillcgkoblgpmj` — Awesome Screen Recorder & Screenshot
Stored: `4.4.43` (`4.4.43_0`), MV3: A.
Code: service worker; 3 content-script entries; side-panel manifest no; action popup; DevTools no; nativeMessaging no.
Permissions: API: `tabs`, `power`, `storage`, `unlimitedStorage`, `desktopCapture`, `tabCapture`, `cookies`, `activeTab`, `contextMenus`, `scripting`, `offscreen`, `alarms`; optional: `downloads`; host: `*://*.awesomescreenshot.com/`, `<all_urls>`; optional host: none.
Gaps: `power`, `unlimitedStorage`, `desktopCapture`, `tabCapture`, `cookies`, `activeTab`, `contextMenus`, `offscreen`, `alarms`, `downloads`. Worker/action caveats above also apply where declared.

### `nmmhkkegccagdldgiimedpiccmgmieda` — Chrome Web Store Payments
Stored: `1.0.0.6` (`1.0.0.6_0`), MV2: D, P3, A.
Code: no background; 0 content-script entries; side-panel manifest no; no action; DevTools no; nativeMessaging no.
Permissions: API: `identity`, `webview`, `https://www.google.com/`, `https://www.googleapis.com/*`, `https://payments.google.com/payments/v4/js/integrator.js`, `https://sandbox.google.com/payments/v4/js/integrator.js`; optional: none; host: none; optional host: none.
Gaps: `identity`, `webview`. Worker/action caveats above also apply where declared.

### `pmabjgjpcbofkbbeiphkiaanogobokgg` — Full Page Screen Capture
Stored: `3.16.3` (`3.16.3_1`), MV3: A.
Code: service worker; 1 content-script entries; side-panel manifest no; action without popup; DevTools no; nativeMessaging no.
Permissions: API: `tabs`, `storage`, `downloads`, `scripting`, `notifications`, `gcm`; optional: none; host: `<all_urls>`; optional host: none.
Gaps: `downloads`, `notifications`, `gcm`. Worker/action caveats above also apply where declared.

## Compatibility verdicts (inference, not runtime evidence)

These predictions concern stock Electron 43.7.7 with no added compatibility layer. “Likely works” means a plausible primary content-script path, not all features. “Partly” means only candidate subfeatures are documented. “Will not work” means the intended full workflow should be treated as blocked by documentation gaps until demonstrated or adapted; it is not an observed runtime failure. No manifest proves actual API usage, successful worker startup, capture, authentication, native-host connectivity, or complete functionality. All gaps below are comparisons against the [tagged supported API list](https://github.com/electron/electron/blob/v43.7.7/docs/api/extensions.md#supported-extensions-apis), not claims that unlisted Chromium APIs can never exist. Archived-only IDs remain historical inventory.

| Extension ID / name | Stored presence | Verdict | One reason |
|---|---|---|---|
| `aeblfdkhhhdcdjpifhhbdiojplfjncoa` — 1Password – Password Manager | Default + Profile 3 + archive; enabled unknown | partly | Autofill content scripts are candidates, but native messaging, action UI and several requested APIs lack documented support; MV3 worker behavior is unverified. |
| `ajopnjidmegmdimjlfnijceegpefgped` — BetterTTV | archived only; not verified enabled | likely works | Its declared Twitch content script and scripting permission fit the support list; worker/action behavior and optional YouTube access still need testing. |
| `apldhonppojnaadpeoghllcjealkkmem` — Color Picker & Eyedropper – GoPickColors | archived only; not verified enabled | partly | Declared injection is a candidate, but its popup/action and MV3 worker are not covered by the tagged support list. |
| `bhlhnicpbhignbdhedgjhgdocnmhomnp` — ColorZilla | archived only; not verified enabled | partly | Scripting/local storage are candidates, but offscreen, popup/action and worker support are undocumented. |
| `cclelndahbckbenkjhflpdbgdldlbecc` — Get cookies.txt LOCALLY | archived only; not verified enabled | will not work | Cookie export depends on cookies/downloads capabilities absent from the documented API list. |
| `ekobnhinclimmneheimhlokgmafjndog` — Screenshot with URL - Full Page Screenshot | archived only; not verified enabled | will not work | Screenshot capture is not provided by the listed tabs methods; downloads and action entry points also lack documented support. |
| `fcoeoabgfenejglbffodgkkbkcdhcgfn` — Claude | Default + Profile 3 + archive; enabled unknown | will not work | The browser assistant requests sidePanel/debugger/tabGroups/offscreen/nativeMessaging, none documented; content scripts cannot establish a working assistant. |
| `fdpohaocaechififmbbbbbknoalclacl` — GoFullPage - Full Page Screen Capture | Default + Profile 3 + archive; enabled unknown | will not work | Full-page capture needs capture/UI behavior beyond documented tabs methods; popup and worker execution are unverified. |
| `ghbmnnjooekpmoecnnnilnnbdlolhkhi` — Google Docs Offline | archived only; not verified enabled | will not work | Offline integration declares offscreen and a worker with no static content scripts; that execution path is not documented as supported. |
| `gighmmpiobklfepjocnamgkkbiglidom` — AdBlock — block ads across the web | Default + Profile 3 + archive; enabled unknown | partly | Content scripts and DevTools are candidates, but declarativeNetRequestWithHostAccess is not listed, so full network blocking cannot be assumed. |
| `hehggadaopoacecdllhhajmbjkdcmajg` — ChatGPT | archived only; not verified enabled | will not work | Its explicit side panel and debugger/nativeMessaging browser integration are outside the documented support list. |
| `hnfanknocfeofbddgcijnmhnfnkdnaad` — Coinbase Wallet extension | archived only; not verified enabled | partly | Scripting/local storage fit, but wallet popup, worker and alarms are not documented as supported; no usable wallet is established. |
| `inomeogfingihgjfjlpeplalcfajhgai` — Chrome Remote Desktop | archived only; not verified enabled | will not work | The declared integration uses nativeMessaging/downloads, neither documented; the native host was not inspected. |
| `jeoeplaeienbiolajhbpjojcjpjljode` — boost. Task management made simple | archived only; not verified enabled | partly | Local storage is a candidate, but identity, notifications, alarms and popup/action support are undocumented. |
| `nlipoenfbbikpbjkfpfillcgkoblgpmj` — Awesome Screen Recorder & Screenshot | archived only; not verified enabled | will not work | desktopCapture/tabCapture/offscreen recording and screenshot capture are outside the documented API list. |
| `nmmhkkegccagdldgiimedpiccmgmieda` — Chrome Web Store Payments | Default + Profile 3 + archive; enabled unknown | will not work | Its identity/webview payment integration is outside the documented extension API list. |
| `pmabjgjpcbofkbbeiphkiaanogobokgg` — Full Page Screen Capture | archived only; not verified enabled | will not work | Capture and download behavior is outside the listed tabs/API support, despite a declared content script. |
