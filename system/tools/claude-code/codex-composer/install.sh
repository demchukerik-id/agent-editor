#!/usr/bin/env bash
# Put the patched Codex in place of the npm one and turn the thin-line input box on. Safe to run again.
# Undo: ./install.sh --undo  (an `npm i -g @openai/codex` update also brings stock back; the setting is then ignored).
set -euo pipefail
dir=$HOME/.npm-global/lib/node_modules/@openai/codex/node_modules/@openai/codex-linux-x64/vendor/x86_64-unknown-linux-musl/bin
cfg=$HOME/.codex/config.toml
if [ "${1:-}" = --undo ]; then
  [ -f "$dir/codex.stock" ] && mv -f "$dir/codex.stock" "$dir/codex"
  sed -i '/^composer_style = "rules"$/d' "$cfg"; echo "stock Codex restored"; exit 0
fi
new=${CODEX_BIN:-$HOME/agent-editor/tools/codex-custom/codex-src/codex-rs/target/release/codex}
[ -f "$dir/codex.stock" ] || cp -p "$dir/codex" "$dir/codex.stock"
install -m 755 "$new" "$dir/codex.new" && mv -f "$dir/codex.new" "$dir/codex"   # rename: running sessions keep the old file
if ! grep -q '^composer_style = ' "$cfg"; then
  if grep -q '^\[tui.rendering\]' "$cfg"; then sed -i '/^\[tui.rendering\]/a composer_style = "rules"' "$cfg"
  else printf '\n[tui.rendering]\ncomposer_style = "rules"\n' >> "$cfg"; fi
fi
cmp -s "$new" "$dir/codex" && echo "installed patched Codex ($("$dir/codex" --version))"
