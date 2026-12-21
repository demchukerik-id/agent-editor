#!/usr/bin/env bash
# init_project.sh DIR "GOAL" "Name vX.Y" [TITLE]
# Creates DIR and DIR/PROJECT.md from the template. Never overwrites an existing PROJECT.md.
set -euo pipefail
[ $# -ge 3 ] || { echo 'usage: init_project.sh DIR "GOAL" "Name vX.Y" [TITLE]' >&2; exit 2; }
dir=$1 goal=$2 agent=$3 title=${4:-$(basename "$1")}
here=$(dirname "$(readlink -f "$0")")
mkdir -p "$dir"
out="$dir/PROJECT.md"
if [ -e "$out" ]; then
  echo "kept existing $out"
  exit 0
fi
python3 -I - "$here/../assets/PROJECT.md" "$out" "$title" "$agent" "$(date +%F)" "$dir" "$goal" <<'EOF'
import sys
src, out, title, agent, date, d, goal = sys.argv[1:]
text = open(src).read()
for key, value in (('TITLE', title), ('AGENT', agent), ('DATE', date), ('DIR', d), ('GOAL', goal)):
    text = text.replace('{{' + key + '}}', value)
open(out, 'w').write(text)
EOF
echo "created $out"
