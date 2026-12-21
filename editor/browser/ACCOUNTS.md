# T23 — named account profiles (D5 investigation)

Read-only source investigation, 2026-11-14. Proposal only; no implementation or runtime validation.
Source roots below: P = src/vs/platform/browserView; W = src/vs/workbench/contrib/browserView,
under /home/demch/agent-editor/build/work/vscodium/vscode.
Bridge paths are relative to /mnt/c/Users/demch/OneDrive/Desktop/agent-editor/browser.

## Facts first

- F1 D5 defines an account as a named persistent session, selected per tab in the address bar or by an agent when opening it. It is a cookie/login container, not an authenticated identity provider.
- F2 P/common/browserView.ts: BrowserViewStorageScope has Global, Workspace, Ephemeral and Agent. IBrowserViewSessionOptions has no profile field. BrowserViewSessionSelector accepts options or a live session ID string.
- F3 P/electron-main/browserSession.ts: getOrCreateGlobal uses persist:vscode-browser, shared across workspaces in this app. getOrCreateWorkspace uses session.fromPath(workspaceStorageHome/workspaceId/browserStorage); without a workspace getOrCreate falls back to ephemeral.
- F4 getOrCreateEphemeral uses a nonpersistent partition per view. getOrCreateAgent is also nonpersistent, keyed by SHA-256 of affinity, otherwise workspace ID, otherwise window ID. Agent scope is not a named persistent account.
- F5 W/electron-browser/browserViewWorkbenchService.ts: createBrowserView passes creation options into _getOrCreateLazy. Its lazy resolve callback chooses createOptions.session first, otherwise _resolveStorageScope(). That resolver uses workbench.browser.dataStorage, defaults local to Global and remote to Workspace, and forces Ephemeral for untrusted workspaces on that fallback path. Explicit session options bypass that resolver.
- F6 P/electron-main/browserViewMainService.ts: _resolveBrowserSession resolves a string only from BrowserSession.get(), or calls BrowserSession.getOrCreate with workspace/window context. A live session ID alone cannot recreate a profile after process restart.
- F7 W/common/browserEditorInput.ts: BrowserEditorInput.serialize stores id, associatedResource, url, title and favicon. BrowserEditorSerializer.deserialize explicitly reconstructs those fields. Neither saves session/profile. Restored tabs therefore use the current default scope. Sleep/wake must retain the same profile too.
- F8 P/electron-main/browserView.ts: setWindowOpenHandler creates children through _createChildView. browserViewMainService.ts:_createNativeBrowserView supplies session: browserSession.id to that child creation callback. showContextMenu also supplies view.session.id for new link/image tabs. Existing child inheritance should be preserved.
- F9 W/electron-browser/browserEditor.ts exposes BrowserWidgetLocation.PreUrl and PostUrl. Features register through BrowserEditor.registerContribution; getWidgets supplies slot/order. Existing PreUrl widgets include remote (0) and site info (10); PostUrl includes zoom (0), sharing (50), favorites (60), tab status (100).
- F10 P/electron-main/browserSessionHistory.ts and browserSessionPermissions.ts key persistent state by session.id (browser.history.entries.*, browser.history.favicons.*, browser.permissions.*). In-memory scopes do not persist those keys. BrowserSession.connectStorage connects history, permissions and certificate trust. Distinct Electron sessions isolate cookies/site storage; unique BrowserSession IDs also separate this metadata.
- F11 BrowserSession.configure installs will-download per session, requires a user gesture, and writes every session's files into app.getPath('downloads'). A static _downloading set avoids filename collisions. Download destinations are NOT isolated by profile.
- F12 extension/extension.js: handle(open) rejects message.profile, opens about:blank through vscode.window.openBrowserTab, attaches CDP, sets lite mode, then navigates. bin/agent-browser: main() has no --profile and sends url/background/full. No profile selection reaches the core today.
- F13 Chrome browser sign-in and ChromeSync are not implemented here. A Chrome user agent is not Chrome account integration. Website Google sign-in is a separate, unmeasured compatibility question (PLAN S2), not a promised capability.

