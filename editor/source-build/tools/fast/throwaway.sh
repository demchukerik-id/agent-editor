#!/usr/bin/env bash
# One long-lived throwaway Agent Editor for the fast loop (replaces copy + cold start per test).
#   throwaway.sh start     stop it, mirror the staged app into fast-app (only changed files), fresh profile, launch, wait until ready
#   throwaway.sh restart   close it the way a user does (state is saved), launch again on the same profile, wait until ready
#   throwaway.sh stop      close it
# Never touches the live editor: every process match requires the fast-app folder in the command line.
set -eo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
PORT=${PORT:-9399}
DATA=${FAST_DATA:-fast-data}   # the test profile folder; another name when the usual one is held by a leftover program
STAGE=${STAGE:-$HOME/agent-editor/build/stage-source}
WT=$(cmd.exe /c 'echo %TEMP%' 2>/dev/null | tr -d '\r')\\ae-canvas-test   # Windows path
W=$(wslpath -u "$WT")
APP="$WT\\fast-app"
ps() { powershell.exe -NoProfile -Command "$1"; }
MINE="Get-CimInstance Win32_Process -Filter \"Name='AgentEditor.exe'\" | Where-Object { \$_.CommandLine -like '*ae-canvas-test\\fast-app\\*' }"
t0=$EPOCHREALTIME; lap() { printf '[throwaway] %-8s %5.1f s\n' "$1" "$(echo "$EPOCHREALTIME - $t0" | bc)"; t0=$EPOCHREALTIME; }

# FAST_DESKTOP=<name>: the test editor (and every program it starts, such as a hosted test browser) runs on a separate
# Windows desktop of that name: nothing of it shows on the user's screen or takes his keyboard. DeskRun.cs is the tool
# (run, list, shot, close); pictures come from `DeskRun.exe shot <name> <png>` or the debugging port as usual.
if [ -n "$FAST_DESKTOP" ] && [ ! "$W/DeskRun.exe" -nt "$HERE/DeskRun.cs" ]; then
  (cd "$HERE" && /mnt/c/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe /nologo /optimize+ /target:exe /platform:x64 "/out:$WT\\DeskRun.exe" /r:System.Drawing.dll DeskRun.cs | tr -d '\r')
fi

