# Removal map: Agent Editor on VSCodium 1.143.17232

Source: VSCodium tag `1.143.17232`, whose `upstream/stable.json` is `{"tag":"1.143.1","commit":"e646868227c3e3a9e3f24277c8c7220be42c0be7"}`. That is microsoft/vscode tag `1.143.1` (2026-10-22). The installed `product.json` commit `c072cf64…` is VSCodium's own build commit, not an upstream one.

Work tree: `~/agent-editor/build/research-src/` (WSL). It holds `vscode/` (sparse checkout at e646868), `vscodium/` (tag checkout), `tools/check.py` and two draft patches. Unless marked otherwise, line numbers refer to upstream e646868.

## How the checks were done

- `tools/deps.py` builds the static import graph of `src/vs` (7,403 files). `tools/check.py` removes the given import lines from `workbench.desktop.main.ts` and `workbench.common.main.ts`, then walks what is still reachable from them. It reports every service that reachable code injects (`@IFoo` or `accessor.get(IFoo)`) but that no reachable `registerSingleton` registers any more.
- A missing service does not stop the build. It fails at runtime: `instantiationService.ts:142` passes `undefined`, and the constructor then throws. For ext-host customers (`mainThread*`) the error is caught in `extensionHostManager.ts:286-305`. The API namespace stops working, but the extension host stays up.
- Microsoft's own trimmed workbench, the Agents window (`src/vs/sessions/sessions.common.main.ts`), already leaves out the scm, search, timeline, outline, userDataSync, welcome, debug and testing UI. It replaces them with `searchQuickAccess.contribution` + `search.common.contribution` (lines 273-279), `scm.service.contribution` + `quickDiff.contribution` (285-289), `timeline.service.contribution` (418), `NullDebugService` (291-296) and `NullTestService`/`NullTestProfileService`/`NullTestResultService` (246-253). The plan below copies that pattern.
- Limit: this is static analysis only. Commands invoked by string ID, menu IDs, context keys and view-container IDs are not traced. Nothing was compiled.

## Patch placement

- `prepare_vscode.sh:150-182` runs in this order: `patches/*.json` remove actions, then `patches/*.patch`, then `patches/{OS}/*.patch`, then `patches/user/*.patch`. Our patches go in `patches/user/`, which accepts `.patch` only.
- Generate our diffs against the tree after VSCodium's patches are applied. For example, `81-ui-disable-onboarding.patch` edits `workbench.common.main.ts:396-398`, and a diff made against upstream fails there (tested). `91-workbench-trim.patch` was regenerated on the post-VSCodium tree.
- Drop built-in extensions through the build filter, not by deleting folders. VSCodium patches `extensions/git`, `extensions/github` and `extensions/github-authentication` (`00-ext-git-ai-coauthor-off`, `00-ext-github-*`, `00-brand-remove-branding`), so deleting those folders makes its patches fail.

## Feature table

Sizes are lines changed. The "imports to remove" column names `workbench.common.main.ts` as **C** and `workbench.desktop.main.ts` as **D**. The web main is not built for desktop and needs no change.

