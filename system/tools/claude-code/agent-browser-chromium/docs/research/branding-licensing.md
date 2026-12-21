# Agent Browser: Chromium rebranding and licensing

Research date 2026-11-18. Read-only research. Paths are relative to the Chromium `src/` tree. Items marked "verify" come from memory of the tree and should be checked against the pinned Chromium tag before patching.

## 1. Rebranding

### F1. What a BRANDING edit plus icon swap covers (no string patches)
- `chrome/app/theme/chromium/BRANDING`: `COMPANY_FULLNAME`, `COMPANY_SHORTNAME`, `PRODUCT_FULLNAME`, `PRODUCT_SHORTNAME`, `PRODUCT_INSTALLER_FULLNAME`, `PRODUCT_INSTALLER_SHORTNAME`, `COPYRIGHT` (plus Mac bundle keys). Read through `build/util/version.py` / `chrome/version.gni` into the Windows `VERSIONINFO` resources (`chrome/app/chrome_exe_version.rc.version`, `chrome/app/chrome_dll.ver`, `chrome/installer/mini_installer/mini_installer_exe_version.rc.version`). This sets ProductName, CompanyName, FileDescription, LegalCopyright in Explorer file properties and Task Manager.
- Icons: `chrome/app/theme/chromium/win/chromium.ico` (exe icon, referenced from `chrome/app/chrome_exe.rc`), the other `.ico` files and `tiles/` in `chrome/app/theme/chromium/win/`, `chrome/app/theme/chromium/product_logo_*.png`, and `chrome/app/theme/default_100_percent/chromium/` + `default_200_percent/chromium/` (`product_logo_*`, used by About page, profile picker, first run). Swap files with the same names and sizes.

### F2. What needs patches
- UI product name: `IDS_PRODUCT_NAME`, `IDS_SHORT_PRODUCT_NAME` and ~200 other messages that hard-code "Chromium" in `chrome/app/chromium_strings.grd`, plus the translations `chrome/app/resources/chromium_strings_*.xtb`. Also "The Chromium Authors" in `IDS_ABOUT_VERSION_COMPANY_NAME`. Common practice (Thorium, Cromite, Supermium): a sed/python pass over `chromium_strings.grd` and all `chromium_strings_*.xtb`, not hand edits. Some strings in `components/` (`components_chromium_strings.grd`) and `chrome/app/settings_chromium_strings.grdp` too.
- Install identity on Windows: `chrome/install_static/chromium_install_modes.cc` (and `.h`): `kProductPathName` ("Chromium" -> user data dir `%LOCALAPPDATA%\Chromium\User Data`), registry path `Software\Chromium`, app GUID, ProgID `ChromiumHTML`, toast activator CLSID, elevation service CLSID/IID. Change all of these or the build collides with any installed Chromium (shared profile dir, file associations, default-browser registration).
- Installer strings: `chrome/installer/util/prebuild/create_installer_string_rc.py` builds from `IDS_*` in `chromium_strings.grd`, so covered by the string pass.
- About page (`chrome://settings/help`) uses `IDS_PRODUCT_NAME` + `product_logo_*`; `chrome://version` shows `IDS_ABOUT_VERSION_COMPANY_NAME` and the version from `chrome/VERSION`.

### F3. How others do it
- ungoogled-chromium: does not rebrand; keeps "Chromium" name and icons. Useful for its de-Google patches and `domain_substitution`, not branding.
- Helium (imputnet/helium, GPL-3.0 for its own patches, BSD for imported ungoogled parts): builds on ungoogled-chromium, own branding patches under `patches/helium/`, logo source at `resources/branding/app_icon/raw.png`, generated icons copied over the `chromium` theme dir. GPL-3 means copying their patches makes our patch set GPL-3; reading them for approach is fine.
- Thorium (Alex313031/thorium): ships an override tree (`src/` mirror) copied over Chromium by `setup.sh`, including `chrome/app/theme/chromium/` icons, `BRANDING`, edited `chromium_strings.grd`/xtb and `chromium_install_modes.cc`.
- Brave: full fork layer, own `brave/app/theme/brave/BRANDING`, `brave_strings.grd` and `chromium_src/` overrides. Too heavy for us.

