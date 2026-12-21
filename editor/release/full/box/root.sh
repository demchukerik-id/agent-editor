#!/usr/bin/env bash
# Runs as root in the fresh Ubuntu box. Safe to run again.   root.sh <linux user>
set -euo pipefail
U=${1:?user}; export DEBIAN_FRONTEND=noninteractive
id -u "$U" >/dev/null 2>&1 || useradd --create-home --shell /bin/bash --uid 1000 "$U"
echo "$U ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/agent-editor; chmod 440 /etc/sudoers.d/agent-editor   # root is open in WSL anyway (wsl -u root)
printf '[user]\ndefault=%s\n\n[boot]\nsystemd=true\n\n[interop]\nenabled=true\nappendWindowsPath=true\n\n[automount]\nenabled=true\n' "$U" > /etc/wsl.conf
echo "STEP user ok"
need=""; for c in tmux:tmux git:git curl:curl python3:python3 jq:jq unzip:unzip xz:xz-utils ffmpeg:ffmpeg gh:gh crontab:cron xclip:xclip rsync:rsync gcc:build-essential; do command -v "${c%%:*}" >/dev/null || need="$need ${c##*:}"; done
if [ -n "$need" ]; then
  echo "installing:$need"
  A="apt-get -o DPkg::Lock::Timeout=900 -o Acquire::http::Timeout=20 -o Acquire::Retries=2 -o Acquire::ForceIPv4=true"
  try() { timeout 900 $A update -qq && timeout 7200 $A install -y -qq --no-install-recommends $need ca-certificates >/dev/null; }
  try || { echo "second package mirror"; sed -i 's#http://archive.ubuntu.com/ubuntu#http://azure.archive.ubuntu.com/ubuntu#g' /etc/apt/sources.list.d/ubuntu.sources; try; } || { echo "STEP packages FAILED: Ubuntu's package servers do not answer"; exit 3; }
fi
echo "STEP packages ok"
if ! node -e 'process.exit(process.versions.node.split(".")[0] >= 22 ? 0 : 1)' 2>/dev/null; then
  trap 'echo "STEP node FAILED: nodejs.org did not answer. Check the internet connection and press Try again."' ERR
  cd /tmp; curl -fsS --retry 3 --max-time 60 https://nodejs.org/dist/latest-v22.x/SHASUMS256.txt -o node.sums
  f=$(grep -oE 'node-v22[0-9.]+-linux-x64\.tar\.xz' node.sums | head -1); curl -fsS --retry 3 --speed-limit 1000 --speed-time 60 "https://nodejs.org/dist/latest-v22.x/$f" -o "$f"
  grep " $f\$" node.sums | sha256sum -c --quiet; tar -xJf "$f" -C /usr/local --strip-components=1 --exclude='*.md' --exclude=LICENSE; rm -f "$f" node.sums; trap - ERR
fi
[ -e /usr/bin/node ] || ln -s /usr/local/bin/node /usr/bin/node   # the tool settings name /usr/bin/node
echo "STEP node ok ($(node -v))"