- F14 src/vscode-dts/vscode.proposed.browser.d.ts: BrowserTabShowOptions exposes viewColumn/preserveFocus/background; BrowserTab has no public ID. api/common/extHostBrowsers.ts: openBrowserTab forwards editor options to $openBrowserTab and returns _getOrCreateTab(dto).value. Internal BrowserTabDto.id maintains object identity without exposing an ID publicly.
- F15 api/browser/mainThreadBrowsers.ts: $openBrowserTab generates the view ID, opens BrowserViewUri with options.viewState={url}, finds the tracked input and returns its DTO. W/electron-browser/browserView.contribution.ts: BrowserEditorResolverContribution.createEditorInput spreads options.viewState into getOrCreateLazy before resolve(). This is a direct profile transport path with no tab correlation needed.
- F16 W/electron-browser/features/browserTabManagementFeatures.ts: NewTabAction.run (Ctrl+T and New Tab toolbar command) accepts _browserEditor but ignores it, opens a fresh BrowserViewUri without viewState, then opens the URL picker. It does not currently inherit the active tab's session.
- F17 W/electron-browser/browserView.contribution.ts lines 26–42 import feature modules. Add the profile contribution import here. MainThreadBrowsers.$startCDPSession resolves the input and calls browserViewCDPService.createSessionGroup; this does not itself authorize arbitrary persistent storage.

## Minimal implementation proposal

- D1 Add optional profile: stable ID to the Global session-options branch. Keep unnamed Global mapped to the existing partition. BrowserSession.getOrCreateGlobal(profileId) creates persist:agent-browser-profile-<validated-id> with unique global:profile:<id> ID. Named profiles remain persistent Global containers, not Agent scope.
- D2 Keep a small application-scoped registry of stable IDs and display names. Display names never become paths; rename preserves ID. Reuse IDs across tabs/windows. No cookie import, sync or deletion UI in this minimum.
- D3 Persist the stable profile ID on BrowserEditorInput, through serialize and BrowserEditorSerializer.deserialize. _getOrCreateLazy reconstructs Global/profile options from data.profile before falling back to _resolveStorageScope. createBrowserView and _createModel must populate it, including main-created child inputs. Sleep/wake retains it. A live session ID is insufficient for restart.
- D4 Put the picker contribution in PostUrl order 70, using getWidgets and BrowserEditor.registerContribution. Switching creates a replacement in the selected profile at the current URL, then closes the old tab after success. Session is fixed at WebContents construction. Preserve the old tab on failure; page-local state/CDP references do not transfer.
- D5 Choose the existing proposed API path: add profile?: string to BrowserTabShowOptions; ExtHostBrowsers.openBrowserTab sends it as an optional fourth RPC argument; MainThreadBrowsersShape.$openBrowserTab and its implementation accept that argument. Main thread validates it against the registry and writes viewState: {url, profile}. BrowserEditorResolverContribution already forwards this state. No new command, public tab ID, BrowserTabDto field or correlation is needed.
- D6 extension/extension.js: handle(open) validates message.profile and passes it to openBrowserTab('about:blank', {profile, background:true, preserveFocus:true}); retain the returned BrowserTab and existing CDP/navigation flow. bin/agent-browser: main adds --profile <id> and forwards it. Relay JSON transport needs no change. Unknown IDs fail before opening/navigating; omission retains existing defaults.
- D7 NewTabAction.run reads the source BrowserEditor input (argument, otherwise active pane) and supplies options.viewState.profile to the new URI before resolution. Ctrl+T and its toolbar action thus inherit the source named profile; without one, preserve current default behavior. Window.open and context-menu children retain their existing session inheritance; map their session descriptor back into input profile metadata for restart.
- D8 Reuse session-keyed history/permissions/trust and connectStorage for every named session. Keep shared Downloads explicit. Apply trust/remote and agent network-filtering policy at the profile-resolution boundary rather than bypassing existing restrictions.

