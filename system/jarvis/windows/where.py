"""Where things are on this PC. where.json (written by setup.ps1) says: distro (the WSL box, empty = the default one), scripts (the
folder with Jarvis's Linux scripts), state (the folder where Agent Editor keeps its state on Windows)."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "where.json"), encoding="utf-8-sig") as f:
    _w = json.load(f)
SCRIPTS, STATE = _w["scripts"], _w["state"]
WSL = ["wsl.exe", *(["-d", _w["distro"]] if _w.get("distro") else []), "-e"]


def bash(line, *args):
    """A command for subprocess: a line for bash in the WSL box, with args as "$0" "$1" ... ; $S is the scripts folder."""
    return [*WSL, "bash", "-lc", 'S="$1"; shift; line="$1"; shift; PATH="$S:$HOME/.local/bin:$PATH"; export S; exec bash -c "$line" "$@"', "_", SCRIPTS, line, *args]
