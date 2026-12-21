#!/usr/bin/env bash
# d.sh <step> [arg]: drive.js against the throwaway editor (port 9398).
T=$(cd "$(dirname "$0")" && pwd)
cd /mnt/c && exec timeout 70 node.exe "$(wslpath -w "$T/drive.js")" 9398 "$1" "$2"