D1. Copy Thorium's approach: an override folder plus a scripted string pass. Patch count: BRANDING, icons, strings script, install_modes.

## 2. Renaming chrome.exe

- Name set by `executable("chrome")` in `chrome/BUILD.gn`, and hard-coded as `chrome::kBrowserProcessExecutableName` (`chrome/common/chrome_constants.cc`) and `installer::kChromeExe` (`chrome/installer/util/util_constants.cc`, verify), used by installer, setup.exe, shortcuts, relaunch, notification_helper, elevation_service and `chrome_proxy.exe`. Brave patches these (`brave.exe`); it is a few files but touches installer paths that are easy to miss.
- A post-build rename of a portable zip mostly runs (relaunch uses the module path), but installer, default-browser registration and the proxy launcher break.
- D2. Keep `chrome.exe` in our own install folder (e.g. `%LOCALAPPDATA%\Agent Browser\Application\chrome.exe`). The host app matches by full path, which is unique. File properties and taskbar still show "Agent Browser" from F1. Revisit only if users complain about the name in Task Manager's Details tab.

## 3. Custom top bar with no or few patches

Zero-patch:
- Policy `BrowserThemeColor` (hex seed colour, Chrome 91+): tints frame, tab strip, toolbar. Set in registry `HKCU\Software\Policies\Chromium` (the policy root follows `components/policy` platform constants, not BRANDING; verify and change if we want our own root). Side effect: "Managed by your organization" appears in the menu and settings.
- Policies to drop clutter: `BrowserSignin=0` (removes sign-in to the browser, avatar becomes local profile button), `SyncDisabled`, `ShowHomeButton=false`, `BookmarkBarEnabled=false`, `PromotionalTabsEnabled=false`, `DefaultBrowserSettingEnabled=false`, `SideSearchEnabled=false`, `GoogleSearchSidePanelEnabled=false`, `ShoppingListEnabled=false`, `TranslateEnabled=false`.
- `initial_preferences` file next to `chrome.exe` (read by `chrome/browser/first_run/`): first-run prefs such as home button, bookmark bar, skip first-run UI, suppress default-browser prompt. Not enforced afterwards.
- Command line: `--no-default-browser-check --no-first-run --hide-crash-restore-bubble`.
- Theme extension (`manifest.json` `"theme": {"colors": {"frame", "toolbar", "tab_text", "tab_background_text", "bookmark_text", "ntp_background"}}`) gives full colour control. Caveat: on Windows, policy force-install of an off-store extension only works on domain-joined/MDM machines, so for retail users load it with `--load-extension=` (shows a developer-mode warning) or ship it as a component extension (needs a patch in `chrome/browser/extensions/component_loader.cc`).
- Hiding individual toolbar buttons (extensions puzzle, side panel, profile) is not possible by policy; users can unpin some via chrome://customize-chrome.

Small patches if needed:
- Default colours: `chrome/browser/ui/color/chrome_color_mixer.cc`, `tab_strip_color_mixer.cc`, `chrome/browser/themes/theme_properties.cc`. One-function patch to change the default palette, no policy banner.
- Toolbar items: `chrome/browser/ui/views/toolbar/toolbar_view.cc` (`Init()` creates each button; hide by not adding or `SetVisible(false)`), pinned actions in `chrome/browser/ui/toolbar/pinned_toolbar/`.
- D3. Start with `BrowserThemeColor` + the policies above to validate the look, then replace with the colour-mixer patch before shipping to drop the "managed" banner.

## 4. Licensing

