#!/usr/bin/env bash
# install.sh: put agent-voice where hooks and shells find it. Safe to run again.
#   ~/.claude/scripts/agent-voice (+ agent-voice-player.ps1)   shared to the other PC by pc-link
#   ~/.local/bin/agent-voice, ~/.local/bin/voice               symlinks (this PC)
#   Start Menu "Agent voice stop" shortcut, Ctrl+Alt+M          (this PC)
#   ~/agent-editor/tools/claude-code/agent-voice -> this folder: the voice-box plugin's marketplace path (no spaces, same on every PC)
# Hooks live in ~/.claude/settings.json and ~/.codex/hooks.json (shared by pc-link), see README.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd -P)   # -P: run as ~/agent-editor/tools/claude-code/agent-voice/install.sh, a plain pwd made ~/agent-editor/tools/claude-code/agent-voice link to itself
dst="$HOME/.claude/scripts"
mkdir -p "$dst" "$HOME/.local/bin" "$HOME/.config/agent-voice"
install -m 755 "$here/bin/agent-voice" "$dst/agent-voice"
install -m 644 "$here/win/player.ps1" "$dst/agent-voice-player.ps1"
install -m 755 "$here/bin/voice-clone-server" "$dst/voice-clone-server"   # local cloned voices (voice id local:<name>)
cmp "$here/bin/agent-voice" "$dst/agent-voice" && cmp "$here/win/player.ps1" "$dst/agent-voice-player.ps1"
ln -sfn "$dst/agent-voice" "$HOME/.local/bin/agent-voice"
ln -sfn "$dst/agent-voice" "$HOME/.local/bin/voice"
ln -sfn "$here" "$HOME/agent-editor/tools/claude-code/agent-voice"
command -v claude >/dev/null && { claude plugin marketplace add "$HOME/agent-editor/tools/claude-code/agent-voice" >/dev/null 2>&1 || true; claude plugin install voice-box@agent-voice >/dev/null 2>&1 || true; }
(cd /mnt/c && powershell.exe -NoProfile -Command '
$lnk = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Agent voice stop.lnk"
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
$s.TargetPath = "$env:WINDIR\System32\cmd.exe"
$s.Arguments = "/c type nul > `"%TEMP%\agent-voice\stop`""
$s.WindowStyle = 7; $s.Hotkey = "CTRL+ALT+M"
$s.Description = "agent-voice: stop the talking agent and clear the queue"
$s.Save()') >/dev/null
[ -s "$HOME/.config/api-keys/elevenlabs.env" ] || echo "note: no ElevenLabs key on this PC, agents stay silent until ~/.config/api-keys/elevenlabs.env exists"
echo "installed agent-voice ($(sha1sum "$dst/agent-voice" | cut -c1-8))"
