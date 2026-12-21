# Agent Editor Link (companion prototype)

A small browser extension plus a native messaging host. The extension lists the open tabs and sends the active
page (address and title) to the editor's outbox. Plan: `../OWN-BROWSER-PLAN.md` A4 / P3. Why it stays this small:
`../GOOGLE-SIGNIN.md`.

What it does not do: no debugger, no content scripts, no host permissions, no page content, cookies or passwords.
Permissions are only `tabs` and `nativeMessaging`. Nothing here automates the browser.

## Files

- `extension/` Manifest V3 extension (popup with the tab list and "Send this page to the editor").
- `LinkHost.cs` the host (C# 5, built with Windows' own csc). Appends accepted messages to the outbox.
- `com.agenteditor.link.json.template` host manifest; `install-host.ps1` registers or removes it.
- `build.sh` compile; `build.sh --test` compile and run the protocol test (temp outbox, no browser, no registry).

The extension id is fixed by the `key` in `manifest.json`: `llijiabnchegehpjnccbmchookehjdfk`. It is already in `allowed_origins`.
The private key was discarded; the id only matters for this key, so a new key means a new id and a new manifest.

## Set up (user steps)

1. Build the host (WSL, from `browser/companion/`): `./build.sh --test`. It compiles `out/LinkHost.exe` with Windows' own csc and runs the protocol test (temp outbox, no browser, no registry). It must end with `test: all passed`.
2. Register the host (Windows PowerShell, same folder): `.\install-host.ps1`. It copies the exe to `%LOCALAPPDATA%\AgentBrowser\link`, writes `com.agenteditor.link.json` there, and sets the default value of `HKCU\Software\Chromium\NativeMessagingHosts\com.agenteditor.link` to that manifest path. No admin needed. `.\install-host.ps1 -Uninstall` removes both. If the script is blocked, run `powershell -ExecutionPolicy Bypass -File .\install-host.ps1`.
3. Load the extension in Agent Browser: open `chrome://extensions`, turn on Developer mode, choose Load unpacked, select the `extension/` folder. The id must read `llijiabnchegehpjnccbmchookehjdfk`.
4. Send a page: open any http(s) page, click the toolbar button, then "Send this page to the editor".
5. Check it (WSL): `agent-browser sent`. The page appears as `time<TAB>title<TAB>url`. `agent-browser sent --since 2026-01-01T00:00:00Z` filters by time, `agent-browser sent --follow` waits for new pages. It only reads the outbox and never changes it. Raw file: `%LOCALAPPDATA%\AgentBrowser\link\outbox.jsonl` (override for tests with `AGENT_EDITOR_LINK_OUTBOX`).

If the popup says the host is not found: check the registry value in step 2 and that the exe path inside the manifest exists. Chromium reads the registration when the extension connects, so no browser restart is needed after step 2.

## Where the registry key comes from

Chromium source, `chrome/browser/extensions/api/messaging/launch_context_win.cc` (`GetManifestPathWithFlags`, `FindManifest`):
https://chromium.googlesource.com/chromium/src/+/refs/heads/main/chrome/browser/extensions/api/messaging/launch_context_win.cc

- In a build with `CHROMIUM_BRANDING` it first reads `SOFTWARE\Chromium\NativeMessagingHosts\<host name>`, then falls back to `SOFTWARE\Google\Chrome\NativeMessagingHosts\<host name>`. Other builds read only the Google Chrome key.
- The value is the key's default value and must be an absolute path to the manifest JSON.
- `HKEY_CURRENT_USER` is tried first (if user-level hosts are allowed), then `HKEY_LOCAL_MACHINE`; the 32-bit view first, then the 64-bit view.

`install-host.ps1` matches this (checked 2026-11-17): key, default value, absolute manifest path, host name rule `[a-z0-9._]`. No change was needed. Not yet proven on a real Agent Browser build: that it was built with `CHROMIUM_BRANDING`. If the host is not found there, also register the same manifest under `HKCU\Software\Google\Chrome\NativeMessagingHosts\com.agenteditor.link`.

## Message format

Extension to host (4-byte little-endian length, then UTF-8 JSON, as Chrome defines):

    {"type":"page","url":"https://example.com/","title":"Example"}

Host replies the same way: `{"ok":true}` or `{"ok":false,"error":"..."}`.
Rules: type must be `page`; url must be absolute http or https (max 8192 chars); title at most 500 chars;
one message is at most 1 MB. Anything else is refused and not written.

Outbox line (one JSON object per line, UTF-8):

    {"type":"page","url":"https://example.com/","title":"Example","receivedAt":"2026-01-01T00:00:00.000Z"}

Test only: set `AGENT_EDITOR_LINK_OUTBOX` to write the outbox somewhere else.
