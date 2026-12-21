#!/usr/bin/env bash
# Builds the Agent Mascots color font from plugin/hooks/sprites.ts and installs it, so a mascot can sit
# in plain text: tmux-bridge heads each message with the sender chat's mascot and name.
#   install-mascot-font.sh             build, install for this user, add it to the editor terminal's fonts
#   install-mascot-font.sh --uninstall remove all of that again
# Writes ~/.local/share/agent-mascots/{AgentMascots.ttf,map.json} (map.json tells tmux-bridge which two
# characters draw "<mascot> <#color>"). On WSL it also installs the font for the Windows user and adds
# "Agent Mascots" after the terminal's current fonts in the editor's settings.json, from pc-link's
# editor profile (~/.config/pc-link/editor.env), else VS Code. The editor needs a restart to load a new font.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OUT="${XDG_DATA_HOME:-$HOME/.local/share}/agent-mascots"
FAMILY="Agent Mascots"
EDITOR_ENV="${PC_LINK_EDITOR_ENV:-$HOME/.config/pc-link/editor.env}"
# shellcheck source=/dev/null
[[ -r "$EDITOR_ENV" ]] && . "$EDITOR_ENV"

win() { (cd /mnt/c && cmd.exe /c "echo %$1%" 2>/dev/null | tr -d '\r'); }
REGKEY='HKCU\Software\Microsoft\Windows NT\CurrentVersion\Fonts'

# Adds (add) or removes (remove) the family in terminal.integrated.fontFamily of settings.json $2.
# Without a fontFamily the terminal uses the editor's font, so that one is kept in front.
terminal_font() {
  [[ -f "$2" ]] || return 0
  python3 -I - "$1" "$2" "$FAMILY" <<'PY'
import json, sys
mode, path, fam = sys.argv[1:4]
try:
    s = json.load(open(path, encoding='utf-8'))
except ValueError:      # VS Code allows comments and trailing commas; leave such a file to the user
    print(f'{path}: could not parse it; add {fam!r} to "terminal.integrated.fontFamily" by hand')
    sys.exit(0)
key = 'terminal.integrated.fontFamily'
cur = s.get(key) or s.get('editor.fontFamily') or "Consolas, 'Courier New', monospace"
parts = [p.strip() for p in cur.split(',') if p.strip() and p.strip().strip("'\"") != fam]
if mode == 'add':
    generic = [p for p in parts if p in ('monospace', 'serif', 'sans-serif')]
    parts = [p for p in parts if p not in generic] + [f"'{fam}'"] + generic
new = ', '.join(parts)
if mode == 'remove' and key not in s:
    sys.exit(0)
if s.get(key) != new:
    s[key] = new
    json.dump(s, open(path, 'w', encoding='utf-8'), indent=4, ensure_ascii=False)
print(f'{path}: {key} = {new}')
PY
}

if [[ "${1:-}" == "--uninstall" ]]; then
  rm -rf "$OUT"
  if command -v cmd.exe >/dev/null; then
    reg.exe delete "$REGKEY" /v "$FAMILY (TrueType)" /f >/dev/null 2>&1 || true
    rm -f "$(wslpath "$(win LOCALAPPDATA)")"/Microsoft/Windows/Fonts/AgentMascots*.ttf 2>/dev/null || true
    terminal_font remove "${EDITOR_USER_DIR:-$(wslpath "$(win APPDATA)")/Code/User}/settings.json"
  fi
  echo "removed; restart the editor"
  exit 0
fi

command -v uv >/dev/null || { echo "needs uv (fontTools is fetched through it)" >&2; exit 1; }
# Build into a temp folder (SOURCE_DATE_EPOCH: same sprites, same bytes, same file name); map.json goes
# live only once a terminal can draw the font, since tmux-bridge reads it as "the mascots show".
BUILD=$(mktemp -d); trap 'rm -rf "$BUILD"' EXIT
SOURCE_DATE_EPOCH=0 uv run -q --with fonttools python -I "$HERE/mascot_font.py" "$HERE/../hooks/sprites.ts" "$BUILD"
mkdir -p "$OUT"; cp -f "$BUILD/AgentMascots.ttf" "$OUT/AgentMascots.ttf"
installed=0
if command -v cmd.exe >/dev/null; then
  fonts="$(wslpath "$(win LOCALAPPDATA)")/Microsoft/Windows/Fonts"
  mkdir -p "$fonts"
  # The file name carries the content hash: Windows' font cache keeps what it read from a path, so a
  # rebuilt font under the old name stayed invisible to Chrome (2026-11-28). Older copies are removed
  # (one still loaded by a running app is locked and stays until the next run).
  file="AgentMascots-$(sha256sum "$OUT/AgentMascots.ttf" | cut -c1-8).ttf"
  if [[ -f "$fonts/$file" ]] && reg.exe query "$REGKEY" /v "$FAMILY (TrueType)" 2>/dev/null | grep -qF "$file"; then
    echo "already installed: $fonts/$file"; installed=1
  elif cp -f "$OUT/AgentMascots.ttf" "$fonts/$file" 2>/dev/null; then
    reg.exe add "$REGKEY" /v "$FAMILY (TrueType)" /t REG_SZ /d "$(wslpath -w "$fonts/$file")" /f >/dev/null
    for old in "$fonts"/AgentMascots*.ttf; do [[ "$old" == "$fonts/$file" ]] || rm -f "$old" 2>/dev/null || true; done
    # Load it into this logon session and tell running apps, or Windows lists it only after the next sign-in.
    (cd /mnt/c && powershell.exe -NoProfile -Command "Add-Type -Namespace W -Name G -MemberDefinition '[DllImport(\"gdi32.dll\", CharSet=CharSet.Unicode)] public static extern int AddFontResource(string f); [DllImport(\"user32.dll\")] public static extern System.IntPtr SendMessageTimeout(System.IntPtr h, uint m, System.IntPtr w, System.IntPtr l, uint f, uint t, out System.IntPtr r);'; [void][W.G]::AddFontResource('$(wslpath -w "$fonts/$file")'); \$r=[IntPtr]::Zero; [void][W.G]::SendMessageTimeout([IntPtr]0xffff, 0x1D, [IntPtr]::Zero, [IntPtr]::Zero, 2, 2000, [ref]\$r)") >/dev/null 2>&1 || true
    echo "installed for the Windows user: $fonts/$file"; installed=1
  else
    echo "font file in use; close the editor and run this again to replace it" >&2
  fi
  terminal_font add "${EDITOR_USER_DIR:-$(wslpath "$(win APPDATA)")/Code/User}/settings.json"
else      # plain Linux: a per-user font for the local terminal
  mkdir -p "$HOME/.local/share/fonts" && cp -f "$OUT/AgentMascots.ttf" "$HOME/.local/share/fonts/" && installed=1
  command -v fc-cache >/dev/null && fc-cache -f "$HOME/.local/share/fonts" >/dev/null 2>&1 || true
fi
if (( installed )); then cp -f "$BUILD/map.json" "$OUT/map.json"; else rm -f "$OUT/map.json"; fi
echo "restart the editor once so its terminal loads the font"
