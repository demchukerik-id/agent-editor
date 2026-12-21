# Tab-group design -> Chromium 159.0.8154.59 code map (research helper, 2026-12-15)

Sources fetched to ./src/ (path flattened with _). Every expected-text anchor below was checked to occur exactly
once. Nothing compiled.

Strip in use: tabs::kTabStripUnification is off by default in official builds, so Tern runs the OLD strip
(TabStrip, TabContainer, Tab, TabGroupHeader, TabGroupUnderline under chrome/browser/ui/views/tabs/). Tab painting:
tabs/common/horizontal_tab_style_views.cc. Other tabs/common/* is the new strip: don't touch. If a later Chromium
enables that flag, every edit needs a port.

- E1 tinted lane: reuse TabGroupUnderline (spans the group). CalculateTabGroupUnderlineBounds returns rect at chip
  y-2, height chip+4; OnPaint fills SkColorSetA(c,0x24) (14%) + 1 px frame at 42%. z_orderable_tab_container_element.cc:
  `if (header || underline) {` -> `if (header) {` so the lane paints below tabs. tab_group_style_views.cc: drop the
  "hidden when collapsed" check. S, low risk.
- E2 badge: tab_group_header.cc — no chip background in CreateHeaderWithTitle/WithoutTitle, 1 px right border; title
  colour AlphaBlend(white, color_, 0.6) in UpdateTitleView; Consolas 10px in Init. Mascot via the existing sync_icon_
  slot: ShouldShowHeaderIcon() true, replace sync_icon_->SetImage. Art compiled from the mockup ROWS grid tinted with
  the group colour, in a new header-only tern_tab_art.h written by apply.py (ImageSkia scale 2). Per-agent mascot:
  no extension API for group icons -> title prefix `{morel}ap1` via chrome.tabGroups.update, parsed and stripped in
  VisualsChanged (unpatched builds show the raw text).
- E3 lifted active tab: underline gone with E1; horizontal_tab_style_views.cc grouped active tab stroke 2 px -> 1 px,
  colour group colour + 20% white. S. (A true floating box would need GetPath() changes: not worth it.)
- E4 globe: Chromium already shows IDR_DEFAULT_FAVICON; swap the 12 default_favicon*.png in
  ui/resources/default_{100,200}_percent/common/ via apply.py ICONS. No C++. A <link rel=icon> in tern-ui/newtab may
  fix the new-tab tab with no rebuild (unverified).
- E5 plain +: frame/horizontal_tab_strip_region_view.cc -> kAddOldIcon; tabs/new_tab_button.cc NewTabButton ctor
  (the class this strip uses): frame-colour background, radii 2, size 22. S.
- E6 close x padding: tab.cc Tab::Layout `int close_x = contents_rect.right();` -> `right() - 5`. S.
- E7 working icons: alert indicator not settable by extensions, throbber tied to loading. Signal = extension prefixes
  document.title with one private-use char U+F8F1..U+F8F6 (6 states); re-apply when the site rewrites the title.
  Tab::OnTabDataChanged strips it into data_ (cleans hover card + a11y name) and calls new TabIcon::SetTernWorkState;
  TabIcon::OnPaint paints the dot matrix (ported from mockup), 33 ms timer only on marked tabs. M, medium-low risk.
  Extension must send the marker only to builds that have this (else tofu box).
- E8 fold: badge click already collapses (tabs to width 0, 200 ms). Paper fold: TabContainer::PaintChildren wraps each
  collapsing tab's paint in perspective rotate + fade driven by its current width (no layers/timers). "+N" in the
  badge from UpdateTitleView. Lengthen duration for collapse only. M, medium risk (clipping, drag mid-fold).
- E9 menu: TabGroupEditorBubbleView::RebuildMenuContents: after title field + colour picker insert Fold/Unfold, New
  tab in group, separator, Close group, return. Full Chromium menu behind --tern-full-group-menu. Fold via
  BrowserView::tabstrip()->ToggleTabGroupCollapsedState (moves the active tab out first; check tabstrip() exists in
  159). 8 colours: skip cyan in InitColorSet, change the 8 *DarkMode constants in
  chrome/browser/ui/color/tab_group_color_ids.h to the mockup swatches (an existing cyan group shows no picked swatch).

No rebuild: chrome.tabGroups.update (title, colour, collapsed), chrome.tabs.group/create/remove, onUpdated events.

Phases: 1 = E1,E3,E4,E5,E6 + compact badge (14 text edits, 8 files, 12 PNGs); 2 = E2 mascot, E7 icons, palette
(~23 edits + tern_tab_art.h); 3 = E8 fold, E9 menu (~7 edits). Total ~44 edits, 13 files, 12 PNGs, 1 header.
