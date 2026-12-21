# B20: accounts and top panel, focused read-only review

2026-11-15. One round against `source-build/patches/98-agent-browser.patch` and its applied source at
`/home/demch/agent-editor/build/work/vscodium/vscode/`. Source references below are relative to that root.
Only this note was written. No build, editor, installed data, real bridge, login, or account was touched.
Reproductions below are source-derived unless explicitly marked as an executed isolated probe.

## Findings, most severe first

### F1 — P1: reopening or copying a named-account tab silently uses Default

`src/vs/workbench/contrib/browserView/common/browserEditorInput.ts:367` builds `toUntyped().options.viewState`
with URL/title/favicon but no profile. `copy():352` likewise creates a fresh input without its profile.
`dispose():420` also replaces `_initialData` without retaining profile. By contrast, only `serialize():431`
keeps it. `src/vs/workbench/services/history/browser/historyService.ts:685` uses `toUntyped()` for reopening
closed editors; `src/vs/workbench/browser/parts/editor/editorGroupView.ts:699` disposes before the close completes.

Normal-use reproduction: open a website in Work, close its tab, use Reopen Closed Editor. The new lazy input
has no profile and resolves the original/default storage scope, so the website can use the user's Default
login. Copy into New Window has the same omission. Restart serialization of an ordinary still-open tab
is a different path and does retain profile.

Evidence: executed the exact `toUntyped` method body from disk with a stub whose profile was `work`.
The resulting viewState contained only URL/title, no profile. No editor or website was involved.

### F2 — P1: the browser row's plus button can create a tab in Default while displaying Work

`src/vs/workbench/contrib/agentEditor/browser/agentBrowser.ts:391` creates the plus button with a mousedown
handler stopping propagation, and a click handler executing the global New Tab command without an originating
editor. `src/vs/workbench/contrib/browserView/electron-browser/features/browserTabManagementFeatures.ts:426`
defaults its source to `editorService.activeEditorPane`; lines 432–437 inherit that source's profile.
`src/vs/workbench/browser/parts/editor/editorGroupView.ts:489` only activates on container focus when the
group is empty; title activation normally uses the mousedown listener at line 521, which this button stops.

Normal-use reproduction: leave a Work browser tab visible beside a terminal/text-editor group, focus the
other group, then click the browser row's plus button directly. The command reads the other group's active
pane, finds no browser profile, and opens a Default-scope tab in the browser group. Pass the browser group's
actual active input, or activate that group before executing the command. This is a source-traced event
ordering finding, not a live click test.

### F3 — P1: account removal leaves other windows' tabs alive and permits removed IDs to reopen

`src/vs/workbench/contrib/agentEditor/browser/agentBrowser.ts:269` disposes only this renderer's
`browsers.getKnownBrowserViews()`, clears the main-process session, then removes the registry entry.
`src/vs/workbench/contrib/browserView/electron-browser/browserViewWorkbenchService.ts:426` does not validate
lazy/restored profile IDs against the registry. `src/vs/platform/browserView/electron-main/browserSession.ts:137`
only validates their syntax, so an otherwise valid removed ID still creates/reuses a persistent partition.

Normal-use reproduction: open Work tabs in two ordinary editor windows sharing user data; remove Work in one.
The second window retains its live Work tabs, which can write cookies/storage/history again after clearing.
Restoring its saved Work tab also reopens the removed partition. The badge's missing-name fallback labels
that orphan session Default. Re-adding the same name can reuse its old ID and inherit data repopulated by the
surviving window. Removal needs main-process/global coordination and an opening/removal gate, including
restored inputs. With only one window and no concurrent opens, the explicit clear path is present.

### F4 — P1: selecting a named account bypasses the existing untrusted-workspace storage boundary

`src/vs/workbench/contrib/browserView/electron-browser/browserViewWorkbenchService.ts:440` directly chooses
`{scope: Global, profile}` for every non-default profile. `_resolveStorageScope():480`, which forces ephemeral
storage in an untrusted workspace at lines 485–493, is called only for the no-profile/default branch.

Normal-use reproduction: open an untrusted workspace and open a named account, or let the agent API create
its implicit Agents tab. The tab gets a persistent global account session instead of the ephemeral storage
mandated by the existing trust policy. A restored named-account tab takes the same branch. Account selection
must apply the trust/storage policy before creating persistent sessions. No trust state was changed here.

### F5 — P2: duplicate visible account names, including Default, are accepted

`src/vs/workbench/contrib/browserView/common/browserProfiles.ts:38` makes only IDs unique; it trims display
names but does not check their uniqueness. `renameProfile():50` can also collide with any existing name.
The card and rename/remove pickers display names without IDs (`agentBrowser.ts:157`, `:235`, `:259`).