## Estimated changed lines (planning ranges, not measured patches)

| File | Functions / changes | Changed lines |
|---|---|---:|
| P/common/browserView.ts | IBrowserViewSessionOptions; profile descriptor in view info | 15–30 |
| P/electron-main/browserSession.ts | getOrCreateGlobal, getOrCreate; validate ID, partition and session ID | 30–55 |
| P/electron-main/browserViewMainService.ts | _getViewInfo profile descriptor; preserve child context | 15–35 |
| W/common/browserEditorInput.ts | IBrowserEditorInputData, accessor, serialize, BrowserEditorSerializer.deserialize | 20–40 |
| W/electron-browser/browserViewWorkbenchService.ts | createBrowserView, _getOrCreateLazy, _createModel; validation/restore/wake/child mapping | 40–75 |
| W/electron-browser/features/browserProfilesFeature.ts (new) | registry, getWidgets picker, replacement | 120–185 |
| W/electron-browser/browserView.contribution.ts | import new feature; resolver already spreads viewState | 1–2 |
| W/electron-browser/features/browserTabManagementFeatures.ts | NewTabAction.run source input and inherited profile viewState | 8–15 |
| src/vscode-dts/vscode.proposed.browser.d.ts | BrowserTabShowOptions.profile and documentation | 4–7 |
| src/vs/workbench/api/common/extHostBrowsers.ts | openBrowserTab fourth RPC argument and type validation | 3–7 |
| src/vs/workbench/api/common/extHost.protocol.ts | MainThreadBrowsersShape.$openBrowserTab optional profile argument | 1–3 |
| src/vs/workbench/api/browser/mainThreadBrowsers.ts | $openBrowserTab validation and viewState.profile | 5–12 |
| extension/extension.js | handle(open) profile validation/forwarding; remove phase-1 rejection | 4–8 |
| bin/agent-browser | main argparse and request profile field | 4–8 |
| BrowserView/API/bridge tests | profile transport, invalid ID, serializer restart, sleep, Ctrl+T, children, replacement failure | 120–190 |

Estimated minimum: 390–672 changed lines including tests. No BrowserTabDto change or relay change.
Optional per-profile download destinations: about 15–30 additional lines in BrowserSession.configure plus tests and retention policy.

## Risks and verification needed

- R1 Explicit session options bypass _resolveStorageScope's workspace-trust fallback. Validate named persistent selection against trust/remote rules before creation, including restored viewState. Never silently substitute another account on rejection.
- R2 isBrowserViewStorageScopeShareableWithAgent and main-service validation restrict filtered agents to Agent scope; sandboxed views require owning Agent affinity. Keep those guards. API transport is now traced, but runtime CDP access to named persistent profiles under each filtering configuration still needs verification.
- R3 Website Google sign-in/OAuth compatibility remains unmeasured (PLAN S2). Chrome browser sign-in and ChromeSync are not implemented; a Chrome user agent does not add them.
- R4 Verify two distinct cookie/history/permission markers across restart, sleep/wake, window.open, context-menu links and Ctrl+T. Test restart with neither session live. Child descriptor-to-input mapping must preserve profile before serialization.
- R5 Shared-profile tabs intentionally share logins/history/grants; Downloads still share a folder. Authorized agents can access that profile's data. Replacement changes tab identity and loses unsaved page state; existing close/open events retire old bridge handles.
- R6 Estimates are static-source ranges. No builds, editor/bridge actions, profile-data access or runtime tests. Remaining uncertainty is behavior under real website login and policy configurations, not the API transport or feature registration location.

## Exactly three user-only questions (recorded, not asked now)

- Q1 Which initial account names should appear, and which should be the default for new user tabs and agent tabs?
- Q2 Which saved profiles may agents use without another confirmation, and which must remain available only to you?
- Q3 Should downloads stay in your shared Downloads folder or go into a separate folder for each profile?