| # | Feature | Imports to remove / change | Dependents and risk (checker result) | VSCodium already | Patch size | Recommendation |
|---|---|---|---|---|---|---|
| F1 | Copilot, chat, inline chat, agent sessions, MCP UI | Remove C231 `remoteAgentHost.contribution`, C232 `chat.view.contribution`, C236 `agentsVoice.contribution`, C238 `mcp.view.contribution`, C393 `agentSessionsWelcome`, C403 `modelPickerTryout`, C435 `remoteCodingAgents`, D198 `chat/electron-browser/tunnelHost.contribution`, D201 `agentsVoiceNativeCommands`. Keep C228 `chat.shared` (3,478 lines, 67 singletons), C229 `chat.contribution`, C230 `agentHost.contribution`, C233 `inlineChat`, C237 `mcp.contribution`, C239-240, D197, D213. | The 9 removals give 0 missing services and 55 fewer modules. Removing `chat.shared` + `chat.contribution` leaves 60+ services missing. Among them, `IQuickChatService` and `IChatWidgetService` are injected by `contrib/search/browser/anythingQuickAccess.ts:148,151`, so **Ctrl+P breaks**. `ILanguageModelToolsService`, `IChatService` and the `mainThreadChat*` customers (22 API files) also go, as do terminal chat and accessibleView. Removing `inlineChat` loses `IInlineChatSessionService`, which is injected by `codeEditor/browser/emptyTextEditorHint/emptyTextEditorHint.ts` and by notebook cell view models (every empty editor). Removing `mcp.contribution` loses `IMcpRegistry`, `IMcpService` and `IWorkbenchMcpGatewayService`, which `authentication.contribution` and `mainThreadMcp` need. `agentHost.contribution` registers `IAgentHostByokLmHandler`, needed by `platform/agentHost/common/agentHostClientByokLmChannel.ts`. Claude Code 2.1.318 calls no `vscode.lm`, `vscode.chat` or `registerMcpServerDefinitionProvider` (0 hits in `extension.js`). Its "mcp" strings belong to its own client. | `52/53-ext-copilot-remove-it` deletes `extensions/copilot` and the agentHost copilot/claude/codex node code (132 paths). `00-copilot-fix-action-condition.patch` sets `chat.disableAIFeatures` default **true** (`chat.shared.contribution.ts:2418`) and gates chat/inline/MCP/scm actions on it. `agentHostEnablementService.ts:32` disables the agent host while that setting is true. `00-copilot-remove-terminal-hint`, `00-copilot-disable-terminal-suggest`. `80/81-ui-disable-onboarding` removes `welcomeOnboarding`. | 2 files, about 9 lines removed (inside `91-workbench-trim.patch`) | Remove the 9 listed. Keep the rest with `chat.disableAIFeatures=true`. Full removal would mean patching about 120 files outside `contrib/chat`, which is not maintainable. |
| F2 | Accounts, Settings Sync, MS/GitHub auth | Remove C426 `userDataSync.contribution`, C432 `editSessions.contribution`, D160 `userDataSync/electron-browser/userDataSync.contribution`. Keep the services at C100, C114, C115-123, D76-77, D92. Default-hide the Accounts icon at `browser/parts/globalCompositeBar.ts:863` by changing the `true` argument to `false`. Exclude extensions `microsoft-authentication` (3.9 MB shipped, native), `github-authentication` and `github`. | The 3 contrib removals give 0 missing and 16 fewer modules. Removing the userDataSync **services** breaks `settingsEditor2`, `relauncher`, `update.ts`, `extensionsWorkbenchService`/`extensionsActions` (`IUserDataSyncWorkbenchService`, `IUserDataSyncEnablementService`, `IUserDataAutoSyncService`) and `settingsResource` (`IUserDataSyncUtilService`). Keep `contrib/authentication`: it hosts the `authentication` extension point and MCP auth actions, and `mainThreadAuthentication` needs the services. None of our extensions call `vscode.authentication`. | `00-cloud-remove.patch` stubs `editSessionsStorageService.ts`. `00-ext-github-authentication-use-pat`, `00-ext-github-remove-vscodedev`. | 2 files and 4 lines, plus 1 line in `globalCompositeBar.ts`, plus 3 names in the extension exclude list | Remove the UI. Keep the services. Default-hide Accounts. |
| F3 | Search view (Ctrl+P must keep working) | At C271-272, replace `search.contribution` + `searchView` with `searchQuickAccess.contribution` + `search.common.contribution`, plus one `registerSingleton(ISearchViewModelWorkbenchService, SearchViewModelWorkbenchService)` (from `search.contribution.ts:43`). Optionally remove C275 `searchEditor.contribution` and extension `search-result`. | With the singleton kept there are 0 missing. Without it, `replaceService.ts:70` loses `ISearchViewModelWorkbenchService`. Ctrl+P (`AnythingQuickAccessProvider`), `@` and `#` symbol pickers stay in `searchQuickAccess.contribution.ts`. Lost: Ctrl+Shift+F / `workbench.action.findInFiles`, `%` text-search quick pick (`search.contribution.ts:87-100`), and `search.*` settings that only `search.contribution.ts:102-240` registers (`search.common.contribution` keeps `search.exclude` etc.). `vscode.workspace.findFiles` (Claude Code) uses `ISearchService` at D90 and is unaffected. | Nothing | 1 file, about 6 lines | Remove (Sessions-proven split) |
| F4 | Source Control view + git ext | Remove C285 `scm.contribution`. Keep C286 `quickDiff`, C287 `scm.service`, C281 `git.contributions`, C282. Exclude extensions `git`, `git-base`, `github`, `merge-conflict`. | 0 missing. Removing all of `contrib/scm` would lose `ISCMService`, `ISCMViewService`, `IQuickDiffService` and `IQuickDiffModelService` (`mainThreadSCM`, `mainThreadEditors`, `mainThreadDocumentsAndEditors`, `formatModified`, `multiDiffEditor/scmMultiDiffSourceResolver`, chat). Removing C281 loses `IGitService` (`mainThreadGitExtensionService`, chat). Effect: no git gutter quick-diff or SCM explorer decorations. Claude Code has no `vscode.git` or `scm` use (0 hits). It runs the git CLI itself. | `00-copilot-fix-action-condition` edits `scm.contribution.ts:680` and `scmInput.ts:849`. The file stays, so there is no conflict. `00-ext-git-ai-coauthor-off`. | 1 line, plus the exclude list | Remove |
| F5 | Run/Debug, Testing | Remove C290-295 (6 debug imports) and C250 `testing.contribution`. Add `NullDebugService`/`NullDebugVisualizerService` and the 3 null testing services, copied from `sessions.common.main.ts:246-253,291-296`. Keep D135 `extensionHostDebugService`. Set `builtInExtensions` to `[]` (drops `ms-vscode.js-debug`, `js-debug-companion`, `vscode-js-profile-table`, about 5.5 MB) and exclude `debug-auto-launch` and `debug-server-ready`. | With the null services, 0 missing and 78 fewer modules. One false positive remains: `ITestResultStorage`, which only the real `TestResultService` uses. `IDebugService` is injected outside debug by `mainThreadDebugService`, `accessibilitySignals`, `notebook/executeActions`, `notebookInlineVariables`, `quickaccess/viewQuickAccess`, `remote/browser/remoteExplorer.ts` (WSL view), `mcp/common/mcpDevMode` and `extensions/debugExtensionHostAction`. All of them are covered by `NullDebugService` (`nullDebugService.ts:106-112` implements `getAdapterManager`/`getModel`/`getViewModel`). | Nothing | 1 file, about 18 lines, plus a product.json overlay | Remove with null services |
| F6 | Timeline, Outline views | Remove C441 `timeline.contribution` (keep C442 `timeline.service`) and C414 `outline.contribution` (keep C413 `documentSymbolsOutline`, C127 `outlineService`). | 0 missing (2 and 4 fewer modules). `ITimelineService` is needed by `localHistory` + `mainThreadTimeline`. `IOutlineService` feeds breadcrumbs, Go to Symbol (`gotoSymbolQuickAccess`) and `mainThreadCustomEditors`. Local History keeps recording and stays reachable through its commands. | Nothing | 2 lines | Remove |
| F7 | Getting Started, Welcome, walkthroughs | Remove C392 `gettingStarted.contribution`, C394 `walkThrough.contribution`, C393 (in F1). | 0 missing. `IWalkthroughsService` stays registered because `remote/browser/remote.ts:55,468` imports `gettingStartedService.ts` (`registerSingleton` at :772), and the WSL Remote Explorer help pane needs it. The `walkthroughs` extension point stays registered too (`gettingStartedService.ts:26`). Lost: the `workbench.action.openWalkthrough` command (`gettingStarted.contribution.ts:43`), which Claude Code calls from its "open walkthrough" command (1 call site, no impact otherwise), and the `workbench.startupEditor` setting (:317), so no startup editor shows. | `80/81-ui-disable-onboarding` removes `welcomeOnboarding` and the onboarding hook in `startupPage.ts`. | 2 lines | Remove. If the Claude Code walkthrough matters, default-off `workbench.startupEditor` to `none` instead (1 line). |
| F8 | Minimap, breadcrumbs | Default-off: `editor/common/config/editorOptions.ts:3488` `enabled: true` becomes `false` (the schema at :3507 follows `defaults.enabled`), and `browser/parts/editor/breadcrumbs.ts:129` `default: true` becomes `false`. | Removal would touch editor core. The minimap is a view part wired in `editor/browser/view.ts`, and its width is part of `EditorLayoutInfo` in `editorOptions.ts`. Breadcrumbs are wired in `editorHeaderControl.ts` and `singleEditorTabsControl.ts`. VSCodium's `00-ui-custom-font.patch` (4,535 lines) edits minimap-width math in the find widget and breadcrumbs CSS, so a removal patch would conflict on every rebase. | Nothing | 2 files, 2 lines | Default-off. It is cheaper and safer. |
| F9 | Gear (Manage) menu items, main menu bar | Delete these `MenuId.GlobalActivity` items: Command Palette at `contrib/quickaccess/browser/quickAccess.contribution.ts:91-98`, Tasks at `contrib/tasks/browser/task.contribution.ts:363-371`, Snippets at `contrib/snippets/browser/commands/configureSnippets.ts:282`. Keep `themes.contribution.ts:903`, `preferences.contribution.ts:241/904`, `extensions.contribution.ts:710` and `userDataProfile.ts:180`. F2 removes the Backup and Sync items (`userDataSync.ts:779-928`). Menu bar: change the `window.menuBarVisibility` default at `browser/workbench.contribution.ts:939` from `'classic'` to `'hidden'`. | Commands stay registered, only the menu entries go. Keep `tasks` and `snippets` contributions: the terminal uses `ITaskService` (`terminalContrib/chatAgentTools`, `mainThreadTask`), and `tabCompletion` + `ISnippetsService` drive editor snippets. Do not remove `menubar.contribution` (C54): it registers the menu models used by Alt-key and native menus. | `00-ui-disable-modernui` hides Layout Density (`modernUI.contribution.ts:65`). `00-update-disable.patch.yet` is applied only with `DISABLE_UPDATE=yes`. | 4 files, about 22 lines | Remove the menu items. Default-off the menu bar. |
| F10 | Built-in extensions trim | Add names to `excludedExtensions` in `build/lib/extensions.ts:318-326` (it already lists `copilot`). This one list drives both the desktop and the REH/WSL-server packaging (`doPackageLocalExtensionsStream`, :424). Set `"builtInExtensions": []` in VSCodium's `product.json` overlay (merged by `jq '.[0] * .[1]'`, `prepare_vscode.sh:126`). | Only cross-dependencies: `git` and `github` both need `git-base`. Nothing on the keep list depends on a dropped one. See the list below. | Excludes `copilot` + test extensions | 1 file, about 50 lines, plus the product.json overlay | Exclude |

