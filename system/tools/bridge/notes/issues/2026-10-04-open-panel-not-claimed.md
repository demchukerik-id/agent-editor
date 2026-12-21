# open-panel does not claim the panel for the caller

## Symptom
`browser-bridge message 1635170955 "<task>"` from pane %25, right after `browser-bridge open-panel --url https://www.upwork.com/hire/esp32-freelancers/` printed 1635170955:

    forbidden: panel 'Claude' is owned by 'orchestrator' in the popup. Caller '%25' cannot dispatch.
      fix: Either dispatch through the owning tmux pane, or change the Default/Per-row relay target in the popup, or re-send with force=true (will be logged).

Pane %25 also received, once each:

    [browser-bridge /br81 → %25] connected
    [browser-bridge /br81 → %25] ok

## Where seen
Pane %25, 2026-10-04 00:34, first message to a freshly opened panel (/br81, tab 1635170955).

## Evidence
- bridge-doctor: all clear, "relay overrides: 1 panel(s) routed to you (%25)".
- relay-state.json: `"default_target": "orchestrator"`.
- panels.json has tab 1635170955.
- cdp.log: `DONE id=696d7a4bb7e49ede tab=1635170955 ok=True agent=fedbot; posting /reply (2 chars)`.
- Archive C-002-12.34AM-tab1635170955: server sent a connect greeting ("Hi, the user here... Reply with a short ok") and the panel answered "ok".
- browser-bridge list: /br79, /br80, /br81 present.

## Expected behavior
Per the browser-claude-bridge skill: open-panel claims the panel for the caller pane, sends no connect greeting, posts no "connected" line, and `message` works without `--force`.

## Related patch-notes items
Check items on open-panel claiming and connect greeting removal.

## Status: open

## Repro 2 (00:38)
Fresh `open-panel` -> 1635170963 (/br82). `message` without --force: same "owned by 'orchestrator'" forbidden.
Pane %25 then got "[browser-bridge /br82 → %25] connected" and
"[browser-bridge /br82 → %25] error: no Claude side panel with tabId=1635170963 in agent 'fedbot' Chrome instance (127.0.0.1:9334)."
CDP /json afterwards lists 0 sidepanel targets. Reproduces on every new panel while relay-state default_target=orchestrator.

## Note (00:41)
Third panel 1635170974 accepted `message` without --force while default_target was still orchestrator. The failure is intermittent.