Normal-use reproduction: add `Work`, then ` Work `, or rename another account to `Work`/`Default`. Distinct
sessions have identical labels, so a person can open or remove the wrong account. Case-only variants also
remain separate. The bridge's ambiguous-name rejection avoids a silent agent fallback, but makes those
accounts unusable by that name; it does not fix the human picker.

Evidence: executed the exact `addProfile` body with in-memory storage. Adding `Work`, ` Work `, `work`, and
`Default` produced IDs `work`, `work-2`, `work-3`, `default-2`, with duplicate visible Work and Default labels.
A rename retains its ID, so rename itself does not create a second session.

### F6 — P2: account badge/current mark is based on global focus and does not refresh on rename

`src/vs/workbench/contrib/agentEditor/browser/agentBrowser.ts:100` reads the window-global active editor.
`paintAccount():376` uses it for the browser group's visible toolbar rather than that group's active input.
The update subscriptions at line 373 have no profile-storage change listener; the card snapshots its list
and current ID at lines 143–144.

Normal-use reproduction: show Work beside a text/terminal group, focus the other group. The visible Work
page's avatar is painted as Default. Rename Work without changing the active editor and its old initial,
color and accessible label can remain until a group/editor event. A card open during an external rename or
removal also remains stale. Bind to the toolbar's input and profile-storage changes, and close/refresh a
card when its captured account state changes. Account creation/removal usually changes editors, but rename
has no such guaranteed event.

### F7 — P2: showTab accepts ordinary user views without an agent-tab check

`src/vs/workbench/contrib/agentEditor/browser/agentBrowser.ts:284` accepts any known view ID, creates/resolves
a preferred group before checking that input, opens it, then opens/maximizes the browser page. No `agentTab`
or other agent-origin/ownership check exists.

Reproduction: an extension calls `agentEditor.browser.showTab` with the ID of an ordinary user tab. That tab
is opened in the browser group and the visible layout changes. An invalid ID can still create a group before
throwing. This requires a command caller supplying that ID; the normal agent-owned-tab path keeps the same
input/session. If showing user tabs is intentionally supported, document that permission explicitly rather
than describing this command as limited to agent tabs.

## Lower-priority notes

- L1 — `agentBrowser.ts:391`: tab-list/plus are focusable `div role=button` elements with click handlers only; Enter/Space have no activation handler or native button behavior.
- L2 — `browserProfiles.ts:29`: valid JSON of the wrong shape (for example `{}` or `[null]`) escapes the parse catch and throws in `added.filter`; this requires damaged/externally written storage, not normal account UI use.
- L3 — `media/agentBrowser.css:141`: toolbar styling applies to every `.browser-root`, including non-browser-page groups; the globally registered account action then anchors only to `.agent-browser-page` (`agentBrowser.ts:145`), so another group's account button can be a no-op or target the wrong toolbar.

## Checked without an additional finding

- Main-thread agent opening (`mainThreadBrowsers.ts:61–68`) rejects empty, unknown and removed string IDs against the registry. Missing profile selects Agents, not Default. Ext-host non-string options are converted to missing (`extHostBrowsers.ts:200`), hence Agents. Explicit `default` is allowed. The restore/internal paths in F3 are the separate gap.
- Link context-menu creation uses the opener's session ID (`browserViewMainService.ts:605–609`); popup creation also carries that session (`:440–448`). The child input records `info.state.profile` (`browserViewWorkbenchService.ts:543`). No popup-to-Default fallback was found in these paths.
- Ordinary open-tab restart serialization and sleep retain profile; show reuses the same BrowserEditorInput. Copy/reopen omissions are F1.
- Removal calls `BrowserSession.clearData()` (`browserSession.ts:428`), which clears certificate trust, per-session history and permissions, then delegates browsing-data clearing to Electron; the account clear service flushes the cookie store (`browserViewMainService.ts:327`). No disk contents or live cache/service-worker clearing were inspected, so this is not runtime erasure proof. Favorites are intentionally shared per the design note and are not removed.
- Account card row/document listeners are returned in a DisposableStore owned by the context view; Escape/outside click have explicit close handlers. Dialogs use `ignoreFocusLost:true`. No additional verified focus trap was found in this source pass.
- Tab-row CSS is scoped by `.agent-browser-page`; the broader browser-toolbar rules are L3. BrowserPage is a window singleton, so reopen does not multiply its subscriptions or minute timer. They remain installed for the window lifetime; there is no per-page disposal, but no repeated-open growth was found.

## Evidence and limits

Two isolated, read-only Node probes executed exact extracted method bodies: missing profile in toUntyped,
and duplicate display names from addProfile. Remaining findings are source/control-flow review. No build,
fixture suite, actual browser interaction, installed-source comparison, multiwindow removal, sign-in,
cache/service-worker erasure test or native editor test ran. The two design notes still say test-only/not
installed and describe the old placeholder account menu in the top-panel note; the lead's brief establishes
installation status for this review, not those stale headings.