### F10: built-in extensions (shipped size measured from the installed `AgentEditor/resources/app/extensions`, 101 MB total)

- **Keep (asked for):** `terminal-suggest` 1.6M, `references-view` 460K, `media-preview` 88K, `simple-browser` 156K, `theme-defaults` 124K, `json` 272K, `json-language-features` 1.0M, `markdown-basics` 72K, `markdown-language-features` 9.6M, `python` 100K, `typescript-basics` 396K, `javascript` 400K, `css` 76K, `html` 72K.
- **Keep (needed or cheap):** `configuration-editing` 144K (settings and keybindings IntelliSense), `theme-seti` 100K (default `workbench.iconTheme` = `vs-seti`, `workbench/services/themes/common/workbenchThemeService.ts:48`), `extensions/node_modules` 17M (shared runtime of the language servers), and small grammars `shellscript`, `bat`, `powershell`, `yaml`, `ini`, `dotenv`, `docker`, `diff`, `log`, `make`, `xml`, `sql` (8-112K each).
- **Optional:** `typescript-language-features` 712K (TS IntelliSense), `css-language-features` 1.7M, `html-language-features` 2.4M, `emmet` 260K.
- **Drop, the largest first:** `mermaid-markdown-features` 47M (also contributes `chatOutputRenderers` and `languageModelTools`), `microsoft-authentication` 3.9M, `cpp` 1.9M, `git` 976K, `markdown-math` 892K, `latex` 688K, `theme-modern-icons` 412K, `extension-editing` 372K, `github` 304K, `github-authentication` 300K, `objective-c` 284K, `php-language-features` 240K, `ipynb` 220K, `npm` 208K, `merge-conflict` 196K, `php` 136K, `swift`, `less`, `csharp`, `search-result` (only if `searchEditor` goes), `ruby`, `perl`, `go`, `r`, `jake`, `scss`, `notebook-renderers`, `grunt`, `julia`, `java`, `razor`, `fsharp`, `debug-server-ready`, `debug-auto-launch`, `coffeescript`, `groovy`, `rust`, `handlebars`, `git-base`, `vb`, `tunnel-forwarding` (dev-tunnel port commands, not WSL forwarding), `pug`, `lua`, `gulp`, `restructuredtext`, `dart`, `shaderlab`, `hlsl`, `clojure`, `prompt-basics`, and `theme-{abyss,kimbie-dark,monokai,monokai-dimmed,quietlight,red,solarized-dark,solarized-light,tomorrow-night-blue}`. The drop set comes to about 62 MB.
- Optional build speed-up: also remove the dropped names from `build/npm/dirs.ts` (43 entries; :25 `extensions/git`, :41 `mermaid-markdown-features`, :42 `microsoft-authentication`). This is how VSCodium handled `copilot`. Without it, `npm install` still runs in those folders, which is harmless.

