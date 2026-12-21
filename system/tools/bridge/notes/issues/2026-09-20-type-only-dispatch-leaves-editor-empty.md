# Type dispatch reports ok but the panel editor stays empty

Date: 2026-09-20
Reported by: pane %3 (jev-fedex)
Panel: /br29, tab 1635165646, name "Claude", the user's work Chrome profile
Severity: blocks every agent-to-panel dispatch from a non-owning pane

## What happens

`browser-bridge type /br29 --force "<text>"` returns a dispatch id and the
panel answers `[type-only dispatch ok]`. The text never appears in the
panel's editor. A following `browser-bridge keys /br29 --force Enter` is
refused with:

```
error: keys-only Enter (click-send) refused: {'ok': False, 'error': 'editor empty — nothing to send'}
```

`browser-bridge read /br29` returns only `[type-only dispatch ok]`, no
conversation content.

## Reproduced with — it is a SIZE threshold

| payload | bytes | reached the editor |
| --- | --- | --- |
| `test from pane %3, reply with ok` | 32 | yes, the user's screenshot shows it sitting in the composer |
| one-paragraph brief, no newlines | 2003 | no, Enter refused with `editor empty` |
| multi-line brief | ~4000 | no, Enter refused with `editor empty` |

The 32-byte line landed and stayed in the composer unsent, so the type
path and the panel binding both work. Something between about 32 bytes
and 2 KB silently drops the payload while the dispatch still returns an
id and the panel still answers `[type-only dispatch ok]`. Newlines are
not the cause: the 2 KB attempt was a single line.

## Other facts

- The first dispatch was refused by the ACL with
  `forbidden: panel 'Claude' is owned by 'orchestrator' in the popup.
  Caller '%3' cannot dispatch.` Every attempt since used `--force`, which
  the server accepted and logged.
- The panel had just been connected and reported `connected` and
  `ok — link works` to %3, so the link itself is up.
- /br28 is also listed, named `✅Claude`, tab 1635165157.

## Suspicion, unverified

The `--force` path may dispatch in a type-only mode that skips the editor
write, or the popup's owner setting ("orchestrator") may route the text
somewhere other than the panel bound to %3. Worth checking whether a
forced dispatch from a non-owning pane takes a different code path than a
normal one.

## What the reporter needs

To send a long brief to /br29 from pane %3 and have the panel act on it.

## Correction, 16:35 — size is NOT the trigger

After the user manually deleted the text sitting in the composer, two
12-byte chunks (`CHUNKTEST-A `, `CHUNKTEST-B`) were dispatched and both
returned ids and `[type-only dispatch ok]`. The Enter that followed was
again refused with `editor empty`. So payloads far below the 32 bytes
that worked earlier now fail too.

Revised reading: exactly one dispatch ever reached the composer, the
32-byte test at about 16:20, and nothing has landed since the user cleared
that text by hand. The composer binding looks like it is established once
and then lost, rather than there being a size limit. Worth checking what
the extension holds a reference to after the composer is emptied or
re-rendered, and whether a manual clear detaches it.

## Second correction, 16:50 — the size limit is real, on a healthy panel

The 16:35 note above is wrong, and here is why. The user closed /br29 and
opened /br30 (tab 1635165667). Dispatches to /br29 then failed with
`no Claude side panel with tabId=1635165646 in agent 'fedbot' Chrome
instance (127.0.0.1:9334)`, so that tab had already died. Every failure I
attributed to a lost composer binding was really a dead tab.

On the healthy /br30:

| payload | bytes | result |
| --- | --- | --- |
| `reply with the single word ready` | 31 | landed, sent, the agent answered |
| the brief | 2003 | `[type-only dispatch ok]` then Enter refused, `editor empty` |
| the brief in 6 labelled parts | ~350 each | mixed, several parts failed the same way |

So a single dispatch above roughly 1 KB is dropped while still reporting
success, and splitting into ~350-byte parts is not reliable either.

Worth knowing for the fix: the CLI's exit output is not a delivery
receipt. `browser-bridge keys ... Enter` returned a dispatch id while the
`editor empty` error arrived separately as a relay notice. Anything that
scripts dispatches cannot tell success from failure by the command's own
output, which is how I reported six parts sent when several had not been.
A synchronous ok/error on the dispatch call would prevent that class of
mistake.

## Status

Fixed 2026-09-20, patch-notes #14. Cause: the keys-only Enter path ran the
clearing pre-send probe, so it deleted the text the previous `type` had put
in the composer and then reported it empty. Size was never the trigger.
Verified with a 2039-char brief typed and submitted to /br30.

