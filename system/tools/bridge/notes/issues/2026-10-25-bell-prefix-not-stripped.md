# 🔔 permission prefix is not stripped from panel group titles

## Symptom
Found by code reading (RQ6 F4, notes/agent-system/research/RQ6-naming-colors-cleanup.md),
not yet seen live. While Claude for Chrome shows a permission prompt it sets the
tab group title to `🔔<title>`. The bridge strips only ⌛ ✅ 🔄 ❌, so a panel's
name reads `🔔name` during a prompt, and `message name`, `close-panel name`,
`name` lookups by name miss.

## Where seen
Lead %20, 2026-10-25, during research for the browser agent system
(notes/agent-system/PLAN.md, goals G5 and G7 depend on this).

## Evidence
- server/server.py:699 `_PANEL_STATUS_PREFIXES = ("⌛", "✅", "\U0001f504", "❌")`
- scripts/browser-bridge:530 `_STATUS_PREFIXES = ("⌛", "✅", "\U0001f504", "❌")`
- Claude for Chrome 1.0.102 bundle, mcpPermissions-BAI1woDG.js:
  `updateTabGroupPrefix` strips `^(⌛|🔔|✅)`; `addPermissionPrefix` sets 🔔.
- Bridge Chrome was not running, so no live reproduction yet.

## Expected behavior
🔔 (U+1F514) is stripped like the other status prefixes in both places, so name
lookups work while a prompt waits.

## Related patch-notes items
The items that introduced `_PANEL_STATUS_PREFIXES` / `_STATUS_PREFIXES`.

Status: fixed, patch-notes #22 (unit-verified; live check needs the bridge Chrome)