close() {   # WM_CLOSE to its windows (saves state like the X button), then wait; kill only what is left after 20 s
  [ -z "$FAST_DESKTOP" ] || "$W/DeskRun.exe" close "$FAST_DESKTOP" > /dev/null || true   # its windows are not seen from this desktop
  ps "Add-Type -Namespace W -Name C -MemberDefinition '[DllImport(\"user32.dll\")] public static extern bool PostMessage(System.IntPtr h, int m, System.IntPtr w, System.IntPtr l);'
      \$ids = @($MINE | % { \$_.ProcessId }); foreach (\$p in Get-Process -Id \$ids -ErrorAction SilentlyContinue) { if (\$p.MainWindowHandle -ne 0) { [W.C]::PostMessage(\$p.MainWindowHandle, 16, 0, 0) | Out-Null } }
      \$t = (Get-Date).AddSeconds(20); while (@($MINE).Count -and (Get-Date) -lt \$t) { Start-Sleep -Milliseconds 200 }
      $MINE | % { Stop-Process -Id \$_.ProcessId -Force -ErrorAction SilentlyContinue }; \$t = (Get-Date).AddSeconds(10); while (@($MINE).Count -and (Get-Date) -lt \$t) { Start-Sleep -Milliseconds 200 }"
  lap close
}
launch() {
  local START="Start-Process '$APP\\AgentEditor.exe' -WindowStyle Minimized -ArgumentList '--user-data-dir=\"$WT\\$DATA\"','--extensions-dir=\"$WT\\fast-ext\"','--remote-debugging-port=$PORT','\"$WT\\fast-ws\"'"
  # on its own desktop (the test folder's paths have no spaces, so the command line needs no quotes)
  [ -z "$FAST_DESKTOP" ] || START="& '$WT\\DeskRun.exe' run '$FAST_DESKTOP' '$APP\\AgentEditor.exe --user-data-dir=$WT\\$DATA --extensions-dir=$WT\\fast-ext --remote-debugging-port=$PORT $WT\\fast-ws' | Out-Null"
  # Fake home: the Agent Files index there names one fake agent whose tmux session does not exist, so a
  # restored tab can never attach to a real session (agent-tabs attaches restored tabs by label).
  # The Store wsl.exe first on PATH fails (EPERM) under another USERPROFILE; System32's wsl.exe works.
  # FAST_PS_ENV: extra PowerShell env lines for one test (e.g. a test LOCALAPPDATA for the browser page)
  ps "Remove-Item Env:ELECTRON_RUN_AS_NODE -ErrorAction SilentlyContinue; ${FAST_PS_ENV}\$env:USERPROFILE = '$WT\\fast-home'; \$env:AGENT_RECORD_DIR = '$WT\\fast-recordings'; \$env:PATH = \"\$env:SystemRoot\\System32;\$env:PATH\"; $START"
  (cd "$HERE" && cmd.exe /c node wait-ready.mjs "$PORT") || { echo '[throwaway] not ready' >&2; exit 1; }
  lap ready
  ps "\$p = $MINE | Where-Object { \$_.CommandLine -notlike '*--type=*' } | Select-Object -First 1; \$h = (Get-Process -Id \$p.ProcessId).MainWindowHandle
      Add-Type -Namespace W -Name S -MemberDefinition '[DllImport(\"user32.dll\")] public static extern bool ShowWindow(System.IntPtr h, int c); [DllImport(\"user32.dll\")] public static extern bool SetWindowPos(System.IntPtr h, System.IntPtr a, int x, int y, int cx, int cy, uint f);'
      [W.S]::ShowWindow(\$h, 4) | Out-Null; [W.S]::SetWindowPos(\$h, [IntPtr]::Zero, -4000, 0, 1500, 950, 0x14) | Out-Null"
  lap offscreen
}

case "$1" in
  start)
    close
    # Only changed files are copied; /MIR also removes files the new build no longer has.
    ps "robocopy '$(wslpath -w "$STAGE")' '$APP' /MIR /NFL /NDL /NJH /NJS /NP | Out-Null; exit (\$LASTEXITCODE -ge 8)"
    lap mirror
    # A log file can stay locked by a program the last test editor started (a hosted browser inherits its handles):
    # everything else is still removed, and the new run writes its own log folder.
    rm -rf "$W/$DATA" "$W/fast-queue" "$W/fast-home" 2>/dev/null || true; mkdir -p "$W/fast-queue" "$W/$DATA/User" "$W/fast-ext" "$W/fast-ws" "$W/fast-home/.claude/agent-files/sessions"
    echo '{"agents":{"Testbird v1.0":{"color":"#7E4A6E","mascot":"enoki","tmux":["zz-tabtest-1"],"sessions":[],"paths":[]}}}' > "$W/fast-home/.claude/agent-files/index.json"
    python3 -c 'import json,sys; m=json.load(open(sys.argv[1])); json.dump({"enoki #7E4A6E": m["enoki #7E4A6E"]}, open(sys.argv[2],"w"))' \
      "$(wslpath -u "$(cmd.exe /c 'echo %USERPROFILE%' 2>/dev/null | tr -d '\r')")/.claude/agent-files/sessions/mascots.json" "$W/fast-home/.claude/agent-files/sessions/mascots.json"
    printf '{"agentTabs.queueDir":"%s","workbench.startupEditor":"none","security.workspace.trust.enabled":false,"terminal.integrated.tabs.title":"${sequence}","agentBrowser.socket":"%s"%s}\n' \
      "$(echo "$WT\\fast-queue" | sed 's/\\/\\\\/g')" "$HOME/.local/state/agent-browser-test/sock" "${EXTRA_SETTINGS:+,$EXTRA_SETTINGS}" > "$W/$DATA/User/settings.json"
    launch ;;
  restart) close; launch ;;
  stop) close ;;
  *) sed -n 2,6p "$0"; exit 2 ;;
esac
