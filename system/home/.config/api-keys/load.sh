#!/usr/bin/env bash
# Export every key in ~/.config/api-keys into the current shell.
#   source ~/.config/api-keys/load.sh          # all services
#   source ~/.config/api-keys/load.sh typesafe # one service
_akd="$HOME/.config/api-keys"
if [ -n "$1" ]; then _akf=("$_akd/$1.env"); else _akf=("$_akd"/*.env); fi
for _f in "${_akf[@]}"; do
  [ -f "$_f" ] || { echo "no such key file: $_f" >&2; continue; }
  set -a; . "$_f"; set +a
done
unset _akd _akf _f
