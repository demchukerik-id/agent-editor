#!/usr/bin/env bash
# Runs once as root inside the Agent Editor Linux box (a fresh Ubuntu WSL image). Idempotent.
#   provision-root.sh <linux-user>
# Prints "STEP <name> ok" per step so the setup screen can show progress.
# The stock Ubuntu 24.04 WSL image already has every tool the core needs, so the normal path
# touches no package server (on 2026-11-09 `apt-get update` took 12 min 50 s here and then failed
# with "Mirror sync in progress"). apt runs only when a tool is missing, with a time limit per
# request and a second mirror.
set -euo pipefail
U=${1:?linux user name}
NEED="tmux git curl python3 tar gzip flock setsid sudo"
export DEBIAN_FRONTEND=noninteractive

if ! id -u "$U" >/dev/null 2>&1; then
  useradd --create-home --shell /bin/bash --uid 1000 "$U"
fi
# Root is always reachable in WSL (wsl -u root), so passwordless sudo adds no exposure.
echo "$U ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/agent-editor && chmod 440 /etc/sudoers.d/agent-editor
echo "STEP user ok"

cat > /etc/wsl.conf <<CONF
[user]
default=$U

[boot]
systemd=true

[interop]
enabled=true
appendWindowsPath=true

[automount]
enabled=true
CONF
echo "STEP wsl.conf ok"

missing=""
for c in $NEED; do command -v "$c" >/dev/null || missing="$missing $c"; done
if [ -n "$missing" ]; then
  echo "installing:$missing"
  APT="apt-get -o Acquire::http::Timeout=20 -o Acquire::https::Timeout=20 -o Acquire::Retries=2 -o Acquire::ForceIPv4=true"
  try() { timeout 300 $APT update -qq && timeout 600 $APT install -y -qq --no-install-recommends $missing util-linux ca-certificates >/dev/null; }
  if ! try; then
    echo "package server failed, trying the second mirror"
    sed -i 's#http://archive.ubuntu.com/ubuntu#http://azure.archive.ubuntu.com/ubuntu#g' /etc/apt/sources.list.d/ubuntu.sources 2>/dev/null || true
    try
  fi
  for c in $missing; do command -v "$c" >/dev/null || { echo "STEP packages FAILED: $c still missing"; exit 3; }; done
fi
echo "STEP packages ok"
