#!/usr/bin/env bash
# Local patch workspace: vscode at VSCodium's pinned commit with VSCodium's patches and our icons
# applied and committed as "vscodium", then our patches on top. Diff our work against that commit.
# Usage: tools/prepare-local.sh [workdir]   (default ~/agent-editor/build/work)
set -eo pipefail
REPO=$(cd "$(dirname "$0")/.." && pwd)
W=${1:-$HOME/agent-editor/build/work}
TAG=$(cat "$REPO/VSCODIUM_TAG")
mkdir -p "$W" && cd "$W"
[ -d vscodium ] || git clone -q --depth 1 --branch "$TAG" https://github.com/VSCodium/vscodium.git
cd vscodium
read -r MS_TAG MS_COMMIT < <(python3 -c 'import json;d=json.load(open("upstream/stable.json"));print(d["tag"],d["commit"])')
if [ ! -d vscode ]; then
  git init -q vscode && cd vscode
  git remote add origin https://github.com/microsoft/vscode.git
  git fetch -q --depth 1 origin "$MS_COMMIT" && git checkout -q FETCH_HEAD
  cd ..
fi
cd vscode
git reset -q --hard "$MS_COMMIT" && git clean -qfd -e node_modules
cp -rp ../src/stable/* .
cp -rp "$REPO/branding/src/stable/." .
export APP_NAME=AgentEditor BINARY_NAME=agent-editor OS_NAME=windows VSCODE_QUALITY=stable RELEASE_VERSION=$TAG ASSETS_REPOSITORY= GH_REPO_PATH= ORG_NAME=AgentEditor
. ../utils.sh
for f in ../patches/*.json; do
  python3 -c 'import json,shutil,sys,os
for a in json.load(open(sys.argv[1])):
  for p in a.get("paths",[]) if a.get("action")=="remove" else []:
    shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)' "$f"
done
for f in ../patches/*.patch ../patches/windows/*.patch; do apply_patch "$f" quiet; done
git add -A && git -c user.name=build -c user.email=build@local commit -qm vscodium --allow-empty
for f in "$REPO"/patches/*.patch; do [ -f "$f" ] && apply_patch "$f"; done
echo "ready: $W/vscodium/vscode (vscode $MS_TAG + VSCodium $TAG + ours)"