## Combined result

All F1-F7 import changes together leave **0 missing services**, with 187 fewer reachable workbench modules (4,772 to 4,585, about 4%). The draft patch, generated on the post-VSCodium tree, is at `~/agent-editor/build/research-src/91-workbench-trim.patch` (2 files, 144 lines, 44 changed). It has not been compiled. The next step is `npm run compile-check-ts-native` (or a full build) and a run with DevTools open, watching for `depends on UNKNOWN service` / `Cannot instantiate named customer`.

## Extension risk (F-section cross-check)

| Extension | APIs used (from bundle or manifest) | Affected by plan? |
|---|---|---|
| `anthropic.claude-code` 2.1.318 | Webview views and panels, `createTerminal`, `window.tabGroups` (28), `workspace.findFiles`, `getDiagnostics`, `vscode.diff`, `vscode.changes`, `registerUriHandler`, commands `workbench.action.openWalkthrough`/`openSettings`/`moveEditorToNewWindow`/`terminal.*`, `revealInExplorer`, `notebook.cell.execute`. Contributes `walkthroughs` and a `secondarySidebar` container. No `lm`, `chat`, `scm`, `debug`, `authentication` or `tests` use. | Only `openWalkthrough` (F7). Everything else is kept. |
| `local.agent-tabs` | `tabGroups`, `terminals`, `createTerminal`, `registerTreeDataProvider`, `vscode.getEditorLayout`/`setEditorLayout`, `workbench.action.terminal.moveToEditor`/`moveToTerminalPanel`/`renameWithArg`, `moveEditorToBelowGroup`. View in the `agentFilesSessions` container. | No |
| `local.agent-files` | Tree view, webview view, custom editor, file decorations, `activeTerminal`, `revealFileInOS`, `vscode.open`, `terminal.renameWithArg`. | No |
| `roster` | `createWebviewPanel`, `registerWebviewPanelSerializer`, `tabGroups`, `terminals`. | No |
| `snap-dictate` | `extensionKind: ui`, spawns `snapd.exe`, no contributes. | No |
| `open-remote-wsl` | Remote resolver plus `contrib/remote`. The Remote Explorer (`remoteExplorer.ts`) injects `IDebugService` (covered by the null service) and `IWalkthroughsService` (kept through `remote.ts`). The REH server packs the same filtered extension list, so a WSL folder gets no `git` extension and no SCM. | Covered |

