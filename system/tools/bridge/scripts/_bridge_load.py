"""Windows collector invocation and the admission decision. No browser access."""
import json
import os
import subprocess
from pathlib import Path

MIN_AVAILABLE_BYTES = 3 * 1024**3
COLLECTOR = Path(__file__).resolve().parent.parent / "windows/bridge-load.ps1"


def collector_command(*args):
    path = subprocess.run(["wslpath", "-w", str(COLLECTOR)], check=True,
                          capture_output=True, text=True, timeout=5).stdout.strip()
    if not path:
        raise ValueError("empty Windows path")
    return ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive",
            "-ExecutionPolicy", "Bypass", "-File", path, *args]


def available_bytes():
    result = subprocess.run(collector_command("-Mode", "Memory"),
                            capture_output=True, text=True, timeout=15, check=True)
    data = json.loads(result.stdout.lstrip("\ufeff"))
    value = data["available_bytes"]
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("invalid available memory")
    return value


def min_available_bytes():
    """3 GiB, or a lower one-run test threshold the user approved
    (BRIDGE_RAM_TEST_MIN_GB, set per command, never in a profile)."""
    test = os.environ.get("BRIDGE_RAM_TEST_MIN_GB")
    return int(float(test) * 1024**3) if test else MIN_AVAILABLE_BYTES


def admission(available, name):
    """Return (exit code, popup text). A successful check is silent."""
    need = min_available_bytes()
    if available >= need:
        return 0, ""
    need_gb = need / 1024**3
    # A blocked 2.99 GiB must not display as the 3.0 GB admission threshold.
    display = min(round(need_gb - 0.1, 1), round(available / 1024**3, 1))
    return 1, (f"Can't start {name}: PC is low on memory "
               f"({display:.1f} GB free, needs {need_gb:g} GB). Close some apps.")
