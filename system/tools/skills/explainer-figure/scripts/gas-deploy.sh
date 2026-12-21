#!/usr/bin/env bash
# Host a built figure as a Google Apps Script web app with clasp, and keep the same /exec URL on updates.
#   gas-deploy.sh OUT.html "Page title" [project dir, default <OUT dir>/gas] [MYSELF|DOMAIN|ANYONE|ANYONE_ANONYMOUS]
# First run creates the script project; later runs push and update the saved deployment (.deployment-id).
# Access defaults to MYSELF. Ask Erik before anything wider: it publishes the page.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
src="$(realpath "$1")"; title="$2"; dir="${3:-$(dirname "$src")/gas}"; access="${4:-MYSELF}"
mkdir -p "$dir"; cd "$dir"
manifest(){ sed "s/\"access\": \"MYSELF\"/\"access\": \"$access\"/" "$here/../assets/gas/appsscript.json" > appsscript.json; }
if [ ! -f .clasp.json ]; then
  # create-script overwrites appsscript.json (drops the webapp block, wrong time zone): write ours after it
  clasp create-script --type standalone --title "$title" --rootDir .
fi
manifest
cp "$src" Index.html
t="${title//\\/\\\\}"; t="${t//\'/\\\'}"
cat > Code.js <<JS
function doGet() {
  return HtmlService.createHtmlOutputFromFile('Index')
    .setTitle('$t')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}
JS
clasp push --force
if [ -s .deployment-id ]; then
  clasp update-deployment "$(cat .deployment-id)" -d "$title $(date +%F)"
else
  out="$(clasp create-deployment -d "$title")"; echo "$out"
  grep -o 'AKfy[A-Za-z0-9_-]*' <<<"$out" | head -1 > .deployment-id
fi
id="$(cat .deployment-id)"; sid="$(grep -o '"scriptId": *"[^"]*"' .clasp.json | sed 's/.*"\([^"]*\)"$/\1/')"
echo "editor: https://script.google.com/d/$sid/edit"
echo "web app: https://script.google.com/macros/s/$id/exec"