## Terminal resize (Q3)

- File: `src/vs/workbench/contrib/terminal/browser/terminalResizeDebouncer.ts` (101 lines), class `TerminalResizeDebouncer`, method `resize(cols, rows, immediate)`.
- Constants at :11-17: `StartDebouncingThreshold = 200`, `DebounceResizeXDelay = 100`.
- :51 resizes both dimensions **at once** when `buffer.normal.length < 200`. That sends a pty resize (SIGWINCH to tmux) on every layout frame of a drag.
- Above 200 lines, :85 resizes rows at once on every frame, and :87 `RunOnceScheduler.schedule()` re-arms the 100 ms timer on each event. That is a trailing debounce, so cols update only after the drag stops.
- Caller: `terminalInstance.ts:2051-2056` `layout()`, then `_resize()` (:2077), then `_resizeDebouncer.resize(cols, rows, immediate ?? false)` (:2118). The callbacks (`terminalInstance.ts:830-855`) call `xterm.resize` and then `_updatePtyDimensions` (:2121), which goes to `processManager.setDimensions`.
- The patch below throttles both dimensions at 100 ms whatever the buffer length is. The first event of a drag applies at once, later sizes apply every 100 ms during the drag, and a scheduled trailing call applies the final size.
- `immediate` callers keep the immediate path (`setOverrideDimensions(…, true)` :2219). So do hidden terminals (idle callback, unchanged) and `flush()` (:1456).
- The patch applies cleanly (`git apply --check`) and no test file references the class. It is saved at `~/agent-editor/build/research-src/90-terminal-resize-throttle.patch`. With it, the 200-blank-line workaround before `tmux attach` is no longer needed.

