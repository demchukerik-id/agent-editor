# Codex composer: rules instead of the grey fill

Source: `~/agent-editor/tools/codex-custom/codex-src`, shallow clone of `github.com/openai/codex` at tag `rust-v0.169.0` (commit `d32063f`), matching the installed `codex-cli 0.169.0`. Read only. Nothing was built, installed or run.

Patch file: `/mnt/c/Users/demch/OneDrive/Desktop/claude code/codex-composer/composer-rules.patch` (round 2: 16 files, +108 −22, of which 44 lines are the snapshot test and its snapshot). `git apply --check` passes against the clone. It has not been compiled. The full diff is in the patch file, not repeated here.

## Findings

- **F1. The fill is one line.** `codex-rs/tui/src/bottom_pane/chat_composer.rs:4852-4853`, in `ChatComposer::render_with_options`:
  `let style = user_message_style(); Block::default().style(style).render(composer_rect, buf);`
- **F2. The colour.** `codex-rs/tui/src/style.rs:83` `user_message_style()` → `user_message_style_for(default_bg())` (line 288) → `user_message_bg()` (line 333), a tint of the terminal background that `default_bg()` got from the terminal (OSC 11). With no known background it returns `Style::default()`, so there is no fill at all in that case.
- **F3. The geometry already has the two rows.** `codex-rs/tui/src/bottom_pane/chat_composer/composer_layout.rs:109`: the textarea is `composer_rect` inset by 1 row on top and 1 row at the bottom (`Insets::tlbr(1 + voice_rows, LIVE_PREFIX_COLS, 1, …)`), and the composer is at least 3 rows (`Constraint::Min(3 + voice_rows)`). Those two padding rows are empty fill today. Drawing the rules on them changes no layout, height or cursor position.
- **F4. A second fill when unfocused.** `chat_composer.rs:5010-5011`: `buf.set_style(composer_rect, quiet_workspace_style())` paints a lighter background over the composer when it has no focus (`style.rs:207`). The patch has to skip this one too.
- **F5. A config switch needs almost no plumbing.** `[tui.rendering]` (`codex-rs/config/src/tui_rendering.rs`, struct `TuiRendering`) is already held in a process-wide value: `tui/src/markdown_render/preferences.rs` `init()` / `current()`, seeded in `tui/src/lib.rs:1634` and `:2181`. A new field there is readable from the composer with one call. `ChatComposer` itself takes no config, and `[tui]` fields reach it through `local_settings.rs`, `startup_draft.rs` and setters, which would touch many more files.
- **F6. The same fill style is used elsewhere on purpose.** `user_message_style()` also backs pickers, popups, the resume picker and user messages in the transcript (about 15 call sites). The patch leaves all of them alone and changes only the composer.

## Decisions

- **D1. Key is `[tui.rendering] composer_style = "rules"`, not `[tui] composer_style`.** Because of F5: 4 files instead of a setter chain through startup code. Values `fill` (default, today's look) and `rules`. If upstream prefers `[tui]`, only the field's home moves.
- **D2. Rules go on the existing padding rows (F3).** Full composer width, `─`, dim, same glyph the pager and resume picker use for separators.
- **D3. Unfocused composer in rules mode is dimmed with no background**, same as the existing branch for an interactive footer.
- **D4. Default stays `fill`.** No snapshot under `chat_composer/snapshots/` changes, which keeps the patch small enough to upstream.

## Config after the patch

```toml
[tui.rendering]
composer_style = "rules"
```

## Round 2 (after review): what the patch does now

All of it hangs on the one enum, read in one place, `codex-rs/tui/src/style.rs`:

- `composer_rules()`: true under `composer_style = "rules"`.
- `surface_style()`: the tinted fill, or `Style::default()` under rules.
- `render_padded_surface(area, buf)`: paints a surface whose first and last rows are padding, and under rules draws the two rules on them. The only rule-drawing code.

Call sites:

| Site | Change |
|---|---|
| `bottom_pane/chat_composer.rs` composer fill | `render_padded_surface(composer_rect, buf)` |
| `bottom_pane/chat_composer.rs` unfocused fill | dim with no background under rules |
| `bottom_pane/selection_popup_common.rs` `render_menu_surface` (approvals, questions, hooks browser, warnings, shortcut HUD) | `render_padded_surface(area, buf)`: its 1-row inset carries the rules |
| 7 panels that fill with no padding rows of their own (`list_selection_view`, `multi_select_picker`, `skills_toggle_view`, `memories_settings_view`, `experimental_features_view`, `app_link_view`, `custom_prompt_view/picker`) | `.style(surface_style())`: no fill, no rules |
| `bottom_pane/effort_ignition.rs` | the animation blends from the terminal background instead of the fill tint under rules, so no grey band shows. Its glyphs only land on blank cells, so they do not overwrite the rules |
| `chat_composer/snapshot_tests.rs` + `snapshots/…rules_composer.snap` | new test `rules_composer_snapshot` |

The composer's own popups (slash commands, file search, skills) never had a fill, so they need no change.

## Still to do at build time

- **A1. Regenerate the schema fixture**: `just write-config-schema`. `core/src/config/schema_tests.rs` fails until then. The regenerated JSON is not in the patch.
- **A2. Compile, `cargo fmt --check`, clippy**, then `cargo test -p codex-config` and `cargo test -p codex-tui`.
- **A3. Check the hand-written snapshot.** `rules_composer.snap` is the stored `draft_composer.snap` with its two blank padding rows replaced by 60 `─`. If insta disagrees, review and accept with `cargo insta review`.

## Risks and open points

- **R1. Not compiled.** Every edit was made by reading the code. Likely places for a compile or lint error: an import left unused after removing `user_message_style` from a file, and `Style::dim()` in `style.rs` (already used there at `quiet_workspace_style`).
- **R2. Panels without a fill have no visible edge.** The 7 panels in the table get neither fill nor rules, because their first row holds content. Whether they still read clearly needs a look on screen.
- **R3. Row highlights.** Selected rows in pickers keep their own styles. Their contrast was tuned against the fill and has not been seen against the bare terminal background.
- **R4. Out of scope, unchanged:** user messages in the transcript, the resume picker, the transcript follow control, the sidebar tab strip and the provider error notice still use the tint.
- **R5. Maintenance.** A local build must be re-patched on every Codex update until the switch is upstream.