- Chromium code is BSD-3-Clause: ship its copyright notice and disclaimer. Third-party notices: `tools/licenses/licenses.py` generates `about_credits.html`, served at `chrome://credits` and built automatically. Keep it reachable and also ship a `LICENSE` + exported `credits.html` in the install folder. Add our own notices.
- LGPL-2.1 FFmpeg (`third_party/ffmpeg`): build with `is_component_ffmpeg=true` so it ships as a separate replaceable `ffmpeg.dll` (Electron does this); that is the clean way to meet LGPL relinking terms.
- Trademarks: "Chrome", "Google Chrome", "Chromium" and their logos are Google trademarks. Product name, icons, installer and About page must not use them. A factual "based on the open-source Chromium project" line on About/credits is normal nominative use.
- Widevine: needs a direct licence from Google (Widevine CDM agreement and VMP signing). Not available to us now; Netflix, Disney+, Spotify web DRM will not play. Keep `enable_widevine` default but no CDM is delivered without the agreement.
- Proprietary codecs: `proprietary_codecs=true ffmpeg_branding="Chrome"` adds H.264, AAC, MP3 decoding in FFmpeg. H.264 and AAC are patent-pooled (Via LA, Access Advance); selling a product that ships these decoders creates royalty exposure (per-unit fees with small-volume free tiers; H.264 US patents largely expire 2027-2030). Without them, MP4/H.264 video on many sites fails (YouTube still works via VP9/AV1). R1: needs a legal decision; a lawyer check before sale.
- Google API keys: not needed for signing in to Google websites (Gmail, Drive, Google Workspace sign-in are plain web cookies and work). Without keys you lose browser sign-in/Chrome Sync (blocked for third-party Chromium builds since March 2021 anyway), Translate, cloud spellcheck, Safe Browsing lookups and Google network geolocation. The "Google API keys are missing" infobar comes from `chrome/browser/ui/startup/google_api_keys_infobar_delegate.cc`; remove with a one-line patch or env `GOOGLE_API_KEY=no` / `GOOGLE_DEFAULT_CLIENT_ID=no` / `GOOGLE_DEFAULT_CLIENT_SECRET=no`. Do not set a client ID/secret (since M69 it makes Google web sign-in also attempt browser sign-in and error).
- R2: Google blocks web sign-in from browsers it detects as automated ("This browser or app may not be secure"), e.g. when `navigator.webdriver` is true or launched with automation flags. If agents drive this browser over CDP, test Gmail sign-in early.

## 5. Services to switch off

- Safe Browsing: needs an API key, so it does nothing useful without one. GN `safe_browsing_mode=0` or policy `SafeBrowsingProtectionLevel=0`. R3: users lose phishing/malware warnings; say so in docs.
- Updates: Chromium has no auto-updater (Omaha/GoogleUpdater is only built for branded Chrome). We ship our own updates through the VS Code fork. `ComponentUpdatesEnabled=false` stops component downloads from Google (loses CRLSet revocation updates; consider keeping).
- Crash reporting: Crashpad is built in but Chromium does not upload without metrics consent and a crash server; force off with policy `MetricsReportingEnabled=false`. Set our own upload URL later if we want crashes.
- Others to disable by policy: `ChromeVariations=2` (field-trial seed fetch), `DomainReliabilityAllowed=false`, `UrlKeyedAnonymizedDataCollectionEnabled=false`, `SpellcheckEnabled` (dictionary download from Google), `SearchSuggestEnabled`, `NetworkPredictionOptions=2`. ungoogled-chromium's patch set removes all of these at source if we want no policy banner.

## 6. Unsigned shipping

R4: unsigned `chrome.exe` / installer gets SmartScreen "Windows protected your PC" and occasional Defender heuristics. Fine for testing; budget an EV or Azure Trusted Signing cert before sale.

## Sources
- https://www.chromium.org/developers/how-tos/api-keys/
- https://github.com/imputnet/helium
- https://github.com/ungoogled-software/ungoogled-chromium
- https://github.com/Alex313031/thorium
- https://github.com/brave/brave-core
- https://source.chromium.org/chromium/chromium/src/+/main:chrome/app/theme/chromium/BRANDING
- https://source.chromium.org/chromium/chromium/src/+/main:chrome/install_static/chromium_install_modes.cc
- https://chromeenterprise.google/policies/ (BrowserThemeColor, BrowserSignin, etc.)
- https://developer.chrome.com/docs/extensions/reference/manifest/theme