```diff
diff --git a/src/vs/workbench/contrib/terminal/browser/terminalResizeDebouncer.ts b/src/vs/workbench/contrib/terminal/browser/terminalResizeDebouncer.ts
--- a/src/vs/workbench/contrib/terminal/browser/terminalResizeDebouncer.ts
+++ b/src/vs/workbench/contrib/terminal/browser/terminalResizeDebouncer.ts
@@ -10,10 +10,10 @@ import type { XtermTerminal } from './xterm/xtermTerminal.js';
 
 const enum Constants {
 	/**
-	 * The _normal_ buffer length threshold at which point resizing starts being debounced.
+	 * Minimum time between two applied resizes while the terminal is being resized (drag).
+	 * Applies regardless of buffer length; the first and last sizes of a drag always apply.
 	 */
-	StartDebouncingThreshold = 200,
-	DebounceResizeXDelay = 100,
+	ResizeThrottleDelay = 100,
 }
 
 export class TerminalResizeDebouncer extends Disposable {
@@ -23,11 +23,13 @@ export class TerminalResizeDebouncer extends Disposable {
 	private readonly _resizeXJob = this._register(new MutableDisposable());
 	private readonly _resizeYJob = this._register(new MutableDisposable());
 
+	private _lastResizeTime: number = 0;
+
 	// Owned by the disposable store so the pending timer is cancelled on dispose,
 	// avoiding callbacks that fire against a torn-down xterm renderer.
-	private readonly _debounceResizeXScheduler = this._register(new RunOnceScheduler(
-		() => this._resizeXCallback(this._latestX),
-		Constants.DebounceResizeXDelay,
+	private readonly _throttleScheduler = this._register(new RunOnceScheduler(
+		() => this._applyLatest(),
+		Constants.ResizeThrottleDelay,
 	));
 
 	constructor(
@@ -47,11 +49,12 @@ export class TerminalResizeDebouncer extends Disposable {
 		this._latestX = cols;
 		this._latestY = rows;
 
-		// Resize immediately if requested explicitly or if the buffer is small
-		if (immediate || this._getXterm()!.raw.buffer.normal.length < Constants.StartDebouncingThreshold) {
+		// Resize immediately only if requested explicitly
+		if (immediate) {
 			this._resizeXJob.clear();
 			this._resizeYJob.clear();
-			this._debounceResizeXScheduler.cancel();
+			this._throttleScheduler.cancel();
+			this._lastResizeTime = Date.now();
 			this._resizeBothCallback(cols, rows);
 			return;
 		}
@@ -80,21 +83,35 @@ export class TerminalResizeDebouncer extends Disposable {
 			return;
 		}
 
-		// Update dimensions independently as vertical resize is cheap and horizontal resize is
-		// expensive due to reflow.
-		this._resizeYCallback(rows);
-		this._latestX = cols;
-		this._debounceResizeXScheduler.schedule();
+		// Throttle: apply the latest size at most once per ResizeThrottleDelay. The first event
+		// of a drag applies at once, later ones apply every ResizeThrottleDelay during the drag,
+		// and the scheduled trailing call applies the final size.
+		if (!this._throttleScheduler.isScheduled()) {
+			const wait = Constants.ResizeThrottleDelay - (Date.now() - this._lastResizeTime);
+			if (wait <= 0) {
+				this._applyLatest();
+			} else {
+				this._throttleScheduler.schedule(wait);
+			}
+		}
+	}
+
+	private _applyLatest(): void {
+		if (this._store.isDisposed) {
+			return;
+		}
+		this._lastResizeTime = Date.now();
+		this._resizeBothCallback(this._latestX, this._latestY);
 	}
 
 	flush(): void {
 		if (this._store.isDisposed) {
 			return;
 		}
-		if (this._resizeXJob.value || this._resizeYJob.value || this._debounceResizeXScheduler.isScheduled()) {
+		if (this._resizeXJob.value || this._resizeYJob.value || this._throttleScheduler.isScheduled()) {
 			this._resizeXJob.clear();
 			this._resizeYJob.clear();
-			this._debounceResizeXScheduler.cancel();
+			this._throttleScheduler.cancel();
 			this._resizeBothCallback(this._latestX, this._latestY);
 		}
 	}
```

Rows are now throttled too. Before, they resized on every frame, and each row resize also triggered a pty resize and a tmux redraw. To keep rows instant, put back `this._resizeYCallback(rows);` before the throttle block. That brings the per-frame SIGWINCH back for vertical drags.
