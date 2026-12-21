#!/usr/bin/env bash
# Launcher: puts the pip-installed CUDA libs on the path, then runs the watcher.
VENV="$HOME/agent-editor/tools/venvs/whisper"
SP="$($VENV/bin/python -c 'import sysconfig;print(sysconfig.get_paths()["purelib"])')"
export LD_LIBRARY_PATH="$SP/nvidia/cublas/lib:$SP/nvidia/cudnn/lib:${LD_LIBRARY_PATH:-}"
DEFAULT_DIR="/mnt/c/Users/demch/Videos/Screen Recordings"

exec "$VENV/bin/python" -u "$(dirname "$0")/whisper-watch.py" "$@"
