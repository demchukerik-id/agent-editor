#!/usr/bin/env python3
"""List every path the Agent Files index credits to an agent, and flag cleanup problems.

  python3 -I scripts/inventory.py "Name vX.Y" [PROJECT_DIR]

Each path is marked `missing` (deleted since), `outside` (not under PROJECT_DIR) or
`leftover?` (looks like a test, scratch or backup file). Exit 0 always; read the marks.
"""

import os
import re
import subprocess
import sys

LEFTOVER = re.compile(r'(^|/)(tmp|scratch)(/|$)|(^|/)[^/]*(-test|_test|\.bak)(/|$|-)|/tmp/', re.I)


def to_wsl(path):
    """Agent Files prints Windows paths; turn them back into WSL paths."""
    path = path.rstrip('\\')
    if path.startswith('\\\\wsl.localhost\\'):
        return '/' + '/'.join(path.split('\\')[4:])
    if re.match(r'^[A-Za-z]:\\', path):
        return '/mnt/' + path[0].lower() + path[2:].replace('\\', '/')
    return path


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    agent, project = sys.argv[1], (sys.argv[2].rstrip('/') if len(sys.argv) > 2 else '')
    try:
        subprocess.run(['agent-files', 'index', '--quiet'], capture_output=True, timeout=60)
        listed = subprocess.run(['agent-files', 'list', agent], capture_output=True, text=True, timeout=60).stdout
    except FileNotFoundError:
        sys.exit('agent-files is not installed')
    paths = [to_wsl(line.strip()) for line in listed.splitlines() if line.startswith('  ')]
    if not paths:
        sys.exit(f'no files credited to "{agent}" (names: agent-files list)')
    outside = leftover = missing = 0
    for path in paths:
        marks = []
        if not os.path.lexists(path):
            marks.append('missing')
            missing += 1
        if project and path != project and not path.startswith(project + '/'):
            marks.append('outside')
            outside += 1
        if LEFTOVER.search(path):
            marks.append('leftover?')
            leftover += 1
        print((f"[{', '.join(marks)}] " if marks else '') + path)
    print(f'\n{len(paths)} paths: {outside} outside the project folder, {leftover} look like leftovers, {missing} missing')


if __name__ == '__main__':
    main()
