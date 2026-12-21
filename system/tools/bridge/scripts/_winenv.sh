# Sourced by the bridge's shell scripts, never run directly.
#
# Resolves the Windows user's folders at run time, so the same scripts work on
# any PC whatever the Windows username is (it was "alice" on one machine and
# "Alice Smith", with a space, on the other; hard-coding either broke the
# other). Override with BRIDGE_WIN_LOCALAPPDATA / BRIDGE_WIN_USERPROFILE.
#
#   WIN_LOCALAPPDATA   C:\Users\<name>\AppData\Local
#   WIN_USERPROFILE    C:\Users\<name>
#   WSL_USERPROFILE    /mnt/c/Users/<name>
#   EDITOR_NAME        "Agent Editor" or "VS Code" (+ EDITOR_APP, EDITOR_EXT_DIR, ...)
#   AGENT_TABS_DIR     the agent-tabs queue (default %USERPROFILE%\.claude\agent-tabs)

# Which editor this PC runs the agent tabs in: pc-link writes ~/.config/pc-link/editor.env per PC.
# Without it (a PC pc-link has not updated yet) the editor is VS Code.
[ -r "$HOME/.config/pc-link/editor.env" ] && . "$HOME/.config/pc-link/editor.env"
EDITOR_NAME="${EDITOR_NAME:-VS Code}"
# BRIDGE_EDITOR_ONLY=1: the caller needs only the editor profile (its AGENT_TABS_DIR is set
# already), so skip the cmd.exe round trip below.
[ "${BRIDGE_EDITOR_ONLY:-}" = 1 ] && return 0

_bridge_win_var() {
  # cd /mnt/c: cmd.exe complains about a UNC cwd when started from a Linux path.
  (cd /mnt/c 2>/dev/null && cmd.exe /c "echo %$1%" 2>/dev/null | tr -d '\r' | tail -n 1)
}

WIN_LOCALAPPDATA="${BRIDGE_WIN_LOCALAPPDATA:-$(_bridge_win_var LOCALAPPDATA)}"
WIN_USERPROFILE="${BRIDGE_WIN_USERPROFILE:-$(_bridge_win_var USERPROFILE)}"
WSL_USERPROFILE="$(wslpath -u "$WIN_USERPROFILE" 2>/dev/null || true)"

if [ -z "$WIN_LOCALAPPDATA" ] || [ "${WIN_LOCALAPPDATA#%}" != "$WIN_LOCALAPPDATA" ]; then
  echo "[bridge] could not resolve the Windows user folder (is cmd.exe on PATH?)." >&2
  echo "[bridge] set BRIDGE_WIN_LOCALAPPDATA='C:\\Users\\<you>\\AppData\\Local' and retry." >&2
fi

# bridge_programs sets WIN_PYTHON and WIN_CHROME (asked for only by scripts that start them: it costs a cmd.exe call).
# Windows' own "python" can be a stub that opens the Microsoft Store, so it counts only when it runs; else dictation's.
bridge_programs() {
  local lad f; lad="$(wslpath -u "$WIN_LOCALAPPDATA" 2>/dev/null)"
  WIN_PYTHON=python
  if ! (cd /mnt/c && timeout 15 cmd.exe /c "python -c pass" </dev/null >/dev/null 2>&1) && [ -f "$lad/agent-dictation/venv/Scripts/python.exe" ]; then
    WIN_PYTHON="${WIN_LOCALAPPDATA}\\agent-dictation\\venv\\Scripts\\python.exe"
  fi
  WIN_CHROME='C:\Program Files\Google\Chrome\Application\chrome.exe'
  for f in "/mnt/c/Program Files" "/mnt/c/Program Files (x86)" "$lad"; do
    [ -f "$f/Google/Chrome/Application/chrome.exe" ] && { WIN_CHROME="$(wslpath -w "$f/Google/Chrome/Application/chrome.exe")"; return 0; }
  done
  echo "[bridge] Google Chrome is not installed on this PC: get it at google.com/chrome, then run this again." >&2
  return 1
}

AGENT_TABS_DIR="${AGENT_TABS_DIR:-$WSL_USERPROFILE/.claude/agent-tabs}"
