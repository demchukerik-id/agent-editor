# Tern: tab-group look + optimization plan (plan lead, final, 2026-12-15 05:10 UTC)

Sources read: plan-lead-brief.md, groups.html (r2 lane, a1 lifted), apply.py, args.gn, build.yml, stage.yml, build.py,
package.py, PROJECT.md (last 25 entries), optimization-audit.md (R-A), agent-panel/extension/background.js,
ChromeHost.cs launch args, and the real 159.0.8154.59 sources (docs/research/tab-groups/src plus 12 more files
fetched from googlesource). R-B's code map (tab-groups/findings.md, items E1-E9) is folded in; section 8 lists where this plan
differs from it and why.

Times are UTC with local (UTC-7) in brackets. The saved tree of run 49182307159 expires 2026-12-17 03:09 UTC
[Dec 16 20:09].

## 1. What the native code already does (no work)

| # | Design element | State in 159 | Evidence |
|---|---|---|---|
| F1 | Click badge = fold | Native: left click on the header toggles collapse, with a width animation | tab_group_header.cc `OnMouseReleased` -> `ToggleTabGroupCollapsedState` |
| F2 | Right-click group menu | Native bubble: name field, colour row, New tab in group, Move to new window, Ungroup, Close group, Delete group (saved), Focus group | tab_group_editor_bubble_view.cc 590-675 |
| F3 | Globe for tabs without an icon | Native default favicon is already the grey globe | chrome/browser/favicon/favicon_utils.cc `GetDefaultFaviconModel` |
| F4 | Plain "+" | New-tab button background = inactive-tab colour = the frame, so it already has no fill | tab_strip_color_mixer.cc 186-189. Confirm on a screenshot only |
| F5 | Active tab lifted | Tern's active tab already has the toolbar ground and an always-on steel outline; over a lane that is the "lifted" look, with a steel frame instead of a group-colour frame | apply.py browser_view.cc + chrome_color_mixer.cc edits |
| F6 | Live tab strip | The legacy views (tabs/tab_group_header.cc, tab_group_underline.cc) are live; tabs/common/* is behind `kTabStripUnification`, off by default | chrome/browser/ui/tabs/features.cc |
| F7 | PGO + ThinLTO | Already on through `is_official_build` and `checkout_pgo_profiles` | args.gn, build.py:67, R-A item 8 |
| F8 | Today's Tern look depends on the field-trial testing config | It turns on AppMenuGlowUp, MenuSimplification, RoundedIcons, TabStripDeclutter, ToolbarGlowUp, TabGroupsFocusing, Glic on Windows | testing/variations/fieldtrial_testing_config.json at the tag |

## 2. Build A: the one short build (6 source files, args.gn untouched)

Goal: lane, square tinted badge, no underline, Tern palette, close-x padding. Only additive `UI_EDITS` entries, so the resumed tree
(marker present) applies them. Every anchor below was counted = 1 in the real 159.0.8154.59 file.

### B1 Lane instead of underline (also removes the underline)
The underline view already spans the group's header and tabs and already follows drags, collapse and focus mode.
Paint it as the lane.

`chrome/browser/ui/views/tabs/tab_group_underline.cc`
1. Constructor: `    : tab_group_views_(tab_group_views), group_(group), style_(style) {}` -> same initialisers, body
   `{\n  // Tern: the lane lies over its tabs' area and must not take their clicks.\n  SetCanProcessEventsWithinSubtree(false);\n}`
   (same call TabGroupHighlight makes for the same reason; TabContainer::TargetForRect returns any non-Tab child first).
2. `OnPaint` body: replace the 6 lines from `  SkPath path = style_->GetUnderlinePath(GetLocalBounds());` to
   `  canvas->DrawPath(path, flags);\n` with:
   ```
     // Tern: a tinted lane behind the group's tabs instead of a line under them.
     const SkColor tern_c = tab_group_views_->GetGroupColor();
     const gfx::Rect b = GetLocalBounds();
     canvas->FillRect(b, SkColorSetA(tern_c, 0x24));
     const SkColor tern_line = SkColorSetA(tern_c, 0x6B);
     canvas->FillRect(gfx::Rect(b.x(), b.y(), b.width(), 1), tern_line);
     canvas->FillRect(gfx::Rect(b.x(), b.bottom() - 1, b.width(), 1), tern_line);
     canvas->FillRect(gfx::Rect(b.x(), b.y(), 1, b.height()), tern_line);
     canvas->FillRect(gfx::Rect(b.right() - 1, b.y(), 1, b.height()), tern_line);
   ```
   (`Canvas::FillRect(const Rect&, SkColor)` is the call the location-bar brackets already compile with; 0x24 = 14 %,
   0x6B = 42 %, the mockup's values.)
3. `    return gfx::Insets::TLBR(0, -kStrokeThickness, 0, -kStrokeThickness);` -> `    return gfx::Insets();  // Tern: the lane ends at the tab's edge`
4. `  return gfx::Rect(group_bounds.x(), y - kStrokeThickness, group_bounds.width(),\n                   kStrokeThickness);` ->
   ```
     // Tern: the lane spans the tabs' height (2 px above the tab shape, down to the toolbar line).
     const int tern_top = group_bounds.y() +
                          GetLayoutConstant(LayoutConstant::kTabStripPadding) - 2;
     return gfx::Rect(group_bounds.x(), tern_top, group_bounds.width(),
                      y - tern_top);
   ```

`chrome/browser/ui/views/tabs/z_orderable_tab_container_element.cc`
5. `  if (header || underline) {` -> `  if (header) {  // Tern: the lane paints under the tabs` (the lane then sorts
   with the drag highlight, below every tab; `underline` stays used by the CHECK above).

### B2 Square tinted badge
`chrome/browser/ui/views/tabs/common/tab_group_style.cc`
6. In `GetChipCornerRadius`: `  return orientation == TabStripOrientation::kHorizontal\n             ? kCornerRadius\n             : kVerticalCornerRadius;`
   -> `? 2  // Tern: square badge`. Do not change `kCornerRadius` itself: it is also the chip's side inset.

`chrome/browser/ui/views/tabs/tab_group_header.cc`
7. `  title_chip_->SetBackground(views::CreateRoundedRectBackground(color_, radii));` ->
   `...CreateRoundedRectBackground(SkColorSetA(color_, 0x3D), radii));  // Tern: tinted, not filled`
8. `      title_->SetEnabledColor(color_utils::GetColorWithMaxContrast(color_));` ->
   `      title_->SetEnabledColor(color_utils::AlphaBlend(SK_ColorWHITE, color_, 0.4f));  // Tern: light text in the group's colour`
   (`AlphaBlend(SkColor, SkColor, float)` is in ui/gfx/color_utils.h, already included by this file.)

A folded group keeps Chromium's rule (lane hidden when only the header is left), so it shows as the tinted badge
alone. No edit to tab_group_style_views.cc.

### B3 Tern palette for the 9 group colours
`chrome/browser/ui/color/chrome_color_mixer.cc`: anchor `    mixer[params.dialog_id] = {params.context_menu_id};\n  }\n`
(end of the group-colour loop), append 27 generated lines: for each of Grey, Blue, Red, Yellow, Green, Pink, Purple,
Cyan, Orange set `kColorTabGroupTabStripFrameActive<X>`, `kColorTabGroupTabStripFrameInactive<X>` and
`kColorTabGroupContextMenu<X>` (the bubble's swatch follows the last one) to
grey #5F6B74, blue #6E86A0 (steel), red #B04A5A (cherry), yellow #C98E3A (amber), green #7A7F3A (olive),
pink #7E4A6E (plum), purple #8E7CC3 (heather), cyan #7FA08A (sage), orange #B8A46A (straw).
Do NOT reuse the `// Apply high contrast recipes` anchor: it sits inside an existing edit's replacement text, and a
second insert there makes the first edit re-apply on the next run.

### B4 Close x with right padding
`chrome/browser/ui/views/tabs/tab.cc` (R-B's E6): `  int close_x = contents_rect.right();` ->
`  int close_x = contents_rect.right() - 5;  // Tern: room right of the close mark`. One integer; the anchor is far
from the existing icon-centring edit in the same file.

### Risk, test, verify
| # | Item | Files | Risk | Test before the push | Verify after install |
|---|---|---|---|---|---|
| B1 | Lane | tab_group_underline.cc, z_orderable_tab_container_element.cc | Medium: geometry is blind (±2 px expected); a missed edit 1 would make grouped tabs unclickable | T1-T3 | Window capture: lane behind tabs of 2 groups, no underline; click a grouped tab, drag a group, fold and unfold |
| B2 | Badge | common/tab_group_style.cc, tab_group_header.cc | Low: two argument changes and one constant | T1-T3 | Capture: square tinted chip, light coloured name, folded group = chip alone |
| B3 | Palette | chrome_color_mixer.cc | Low: same pattern as the steel-hairline lines | T1-T3 | Capture: bubble swatches and lanes show the 9 Tern colours |
| B4 | Close x padding | tab.cc | Low: one integer | T1-T3 | Capture: 5 px between the x and the tab's right edge; narrow tabs still show the x centred |

- T1 Apply test on real files, two paths that must end byte-identical: (a) pristine 159.0.8154.59 files -> apply.py at
  HEAD c7bd74b (= the saved tree) -> new apply.py twice; (b) pristine -> new apply.py twice. Second runs change nothing.
- T2 Compile review by a second reader (not the author) of the patched files: every identifier used
  (`SetCanProcessEventsWithinSubtree`, `SkColorSetA`, `gfx::Rect`, `FillRect`, `GetLayoutConstant`,
  `LayoutConstant::kTabStripPadding`, `color_utils::AlphaBlend`, `SK_ColorWHITE`, the 27 colour ids) must be found in
  a header that file already includes; no variable left unused (warnings are errors).
- T3 Packaging: package.py, uifont.mjs, restyle.mjs and tern/ui stay untouched in build A (they passed in run
  49182307159). If anything in them changes, run both node steps locally on a copy of the installed folder first.
- Install as before: browser closed, chrome.dll renamed to chrome.dll.old-<time> in chromium\ and agent-chromium\, new
  one copied and hard-linked; sandboxed headless page load; captures of a test profile at the bottom of the z-order.
  Input tests only after 30 s of user idle. Rollback = the .old file.

## 3. No build (Drift can do these today)

| # | Item | Where | Test |
|---|---|---|---|
| N1 | One Chromium colour per agent instead of `'red'` for all: plum->pink, steel->blue, olive->green, cherry->red, amber->yellow, sage->cyan (order of `AGENT_COLOURS`) | agent-panel/extension/background.js 365, 375 | Two agents -> two colours; after build A they show the exact Tern colours |
| N2 | Launch flags: `--disable-features=Glic,OptimizationHints,OptimizationTargetPrediction,MediaRouter,TabGroupsFocusing` | ChromeHost.cs `LaunchArgs` (~232) + selftest lines, agent-login's launcher | Process count and memory before/after (R-A baseline 10 processes, 631 MB private); group bubble has no Focus entry; pages, extensions, 1Password still work |
| N3 | Working icon in the tab (thinking, waiting, searching, reading, writing, done) as a favicon swap from the extension: a 16 px canvas frame set as the page's icon link, 4 fps, only on the tab the agent works in, site icon restored after | background.js / page.js, next to `spinIcon` | Measure browser-process CPU and the Favicons file size over 10 min of "working"; if either moves visibly, stop and take L6 |
| N4 | A/B the field-trial config on a COPY of the browser: `--disable-field-trial-config` vs today, captures of tab strip, app menu, toolbar | test copy only | Expected: the short menu, globe button or icons change (F8). Result decides L8 |
| N5 | State marks stay in the group title (⌛ 🔔 ✅) until N3 or L6 replaces them | none | none |

## 4. Later builds (build B resumes from build A's tree, kept 3 days after A finishes)

| # | Item | Why not in A |
|---|---|---|
| L1 | Pixel tuning of lane and badge after seeing A on screen | Needs the picture |
| L2 | Mascot in the badge, R-B's route (E2): the header's existing `sync_icon_` slot shows art compiled from the mockup's ROWS grid in the group colour (new header tern_tab_art.h written by apply.py). Per-agent mascot: title prefix `{morel}ap1` set by the extension, parsed and stripped in `VisualsChanged`; the extension's `remap()` title match must learn the prefix, and the prefix is sent only to builds that strip it | New header, new parsing and an extension change; best on top of a seen A |
| L3 | Group bubble trimmed to the mockup, R-B's route (E9): in `RebuildMenuContents` after the name field and colour row add Fold/Unfold, New tab in group, separator, Close group, then return; Chromium's full bubble behind `--tern-full-group-menu` | Works today; an early return can leave builder functions unused, so it needs the compile review of a seen build; Focus entry already goes with N2 |
| L4 | Active tab frame in the group's colour (R-B's E3: grouped active tab stroke 1 px, group colour + 20 % white, in the live tab painter) | Touches tab painting; small visual gain |
| L4b | New-tab button and default globe art, only if the build A capture shows they differ from the mockup (R-B's E5: kAddOldIcon, frame background, radius 2; E4: swap the 12 default_favicon PNGs through apply.py ICONS) | F3/F4 say they are probably right already; decide on the picture |
| L5 | 20 px tabs with 11 px text inside lanes | Changing tab height moves every tab; current 22 px tab shape is within 2 px of the mockup |
| L6 | Native working icons, R-B's route (E7): the extension prefixes the page title with one private-use character (U+F8F1..U+F8F6), `Tab::OnTabDataChanged` strips it and sets a state on TabIcon, which paints the dot matrix on a 33 ms timer for marked tabs only | Medium size (tab.cc, tab_icon.cc/.h); only if N3's favicon swap costs too much or looks wrong |
| L7 | 3D paper-fold, R-B's route (E8): `TabContainer::PaintChildren` wraps each collapsing tab's paint in a perspective rotate and fade driven by its width, "+N" in the badge | Medium risk (clipping, a drag mid-fold) for an effect on top of a fold that already animates; last in line |
| L8 | `disable_fieldtrial_testing_config=true` plus the features Tern's look needs pinned on | Build cost is small: the arg only feeds `FIELDTRIAL_TESTING_ENABLED` in components/variations/service/buildflags.h (BUILD.gn 8-32), so a resumed tree recompiles the few variations-service files that include it and relinks; it stays a short build. It is kept out of A for behaviour, not build time: done blind it removes parts of today's look (F8). Only after N4 |
| L9 | N2's flags as defaults in the binary, so every launcher gets them | After N2 is proven in use |
| L10 | `-march=x86-64-v3` | Full rebuild for 0-3 % (R-A item 7); not planned |

## 5. Order of work

| # | When (UTC [local]) | Who | Step |
|---|---|---|---|
| A1 | Dec 15 05:00-08:00 [Dec 14 22:00-01:00] or first thing Dec 15 local | Drift | N1, N2 on a test copy; write B1-B4 into apply.py; T1 |
| A2 | +1 h | second agent | T2 compile review of the patched files |
| A3 | Dec 15 by 19:00 [12:00] | user | says "push"; Drift disables check-stable, pushes, starts `gh workflow run build.yml -f version=159.0.8154.59 -f resume_run=49182307159` |
| A4 | +2-3 h, about Dec 15 22:00 [15:00] | Drift | SHA check, install with the browser closed, captures, click tests when the user is idle; re-enable check-stable |
| A5 | if the compile fails | Drift | Fix and start again from the same resume_run. A compile error shows within the first part of the stage (6 changed files compile before the long link; timing is an estimate), so a retry costs well under a full build while the tree lives |
| A6 | Dec 16 19:00 [12:00] | - | Last safe start for any attempt (8 h before the tree expires) |
| A7 | within 3 days of A4 | Drift | Build B (L1-L3) from build A's tree, again on the user's word |

Never two runs at once: the workflow cancels the older one.

## 6. Decisions

- D1 Lane = the existing underline view repainted, not a new view. It already has the bounds, drag and collapse logic; 5 small edits instead of a new class and layout code.
- D2 Build A changes no GN argument. Every audit item worth doing now is a launch flag or pref; a GN change widens the rebuild and adds risk to the one build that must land before the deadline.
- D3 Build A goes early (Dec 15), not near the deadline. A finished build saves a new tree for 3 days, so A also keeps short builds possible for B; a failed A can be retried from the same tree.
- D4 Badge in A is square and tinted with a light coloured name; the mascot waits for B (L2). The mascot is the one soul shape in the group's colour, as in the mockup: a per-agent shape needs the title-prefix channel of L2 and an extension change, so it comes after the single shape.
- D5 Fold uses Chromium's own collapse animation for now; the 3D paper fold is possible (L7) but last in line.
- D6 The group menu stays Chromium's bubble, trimmed in B, instead of a new menu. It already has the name field, colours, New tab in group and Close group.
- D7 9 colours, not 8: Chromium's colour ids are fixed at 9 and removing one touches the enum, sync and the extension API. The ninth is straw.
- D8 Working icons start as a favicon swap in the extension (N3) with a measured cost limit; native icons only if that fails (L6).
- D9 Active tab keeps the steel frame in A (F5); group-colour frame is L4.
- D10 `--disable-field-trial-config` is NOT applied now, against the audit's rank 1: F8 shows the config supplies parts of the current look. N4 tests it on a copy first.
- D11 Memory Saver stays off for now, against the audit's rank 2: it discards idle tabs by time, exceptions are URL patterns, and agents work on arbitrary sites in background tabs. Easiest to reverse; revisit with a test of an agent on a discarded tab.
- D12 Not taken from the audit, as it recommends: no process limit, no site-isolation change, no component-update or background-networking switch.

## 7. Open for the user

- Q1 The word "push" for build A (step A3).
- Q2 Delete the caches the audit lists (component_crx_cache, SODA, about 0.5 GB) and the three chrome.dll.old-* plus locales.old-20261214-210225 rollbacks? The newest rollback should stay until build A is installed and seen.
- Q3 Memory Saver (D11): keep off, or switch on with a long timer once the discarded-agent-tab test is done.

## 8. Where this plan differs from the code map (findings.md)

Agreed: old strip is live, lane = repainted underline with the z-order edit, fold and bubble are native, the globe
is the native default icon. Its phase 1 is 14 edits in 8 files plus 12 PNGs; build A here is 10 edits in 6 files.

| # | Topic | Code map | This plan | Why |
|---|---|---|---|---|
| X1 | Folded group | Drop the "hidden when collapsed" check so the lane stays | Keep the check; the badge has its own tint | With Tern's tab overlap of 0 the header is 4 px narrower than its chip, so a lane around a lone header would be cut inside the chip. One edit and one file fewer |
| X2 | Badge background | None, 1 px right border | Tint 0x3D | A border needs new paint code; a tint is one changed argument and reads as a badge on the lane and alone |
| X3 | Lane height | Chip y-2, chip height + 4 | Tab shape top - 2 down to the toolbar line | Both give 24 px; the tab-based form needs no chip geometry in the underline file. Tune in B (L1) |
| X4 | Palette | Change 8 `*DarkMode` constants in tab_group_color_ids.h, hide cyan | Override 27 mixer ids after the loop, keep 9 | The constants are used only when the colour-refresh feature is on, and a header edit recompiles more; the mixer override wins in both cases. A hidden cyan leaves existing cyan groups without a picked swatch |
| X5 | Badge font | Consolas 10 px in `Init` | No edit | The interface font is already Consolas through the language file (uifont.mjs); size waits for the picture |
| X6 | Plain +, globe art, active stroke | Phase 1 | L4, L4b | Likely right or close already; not worth compile risk before a capture |
| X7 | Working icons | Native, phase 2 | Extension first (N3), native as L6 | No build needed to learn whether the cheap version is enough |
