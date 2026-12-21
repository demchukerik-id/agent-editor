#!/usr/bin/env python3
"""agent-files: which files and folders each named agent created or edited.

An agent is a Claude Code chat with a pinned-buddy name (~/.local/state/pinned-buddy/<session>.json).
The index reads only those chats' transcripts and records the paths their file tools wrote
(Write, Edit, MultiEdit, NotebookEdit), the paths their shell commands wrote to
(redirects, tee, sed -i, mkdir, cp, mv, rsync, ln, inline Python), the files known
commands write for them (TOOL_WRITES) and the chat's own pin file. Paths that no
longer exist are left out.

The VS Code "Agent Files" view reads index.json and filter.json from
%USERPROFILE%\\.claude\\agent-files\\ and shows only the filtered agent's paths.

  agent-files index            update the index (reads only what each chat logged since last time)
  agent-files filter <name>    rebuild, then show only <name>'s files in the sidebar
  agent-files filter off       show every agent's files again
  agent-files list [name]      print the indexed paths
  agent-files flash [path...]  mark these paths in the sidebar for 2 min, opening the folders above them
                               (no path: every file of the chat that runs it)
  agent-files mark [path...]   mark these paths in the sidebar until removed, in every agent's list
                               (no path: list the marks; `mark off [path...]` removes those, or all)
  agent-files check            writes the parser missed, waiting for a fix
  agent-files resolved ID PATH remove one fixed item from that list
  agent-files rebuild          re-read every chat from the start (after a parser fix)
  agent-files verify [DAY]     recount DAY's Agent Sessions numbers with separate code (default: today
                               and yesterday); runs by itself in the background once an hour
  agent-files sessions [DAY]   each named chat's minutes, tokens and context on DAY (default today),
                               as the Agent Sessions view shows them
"""

import ast
import copy
import calendar
import fnmatch
import glob
import json
import os
import re
import shlex
import shutil
import subprocess
import stat
import sys
import time

import sessions

PINS = os.path.expanduser('~/.local/state/pinned-buddy')
CODEX = os.path.expanduser('~/.codex/sessions')
STATE = os.path.expanduser('~/.cache/agent-files')
TRANSCRIPTS = os.path.expanduser('~/.claude/projects')
# Where the VS Code view reads the index: the Windows profile's .claude/agent-files, as
# install.sh found it (~/.config/agent-files/out), or AGENT_FILES_OUT.
OUT_FILE = os.path.expanduser('~/.config/agent-files/out')
OUT = os.environ.get('AGENT_FILES_OUT') or (open(OUT_FILE).read().strip() if os.path.isfile(OUT_FILE)
                                            else os.path.expanduser('~/.claude/agent-files'))
INDEX = os.path.join(OUT, 'index.json')
SEEN = os.path.join(STATE, 'agents-seen.json')
REBUILD_AFTER = 24 * 3600
# A path counts only if it changed after the agent's first command claiming it. ctime
# cannot be set back by cp -p or rsync -a, so a file it predates was not written then.
SLACK = 2
ANOMALIES = os.path.join(STATE, 'anomalies.json')
FIXES_NOTE = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), 'notes', 'fixes.md')
# Read-only checks that, next to a powershell -File script, name the file the script wrote.
PS_CHECKS = {'cmp', 'diff', 'ls', 'stat', 'sha256sum', 'sha1sum', 'md5sum', 'b2sum', 'cksum'}
# Commands that change a file's ctime without writing it, or only read it.
METADATA_ONLY = {'chmod', 'chown', 'chgrp', 'touch', 'stat', 'ls', 'cat', 'head', 'tail', 'wc', 'diff', 'cmp', 'grep',
                 'readlink', 'realpath', 'sha256sum', 'sha1sum', 'md5sum', 'b2sum', 'cksum',
                 # screenshot_html.sh PAGE OUT.png only reads PAGE; the screenshot is in a temp folder.
                 'screenshot_html.sh',
                 # shot.sh PAGE OUT.png (a scratchpad screenshot helper) only reads PAGE too.
                 'shot.sh',
                 # fast-loop.sh TEST.mjs (the editor test runner) only reads the test script it runs; results go to a temp folder.
                 'fast-loop.sh',
                 # open_review.sh PAGE only opens PAGE in the viewer; the build script before it wrote the page.
                 'open_review.sh',
                 # ffprobe only prints a file's streams; it has no output file.
                 'ffprobe',
                 # awk/cut only print the files they name (a growing log read by awk is not written by it).
                 'awk', 'gawk', 'mawk', 'cut',
                 # [ -e FILE ], [[ -f FILE ]] and test -s FILE only check the file; a background worker may be the writer.
                 '[', '[[', 'test',
                 # rg PATTERN FILE... and nl FILE only print the files they name (another agent's build may change them meanwhile).
                 'rg', 'nl'}
# Read-only subcommands of commands that can also write: (command, subcommand).
READ_ONLY_SUBCOMMANDS = {('tmux', 'source-file'), ('tmux', 'source'),
                         # agent-files resolved ID PATH only edits the queue; PATH is a key, not written.
                         ('agent-files', 'resolved'),
                         # git checkout/restore PATH puts back the committed text: no one wrote it.
                         ('git', 'checkout'), ('git', 'restore'),
                         # git diff/show/log/status PATH only print; they write nothing.
                         ('git', 'diff'), ('git', 'show'), ('git', 'log'), ('git', 'status')}
DISTRO = os.environ.get('WSL_DISTRO_NAME', 'Ubuntu')
FILE_TOOLS = {'Write', 'Edit', 'MultiEdit', 'NotebookEdit'}
FILE_TEXT_MAX = 1 << 20  # bytes: a script's source file read for its text, at most
SKIP_PREFIXES = ('/tmp/', '/dev/', '/proc/')
# Folders a tool keeps for itself: not listed when a folder is claimed whole.
SKIP_DIRS = {'.git', '__pycache__', 'node_modules'}
HOME = os.path.expanduser('~')
# Files a command writes on the agent's behalf, keyed by its first words. Not the index's
# own files (index.json, filter.json): every chat's reply rewrites them, so a chat that ran
# `agent-files index` or `filter` by hand did no more to them than any other.
TOOL_WRITES = {
    ('claude', 'plugin'): [HOME + '/.claude/settings.json',
                           HOME + '/.claude/plugins/installed_plugins.json',
                           HOME + '/.claude/plugins/known_marketplaces.json'],
    # `speed page` (no output argument) writes the speed page; the script runs speed-page.py, so no path is in the command.
    ('speed', 'page'): [HOME + '/.local/state/speed/speed.html'],
}


def win_path(path):
    # The view runs on Windows: /mnt/c/... is C:\..., anything else is reached through WSL.
    if path.startswith('/mnt/') and len(path) > 6 and path[6] == '/':
        return path[5].upper() + ':' + path[6:].replace('/', '\\')
    return '\\\\wsl.localhost\\' + DISTRO + path.replace('/', '\\')


def shell_env(command):
    # Simple NAME=value assignments in a command line, quotes removed.
    return {k: v.strip('"\'') for k, v in re.findall(r'(?:^|[\s;])([A-Za-z_]\w*)=("[^"]*"|\'[^\']*\'|[^\s;]+)', command)}


def expand(text, env):
    # $NAME and ${NAME} replaced by their assigned values; unknown names stay.
    return re.sub(r'\$\{?(\w+)\}?', lambda m: env.get(m.group(1), m.group(0)), text)


def resolve(path, cwd):
    return os.path.normpath(path if os.path.isabs(path) else os.path.join(cwd, path))


def braces(word):
    # a/{x,y}.js -> a/x.js a/y.js (one level, no nesting).
    m = re.search(r'\{([^{}]*,[^{}]*)\}', word)
    return [word[:m.start()] + part + word[m.end():] for part in m.group(1).split(',')] if m else [word]


def loop_values(command):
    # `for NAME in a b c; do`: the words NAME takes, ~ expanded.
    out = {}
    env = shell_env(strip_heredocs(command))
    for m in re.finditer(r'\bfor\s+([A-Za-z_]\w*)\s+in\s+([^;\n]*?)\s*[;\n]\s*do\b', strip_heredocs(command)):
        try:
            # for p in "$SRC" $INS: the words are the assigned values (SRC=... may hold spaces).
            out[m.group(1)] = [os.path.expanduser(expand(w, env)) for w in shlex.split(m.group(2))]
        except ValueError:
            continue
    return out


def strip_suffix(word, name, value):
    # ${NAME%SUFFIX} / ${NAME#PREFIX} (and $NAME, ${NAME}) with NAME = value: ${f%.wav}-eq.wav -> a-eq.wav.
    def one(m):
        op, pat = m.group(1), m.group(2)
        if op in ('%', '%%'):
            return value[:-len(pat)] if pat and value.endswith(pat) else value
        return value[len(pat):] if pat and value.startswith(pat) else value
    word = re.sub(r'\$\{' + re.escape(name) + r'(%%?|##?)([^}*?]*)\}', one, word)
    return expand(word, {name: value})


def each_value(word, loops):
    # "$E" with E a for-loop name -> each word of the loop; any other word stays.
    m = re.fullmatch(r'\$\{?(\w+)\}?', word)
    return loops.get(m.group(1), [word]) if m else [word]


def segments_at(command, cwd):
    """Each part of a command line with the folder it runs in: a `cd DIR` part moves the
    parts after it, as in `D=...; cd "$D" && mv a b`."""
    env = shell_env(command)
    # A backslash at the end of a line continues the command on the next line.
    for segment in segments(re.sub(r'\\\n', ' ', strip_heredocs(command))):
        m = re.fullmatch(r'\s*cd\s+("[^"]+"|\'[^\']+\'|[^\s;&|]+)\s*', segment)
        if m:
            target = os.path.expanduser(expand(m.group(1).strip('"\''), env))
            if '$' not in target and target != '-':
                cwd = os.path.normpath(os.path.join(cwd, target))
                # A symlinked folder (~/agent-editor/tools/claude-code/agent-voice -> the real one): files are listed by
                # real path, so the parts after the cd run in the real folder.
                if os.path.islink(cwd):
                    cwd = os.path.realpath(cwd)
        yield segment, cwd


def strip_heredocs(command):
    # Drop heredoc bodies so their text is not read as shell words.
    out, lines, i = [], command.split('\n'), 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        m = re.search(r"<<-?\s*['\"]?(\w+)['\"]?", line)
        if m:
            end = m.group(1)
            i += 1
            while i < len(lines) and lines[i].strip() != end:
                i += 1
        i += 1
    return '\n'.join(out)


def segments(command):
    # Splits a command line at ; && || | and newlines that are outside quotes.
    out, cur, quote, i = [], [], None, 0
    while i < len(command):
        ch = command[i]
        if quote:
            if ch == quote:
                quote = None
            elif ch == '\\' and quote == '"' and i + 1 < len(command):
                cur.append(ch)
                i += 1
                ch = command[i]
        elif ch in '\'"':
            quote = ch
        elif ch == '\\' and i + 1 < len(command):
            cur.append(ch)
            i += 1
            ch = command[i]
        elif ch in ';|\n' or command.startswith('&&', i):
            out.append(''.join(cur))
            cur = []
            i += 2 if command.startswith(('&&', '||'), i) else 1
            continue
        cur.append(ch)
        i += 1
    out.append(''.join(cur))
    return out


# A Python script that writes a file: open(..., 'w'/'a'), .write(), .write_text(), json.dump().
WRITE_CALL = r"open\([^)]*['\"][wa]|\.write(_text|_bytes)?\(|json\.dump\("


def shell_targets(command, cwd, mkdirs=None):
    """Paths a shell command wrote to, best effort: simple VAR=value assignments are
    substituted; anything built at run time (command substitution, loops) is skipped.
    Files handed to an inline Python script (python3 - FILE <<EOF) count as edited when
    the script has a write call. mkdirs: a list that also gets the folders `mkdir` names
    (credited only if the command made them: `mkdir -p` on an existing folder makes none)."""
    found, env, copied, loops, made = [], {}, [], loop_values(command), set()
    rooms, named = set(), []
    # `name() { src="$1"; dst="$2"; ... mv "$src" "$dst"; ... }` then `name A B`: the call moves like mv A B.
    funcs = {m.group(1): m.group(3) for m in re.finditer(r'(\w+)\(\)\s*\{(.*?)\b(mv|cp)\s+(?:-\w+\s+)*"?\$\{?\w+\}?"?\s+"?\$\{?\w+\}?"?', command, re.S)
             if '"$1"' in m.group(0) and '"$2"' in m.group(0)}
    for segment, here in segments_at(command, cwd):
        found_at = len(found)
        # Two loops can reuse one name (`for f in a b; ...; for f in c d; ...`): the one
        # that starts last before this part is the one in force.
        if re.match(r'\s*for\s+\w+\s+in\s', segment):
            loops.update({k: [expand(w, env) for w in v] for k, v in loop_values(segment + '; do').items()})
        for name, value in re.findall(r'(?:^|\s)([A-Za-z_]\w*)=("[^"]*"|\'[^\']*\'|\S+)', segment):
            env[name] = value.strip('"\'')
        expanded = expand(segment, env)
        expanded = expanded.replace('~/', os.path.expanduser('~') + '/')
        try:
            lexer = shlex.shlex(expanded, posix=True, punctuation_chars='|<>&')
            lexer.whitespace_split = True
            tokens = list(lexer)
        except ValueError:
            continue
        # Redirect targets, outside quotes; a pipe starts the next command.
        words = []
        for i, tok in enumerate(tokens):
            if tok in ('>', '>>') and i + 1 < len(tokens):
                found.append(tokens[i + 1])
            if tok == '|':
                words.append(None)
            elif (not set(tok) <= set('|<>&') and not (i and tokens[i - 1] in ('>', '>>', '<', '<<', '<<<', '>&', '<&'))
                  # The 2 of 2>/dev/null is a file descriptor, not an argument.
                  and not (tok.isdigit() and i + 1 < len(tokens) and tokens[i + 1][:1] in '<>')):
                words += braces(tok)
        command_words = [[]]
        for w in words:
            if w is None:
                command_words.append([])
            else:
                command_words[-1].append(w)
        for cw in command_words:
            # A subshell or group opener in front ( ( /usr/bin/time node ... ) is not the command.
            while cw and cw[0] in ('(', '{'):
                cw = cw[1:]
            # Assignments and the `do` of a loop come before the command.
            while cw and (re.match(r'^[A-Za-z_]\w*=', cw[0]) or cw[0] in ('do', 'then', 'else')):
                # NAME=$(cmd ...): the command substitution starts the command.
                sub = re.match(r'^[A-Za-z_]\w*=\$\((.*)$', cw[0])
                cw = ([sub.group(1)] if sub and sub.group(1) else []) + cw[1:]
                if sub and sub.group(1):
                    break
            # /usr/bin/time [-f FMT] CMD and nohup CMD run CMD: judge CMD, not the wrapper.
            # heavy-run CMD (queue wrapper, no options) runs CMD the same way.
            while cw and os.path.basename(cw[0]) in ('time', 'nohup', 'heavy-run'):
                cw = cw[1:]
                while cw and cw[0][:1] == '-':
                    cw = cw[2:] if cw[0] in ('-f', '--format', '-o', '--output') else cw[1:]
            # timeout [-k N] DURATION CMD runs CMD the same way.
            while cw and os.path.basename(cw[0]) == 'timeout':
                cw = cw[1:]
                while cw and cw[0][:1] == '-':
                    cw = cw[2:] if cw[0] in ('-k', '-s', '--kill-after', '--signal') else cw[1:]
                if cw and re.match(r'^\d+(\.\d+)?[smhd]?$', cw[0]):
                    cw = cw[1:]
            # python3 -u / -I / -B SCRIPT: interpreter flags come before the script.
            if cw and os.path.basename(cw[0]) in ('python', 'python3'):
                while len(cw) > 1 and cw[1] in ('-u', '-I', '-B', '-E', '-s', '-S'):
                    cw = cw[:1] + cw[2:]
            if not cw:
                continue
            cmd, args = os.path.basename(cw[0]), [w for w in cw[1:] if not w.startswith('-')]
            named += [resolve(w, here) for w in cw[1:] if '/' in w and '$' not in w and w[:1] != '-']
            if cmd in funcs and len(args) >= 2:
                cmd, args = funcs[cmd], args[:2]   # a shell function that mv/cp's its two arguments
            if cmd == 'git' and args[:1] == ['mv']:
                cmd, args = 'mv', args[1:]   # git mv SRC... DST moves like mv
            for key, written in TOOL_WRITES.items():
                if tuple(os.path.basename(w) if i == 0 else w for i, w in enumerate(cw[:len(key)])) == key:
                    if key[0] != 'claude' or plugin_writes(cw):
                        found += written
            if cmd in ('python', 'python3', 'node', 'bash', 'sh', 'bun') and any(w.endswith(('.py', '.js', '.mjs', '.cjs', '.sh', '.ts')) for w in cw[1:]):
                # A script run with --out FILE / --out=FILE saves FILE (a report or result file).
                for i, w in enumerate(cw[1:]):
                    if w == '--out' and i + 2 < len(cw):
                        found.append(cw[i + 2])
                    elif w.startswith('--out='):
                        found.append(w[6:])
                # node export.cjs SCENE OUT.js: a node script given a .js/.json file after the script saves it (the last such argument).
                if cmd == 'node':
                    si = next((i for i, w in enumerate(cw[1:], 1) if w.endswith(('.js', '.mjs', '.cjs'))), None)
                    outs = [w for w in cw[si + 1:] if w[:1] != '-' and w.endswith(('.js', '.mjs', '.cjs', '.json'))] if si and not any(w.startswith('--out') for w in cw) else []
                    found += [o for o in outs[-1:] if o not in found]
                    # node pod.mjs get REMOTE LOCAL: a `get` subcommand downloads REMOTE and saves it as LOCAL (the last argument).
                    sub = [w for w in cw[si + 1:] if w[:1] != '-'] if si else []
                    if len(sub) == 3 and sub[0] == 'get' and sub[2] not in found:
                        found.append(sub[2])
                # node glb-dabs.cjs MODEL.glb WORKDIR N: a script given a folder writes into it; a file of that folder
                # named elsewhere in the command (a later script reading WORKDIR/samples.bin) is one it saved.
                rooms.update(resolve(w, here) for w in cw[1:] if '/' in w and '$' not in w and w[:1] != '-' and not os.path.splitext(w)[1])
                # python3 draw.py OUT.png: an image named on the command line is what the script saves.
                found += [w for w in cw[1:] if w.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp'))]
            if cmd.startswith('python') and len(args) >= 3 and args[0].endswith('html-file/scripts/build.py'):
                # html-file build.py SRC_DIR OUT.html TITLE writes OUT.html, its second argument.
                found.append(args[2])
            if args[:1] in (['shot'], ['screenshot']) and len(args) > 1 and args[1].lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp')):
                # tool.sh shot FILE.png: the `shot` subcommand of a script saves the image it is given.
                found.append(args[1])
            imgs = [a for a in args if a.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp'))]
            if imgs and 'shot' in cmd.lower() and cmd.endswith(('.sh', '.py', '.js')):
                # shot.sh PAGE.html OUT.png: a screenshot script run directly saves the last image it is given.
                found.append(imgs[-1])
            if cmd == 'curl':
                # curl -o FILE / --output FILE / -oFILE / --output=FILE saves the download.
                for i, w in enumerate(cw[1:]):
                    if w in ('-o', '--output') and i + 2 < len(cw):
                        found.append(cw[i + 2])
                    elif w.startswith('--output='):
                        found.append(w[9:])
                    elif re.match(r'^-[A-Za-z]*o.+', w) and not w.startswith('--') and len(w) > 2 and w[1] == 'o':
                        found.append(w[2:])
            elif cmd == 'tar':
                # tar -czf ARCHIVE ... / tar cf ARCHIVE / tar -c -f ARCHIVE writes ARCHIVE (the word after the f option).
                bundle = [i for i, w in enumerate(cw[1:], 1) if re.match(r'^-?[A-Za-z]+$', w) and 'f' in w and (w[0] != '-' or w[1] != '-')]
                creating = bool(bundle) and any(re.match(r'^-?[A-Za-z]*c[A-Za-z]*$', w) or w == '--create' for w in cw[1:bundle[0] + 1])
                if creating and bundle[0] + 1 < len(cw):
                    found.append(cw[bundle[0] + 1])
            elif cmd.lower() in ('csc', 'csc.exe'):
                # csc /out:FILE (or -out:FILE) writes the compiled program FILE.
                found += [w.split(':', 1)[1] for w in cw[1:] if re.match(r'^[/-]out:.+', w)]
            elif cmd == 'openssl':
                # openssl genrsa -out FILE / req -out FILE / rsa -out FILE writes FILE.
                found += [cw[i + 2] for i, w in enumerate(cw[1:]) if w in ('-out', '-keyout') and i + 2 < len(cw)]
            elif cmd in ('tee', 'mkdir'):
                if cmd == 'mkdir':
                    made.update(range(len(found), len(found) + len(args)))
                found += args
            elif cmd == 'remote-bridge' and args[:1] == ['get'] and len(args) >= 2 and ':' in args[1]:
                # remote-bridge get PEER:FILE [DIR] saves FILE in DIR (default ~/.remote-bridge/received/PEER/).
                peer, name = args[1].split(':', 1)
                found.append(os.path.join(args[2] if len(args) > 2 and not args[2].isdigit() else os.path.expanduser('~/.remote-bridge/received/' + peer),
                                          os.path.basename(name)))
            elif cmd == 'ffmpeg' and len(cw) > 2 and '-i' in cw[1:] and not cw[-1].startswith('-') and cw[-2] != '-i' and os.path.splitext(cw[-1])[1]:
                # ffmpeg ... -i IN [options] OUT writes OUT, the last argument (an option value has no extension).
                found.append(cw[-1])
            elif cmd == 'sed' and '-i' in cw[1:] and args:
                # Every file after the script; a script given with -e/-f is not a file.
                rest = [w for i, w in enumerate(cw[1:]) if not w.startswith('-') and (i == 0 or cw[i] not in ('-e', '-f'))]
                # `for O in a b; do sed -i ... $O; done`: one file per word of the loop.
                found += [v for w in (rest if {'-e', '-f'} & set(cw[1:]) else rest[1:]) for v in each_value(w, loops)]
            elif cmd in ('cp', 'mv', 'rsync', 'ln') and len(args) >= 2 and not dry_run(cw):
                if cmd == 'mv' and any(c in a for a in args[:-1] for c in '*?['):
                    # mv DIR/* DST: the sources are gone, so DST's files named by the pattern are what moved.
                    dst_dir = resolve(args[-1], here)
                    for a in args[:-1]:
                        if os.path.isdir(dst_dir) and any(c in a for c in '*?['):
                            found += [os.path.join(dst_dir, f) for f in sorted(os.listdir(dst_dir))
                                      if fnmatch.fnmatch(f, os.path.basename(a))]
                # `for f in a b; do cp $S/$f $f; done`: one copy per word of the loop.
                used = sorted({n for a in args for n in re.findall(r'\$\{?(\w+)\}?', a) if n in loops})
                rounds = [args] if not used else [[expand(a, {used[0]: v}) for a in args] for v in loops[used[0]]]
                for round_args in rounds:
                    plain = [a for a in round_args[:-1] if not (cmd == 'mv' and any(c in a for c in '*?['))]
                    for _, dst in (copy_targets(cmd, plain + round_args[-1:], here) if plain else []):
                        found.append(dst)
                        if cmd != 'ln':
                            copied.append(dst)
            elif cmd.startswith('python') and '-' in cw[1:] and re.search(WRITE_CALL, command):
                found += [v for a in args for v in each_value(a, loops) if os.path.isfile(resolve(v, here))]
        # Relative paths are read from the folder this part ran in.
        found[found_at:] = [resolve(p, here) if p else p for p in found[found_at:]]
    found += [n for n in named if os.path.dirname(n) in rooms and n not in found]
    paths = []
    for i, p in enumerate(found):
        if not p or '$' in p or '`' in p or '*' in p or p.startswith('/dev/'):
            continue
        full = resolve(p, cwd)
        if i in made and mkdirs is not None:
            mkdirs.append(full)
            continue
        paths.append(full)
        # A folder the agent copied in whole is its own, everything inside included.
        if p in copied and os.path.isdir(full):
            for root, dirs, files in os.walk(full):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
                paths += [os.path.join(root, n) for n in dirs + files]
                if len(paths) > 5000:
                    break
    return paths


SNIPPET_MAX = 20000   # characters kept per written text
SNIPPETS_PER_FILE = 400


def heredoc_writes(command, cwd):
    """(path, text) for `cat > FILE <<EOF ... EOF` and `tee FILE <<EOF` in a shell command."""
    env = shell_env(command)
    out = []
    pattern = r'(cat\s*>>?|tee\s+(?:-a\s+)?)\s*("[^"]+"|\'[^\']+\'|[^\s<>]+)\s*<<-?\s*([\'"]?)(\w+)[\'"]?[^\n]*\n(?:(.*?)\n)??\4(?:\n|$)'
    for m in re.finditer(pattern, command, re.S):
        path = expand(m.group(2).strip('"\''), env)
        if '$' in path:
            continue
        path = os.path.normpath(os.path.join(cwd, path.replace('~/', os.path.expanduser('~') + '/')))
        body = m.group(5) or ''   # an empty heredoc has no body line
        if not m.group(3):
            # Unquoted delimiter: the shell drops the backslash in \` \$ \\ before writing.
            body = re.sub(r'\\([`$\\])', r'\1', body)
        out.append((path, body))
        if m.group(1).replace(' ', '') == 'cat>':
            out.append((path, CREATED))
    return out


def sed_writes(command, cwd):
    """(path, text) for the replacement text of `sed -i 's/old/new/' FILE`."""
    env = shell_env(command)
    out, loops = [], loop_values(command)
    for segment, here in segments_at(command, cwd):
        expanded = expand(segment, env)
        try:
            words = shlex.split(expanded)
        except ValueError:
            continue
        if not words or os.path.basename(words[0]) != 'sed' or '-i' not in words:
            continue
        args = [w for w in words[1:] if not w.startswith('-')]
        if len(args) < 2:
            continue
        # One script can hold several `;`-separated substitutions, and every file after it
        # gets all of them.
        for pattern, replacement in sed_substitutions(args[0]):
            if not replacement.strip():
                continue
            # A replacement often repeats the matched text around the new text: keep only
            # the lines that are not the pattern itself.
            matched = re.sub(r'\\(.)', r'\1', pattern).strip('^$')
            # sed's own escapes (\. \/ \&) are gone from what lands in the file.
            text = re.sub(r'\\(.)', lambda e: '\n' if e.group(1) == 'n' else e.group(1), replacement)
            new = [l for l in text.split('\n') if l != matched]
            for path in [v for w in args[1:] for v in each_value(w, loops)]:
                out.append((resolve(os.path.expanduser(path), here), '\n'.join(new)))
    return out


def sed_substitutions(script):
    """(pattern, replacement) of each `s` command in a sed script like `s/a/b/; s/c/d/g`."""
    out = []
    i = 0
    while True:
        while i < len(script) and script[i] in ' \t\n;':
            i += 1
        if i + 1 >= len(script) or script[i] != 's':
            return out
        delim = script[i + 1]
        fields, field, i = [], '', i + 2
        while i < len(script) and len(fields) < 2:
            c = script[i]
            if c == '\\' and i + 1 < len(script):
                field += script[i:i + 2]
                i += 2
                continue
            if c == delim:
                fields.append(field)
                field = ''
            else:
                field += c
            i += 1
        if len(fields) < 2:
            return out
        out.append((fields[0], fields[1]))
        # Skip the flags (g, p, 2, ...) up to the next command.
        while i < len(script) and script[i] not in ';\n':
            i += 1


# Marks for the editor where no text was typed: WHOLE = the tool wrote the whole file
# for the agent, KEY + word = lines that contain the word.
WHOLE = '\u0001*'
KEY = '\u0001'
# A script rewrote the file whole (json.dump): the whole file is the agent's when the
# agent created the file, else nothing can be said about its lines.
REWRITTEN = '\u0002*'
CREATED = '\u0002+'
# A script wrote the file back with part of its text cut off (open(p, 'w').write(s[:i])): no line is new.
REMOVED = '\u0002-'


def plugin_writes(words):
    # `claude plugin install|uninstall|enable|disable|update|marketplace add|remove` change
    # the plugin files; validate, list and the rest only read them.
    rest = [w for w in words[2:] if not w.startswith('-')]
    if not rest:
        return False
    if rest[0] == 'marketplace':
        return len(rest) > 1 and rest[1] in ('add', 'remove', 'update')
    return rest[0] in ('install', 'uninstall', 'enable', 'disable', 'update')


def tool_marks(command):
    """(path, mark) for files a known command writes on the agent's behalf."""
    out = []
    for segment in segments(strip_heredocs(command)):
        try:
            words = shlex.split(segment)
        except ValueError:
            continue
        while words and re.match(r'^[A-Za-z_]\w*=', words[0]):
            words = words[1:]
        if len(words) < 2:
            continue
        cmd = os.path.basename(words[0])
        if cmd == 'claude' and words[1] == 'plugin' and plugin_writes(words):
            # Lines naming what was installed or added: pinned-buddy@pinned-buddy -> both parts.
            keys = set()
            for w in words[2:]:
                if w.startswith('-') or any(c in w for c in '$<>&') or w in (
                        'install', 'uninstall', 'enable', 'disable', 'update', 'marketplace', 'add', 'remove', 'user', 'project'):
                    continue
                keys.add(w.rstrip('/'))
                keys.update(part for part in w.split('@') if len(part) >= 4)
                if '/' in w:
                    keys.add(os.path.basename(w.rstrip('/')))
            for path in TOOL_WRITES[('claude', 'plugin')]:
                out += [(path, KEY + k) for k in keys if len(k) >= 4]
    return out


# A file name: a dot and an extension that starts with a letter, so 0.2.3 is not one.
PATH_SHAPED = r'[\w./-]+\.[A-Za-z]\w{0,4}'


class ReplaceTexts(ast.NodeVisitor):
    # Walks a script in order, so a name reused for several replacements resolves to the
    # value it had at each call. Each new text goes to the file the script was on at that
    # point: the last path-shaped string it named (p = 'README.md', edit('README.md', ...)),
    # or every file of a `for p in ('a.md', 'b.md')` loop; None when it named none.
    def collect(self, tree, json_out=False):
        # json_out: the script saves JSON, so values it puts into a dict or list are new lines.
        self.names, self.new, self.files, self.json_out = {}, [], [None], json_out
        self.json_file = None  # the last .json path named: where values added to a dict go
        self.lists, self.iters = {}, {}
        self.assigns = {t.id: n.value for n in ast.walk(tree) if isinstance(n, ast.Assign)
                        for t in n.targets if isinstance(t, ast.Name)}
        self.handles, self.path_names, self.opened_paths = {}, {}, set()
        # Names the script opens for writing, open(p, 'w'): p = 'bin/tool' (no extension) names the file.
        self.write_names = {c.args[0].id for c in ast.walk(tree) if isinstance(c, ast.Call)
                            and getattr(c.func, 'id', None) == 'open' and len(c.args) >= 2
                            and isinstance(c.args[0], ast.Name) and isinstance(c.args[1], ast.Constant)
                            and set(str(c.args[1].value)) & set('wa+x')}
        # Helper functions that replace with one of their parameters: def edit(p, a, b):
        # ... s.replace(a, b) -> edit's third argument is new text.
        self.helpers, self.pair_helpers = {}, {}
        # re.sub(pattern, fn, s) with a function defined here: what fn returns is new text.
        self.funcs = {fn.name: fn for fn in ast.walk(tree) if isinstance(fn, ast.FunctionDef)}
        for fn in ast.walk(tree):
            if isinstance(fn, ast.FunctionDef):
                params = [a.arg for a in fn.args.args]
                for call in ast.walk(fn):
                    if (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                            and call.func.attr == 'replace' and len(call.args) >= 2
                            and isinstance(call.args[1], ast.Name) and call.args[1].id in params):
                        self.helpers[fn.name] = params.index(call.args[1].id)
                # def ed(f, pairs): for a, b in pairs: s = s.replace(a, b) -> ed('x.py', [(old, new), ...]).
                for loop in ast.walk(fn):
                    if (isinstance(loop, ast.For) and isinstance(loop.iter, ast.Name) and loop.iter.id in params
                            and isinstance(loop.target, ast.Tuple) and len(loop.target.elts) >= 2  # for a, b, *n in pairs
                            and any(isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                                    and c.func.attr == 'replace' for c in ast.walk(loop))):
                        self.pair_helpers[fn.name] = params.index(loop.iter.id)
        self.visit(tree)
        return self.new

    def add(self, text):
        self.new += [(f, text) for f in self.files]

    def visit_Constant(self, node):
        if isinstance(node.value, str) and re.fullmatch(PATH_SHAPED, node.value):
            self.files = [node.value]
            if self.json_out and node.value.endswith('.json'):
                self.json_file = [node.value]

    def visit_Dict(self, node):
        # A dict key without a slash is a setting name ('window.title'), not a file: the script is
        # not "on" it. Values and keys with a slash are visited as usual.
        for k, v in zip(node.keys, node.values):
            if k is not None and not (isinstance(k, ast.Constant) and isinstance(k.value, str) and '/' not in k.value):
                self.visit(k)
            self.visit(v)

    def visit_With(self, node):
        # Resolve each open where it occurs, before later assignments or handle reuse.
        previous = self.handles.copy()
        try:
            for item in node.items:
                self.visit(item.context_expr)
                call = item.context_expr
                if not (isinstance(item.optional_vars, ast.Name) and isinstance(call, ast.Call)):
                    continue
                if getattr(call.func, 'id', None) == 'open' and call.args:
                    expr = call.args[0]
                elif isinstance(call.func, ast.Attribute) and call.func.attr == 'open':
                    expr = call.func.value
                else:
                    continue
                paths = path_values(None, self.path_names)(expr)
                self.handles[item.optional_vars.id] = paths
                self.opened_paths.update(paths)
            for stmt in node.body:
                self.visit(stmt)
        finally:
            self.handles = previous

    def visit_For(self, node):
        # The list may be named first: rep = [('old', 'new'), ...]; for a, b in rep.
        elts = getattr(node.iter, 'elts', None) or self.lists.get(getattr(node.iter, 'id', None), [])
        # for a, b in [('old', 'new'), ...]: the body runs once per pair, names bound.
        if isinstance(node.target, ast.Tuple) and elts and all(isinstance(e, ast.Tuple) for e in elts):
            names = [getattr(t, 'id', None) for t in node.target.elts]
            for e in elts:
                for name, value in zip(names, e.elts):
                    if name and isinstance(value, ast.Constant) and isinstance(value.value, str):
                        self.names[name] = value.value
                for stmt in node.body:
                    self.visit(stmt)
            return
        paths = [e.value for e in elts
                 if isinstance(e, ast.Constant) and isinstance(e.value, str) and re.fullmatch(PATH_SHAPED, e.value)]
        if not paths:
            return self.generic_visit(node)
        for stmt in node.body:
            self.files = paths
            self.visit(stmt)

    def visit_FunctionDef(self, node):
        # A helper's body runs where it is called, not where it is defined.
        pass

    def visit_Assign(self, node):
        before = self.files
        self.generic_visit(node)
        # m['vscode'] = {... 'README.md' ...} before json.dumps: path-shaped values are data, the
        # script is still on the JSON file.
        if self.json_out and any(isinstance(t, ast.Subscript) for t in node.targets):
            self.files = self.json_file or before
        if (isinstance(node.value, ast.Constant) and isinstance(node.value.value, str) and '/' in node.value.value
                and any(isinstance(t, ast.Name) and t.id in self.write_names for t in node.targets)):
            self.files = [node.value.value]
            self.opened_paths.add(node.value.value)  # every file the name was set to, not only the last
        for target in node.targets:
            if isinstance(target, ast.Name):
                self.path_names[target.id] = node.value
        # d['version'] = '0.2.3' before json.dump: the lines holding the new values.
        if self.json_out and any(isinstance(t, ast.Subscript) for t in node.targets):
            self.mark_values(node.value)
            # h['timeout'] = 3: a short number is still the new value (mark_values skips 1 char).
            if isinstance(node.value, ast.Constant) and not isinstance(node.value.value, (str, type(None))):
                self.add('\u0001' + str(node.value.value))
        # lines[i] = 'new line'; '\n'.join(lines) written back: the line put in is new text.
        elif any(isinstance(t, ast.Subscript) for t in node.targets):
            text = self.text_of(node.value)
            if isinstance(text, str) and len(text.strip()) >= 8:
                self.add(text)
        if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    self.names[target.id] = node.value.value
        # new = open('/abs/note.md').read().rstrip().split('\n\n')[-1]: that part of the file,
        # read now, is the text a later splice puts into the file the script writes.
        elif isinstance(text := self.file_text(node.value), str):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    self.names[target.id] = text
        # page = f'''<h1>{x}</h1>...'''; open('page.html', 'w').write(page): the f-string's fixed parts.
        elif isinstance(node.value, ast.JoinedStr):
            text = self.text_of(node.value)
            # svg = f'<svg width="{w}" ...>{rects}</svg>' written as one line: no recorded line
            # equals the text, so the longest fixed part, as a word mark, is what the file holds.
            consts = [v.value for v in node.value.values if isinstance(v, ast.Constant) and isinstance(v.value, str)]
            if (any(isinstance(v, ast.FormattedValue) for v in node.value.values)
                    and not any('\n' in c for c in consts) and consts and len(max(consts, key=len).strip()) >= 8):
                text = '\u0001' + max(consts, key=len).strip()
            for target in node.targets:
                if isinstance(target, ast.Name) and text.strip():
                    self.names[target.id] = text
        # p = p[:i] + 'new text': the name now holds the new text; the old part is not it.
        elif isinstance(node.value, ast.BinOp) and isinstance(node.value.op, ast.Add):
            parts = [self.text_of(side) for side in (node.value.left, node.value.right)]
            text = ''.join(t for t in parts if isinstance(t, str))
            if len(text.strip()) >= 8:
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        self.names[target.id] = text
        if isinstance(node.value, (ast.List, ast.Tuple)):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    self.lists[target.id] = node.value.elts
        # it = iter([b1, b2]); re.sub(pat, lambda m: next(it), s): the iterator hands out these texts.
        v = node.value
        if (isinstance(v, ast.Call) and getattr(v.func, 'id', None) == 'iter' and len(v.args) == 1
                and isinstance(v.args[0], (ast.List, ast.Tuple))):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    self.iters[target.id] = v.args[0].elts

    def visit_Compare(self, node):
        # x['command'] not in ('agentFiles.pick', ...): names compared are data, not the file the script is on.
        files = self.files
        self.generic_visit(node)
        self.files = files

    def visit_BinOp(self, node):
        # s[:a] + new + s[b:]: a string spliced into the file's text is new text too.
        self.generic_visit(node)
        if isinstance(node.op, ast.Add):
            for side in (node.left, node.right):
                text = self.text_of(side)  # also body.lstrip('\n'): a stripped literal or name
                if isinstance(text, str) and len(text.strip()) >= 8:
                    self.add(text)

    def visit_AugAssign(self, node):
        # s += '''...''': text appended to the file's text.
        files = self.files
        self.generic_visit(node)
        if self.json_out and isinstance(node.target, ast.Subscript) and isinstance(node.value, (ast.List, ast.Tuple)):
            # d['commands'] += [{...}] before json.dump: the values added.
            self.files = files
            self.mark_values(node.value)
        elif isinstance(node.op, ast.Add):
            text = node.value.value if isinstance(node.value, ast.Constant) else self.names.get(getattr(node.value, 'id', None))
            if isinstance(text, str) and len(text.strip()) >= 8:
                self.add(text)

    def mark_values(self, node):
        # Values only: keys such as "command" repeat on many lines the script did not add.
        keys = {id(k) for d in ast.walk(node) if isinstance(d, ast.Dict) for k in d.keys}
        for v in ast.walk(node):
            if (isinstance(v, ast.Constant) and id(v) not in keys and not isinstance(v.value, bool)
                    and len(str(v.value)) >= 2):
                self.add('\u0001' + str(v.value))
            elif isinstance(v, ast.Name) and id(v) not in keys and isinstance(self.names.get(v.id), str) \
                    and len(self.names[v.id]) >= 2:
                # append({"src": s}) with s = '/path/x.js' set earlier: the value is s's text.
                self.add('\u0001' + self.names[v.id])

    def visit_Call(self, node):
        files = self.files
        func = node.func
        fname = func.attr if isinstance(func, ast.Attribute) else getattr(func, 'id', '')
        moves = isinstance(func, ast.Attribute) and getattr(func.value, 'id', None) in ('os', 'shutil')
        if fname == 'replace' and isinstance(func, ast.Attribute) and not moves:
            # s.replace('old.png', 'new.png'): the arguments are text, the script is not on a file they name.
            self.visit(func)
            keep = self.files
            for a in node.args + [k.value for k in node.keywords]:
                self.visit(a)
            self.files = keep
        elif (fname == 'open' and isinstance(func, ast.Name)) or moves:
            # open(p + '.tmp', 'w'): a path being built is not text put into a file.
            mark, json_file = len(self.new), self.json_file
            self.generic_visit(node)
            del self.new[mark:]
            if moves:  # shutil.copy2(F, '/tmp/F.before.json'): the backup is not the file the script saves
                self.json_file = json_file
        else:
            self.generic_visit(node)
        # d['list'].append({...}) before json.dump: the values added. A path-shaped value in
        # them ("id": "agentFiles.flash") is data, not the file the script is on.
        if self.json_out and isinstance(func, ast.Attribute) and fname in ('append', 'extend', 'insert', 'update'):
            self.files = self.json_file or files
            for arg in node.args:
                self.mark_values(arg)
                # d.update(new) with new = {"k": False}: the keys are new settings, and their
                # values (booleans, one character) may be too short to mark.
                d = self.assigns.get(arg.id) if isinstance(arg, ast.Name) else arg
                if fname == 'update' and isinstance(d, ast.Dict):
                    for k in d.keys:
                        if isinstance(k, ast.Constant) and isinstance(k.value, str) and len(k.value) >= 2:
                            self.add('\u0001' + k.value)
        # d['keys'].remove('x') / d.pop('x') before json.dump: a key taken out, no new text.
        elif self.json_out and isinstance(func, ast.Attribute) and fname in ('remove', 'pop'):
            self.add(REMOVED)
        # lines = s.splitlines(True); lines.insert(i, 'new line\n'); writelines(lines):
        # a string put into the file's list of lines is new text.
        # sys.path.insert(0, 'plugin/strip') adds an import folder, not text.
        elif (isinstance(func, ast.Attribute) and fname in ('append', 'insert') and node.args
                and ast.unparse(func.value) != 'sys.path'):
            text = self.text_of(node.args[-1])
            if isinstance(text, str) and len(text.strip()) >= 8:
                self.add(text)
        # open('page.css', 'a').write('''...'''): a literal written straight into the file.
        elif (fname in ('write', 'writelines') and isinstance(func, ast.Attribute) and node.args
                and ((isinstance(func.value, ast.Call) and getattr(func.value.func, 'id', None) == 'open')
                     or getattr(func.value, 'id', None) in self.handles)):
            text = self.text_of(node.args[0])
            # write(f'window.V = {n};\n'): the file's line has the value in it, so no recorded
            # line equals the text. The longest fixed part, as a word mark, is what the file holds.
            if isinstance(node.args[0], ast.JoinedStr) and any(isinstance(v, ast.FormattedValue) for v in node.args[0].values):
                parts = [v.value.strip() for v in node.args[0].values if isinstance(v, ast.Constant) and isinstance(v.value, str)]
                text = '\u0001' + max(parts, key=len) if parts and len(max(parts, key=len)) >= 8 else text
            if isinstance(text, str) and len(text.strip()) >= 8:
                handle = self.handles.get(getattr(func.value, 'id', None))
                keep = self.files
                self.files = handle if handle else keep
                self.add(text)
                self.files = keep
            elif text is None and any(isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Slice)
                                      for n in ast.walk(node.args[0])):
                self.add(REMOVED)
            elif text is None and self.only_filtered(node.args[0]):
                # keep = [l for l in lines if cond]; writelines(keep): lines dropped, none added.
                self.add(REMOVED)
            elif text is None and self.only_slices(node.args[0], tree_assigns=self.assigns):
                # s = s[:i] + s[j:]; open(p, 'w').write(s): only pieces of the old text, a cut.
                self.add(REMOVED)
        # Path('/abs/out.ps1').write_text(p) / write_bytes(Path('/abs/src').read_bytes()): the text
        # goes to the file the Path names, not to the last path-shaped string the script saw.
        if (fname in ('write_text', 'write_bytes') and isinstance(func, ast.Attribute) and node.args
                and isinstance(func.value, ast.Call) and getattr(func.value.func, 'id', None) == 'Path'
                and len(func.value.args) == 1 and isinstance(func.value.args[0], ast.Constant)
                and isinstance(func.value.args[0].value, str)):
            text = self.text_of(node.args[0])
            if not isinstance(text, str):
                text = self.file_text(node.args[0])
            if isinstance(text, str) and len(text.strip()) >= 8:
                self.files = [func.value.args[0].value]
                self.add(text)
                self.files = files
        if fname in self.pair_helpers and len(node.args) > self.pair_helpers[fname]:
            first = node.args[0]
            for row in getattr(node.args[self.pair_helpers[fname]], 'elts', []):
                # ["" or (old, new)] / [x and (old, new)]: the pair is the last operand.
                while isinstance(row, ast.BoolOp) and row.values:
                    row = row.values[-1]
                if isinstance(row, (ast.Tuple, ast.List)) and len(row.elts) >= 2:
                    text = self.text_of(row.elts[1])
                    if isinstance(text, str) and text.strip():
                        if isinstance(first, ast.Constant) and isinstance(first.value, str):
                            self.files = [first.value]
                        self.add(text)
            self.files = files
        base = getattr(getattr(func, 'value', None), 'id', None)
        # rx = re.compile(...); rx.subn(fn, s) substitutes like re.subn(pat, fn, s).
        compiled = isinstance(self.assigns.get(base), ast.Call) and getattr(self.assigns[base].func, 'attr', None) == 'compile'
        is_re_sub = fname in ('sub', 'subn') and (base == 're' or compiled)
        if is_re_sub and compiled and len(node.args) >= 1:
            # rx.subn(lambda m: m.group(1) + '/' + M[m.group(2)], s): every value of the dict M
            # the lambda looks up is new text in the file.
            for sub in ast.walk(node.args[0]):
                table = self.assigns.get(sub.value.id) if isinstance(sub, ast.Subscript) and isinstance(sub.value, ast.Name) else None
                if isinstance(table, ast.Dict):
                    for v in table.values:
                        if isinstance(v, ast.Constant) and isinstance(v.value, str) and len(v.value.strip()) >= 4:
                            self.add('\u0001' + v.value.strip())
        at = self.helpers[fname] if fname in self.helpers else 1 if fname in ('replace', 'rep') or is_re_sub else None
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Constant) and isinstance(func.value.value, str):
            at = None  # '''template'''.replace('YPOS', '5') fills a template, it edits no file
        if moves or compiled:  # os.replace(tmp, path) swaps files, it replaces no text; a compiled pattern's replacement is handled above
            at = None
        if at is not None and len(node.args) > at:
            text = self.text_of(node.args[at])
            # re.sub(pat, '.kz-' + n, s): a name joined to a short fixed part is worked out when the
            # script runs, so the lines are marked by that fixed part, as a word.
            arg = node.args[at]
            if is_re_sub and isinstance(arg, ast.BinOp) and isinstance(arg.op, ast.Add):
                fixed = max((side.value.strip() for side in (arg.left, arg.right)
                             if isinstance(side, ast.Constant) and isinstance(side.value, str)), key=len, default='')
                if 3 <= len(fixed) < 8:
                    self.add('\u0001' + fixed)
            if isinstance(text, str) and text.strip():
                self.add(text)
                # s.replace(a, f'    background: {corners}; x }}'): a value worked out when the
                # script runs sits inside the line, so the line is marked by its longest fixed part.
                if isinstance(node.args[at], ast.JoinedStr) and any(isinstance(v, ast.FormattedValue) for v in node.args[at].values):
                    fixed = max((v.value.strip() for v in node.args[at].values if isinstance(v, ast.Constant)), key=len, default='')
                    if len(fixed) >= 8:
                        self.add('\u0001' + fixed)
                # re.sub(pat, r'\1 "scope": "machine",', s): a group put back is old text, so the
                # line is marked by the longest fixed part around the groups.
                if is_re_sub and re.search(r'\\(?:\d|g<)', text):
                    fixed = max(re.split(r'\\(?:\d+|g<\w+>)', text), key=lambda t: len(t.strip()))
                    if len(fixed.strip()) >= 4:
                        self.add('\u0001' + fixed.strip())
                # re.sub(r'\bshown\b', 'talking', s): a renamed word under 8 characters is no line
                # of its own, so it is marked as a word, like a short number in JSON.
                if 3 <= len(text.strip()) < 8 and re.search(r'\w', text) and not text.isspace():
                    self.add('\u0001' + text.strip())
                # s.replace('.then(...); // DEBUG', ';'): one or two characters put where a statement
                # was, no line of their own, so it is a cut like replace(x, '').
                elif len(text.strip()) < 3 and not re.search(r'\w', text):
                    self.add(REMOVED)
            elif isinstance(text, str) and (fname in ('replace', 'rep') or fname in self.helpers or is_re_sub):
                # s.replace('<<<<<<< HEAD\n', '') or re.sub(pat, '', s): text taken out, no new line.
                self.add(REMOVED)
            elif fname == 'replace' and (key := self.looked_up_key(node.args[0])):
                # t.replace(json.loads(t)['checksums']['vs/main.css'], digest): the new value is
                # worked out when the script runs, so the line is marked by the key it sits under.
                self.add(KEY + key)

    def looked_up_key(self, node, depth=0):
        # The string key a value was read by: d['a']['vs/main.css'], cs[key], or a name set to one.
        if isinstance(node, ast.Name) and depth < 4:
            return self.looked_up_key(self.assigns.get(node.id), depth + 1)
        if not isinstance(node, ast.Subscript):
            return None
        key = self.names.get(node.slice.id) if isinstance(node.slice, ast.Name) else getattr(node.slice, 'value', None)
        return key if isinstance(key, str) and len(key) >= 4 else None

    def only_filtered(self, node):
        # A name last assigned [x for x in old if cond] (or ''.join of it) holds old lines only.
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'join' and node.args:
            node = node.args[0]
        if isinstance(node, ast.Name):
            node = self.assigns.get(node.id)
        return (isinstance(node, (ast.ListComp, ast.GeneratorExp)) and len(node.generators) == 1
                and node.generators[0].ifs and isinstance(node.elt, ast.Name)
                and isinstance(node.generators[0].target, ast.Name) and node.elt.id == node.generators[0].target.id)

    def only_slices(self, node, tree_assigns):
        # A name last assigned a sum of slices (s[:i] + s[j:]) holds old text only.
        if isinstance(node, ast.Name):
            node = tree_assigns.get(node.id)
        def pure(n):
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
                return pure(n.left) and pure(n.right)
            return isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Slice)
        return node is not None and pure(node)

    def file_text(self, node):
        # open('/abs/file').read() followed by str methods with literal arguments (strip,
        # rstrip, split, splitlines) and literal indexes; None when it is anything else or
        # the file is gone.
        if isinstance(node, ast.Subscript):
            base = self.file_text(node.value)
            try:
                index = ast.literal_eval(node.slice)  # -1 is a UnaryOp, not a Constant
            except ValueError:
                return None
            if isinstance(base, list) and isinstance(index, int) and -len(base) <= index < len(base):
                return base[index]
            return None
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)) or node.keywords:
            return None
        if node.func.attr in ('read_text', 'read_bytes') and not node.args:
            # Path('/abs/file').read_text(): the same as open('/abs/file').read().
            op = node.func.value
            if (isinstance(op, ast.Call) and getattr(op.func, 'id', None) == 'Path' and len(op.args) == 1
                    and isinstance(op.args[0], ast.Constant) and isinstance(op.args[0].value, str)):
                return self.file_text(ast.Call(
                    func=ast.Attribute(value=ast.Call(func=ast.Name(id='open'), args=[op.args[0]], keywords=[]),
                                       attr='read'), args=[], keywords=[]))
            return None
        if node.func.attr == 'read' and not node.args:
            op = node.func.value
            if (isinstance(op, ast.Call) and getattr(op.func, 'id', None) == 'open' and len(op.args) == 1
                    and isinstance(op.args[0], ast.Constant) and isinstance(op.args[0].value, str)
                    and os.path.isabs(op.args[0].value)):
                # A regular file up to 1 MB only: a FIFO or /dev path would block the run,
                # a big file cost memory. It is read as it is now, not as the script saw it.
                try:
                    info = os.stat(op.args[0].value)
                    if not stat.S_ISREG(info.st_mode) or info.st_size > FILE_TEXT_MAX:
                        return None
                    with open(op.args[0].value, 'rb') as f:
                        data = f.read(FILE_TEXT_MAX + 1)
                    return data.decode('utf-8', errors='replace') if len(data) <= FILE_TEXT_MAX else None
                except OSError:
                    return None
            return None
        if node.func.attr not in ('strip', 'rstrip', 'lstrip', 'split', 'splitlines'):
            return None
        if not all(isinstance(a, ast.Constant) for a in node.args):
            return None
        base = self.file_text(node.func.value)
        if not isinstance(base, str):
            return None
        try:
            return getattr(base, node.func.attr)(*[a.value for a in node.args])
        except (TypeError, ValueError, OverflowError):
            # A script may catch this itself. Reading its syntax must not stop the index.
            return None

    def text_of(self, arg):
        # A string, a name assigned one, or ' '.join(['a', b]) of those.
        if isinstance(arg, ast.Constant):
            return arg.value
        if isinstance(arg, ast.Lambda):
            # lambda m: next(it): the texts the iterator hands out.
            body = arg.body
            if (isinstance(body, ast.Call) and getattr(body.func, 'id', None) == 'next' and body.args
                    and isinstance(body.args[0], ast.Name) and body.args[0].id in self.iters):
                parts = [self.text_of(e) for e in self.iters[body.args[0].id]]
                return '\n'.join(p for p in parts if isinstance(p, str)) or None
            # lambda m: (A if c else GUARD if d else ...): a name set to a long text, picked by a
            # conditional, is the text the substitution puts in.
            if isinstance(body, ast.IfExp):
                names = [n.id for n in ast.walk(body) if isinstance(n, ast.Name) and isinstance(self.names.get(n.id), str)
                         and len(self.names[n.id].strip()) >= 8]
                return '\n'.join(dict.fromkeys(self.names[n] for n in names)) or None
            return None
        if isinstance(arg, ast.Name) and arg.id not in self.names and arg.id in self.funcs:
            # A replacement function: the text of what it returns.
            texts = [self.text_of(r.value) for r in ast.walk(self.funcs[arg.id])
                     if isinstance(r, ast.Return) and r.value is not None]
            texts = [t for t in texts if isinstance(t, str)]
            return '\n'.join(texts) if texts else None
        if (isinstance(arg, ast.Call) and isinstance(arg.func, ast.Attribute) and arg.func.attr == 'replace'
                and len(arg.args) == 2 and not arg.keywords
                and all(isinstance(x, ast.Constant) and isinstance(x.value, str) for x in arg.args)):
            # '''text YPOS'''.replace('YPOS', '5'): the text with the value put in.
            base = self.text_of(arg.func.value)
            return base.replace(arg.args[0].value, arg.args[1].value) if isinstance(base, str) else None
        if (isinstance(arg, ast.Call) and isinstance(arg.func, ast.Attribute)
                and arg.func.attr in ('strip', 'lstrip', 'rstrip') and not arg.keywords and len(arg.args) <= 1
                and all(isinstance(x, ast.Constant) and isinstance(x.value, str) for x in arg.args)):
            # body.lstrip('\n'): the text with its ends trimmed.
            base = self.text_of(arg.func.value)
            if isinstance(base, str):
                return getattr(base, arg.func.attr)(*[x.value for x in arg.args])
            return None
        if isinstance(arg, ast.Name):
            return self.names.get(arg.id)
        if isinstance(arg, ast.JoinedStr):
            # f'{head} under {x}\n\nFixed text.': its literal parts, one per line.
            return '\n'.join(v.value for v in arg.values if isinstance(v, ast.Constant))
        if (isinstance(arg, ast.Call) and isinstance(arg.func, ast.Attribute) and arg.func.attr == 'join'
                and isinstance(arg.func.value, ast.Constant) and isinstance(arg.func.value.value, str)
                and len(arg.args) == 1 and isinstance(arg.args[0], (ast.List, ast.Tuple))):
            parts = [self.text_of(e) for e in arg.args[0].elts]
            if all(isinstance(p, str) for p in parts):
                return arg.func.value.value.join(parts)
        return None


def python_writes(command, cwd):
    """(path, text) for an inline Python edit, `python3 - FILE <<EOF ... EOF`: the new text
    of each replace(old, new) or rep(old, new) call in the script, strings resolved through
    simple assignments. Only the new text counts, so lines the edit kept are not claimed.
    `cwd` is the folder the command starts in: each script runs where the `cd`s before it
    left it, as in `cd a && python3 - <<EOF ... EOF; cd .. && python3 - <<EOF ... EOF`."""
    out = []
    # The shell's own assignments only: a name the script sets (p = sys.argv[1]) is not a shell one.
    env, loops = shell_env(strip_heredocs(command)), loop_values(command)
    pattern = r'python3?\s+(?:-[IBsSEuO]+\s+)*-\s+([^<\n]*?)\s*<<-?\s*[\'"]?(\w+)[\'"]?[^\n]*\n(.*?)\n\2(?:\n|$)'
    start_cwd = cwd
    for m in re.finditer(pattern, command, re.S):
        for _, cwd in segments_at(command[:m.start()], start_cwd):
            pass
        try:
            # for E in a b; do python3 - "$E" <<EOF: the script runs on a, then on b.
            words = [v for w in shlex.split(m.group(1)) for v in each_value(expand(w, env), loops)]
            tree = ast.parse(m.group(3))
        except (ValueError, SyntaxError):
            continue
        # R = sys.argv[1]; open(os.path.join(R, 'a.json'), 'w'): the folder argument is the
        # base of the joined name, so the join is that full path, not a name under the cwd.
        argv_dirs = {}
        for a in ast.walk(tree):
            if (isinstance(a, ast.Assign) and len(a.targets) == 1 and isinstance(a.targets[0], ast.Name)
                    and isinstance(a.value, ast.Subscript) and ast.unparse(a.value.value) == 'sys.argv'
                    and isinstance(a.value.slice, ast.Constant) and isinstance(a.value.slice.value, int)
                    and 1 <= a.value.slice.value <= len(words) and '$' not in words[a.value.slice.value - 1]):
                argv_dirs[a.targets[0].id] = resolve(words[a.value.slice.value - 1], cwd)

        class JoinArgv(ast.NodeTransformer):
            def visit_Call(self, node):
                self.generic_visit(node)
                if (isinstance(node.func, ast.Attribute) and node.func.attr == 'join' and len(node.args) >= 2
                        and isinstance(node.args[0], ast.Name) and node.args[0].id in argv_dirs
                        and all(isinstance(x, ast.Constant) and isinstance(x.value, str) for x in node.args[1:])):
                    return ast.copy_location(ast.Constant(os.path.join(argv_dirs[node.args[0].id], *(x.value for x in node.args[1:]))), node)
                return node
        if argv_dirs:
            tree = ast.fix_missing_locations(JoinArgv().visit(tree))
        files = [resolve(w, cwd)
                 for w in words if not w.startswith('-') and '$' not in w]
        # A + 'product.json' with A = '/app/': the tail names /app/product.json, not a
        # product.json in the script's folder.
        # The strings joined are parts of a path, not text put into a file.
        values, joined, path_parts = path_values(tree), {}, set()
        for b in ast.walk(tree):
            if isinstance(b, ast.BinOp) and isinstance(b.op, ast.Add):
                full = values(b, at=b)
                if len(full) == 1 and os.path.isabs(os.path.expanduser(full[0])):
                    joined.update({c.value: os.path.expanduser(full[0]) for c in ast.walk(b) if isinstance(c, ast.Constant)
                                   and isinstance(c.value, str) and re.fullmatch(PATH_SHAPED, c.value)})
                    path_parts.update(v for side in (b.left, b.right) for v in values(side, at=b))
        # Files the script names itself, as in p = 'hooks/register.tsx'; open(p, 'w').
        # A file may be gone since (moved or copied away), so a path-shaped name counts too.
        settings = {id(k) for d in ast.walk(tree) if isinstance(d, ast.Dict) for k in d.keys
                    if isinstance(k, ast.Constant) and isinstance(k.value, str) and '/' not in k.value}
        # s.replace('old.png', 'new.png'): arguments of a replace are text, not files.
        texty = {id(a) for c in ast.walk(tree) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                 and c.func.attr == 'replace' and getattr(c.func.value, 'id', None) not in ('os', 'shutil')
                 for a in c.args}
        files += [os.path.normpath(os.path.join(cwd, joined.get(n.value, n.value))) for n in ast.walk(tree)
                  if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in settings
                  and id(n) not in texty
                  and re.fullmatch(PATH_SHAPED, n.value)]
        # A folder passed as an argument and joined to a literal tail, p = r + '/plugin/x.py' with
        # r = sys.argv[1]: the tail under that folder (the folder may hold spaces, so it is
        # expanded after the words are split).
        dirs = [resolve(w, cwd) for w in words if not w.startswith('-') and '$' not in w
                and os.path.isdir(resolve(w, cwd))]
        tails = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
                 and re.fullmatch(r'/[\w.-]+(?:/[\w.-]+)+', n.value)
                 and not os.path.exists(os.path.dirname(n.value))}
        files = [f for f in files if not (dirs and f in tails)]
        files += [os.path.normpath(d + n) for d in dirs for n in tails]
        # A name with no extension counts when the script opens it for writing: p = 'run'; open(p, 'w').
        files += python_opened(m.group(0), cwd)
        collector = ReplaceTexts()
        texts = [(named, t) for named, t in collector.collect(tree, json_out='json.dump' in m.group(3))
                 if t not in path_parts]
        files += [os.path.normpath(os.path.join(cwd, p)) for p in collector.opened_paths]
        files = sorted({f for f in files if not os.path.isdir(f)})
        # open(sys.argv[1]).read() with open(sys.argv[2], 'w'): an argument the script only
        # opens for reading is a source, not a file it wrote.
        def argv_opened(write):
            got = set()
            for c in ast.walk(tree):
                if (isinstance(c, ast.Call) and getattr(c.func, 'id', None) == 'open' and c.args
                        and isinstance(c.args[0], ast.Subscript) and ast.unparse(c.args[0].value) == 'sys.argv'
                        and isinstance(c.args[0].slice, ast.Constant) and isinstance(c.args[0].slice.value, int)
                        and 1 <= c.args[0].slice.value <= len(words)
                        and bool(len(c.args) >= 2 and isinstance(c.args[1], ast.Constant)
                                 and set(str(c.args[1].value)) & set('wa+x')) == write):
                    got.add(resolve(words[c.args[0].slice.value - 1], cwd))
            return got
        files = [f for f in files if f not in argv_opened(False) - argv_opened(True)]
        # A script that only reads files (no write call) edited nothing.
        if not files or not re.search(WRITE_CALL, m.group(3)):
            continue
        opened = set(python_opened(m.group(0), cwd))
        # Files the script opens by a literal name and only reads: open('SRC.md').read(), or
        # Path('SRC.md').read_text() / read_bytes().
        read_only = {os.path.normpath(os.path.join(cwd, c.args[0].value)) for c in ast.walk(tree)
                     if isinstance(c, ast.Call) and getattr(c.func, 'id', None) == 'open' and len(c.args) == 1
                     and isinstance(c.args[0], ast.Constant) and isinstance(c.args[0].value, str)}
        read_only |= {os.path.normpath(os.path.join(cwd, c.func.value.args[0].value)) for c in ast.walk(tree)
                      if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr in ('read_text', 'read_bytes')
                      and isinstance(c.func.value, ast.Call) and getattr(c.func.value.func, 'id', None) == 'Path'
                      and len(c.func.value.args) == 1 and isinstance(c.func.value.args[0], ast.Constant)
                      and isinstance(c.func.value.args[0].value, str)}
        # A read-only source keeps no text that the script also wrote to another file:
        # p = Path(SRC).read_text(); p = p[:i] + new; Path(DST).write_text(p) wrote DST only.
        at = lambda named: (os.path.normpath(os.path.join(cwd, joined.get(named, named))) if named else None)
        # The script's own tail, '/plugin/x.py' after r + ..., is the file under each folder argument.
        texts = [(n, t) for named, t in texts if not (dirs and t in tails) for n in
                 ([d + named for d in dirs] if dirs and named in tails and len(tails) == 1
                  else [None] if dirs and named in tails else [named])]
        elsewhere = {t for named, t in texts if at(named) not in read_only}
        texts = [(named, t) for named, t in texts if not (at(named) in read_only and t in elsewhere)]
        for named, text in texts:
            target = at(named)
            # Text built from a file the script only reads (s = open(SRC).read() ... open(DST, 'w'))
            # is what it wrote into the file it opens for writing.
            if target in read_only and target not in opened and any(f in opened for f in files):
                out += [(f, text) for f in opened if f in files]
            else:
                out += [(f, text) for f in files if target in (None, f)]
        # Files the script opens without a write mode: it read them, so they hold more than
        # what this script wrote.
        reads = {os.path.normpath(os.path.join(cwd, os.path.expanduser(v))) for c in ast.walk(tree)
                 if isinstance(c, ast.Call) and getattr(c.func, 'id', None) == 'open' and c.args
                 and not (len(c.args) >= 2 and isinstance(c.args[1], ast.Constant)
                          and set(str(c.args[1].value)) & set('wa+x'))
                 for v in values(c.args[0], at=c) if v}
        # s = open(F).read() ... s.replace(a, b) ... open(F, 'w').write(s): the file's whole text is
        # read back from the disk, not typed; only the replace() texts are new.
        def readback(f, t):
            try:
                return (f in reads and t not in (WHOLE, REWRITTEN) and len(t) > 200
                        and os.path.getsize(f) <= FILE_TEXT_MAX and t == open(f, encoding='utf-8', errors='replace').read())
            except OSError:
                return False
        out = [(f, t) for f, t in out if not readback(f, t)]
        # json.dump rewrites a JSON file whole; the script's other files only got their texts.
        # A JSON file the script never reads is written from new data: the whole file is its text.
        if 'json.dump' in m.group(3):
            out += [(f, REWRITTEN if f in reads else WHOLE) for f in files if f.endswith('.json')]
        # A file the script opens with 'w' and never reads, whose text was built from other
        # files (open('out.md', 'w').write('\n'.join(parts)), parts read in a loop): no typed
        # text to mark, the script wrote the whole file.
        got = {f for f, _ in out}
        out += [(f, WHOLE) for f in sorted(opened) if f in files and f not in got and f not in reads]
        # A file the script reads and rewrites with text a command it ran printed (subprocess
        # git diff output spliced into a patch): no typed text to mark, the script wrote it whole.
        got = {f for f, _ in out}
        if 'subprocess' in m.group(3):
            out += [(f, WHOLE) for f in sorted(opened) if f in files and f not in got]
        # A file the script reads and rewrites with text it got from the command line
        # (s = s[:-6] + sys.argv[1]): the argument words are the text it put in.
        got = {f for f, _ in out}
        if 'sys.argv' in m.group(3):
            out += [(f, w) for f in sorted(opened) if f in files and f not in got
                    for w in words if len(w.strip()) >= 8 and not w.startswith('-') and not re.fullmatch(PATH_SHAPED, w)]
    return out


def python_opened(command, cwd, text_only=False):
    """Files an inline Python script opens for writing, open(p, 'w') with p a string, a
    name assigned one, or strings joined (A + 'product.json' with A = '/app/', also through
    c = A + 'main.css'; open(c, 'wb')), whatever the script writes into them. text_only:
    not the ones opened in a binary mode, which get bytes and so no line to highlight."""
    out = []
    pattern = r'python3?\s+(?:-[IBsSEuO]+\s+)*-\s+[^<\n]*?\s*<<-?\s*[\'"]?(\w+)[\'"]?[^\n]*\n(.*?)\n\1(?:\n|$)'
    for m in re.finditer(pattern, command, re.S):
        try:
            tree = ast.parse(m.group(2))
        except SyntaxError:
            continue
        values = path_values(tree)
        # open(p + '.tmp', 'w') then os.replace(p + '.tmp', p): the file written is p.
        moved = {src: dst for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                 and n.func.attr in ('replace', 'rename') and getattr(n.func.value, 'id', None) == 'os' and len(n.args) == 2
                 for src in values(n.args[0], at=n) for dst in values(n.args[1], at=n)}
        for n in ast.walk(tree):
            if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'open'
                    and len(n.args) >= 2 and isinstance(n.args[1], ast.Constant)
                    and isinstance(n.args[1].value, str) and set(n.args[1].value) & set('wa')
                    and not (text_only and 'b' in n.args[1].value)):
                continue
            out += [resolve(os.path.expanduser(moved.get(path, path)), cwd) for path in values(n.args[0], at=n) if path]
    return out


def python_bytes_written(command, cwd):
    """Files an inline Python script writes with Path.write_bytes/write_text, such as
    (root / 'evidence' / f'{label}.png').write_bytes(...) with label a loop variable, or
    saves by name, image.save('/out/sheet.png') (PIL; a name with an extension, so
    image.save(buffer, 'PNG') is not one).
    Binary: no text to highlight, so these are credited as paths only."""
    out = []
    pattern = r'python3?\s+(?:-[IBsSEuO]+\s+)*-\s+[^<\n]*?\s*<<-?\s*[\'"]?(\w+)[\'"]?[^\n]*\n(.*?)\n\1(?:\n|$)'
    start_cwd = cwd
    for m in re.finditer(pattern, command, re.S):
        script_cwd = start_cwd
        for _, script_cwd in segments_at(command[:m.start()], start_cwd):
            pass
        try:
            tree = ast.parse(m.group(2))
        except SyntaxError:
            continue
        values = path_values(tree)
        functions = {fn.name: fn for fn in ast.walk(tree) if isinstance(fn, ast.FunctionDef)}
        owners = {child: fn for fn in functions.values() for child in ast.walk(fn)}
        for n in ast.walk(tree):
            if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                    and (n.func.attr in ('write_bytes', 'write_text') or n.func.attr == 'save' and n.args)):
                continue
            saved = n.func.attr == 'save'
            target = n.args[0] if saved else n.func.value
            # A helper's parameters take their values at each call, including loop rows.
            fn = owners.get(n)
            contexts = [(n, {})] if fn is None else [
                (call, {param.arg: arg for param, arg in zip(fn.args.args, call.args)})
                for call in ast.walk(tree) if isinstance(call, ast.Call)
                and getattr(call.func, 'id', None) == fn.name and call not in owners]
            for at, bindings in contexts:
                out += [resolve(os.path.expanduser(v), script_cwd)
                        for v in values(target, at=at, bindings=bindings, inside=n if fn else None)
                        if v and not (saved and ('$' in v or not os.path.splitext(v)[1]))]
    return out


def iter_elements(e):
    """The element expressions of a literal loop list: [a, b], (a, b), such lists joined with +,
    and [X + f for f in (a, b)] (one element per value, f replaced by it). None when not literal."""
    if isinstance(e, (ast.List, ast.Tuple)):
        return list(e.elts)
    if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Add):
        left, right = iter_elements(e.left), iter_elements(e.right)
        return left + right if left is not None and right is not None else None
    if isinstance(e, ast.ListComp) and len(e.generators) == 1 and not e.generators[0].ifs \
            and isinstance(e.generators[0].target, ast.Name):
        values = iter_elements(e.generators[0].iter)
        if values is None:
            return None
        name = e.generators[0].target.id

        class Fill(ast.NodeTransformer):
            def __init__(self, value):
                self.value = value

            def visit_Name(self, node):
                return self.value if node.id == name else node
        return [Fill(v).visit(copy.deepcopy(e.elt)) for v in values]
    return None


def path_values(tree, names=None):
    """Resolve literal Path expressions without executing the script. Loop bindings stay
    together per row and apply only within that loop's body, including repeated names."""
    names = {} if names is None else dict(names)
    parents, loops, assigned = {}, [], {}
    if tree is not None:
        for n in ast.walk(tree):
            for child in ast.iter_child_nodes(n):
                parents[child] = n
            if isinstance(n, ast.Assign):
                for target in n.targets:
                    if isinstance(target, ast.Name):
                        names[target.id] = n.value
                        assigned.setdefault(target.id, []).append(((n.end_lineno, n.end_col_offset), n.value))
            elif isinstance(n, ast.For) and iter_elements(n.iter) is not None:
                targets = n.target.elts if isinstance(n.target, ast.Tuple) else [n.target]
                rows = []
                for row in iter_elements(n.iter):
                    cells = row.elts if isinstance(n.target, ast.Tuple) and isinstance(row, ast.Tuple) else [row]
                    if len(cells) == len(targets):
                        rows.append({target.id: cell for target, cell in zip(targets, cells)
                                     if isinstance(target, ast.Name)})
                loops.append((n, rows))
        for values_of in assigned.values():
            values_of.sort(key=lambda a: a[0])

    def render(e, bound, depth=0):
        if depth > 8:
            return []
        if isinstance(e, ast.Constant):
            return [e.value] if isinstance(e.value, str) else []
        if isinstance(e, ast.Name):
            value = bound.get(e.id)
            if value is None:
                # p = 'a.txt'; open(p, 'w'); p = 'b.txt'; open(p, 'w'): the value set last before
                # this use (a name used in a function defined above its assignment: the last one).
                here = (getattr(e, 'lineno', 0), getattr(e, 'col_offset', 0))
                earlier = [v for end, v in assigned.get(e.id, []) if end <= here]
                value = earlier[-1] if earlier else names.get(e.id)
            return render(value, bound, depth + 1) if value is not None else []
        if isinstance(e, ast.Call) and getattr(e.func, 'id', None) == 'Path' and len(e.args) == 1:
            return render(e.args[0], bound, depth + 1)
        # p = os.path.expanduser('~/a/b.py'); open(p, 'w'): the home folder is the path's start.
        if (isinstance(e, ast.Call) and isinstance(e.func, ast.Attribute) and e.func.attr == 'expanduser'
                and len(e.args) == 1):
            return [os.path.expanduser(v) for v in render(e.args[0], bound, depth + 1)]
        if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Div):
            return [os.path.join(l, r) for l in render(e.left, bound, depth + 1)
                    for r in render(e.right, bound, depth + 1)]
        # A = '/app/'; open(A + 'product.json', 'w'): strings joined with +.
        if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Add):
            return [l + r for l in render(e.left, bound, depth + 1)
                    for r in render(e.right, bound, depth + 1)]
        if isinstance(e, ast.JoinedStr):
            outs = ['']
            for part in e.values:
                parts = [part.value] if isinstance(part, ast.Constant) else (
                    render(part.value, bound, depth + 1) if isinstance(part, ast.FormattedValue) else [])
                outs = [out + value for out in outs for value in parts]
            return outs
        return []

    def values(e, at=None, bindings=None, inside=None):
        bindings = bindings or {}
        referenced = set()

        def references(expr, depth=0):
            if depth > 8:
                return
            for n in ast.walk(expr):
                if isinstance(n, ast.Name) and n.id not in referenced:
                    referenced.add(n.id)
                    value = bindings.get(n.id, names.get(n.id))
                    if value is not None:
                        references(value, depth + 1)

        references(e)
        def enclosing(node):
            ancestors = set()
            while node is not None and not isinstance(node, ast.FunctionDef):
                ancestors.add(node)
                node = parents.get(node)
            return ancestors

        def loop_environments(environments, ancestors):
            for loop, rows in loops:
                if loop in ancestors and any(referenced.intersection(row) for row in rows):
                    environments = [dict(env, **row) for env in environments for row in rows]
            return environments

        environments = loop_environments([{}], enclosing(at))
        if inside is not None:
            # Arguments belong to the caller. Freeze them before entering the helper,
            # whose parameters may reuse the caller's loop-variable names.
            bound_environments = []
            for caller in environments:
                arguments = [dict(caller)]
                for param, expr in bindings.items():
                    if param not in referenced:
                        continue
                    arguments = [dict(env, **{param: ast.Constant(value=value)})
                                 for env in arguments for value in render(expr, caller)]
                bound_environments.extend(arguments)
            environments = loop_environments(bound_environments, enclosing(inside))
        return [value for env in environments for value in render(e, env)]
    return values


def written_texts(tool, args):
    # The text a file tool put into a file: an edit's new text, or a whole written file.
    if tool == 'Write':
        return [args.get('content', '')]
    if tool == 'Edit':
        return [args.get('new_string', '')]
    if tool == 'MultiEdit':
        return [e.get('new_string', '') for e in args.get('edits') or []]
    if tool == 'NotebookEdit':
        return [args.get('new_source', '')]
    return []


def command_cwd(command, cwd):
    # A command that starts with `cd <folder> &&` runs the rest there.
    m = re.match(r'\s*cd\s+("[^"]+"|\'[^\']+\'|[^\s;&]+)\s*&&', command)
    if not m:
        return cwd
    env = shell_env(command)
    target = expand(m.group(1).strip('"\''), env)
    target = os.path.expanduser(target)
    return cwd if '$' in target else os.path.normpath(os.path.join(cwd, target))


def copy_targets(cmd, args, cwd):
    # (source, destination) per source of cp/mv/rsync/ln SRC... DST. Into an existing
    # folder each source lands as DST/<its name>; `rsync a/ b` copies a's contents into b.
    dst = resolve(args[-1], cwd)
    pairs = []
    for src in args[:-1]:
        full = resolve(src, cwd)
        # Read after the command ran, so a folder at DST may be the source itself
        # (`mv a b`, `cp -r a b` with no b before): it went in only if DST/<name> is there,
        # or the source is a file cp copied.
        into = (os.path.isdir(dst) and not (cmd == 'rsync' and src.endswith('/'))
                and (os.path.lexists(os.path.join(dst, os.path.basename(full)))
                     or cmd != 'mv' and os.path.isfile(full)))
        pairs.append((full, os.path.join(dst, os.path.basename(full)) if into else dst))
    return pairs


def dry_run(words):
    # `rsync -n` / `--dry-run` only lists what it would copy.
    return os.path.basename(words[0]) == 'rsync' and any(
        w == '--dry-run' or (re.match(r'^-[A-Za-z]+$', w) and 'n' in w) for w in words[1:])


def copy_pairs(command, cwd):
    """(source, destination) folders of `cp -r` and `rsync` in a shell command."""
    out = []
    env = shell_env(command)
    for segment, here in segments_at(command, cwd):
        expanded = expand(segment, env)
        try:
            words = [b for w in shlex.split(expanded) for b in braces(w)]
        except ValueError:
            continue
        if words and os.path.basename(words[0]) == 'sed' and '>' in words:
            # sed 's/a/b/' SRC > DST: DST is SRC's text with a change.
            at = words.index('>')
            if 0 < at < len(words) - 1 and '$' not in words[at - 1] + words[at + 1]:
                src, dst = (os.path.normpath(os.path.join(here, os.path.expanduser(w))) for w in (words[at - 1], words[at + 1]))
                out.append((src, dst))
            continue
        if not words or os.path.basename(words[0]) not in ('cp', 'mv', 'rsync') or dry_run(words):
            continue
        # Redirections (2>/dev/null, >log) end the argument list. rsync keeps only the
        # last two words (option values such as `--exclude x` come earlier).
        words = words[:next((i for i, w in enumerate(words) if re.match(r'^\d*[<>]', w)), len(words))]
        args = [os.path.expanduser(w) for w in words[1:] if not w.startswith('-')]
        if os.path.basename(words[0]) == 'rsync':
            args = args[-2:]
        if len(args) >= 2 and not any('$' in a for a in args):
            out += copy_targets(os.path.basename(words[0]), args, here)
    return out


def program_paths(script, cache={}):
    """Absolute paths a script names in its own source: Python string constants and
    os.path.join / os.path.expanduser of them through simple assignments, or ~/... and
    $HOME/... words in a shell script. Read once per version of the script."""
    try:
        st = os.stat(script)
        if st.st_size > 500_000:
            return []
        key = (script, st.st_mtime)
        if key in cache:
            return cache[key]
        with open(script, encoding='utf-8', errors='replace') as f:
            source = f.read()
    except OSError:
        return []
    found = set()
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        tree = None
    if tree is not None:
        names = {}

        def value(n):
            if isinstance(n, ast.Constant) and isinstance(n.value, str):
                return n.value
            if isinstance(n, ast.Name):
                return names.get(n.id)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
                args = [value(a) for a in n.args]
                if None in args or not args:
                    return None
                if n.func.attr == 'expanduser':
                    return os.path.expanduser(args[0])
                if n.func.attr == 'join':
                    return os.path.join(*args)
            return None
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                v = value(node.value)
                if v is not None:
                    names[node.targets[0].id] = v
            v = value(node) if isinstance(node, (ast.Call, ast.Constant)) else None
            if v and v.startswith(('/', '~')):
                found.add(os.path.normpath(os.path.expanduser(v)))
    else:
        for m in re.finditer(r'(?:~|\$HOME|\$\{HOME\})(/[\w./-]+)', source):
            found.add(os.path.normpath(HOME + m.group(1)))
        # A node script's quoted absolute paths: writeFileSync('/mnt/c/.../page.html', ...).
        for m in re.finditer(r'''["'`](/[\w.-]+(?:/[\w.-]+)+)["'`]''', source):
            found.add(os.path.normpath(m.group(1)))
    out = cache[key] = sorted(found)
    return out


# PATH without the Windows folders WSL adds (/mnt/c/...): a chat's own scripts live in WSL,
# and every lookup on /mnt/c crosses into Windows. Each name is looked up once per run.
LINUX_PATH = os.pathsep.join(d for d in os.environ.get('PATH', '').split(os.pathsep) if not d.startswith('/mnt/'))
_which = {}


def which(name):
    if name not in _which:
        _which[name] = shutil.which(name, path=LINUX_PATH)
    return _which[name]


UV_VALUE_FLAGS = ('--with', '--with-requirements', '--with-editable', '--python', '-p', '--project', '--directory',
                  '--env-file', '--extra', '--group', '--index', '--script', '--package')


def strip_uv(words):
    """`uv run -q --with pillow python3 s.py a b` runs `python3 s.py a b`: drop uv's own words."""
    if len(words) > 2 and os.path.basename(words[0]) == 'uv' and words[1] == 'run':
        words = words[2:]
        while words and words[0][:1] == '-':
            words = words[2:] if words[0] in UV_VALUE_FLAGS else words[1:]
    return words


def programs_run(command, cwd):
    """Real paths of the scripts a command runs: `name args` found on PATH or by path,
    and `python3 / bash / sh / node FILE`."""
    out = []
    env = shell_env(command)
    for segment, here in segments_at(command, cwd):
        try:
            words = shlex.split(expand(segment, env).replace('~/', HOME + '/'))
        except ValueError:
            continue
        # Assignments and wrappers (time, nohup, env, exec, timeout N) come before the program.
        while words and (re.match(r'^[A-Za-z_]\w*=', words[0]) or words[0] in ('time', 'nohup', 'env', 'exec', 'sudo', 'do', 'then', 'else', '{', '!')
                         or words[0] == 'timeout' and len(words) > 1):
            words = words[2:] if words[0] == 'timeout' else words[1:]
        # /usr/bin/time [-f FMT | -o FILE | -p ...] PROG is the same wrapper as time.
        if words and os.path.basename(words[0]) == 'time' and '/' in words[0]:
            words = words[1:]
            while words and words[0][:1] == '-':
                words = words[2:] if words[0] in ('-f', '-o', '--format', '--output') else words[1:]
        words = strip_uv(words)
        if not words:
            continue
        first = words[0]
        # python3 -I / -B / -u / -E / -s / -S FILE: isolation and buffering flags, then the script.
        if os.path.basename(first).startswith('python'):
            while len(words) > 1 and words[1] in ('-I', '-B', '-u', '-E', '-s', '-S', '-O', '-OO'):
                words = words[:1] + words[2:]
        # bash -x / -e / -u FILE: shell flags with no argument, then the script.
        if os.path.basename(first) in ('bash', 'sh'):
            while len(words) > 1 and re.match(r'^-[a-zA-Z]+$', words[1]) and 'c' not in words[1]:
                words = words[:1] + words[2:]
        if os.path.basename(first) in ('python', 'python3', 'bash', 'sh', 'node') and len(words) > 1 \
                and not words[1].startswith('-'):
            first = words[1]
        found = resolve(first, here) if '/' in first else which(first)
        if found and stat_once(found) and stat.S_ISREG(stat_once(found).st_mode):
            out.append(real_once(found))
    return out


# A script that writes one of its own arguments: fs.writeFileSync(process.argv[4], ...) in
# node, open(sys.argv[2], 'w') in Python.
ARGV_WRITE = {'node': r'(?:writeFileSync|writeFile|appendFileSync|appendFile|createWriteStream|Bun\.write)\(\s*process\.argv\[(\d+)\]',
              'python': r'open\(\s*sys\.argv\[(\d+)\]\s*,\s*[\'"][^\'"]*[wax]'}
ARGV_ITEM = {'node': r'process\.argv\[(\d+)\]', 'python': r'sys\.argv\[(\d+)\]'}
# bun runs the same scripts as node (process.argv, plus Bun.write).
ARGV_WRITE['bun'], ARGV_ITEM['bun'] = ARGV_WRITE['node'], ARGV_ITEM['node']


def argv_names(source, runner):
    # Names a script binds to its arguments: `out = sys.argv[2]`, `src, out = sys.argv[1], sys.argv[2]`,
    # `const out = process.argv[3]`. Returns {name: N}.
    names = {}
    # `const [, , name = 'x', out = 'y.js'] = process.argv;`: slots of the array are arguments 0, 1, 2 ...
    for lhs in re.findall(r'(?m)^[ \t]*(?:const|let|var)[ \t]*\[([^\]=]*(?:=[^\]]*)?)\][ \t]*=[ \t]*process\.argv\b', source) if runner != 'python' else []:
        slots = re.split(r',(?![^\'"]*[\'"](?:[^\'"]*[\'"][^\'"]*[\'"])*[^\'"]*$)', lhs)
        for k, slot in enumerate(slots):
            m = re.match(r'\s*([A-Za-z_]\w*)\s*(?:=|$)', slot)
            if m:
                names[m.group(1)] = str(k)
    for lhs, rhs in re.findall(r'(?m)^[ \t]*(?:(?:const|let|var)[ \t]+)?([A-Za-z_][\w \t,]*?)[ \t]*=[ \t]*([^=\n;][^\n;]*)', source):
        left, right = [w.strip() for w in lhs.split(',')], [w.strip() for w in rhs.split(',')]
        # `const out = process.argv[3] || path.join(a, b)`: one name, a default after || / ??, which may hold commas.
        if len(left) == 1:
            right = [re.sub(r'\s*(?:\|\||\?\?)\s.*$', '', rhs.strip())]
        # `ext, data, out = sys.argv[1:4]`: a slice unpacked into names, one argument each.
        sl = runner == 'python' and len(left) > 1 and re.fullmatch(r'sys\.argv\[(\d+):\d*\]', rhs.strip())
        if sl:
            for k, name in enumerate(left):
                if re.fullmatch(r'[A-Za-z_]\w*', name):
                    names[name] = str(int(sl.group(1)) + k)
        elif len(left) == len(right):
            for name, value in zip(left, right):
                m = re.fullmatch(ARGV_ITEM[runner], value)
                if m and re.fullmatch(r'[A-Za-z_]\w*', name):
                    names[name] = m.group(1)
    return names


def argv_passed_writes(source):
    """Argument numbers a Python script hands to a function that opens that parameter for
    writing: `preview(rows, sys.argv[1])` with `def preview(rows, path): open(path, 'wb')`."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    writers = {}
    for f in ast.walk(tree):
        if isinstance(f, ast.FunctionDef):
            params = [a.arg for a in f.args.args]
            opened = {c.args[0].id for c in ast.walk(f) if isinstance(c, ast.Call) and getattr(c.func, 'id', None) == 'open'
                      and len(c.args) > 1 and isinstance(c.args[0], ast.Name) and isinstance(c.args[1], ast.Constant)
                      and set(str(c.args[1].value)) & set('wax')}
            writers[f.name] = [i for i, p in enumerate(params) if p in opened]
    out = []
    for c in ast.walk(tree):
        if isinstance(c, ast.Call) and getattr(c.func, 'id', None) in writers:
            for i in writers[c.func.id]:
                a = c.args[i] if i < len(c.args) else None
                if (isinstance(a, ast.Subscript) and ast.unparse(a.value) == 'sys.argv' and isinstance(a.slice, ast.Constant)
                        and isinstance(a.slice.value, int)):
                    out.append(str(a.slice.value))
    return out


def argv_writes(command, cwd):
    """Files a `node FILE ...` or `python3 FILE ...` run wrote because the script writes the
    argument at that place: node's argv[N] is word N, Python's sys.argv[N] is word N + 1."""
    out = []
    env, loops = shell_env(command), loop_values(command)
    for segment, here in segments_at(command, cwd):
        try:
            words = shlex.split(expand(segment, env).replace('~/', HOME + '/'))
        except ValueError:
            continue
        while words and (re.match(r'^[A-Za-z_]\w*=', words[0]) or words[0] in ('time', 'nohup', 'env', 'exec', 'sudo', 'do', 'then', 'else', '{', '!')
                         or words[0] == 'timeout' and len(words) > 1):
            words = words[2:] if words[0] == 'timeout' else words[1:]
        # /usr/bin/time [-f FMT | -o FILE | -p ...] PROG is the same wrapper as time.
        if words and os.path.basename(words[0]) == 'time' and '/' in words[0]:
            words = words[1:]
            while words and words[0][:1] == '-':
                words = words[2:] if words[0] in ('-f', '-o', '--format', '--output') else words[1:]
        words = strip_uv(words)
        runner = os.path.basename(words[0]) if words else ''
        runner = 'python' if runner.startswith('python') else runner
        # python3 -I / -B / -u FILE: flags come before the script, as in programs_run.
        if runner == 'python':
            while len(words) > 1 and words[1] in ('-I', '-B', '-u', '-E', '-s', '-S', '-O', '-OO'):
                words = words[:1] + words[2:]
        if runner not in ARGV_WRITE or len(words) < 2 or words[1].startswith('-'):
            continue
        script = resolve(words[1], here)
        # jev_run.py PLAYBOOK --param out=FILE: the playbook's save_image step writes FILE.
        if runner == 'python' and os.path.basename(script) == 'jev_run.py':
            out += [resolve(w[4:], here) for i, w in enumerate(words) if w.startswith('out=') and words[i - 1] == '--param' and '$' not in w]
            continue
        try:
            if os.path.getsize(script) > 500_000:
                continue
            with open(script, encoding='utf-8', errors='replace') as f:
                source = f.read()
        except OSError:
            continue
        found = re.findall(ARGV_WRITE[runner], source)
        if runner == 'python':
            found += argv_passed_writes(source)
            # sf.write(sys.argv[2], audio, sr) (soundfile) writes its first argument.
            found += re.findall(r'\b(?:sf|soundfile)\.write\(\s*sys\.argv\[(\d+)\]', source)
            # p = Path(sys.argv[1]) ... p.write_text(t): the Path object is the argument.
            path_arg = r'(?:pathlib\.)?Path\(\s*sys\.argv\[(\d+)\]\s*\)'
            found += re.findall(path_arg + r'\.(?:write_text|write_bytes)\(', source)
            for name, n in re.findall(r'(?m)(?:^|;)[ \t]*(\w+)[ \t]*=[ \t]*' + path_arg, source):
                if re.search(r'\b' + name + r'\.(?:write_text|write_bytes)\(', source):
                    found.append(n)
        for name, n in argv_names(source, runner).items():
            # Image.fromarray(a).save(dst) with dst = sys.argv[2] (PIL) writes that argument.
            if runner == 'python' and re.search(r'\.save\(\s*' + re.escape(name) + r'\b', source):
                found.append(n)
            if re.search(ARGV_WRITE[runner].replace(ARGV_ITEM[runner], re.escape(name) + r'\b'), source):
                found.append(n)
        # here = Path(__file__).parent; (here / 'index.html').write_text(...) or p = here / 'x'; p.write_text(...):
        # a Python script that writes a fixed name beside itself.
        if runner == 'python':
            for dirvar in re.findall(r'(?m)^[ \t]*(\w+)[ \t]*=[ \t]*(?:pathlib\.)?Path\(__file__\)(?:\.resolve\(\))?\.parent\b', source):
                join = r'\b' + dirvar + r'[ \t]*/[ \t]*[\'"]([^\'"]+)[\'"]'
                for fname in re.findall(r'\(\s*' + join + r'\s*\)\.write_(?:text|bytes)\(', source):
                    out.append(os.path.join(os.path.dirname(script), fname))
                for var, fname in re.findall(r'(?m)^[ \t]*(\w+)[ \t]*=[ \t]*' + join + r'[ \t]*$', source):
                    if re.search(r'\b' + var + r'\.write_(?:text|bytes)\(', source):
                        out.append(os.path.join(os.path.dirname(script), fname))
        # here = os.path.dirname(os.path.abspath(__file__)); open(here + '/x.html', 'w'): a fixed name beside the script.
        if runner == 'python':
            for dirvar in re.findall(r'(?m)^[ \t]*(\w+)[ \t]*=[ \t]*os\.path\.dirname\(\s*os\.path\.(?:abspath|realpath)\(\s*__file__\s*\)\s*\)[ \t]*(?:;|$)', source):
                for fname in re.findall(r'\bopen\(\s*' + dirvar + r'\s*\+\s*[\'"]/([^\'"]+)[\'"]\s*,\s*[\'"][wa]b?[\'"]', source):
                    out.append(os.path.join(os.path.dirname(script), fname))
        # def edit(p, reps): ... open(p, 'wb').write(...) and then edit('box/x.py', [...]): the helper
        # writes its first argument, so each literal first argument of a call is written.
        if runner == 'python':
            for helper in re.findall(r'(?m)^def (\w+)\(\s*(\w+)[^)]*\):[^\n]*\n((?:[ \t]+[^\n]*\n?|\n)*)', source):
                name, arg, body = helper
                if re.search(r'\bopen\(\s*' + arg + r'\s*,\s*[\'"][wa]b?[\'"]', body) or re.search(r'\b' + arg + r'\.write_(?:text|bytes)\(', body):
                    out += [resolve(f, here) for f in re.findall(r'(?m)^[ \t]*' + name + r'\(\s*[\'"]([^\'"$]+)[\'"]', source)]
        for n in found:
            i = int(n) + (runner == 'python')
            if i < len(words) and not words[i].startswith('-'):
                # for d in A B; do python3 s.py "$d/x" ...: each loop word fills the name.
                names = re.findall(r'\$\{?(\w+)', words[i])
                if not names:
                    out.append(resolve(words[i], here))
                elif len(set(names)) == 1 and names[0] in loops:
                    # for f in grid/n*.wav: the glob lists what exists in the folder the loop runs in.
                    values = [g for v in loops[names[0]]
                              for g in (sorted(glob.glob(resolve(v, here))) if re.search(r'[*?\[]', v) else [v])]
                    made = [resolve(strip_suffix(words[i], names[0], v), here) for v in values]
                    # a glob also lists earlier outputs (n1-eq.wav): only names that exist are writes.
                    out += [m for m in made if os.path.exists(m)] if values != loops[names[0]] else made
    return out


_stats = {}


def stat_once(path):
    # os.stat once per path per run: many runs of one script name the same paths.
    if path not in _stats:
        try:
            _stats[path] = os.stat(path)
        except OSError:
            _stats[path] = None
    return _stats[path]


_reals = {}


def real_once(path):
    if path not in _reals:
        _reals[path] = os.path.realpath(path)
    return _reals[path]


def created_paths(candidates, start, end):
    """The candidates that came into existence between start and end: birth time where
    the file system has one (WSL's own), else the last change."""
    # A path last changed before the run began cannot have been born in it: only the rest
    # need a birth time, which costs a process.
    present = [p for p in candidates if stat_once(p) and stat_once(p).st_ctime >= start - SLACK]
    if not present:
        return []
    try:
        births = subprocess.run(['stat', '-c', '%W', '--', *present], capture_output=True, text=True,
                                timeout=5).stdout.split()
    except (OSError, subprocess.SubprocessError):
        births = []
    out = []
    for path, birth in zip(present, births + ['0'] * (len(present) - len(births))):
        born = birth.isdigit() and int(birth) > 0
        when = int(birth) if born else stat_once(path).st_ctime
        if start - SLACK <= when <= end + SLACK and (born or not holds_older(path, start - SLACK)):
            out.append(path)
    return out


def holds_older(folder, before, look=64):
    """A folder with no birth time (/mnt/c) changes its change time when something is put
    in it: an entry older than the command shows it was there before. `mkdir -p` of a
    shared 3.4 GB recordings folder plus one `cp` into it credited the whole folder to that
    chat, and its size was walked again on every run (2026-11-30)."""
    try:
        with os.scandir(folder) as it:
            for i, e in enumerate(it):
                if i >= look:
                    break
                try:
                    if e.stat(follow_symlinks=False).st_mtime < before:
                        return True
                except OSError:
                    pass
    except OSError:
        pass
    return False


# Codex rollouts. Its tools are function calls (shell, exec_command, apply_patch) or, in code
# mode, one `exec` call whose JavaScript calls tools.exec_command / tools.apply_patch. The
# JavaScript is never run: only calls whose arguments are plain string literals are read.
JS_ESCAPES = {'n': '\n', 't': '\t', 'r': '\r', 'b': '\b', 'f': '\f', 'v': '\v', '0': '\0'}


def js_string(src, i):
    """The string literal at src[i] ('..', "..", or `..` with no ${}) and the index after it,
    or (None, i) when there is none."""
    quote = src[i:i + 1]
    if quote not in ('"', "'", '`'):
        return None, i
    out, i = [], i + 1
    while i < len(src):
        c = src[i]
        if c == quote:
            return ''.join(out), i + 1
        if c == '\\' and i + 1 < len(src):
            e = src[i + 1]
            if e in 'ux':
                width = 4 if e == 'u' else 2
                try:
                    out.append(chr(int(src[i + 2:i + 2 + width], 16)))
                except ValueError:
                    return None, i
                i += 2 + width
                continue
            out.append(JS_ESCAPES.get(e, '' if e == '\n' else e))
            i += 2
            continue
        if quote == '`' and src.startswith('${', i):
            return None, i
        out.append(c)
        i += 1
    return None, i


def js_skip(src, i):
    """The index after the string or comment at src[i] (a template's ${...} parts included),
    or i when there is none."""
    c, two = src[i:i + 1], src[i:i + 2]
    if two == '//':
        j = src.find('\n', i)
        return len(src) if j < 0 else j
    if two == '/*':
        j = src.find('*/', i + 2)
        return len(src) if j < 0 else j + 2
    if c not in '"\'`':
        return i
    i += 1
    while i < len(src) and src[i] != c:
        if src[i] == '\\':
            i += 1
        elif c == '`' and src.startswith('${', i):
            depth, i = 1, i + 2
            while i < len(src) and depth:
                j = js_skip(src, i)
                if j != i:
                    i = j
                    continue
                depth += {'{': 1, '}': -1}.get(src[i], 0)
                i += 1
            continue
        i += 1
    return i + 1


def js_literal(src, i, ends):
    """A plain string literal at src[i] that is the whole value (the next character is one
    of `ends`), or None: "a" + b is computed."""
    text, j = js_string(src, i)
    m = re.match(r'\s*', src[j:])
    return text if text is not None and src[j + m.end():j + m.end() + 1] in tuple(ends) else None


def js_object(src, i):
    """The keys of the object literal at src[i] whose values are plain strings."""
    found, depth = {}, 0
    while i < len(src):
        c = src[i]
        if c in '"\'`':
            text, j = js_string(src, i)
            if text is None:
                return found
            key = re.match(r'\s*:\s*', src[j:]) if depth == 1 else None
            if key:                                       # a quoted key: "cmd": ...
                value = js_literal(src, j + key.end(), ',}')
                if value is not None:
                    found[text] = value
                j += key.end()
                j = js_skip(src, j) if js_skip(src, j) != j else j
            i = j
            continue
        if c in '{[(':
            depth += 1
        elif c in '}])':
            depth -= 1
            if depth == 0:
                return found
        elif depth == 1:
            key = re.match(r'([A-Za-z_$][\w$]*)\s*:\s*', src[i:])
            if key and not re.match(r'[\w$]', src[i - 1]):
                value = js_literal(src, i + key.end(), ',}')
                if value is not None:
                    found[key.group(1)] = value
                i += key.end()
                continue
        i += 1
    return found


def code_mode_calls(code):
    """(tool, args) for each tools.exec_command / tools.apply_patch call with literal arguments."""
    calls, i = [], 0
    while i < len(code):
        j = js_skip(code, i)                              # text inside strings and comments
        if j != i:
            i = j
            continue
        m = re.compile(r'\btools\.(exec_command|apply_patch)\s*\(\s*').match(code, i)
        if not m or (i and re.match(r'[\w$.]', code[i - 1])):
            i += 1
            continue
        if code[m.end():m.end() + 1] == '{':
            args = js_object(code, m.end())
        else:
            text = js_literal(code, m.end(), ')')
            args = {'input': text} if text is not None else {}
        calls.append((m.group(1), args))
        i = m.end()
    return calls


def patch_blocks(patch, cwd, call_id):
    """Claude-style tool blocks for an apply_patch: Write for an added file, Edit (its +
    lines) for an updated one, rm and mv commands for a deleted or moved one."""
    blocks, path, added = [], None, None

    def flush():
        if path and added is not None:
            blocks.append({'id': call_id, 'name': path[0], 'input': {'file_path': path[1], path[2]: '\n'.join(added)}})

    for line in patch.split('\n'):
        m = re.match(r'\*\*\* (Add|Update|Delete) File: (.+)', line)
        move = re.match(r'\*\*\* Move to: (.+)', line)
        if m or move or line.startswith('*** End Patch'):
            flush()
            added = None
        if m:
            p = resolve(m.group(2).strip(), cwd)
            if m.group(1) == 'Delete':
                path = None
                blocks.append({'id': call_id, 'name': 'Bash', 'input': {'command': 'rm -f ' + shlex.quote(p)}})
            else:
                path, added = (('Write', p, 'content') if m.group(1) == 'Add' else ('Edit', p, 'new_string')), []
        elif move and path:
            new = resolve(move.group(1).strip(), cwd)
            blocks.append({'id': call_id, 'name': 'Bash', 'input': {'command': f'mv {shlex.quote(path[1])} {shlex.quote(new)}'}})
            path, added = ('Edit', new, 'new_string'), []
        elif added is not None and line.startswith('+'):
            added.append(line[1:])
    flush()
    return blocks


def file_change_blocks(item):
    """Codex's own record of a patch it applied (item_completed, FileChange): the files and
    text it changed, also for a patch built at run time in a code-mode script. Only a
    completed one counts."""
    if item.get('type') != 'FileChange' or item.get('status') != 'completed':
        return []
    blocks, call_id = [], item.get('id')
    for path, change in (item.get('changes') or {}).items():
        kind = change.get('type')
        if kind == 'add':
            blocks.append({'id': call_id, 'name': 'Write', 'input': {'file_path': path, 'content': (change.get('content') or '').rstrip('\n')}})
        elif kind == 'delete':
            blocks.append({'id': call_id, 'name': 'Bash', 'input': {'command': 'rm -f ' + shlex.quote(path)}})
        elif kind == 'update':
            new = change.get('move_path') or path
            if new != path:
                blocks.append({'id': call_id, 'name': 'Bash', 'input': {'command': f'mv {shlex.quote(path)} {shlex.quote(new)}'}})
            added = [l[1:] for l in (change.get('unified_diff') or '').split('\n') if l.startswith('+') and not l.startswith('+++')]
            blocks.append({'id': call_id, 'name': 'Edit', 'input': {'file_path': new, 'new_string': '\n'.join(added)}})
    return blocks


def shell_block(args, call_id, cwd):
    command = args.get('cmd') or args.get('command') or ''
    if isinstance(command, list):                         # ["bash", "-lc", "..."]
        command = command[-1] if len(command) == 3 and command[1] in ('-lc', '-c') else shlex.join(command)
    workdir = args.get('workdir')
    if workdir and workdir != cwd:
        command = f'cd {shlex.quote(workdir)} && {command}'
    return {'id': call_id, 'name': 'Bash', 'input': {'command': command}}


def codex_entry(line, ctx):
    """A Codex rollout line as a Claude transcript entry: {'type': 'assistant', ...} with
    tool_use blocks, {'result': call_id, 'timestamp'} for a call's output, or None. ctx keeps
    the chat's folder (session_meta, then each turn_context)."""
    if not re.search(r'"type"\s*:\s*"(response_item|turn_context|session_meta)"', line) and '"FileChange"' not in line:
        return None
    try:
        entry = json.loads(line)
    except ValueError:
        return None
    if entry.get('type') not in ('response_item', 'turn_context', 'session_meta', 'event_msg'):
        return None
    item = entry.get('payload') or {}
    if entry.get('type') == 'event_msg':
        blocks = file_change_blocks(item.get('item') or {})
        return {'type': 'assistant', 'cwd': ctx.get('cwd') or HOME, 'timestamp': entry.get('timestamp', ''),
                'message': {'content': [dict(b, type='tool_use') for b in blocks]}} if blocks else None
    if entry.get('type') != 'response_item':
        ctx['cwd'] = item.get('cwd') or ctx.get('cwd')
        return None
    kind, name, call_id = item.get('type'), item.get('name'), item.get('call_id')
    if kind in ('function_call_output', 'custom_tool_call_output'):
        return {'result': call_id, 'timestamp': entry.get('timestamp', '')}
    cwd = ctx.get('cwd') or HOME
    if kind == 'function_call':
        try:
            args = json.loads(item.get('arguments') or '{}')
        except ValueError:
            return None
        calls = [(name, args)]
    elif kind == 'custom_tool_call':
        calls = code_mode_calls(item.get('input') or '') if name == 'exec' else [(name, {'input': item.get('input') or ''})]
    else:
        return None
    blocks = []
    for tool, args in calls:
        if tool in ('shell', 'exec_command', 'local_shell'):
            blocks.append(shell_block(args, call_id, cwd))
        elif tool == 'apply_patch' and args.get('input'):
            blocks += patch_blocks(args['input'], args.get('workdir') or cwd, call_id)
    return {'type': 'assistant', 'cwd': cwd, 'timestamp': entry.get('timestamp', ''),
            'message': {'content': [dict(b, type='tool_use') for b in blocks]}} if blocks else None


def codex_failed(lines):
    """Call ids of Codex calls that failed: a code-mode script that failed, or a direct call
    whose output has a non-zero exit code or an error (an exec script's output holds each
    inner command's exit code, so one failed command does not fail its patches)."""
    names, failed = {}, set()
    for line in lines:
        if '_call' not in line or not re.search(r'"type"\s*:\s*"response_item"', line):
            continue
        try:
            item = json.loads(line).get('payload') or {}
        except ValueError:
            continue
        if item.get('type') in ('function_call', 'custom_tool_call'):
            names[item.get('call_id')] = item.get('name')
        elif item.get('type') in ('function_call_output', 'custom_tool_call_output'):
            out = item.get('output')
            text = out if isinstance(out, str) else json.dumps(out)
            if names.get(item.get('call_id')) == 'exec':
                bad = re.search(r'Script (failed|error)', text)
            else:
                bad = re.search(r'exit_code\\?"?\s*:\s*[1-9]|Exit code: [1-9]|Process exited with code [1-9]'
                                r'|apply_patch verification failed|^error', text)
            if bad:
                failed.add(item.get('call_id'))
    return failed


def codex_cwd(transcript, offset):
    """The folder a Codex chat was in at byte offset: the cwd of the last turn_context or
    session_meta before it, read backwards in 64 KB blocks. A line split across blocks is
    carried into the next read, so lines of any length are read whole, and every read moves
    back (2026-10-31: a line over 64 KB made the old loop spin forever)."""
    pos, carry = offset, b''
    with open(transcript, 'rb') as f:
        while pos > 0:
            start = max(0, pos - 65536)
            f.seek(start)
            lines = (f.read(pos - start) + carry).split(b'\n')
            carry = lines.pop(0) if start else b''
            for raw in reversed(lines):
                if b'"turn_context"' in raw or b'"session_meta"' in raw:
                    try:
                        entry = json.loads(raw)
                    except ValueError:
                        continue
                    if entry.get('type') in ('turn_context', 'session_meta'):
                        return (entry.get('payload') or {}).get('cwd')
            pos = start
    return None


def touched(transcript, offset, own=(), after=None, limit=None):
    """(path, unix time, text written or None) for every path the chat's tools wrote after
    byte `offset`, and the offset to start from next time (the end of the last complete line).
    after: calls stamped up to this time are copies of another transcript's (copied_until)."""
    out = []
    with open(transcript, 'rb') as f:
        f.seek(offset)
        data = f.read(limit) if limit else f.read()   # limit: read a big transcript a piece at a time
    end = data.rfind(b'\n') + 1
    # Calls that failed (an edit refused, a write denied) changed nothing.
    failed = set(re.findall(rb'"tool_use_id":"([^"]+)"[^\n]{0,400}?"is_error":true', data[:end]))
    failed |= set(re.findall(rb'"is_error":true[^\n]{0,400}?"tool_use_id":"([^"]+)"', data[:end]))
    failed = {f.decode() for f in failed}
    failed |= codex_failed(data[:end].decode('utf-8', errors='ignore').split('\n'))
    codex = {'cwd': codex_cwd(transcript, offset)} if offset and os.path.basename(transcript).startswith('rollout-') else {}
    copies, commands, finished, removed = [], [], {}, set()
    last_writer = {}
    file_claims = {}  # call id -> paths its file tools (apply_patch, Edit, Write) wrote
    last_when = os.path.getmtime(transcript)
    for raw in data[:end].split(b'\n'):
        line = raw.decode('utf-8', errors='ignore')
        if line:
            entry = codex_entry(line, codex)
            if entry and 'result' in entry:
                finished[entry['result']] = calendar.timegm(time.strptime(entry['timestamp'][:19], '%Y-%m-%dT%H:%M:%S')) + 1
                continue
            if entry is None:
                if '"tool_result"' in line:
                    for tool_id, stamp in re.findall(r'"tool_use_id":"([^"]+)".*?"timestamp":"([^"]+)"', line)[:1]:
                        finished[tool_id] = calendar.timegm(time.strptime(stamp[:19], '%Y-%m-%dT%H:%M:%S')) + 1
                if '"tool_use"' not in line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
            # Only the chat's own calls: api-request-blob lines repeat earlier ones.
            if entry.get('type') != 'assistant':
                continue
            cwd = entry.get('cwd') or os.path.expanduser('~')
            # A line without a timestamp takes the last one seen: lines are in order, and a
            # claim at time 0 would pass every change-time check.
            stamp = entry.get('timestamp', '')
            try:
                when = last_when = calendar.timegm(time.strptime(stamp[:19], '%Y-%m-%dT%H:%M:%S'))
            except ValueError:
                when = last_when
            if after is not None and when + 1 <= after:
                continue
            for block in (entry.get('message') or {}).get('content') or []:
                if not isinstance(block, dict) or block.get('type') != 'tool_use':
                    continue
                tool, args = block.get('name'), block.get('input') or {}
                # A shell command that exited non-zero may have written files before it
                # failed: the ctime check drops what it did not write.
                if block.get('id') in failed and tool != 'Bash':
                    continue
                if tool in FILE_TOOLS:
                    p = args.get('file_path') or args.get('notebook_path')
                    if p:
                        last_writer[p] = block.get('id')
                        file_claims.setdefault(block.get('id'), set()).add(p)
                        out.append((p, when, None))
                        if tool == 'Write':
                            out.append((p, when, CREATED))
                        out += [(p, when, t) for t in written_texts(tool, args) if t.strip()]
                elif tool == 'Bash':
                    command = args.get('command', '')
                    # Functions that follow each `cd` themselves start from the chat's folder.
                    start_cwd, cwd = cwd, command_cwd(command, cwd)
                    removed |= removed_paths(command, start_cwd)
                    pairs = copy_pairs(command, start_cwd)
                    copies += pairs
                    mkdirs = []
                    targets = (shell_targets(command, start_cwd, mkdirs) + python_opened(command, cwd) + argv_writes(command, start_cwd)
                               + python_bytes_written(command, start_cwd))
                    start = len(out)
                    out += [(p, when, None) for p in targets]
                    out += [(p, when, t) for p, t in heredoc_writes(command, cwd) + sed_writes(command, start_cwd)
                            + python_writes(command, start_cwd) if t.strip()]
                    out += [(p, when, t) for p, t in tool_marks(command)]
                    claimed = {resolve(p, cwd) for p, _, _ in out[start:]} | {d for _, d in pairs} | set(mkdirs)
                    for p in claimed:
                        last_writer[p] = block.get('id')
                    commands.append({'id': block.get('id'), 'when': when, 'command': command, 'mkdirs': mkdirs,
                                     'cwd': start_cwd, 'claimed': claimed,
                                     'texts': [(resolve(p, cwd), t) for p, _, t in out[start:]
                                               if t and (not t.startswith('\u0002') or t == REMOVED)],
                                     'scripted': set(python_opened(command, cwd, text_only=True)),
                                     # `sed -i` rewrites its file even when the pattern matched nothing.
                                     'sed_only': {resolve(p, start_cwd) for p, _ in sed_writes(command, start_cwd)}
                                     - {resolve(p, cwd) for p, _ in heredoc_writes(command, cwd) + python_writes(command, start_cwd)}
                                     - set(python_opened(command, cwd)),
                                     'redirected': redirect_targets(command, start_cwd),
                                     'programs': programs_run(command, start_cwd)})
    missed = []
    # Paths as written: a chat writes its scripts at their real paths, and resolving every
    # path it ever wrote would cost a lookup each on /mnt/c.
    own = set(own) | {p for p, _, _ in out}
    for c in commands:
        if c['id'] in finished:
            out += [(p, c['when'], t) for p, t in snapshot(c, last_writer, finished[c['id']])]
            # A folder `mkdir` names is the chat's only if it was born while the command ran.
            out += [(p, c['when'], None) for p in created_paths(c['mkdirs'], c['when'], finished[c['id']])]
        # A script the chat wrote and ran made these: paths its source names that were
        # created while it ran (e.g. the folders it keeps its state in), or that it made
        # in an earlier run and changed in this one. A file left as the run wrote it is
        # read back, so its lines are highlighted.
        mine = [s for s in c.get('programs', []) if s in own]
        if mine and c['id'] in finished:
            # Not `end`: that name holds the byte offset this function returns.
            ran_until = finished[c['id']]
            ignore = (STATE, PINS, TRANSCRIPTS, OUT, HOME + '/.claude/') + SKIP_PREFIXES
            names = sorted({p for s in mine for p in program_paths(s)
                            if not p.startswith(ignore) and not HOME.startswith(p) and p != HOME})
            made = set(created_paths(names, c['when'], ran_until))
            made |= {p for p in names if p in own and stat_once(p) and stat.S_ISREG(stat_once(p).st_mode)
                     and c['when'] - SLACK <= stat_once(p).st_mtime <= ran_until + SLACK}
            for p in sorted(made):
                own.add(p)
                out.append((p, c['when'], None))
                text = read_back(p, c['when'], ran_until)
                if text:
                    out.append((p, c['when'], text))
        if c['id'] in finished:
            missed += [{'id': c['id'], 'when': c['when'], 'cwd': c['cwd'], 'command': c['command'][:4000],
                        'path': p} for p in missed_writes(c, finished[c['id']], siblings(commands, c) | file_claims.get(c['id'], set()))]
            # This command's own change must leave a highlighted line, even in a file the
            # chat's earlier texts already mark.
            # A script opened a file for writing but its text is computed (a script the same
            # command wrote and ran: build.sh -> python heredoc -> open(..., 'w').write(body)):
            # what the file holds is what the run wrote: read it back like a `>` redirect, else mark it whole.
            candidates = highlight_candidates(c, last_writer, done=finished[c['id']])
            for p, texts in candidates:
                if not texts:
                    # Rewritten by a later run since: the whole file was the script's text.
                    t = read_back(p, c['when'], finished[c['id']]) or WHOLE
                    out.append((p, c['when'], t))
                    texts.append(t)
            missed += [{'id': c['id'], 'when': c['when'], 'cwd': c['cwd'], 'command': c['command'][:4000],
                        'path': p, 'kind': 'no highlight'}
                       for p, texts in candidates
                       if not has_highlight(p, texts + [t for q, t in snapshot(c, last_writer, finished[c['id']]) if q == p])]
    return out, offset + end, copies, missed, removed  # end: bytes read, never a time


HIGHLIGHT_CHECK_FOR = 1800  # seconds: only recent commands, so a rebuild checks nothing
SNAPSHOT_MAX = 200_000      # bytes: a file a redirect wrote is read back only up to this size


def redirect_targets(command, cwd):
    """Files a `>` redirect replaced whole (not `>>`, not `2>`, not /dev/...)."""
    out = []
    for segment, here in segments_at(command, cwd):
        try:
            lexer = shlex.shlex(expand(segment, shell_env(command)).replace('~/', HOME + '/'),
                                posix=True, punctuation_chars='|<>&')
            lexer.whitespace_split = True
            tokens = list(lexer)
        except ValueError:
            continue
        for i, tok in enumerate(tokens[:-1]):
            if tok == '>' and not (i and tokens[i - 1].isdigit()) and '$' not in tokens[i + 1]:
                target = resolve(tokens[i + 1], here)
                if not target.startswith('/dev/'):
                    out.append(target)
    return out


def read_back(path, start, end):
    """The text of a file whose last change falls in [start, end]: what that run wrote."""
    st = stat_once(path)
    if not st or not stat.S_ISREG(st.st_mode) or st.st_size > SNAPSHOT_MAX or not start - SLACK <= st.st_mtime <= end + SLACK:
        return None
    try:
        with open(path, encoding='utf-8') as f:
            text = f.read()
    except (OSError, UnicodeDecodeError):
        return None
    return text[:SNIPPET_MAX] if text.strip() and '\x00' not in text else None


def snapshot(command, last_writer, end):
    """(path, text) for files a command replaced with `>`, that no later call in this batch
    wrote and that have not changed since it ended: what the file holds is what it wrote."""
    out = []
    for path in command['redirected']:
        if last_writer.get(path) == command['id']:
            text = read_back(path, command['when'], end)
            if text:
                out.append((path, text))
    return out


def highlight_candidates(command, last_writer, now=None, done=None):
    """(path, texts) for files a recent shell command wrote as text (a Python script, sed -i,
    a heredoc) that no later call in this batch wrote: the texts this command recorded for
    the file, of which at least one must mark a line. With `done` (when the command ended),
    only files changed while it ran: a command that failed before its write left none."""
    if (now or time.time()) - command['when'] > HIGHLIGHT_CHECK_FOR:
        return []
    texts = {}
    for p, t in command['texts']:
        texts.setdefault(p, []).append(t)
    paths = (command['scripted'] | set(texts)) - command.get('sed_only', set())

    def changed_in_run(p):
        if done is None:
            return True
        try:
            return command['when'] - SLACK <= os.stat(p).st_mtime <= done + SLACK
        except OSError:
            return False
    # Paths under SKIP_PREFIXES (/tmp/ ...) are never listed, so they need no highlight.
    return [(p, texts.get(p, [])) for p in sorted(paths)
            if last_writer.get(p) == command['id'] and os.path.isfile(p) and not p.startswith(SKIP_PREFIXES)
            and changed_in_run(p)]


def has_highlight(path, texts):
    """Whether the editor would mark at least one line of `path` with these texts: a mark
    for the whole file or a word, the text itself, or one of its lines of 8+ characters."""
    if any(t.startswith('\u0001') or t == REMOVED for t in texts):
        return True
    try:
        if os.path.getsize(path) > 2_000_000:
            return True
        with open(path, encoding='utf-8', errors='replace') as f:
            content = f.read()
    except OSError:
        return True
    lines = {l.strip() for l in content.split('\n')}
    return any(t.strip() in content or any(l.strip() in lines for l in t.split('\n') if len(l.strip()) >= 8)
               for t in texts if len(t.strip()) >= 8)


def removed_paths(command, cwd):
    # Paths rm, rmdir, unlink, mv (its sources) and git rm/mv take away.
    out, env = [], shell_env(command)
    for segment, here in segments_at(command, cwd):
        try:
            words = [b for w in shlex.split(expand(segment, env).replace('~/', HOME + '/')) for b in braces(w)]
        except ValueError:
            continue
        if words and os.path.basename(words[0]) == 'git' and len(words) > 1 and words[1] in ('rm', 'mv'):
            words = words[1:]
        if not words:
            continue
        cmd, args = os.path.basename(words[0]), [w for w in words[1:] if not w.startswith('-')]
        if cmd in ('rm', 'rmdir', 'unlink'):
            out += [resolve(a, here) for a in args]
        elif cmd == 'mv':
            out += [resolve(a, here) for a in args[:-1]]
    return {p for p in out if '$' not in p and '*' not in p}


def mentioned_files(command, cwd):
    # Existing files a command names outright: the ones it may have written.
    env, names = shell_env(command), set()
    # A powershell -File script.ps1 writes files the parser cannot see inside the script, so a
    # read-only check of a file in the same command (cmp, ls, sha256sum) names what it wrote.
    ps_script = re.search(r'(?:^|[;&|\s])(?:powershell|pwsh)(?:\.exe)?\s[^;&|]*-File\b', command) is not None
    for segment, here in segments_at(command, cwd):
        try:
            words = shlex.split(expand(segment, env).replace('~/', HOME + '/'))
        except ValueError:
            continue
        # A loop/if keyword in front of the command (do tail ..., then wc ...) is not the command.
        while words and words[0] in ('do', 'then', 'else', 'elif', 'until', 'while', '{', '(', '!'):
            words = words[1:]
        # A function definition in front (q(){ cp "$P" X) is not the command either.
        while words and re.match(r'^[A-Za-z_]\w*\(\)\{?$', words[0]):
            words = words[1:]
            while words and words[0] == '{':
                words = words[1:]
        # VAR=$(cmd ARGS) / VAR=`cmd ARGS`: the command inside runs; the assignment is not the command.
        if words and re.match(r'^[A-Za-z_]\w*=(\$\(|`)', words[0]):
            words[0] = re.sub(r'^[A-Za-z_]\w*=(\$\(|`)', '', words[0])
            words = [w for w in words if w]
        # heavy-run / time / nohup in front only queue or time the command; look at the command itself.
        while words and (os.path.basename(words[0]) in ('heavy-run', 'time', 'nohup') or re.match(r'^[A-Za-z_]\w*=', words[0])) and len(words) > 1:
            words = words[1:]
        # timeout [-flags] DURATION CMD only limits how long CMD runs; look at CMD itself.
        if len(words) > 2 and os.path.basename(words[0]) == 'timeout':
            words = words[1:]
            while words[:1] and words[0][:1] == '-':
                words = words[1:]
            words = words[1:]
        if not words or os.path.basename(words[0]) in METADATA_ONLY - (PS_CHECKS if ps_script else set()):
            continue
        # `< FILE` (also `<FILE`) only feeds FILE to stdin: a read, so the file is not named as written.
        words = [w for i, w in enumerate(words) if not (w[:1] == '<' and w[:2] != '<<' and w != '<' or words[i - 1:i] == ['<'] and i)]
        if not words:
            continue
        # A bare NAME=/path assignment only stores the path; a later segment that writes it expands $NAME.
        if all(re.match(r'^[A-Za-z_]\w*=', w) for w in words):
            continue
        if (os.path.basename(words[0]), words[1] if len(words) > 1 else '') in READ_ONLY_SUBCOMMANDS:
            continue
        # python -m py_compile FILE only checks the syntax of FILE (the .pyc goes to __pycache__).
        if words[:1] and re.match(r'python[\d.]*$', os.path.basename(words[0])) and words[1:3] == ['-m', 'py_compile']:
            continue
        # git config --get / --list / --get-all (also --file F) only prints a setting.
        if os.path.basename(words[0]) == 'git' and 'config' in words[1:3] and any(
                w in ('--get', '--get-all', '--get-regexp', '--list', '-l') for w in words):
            continue
        # git reset [-q] TREE -- FILE (mixed, soft, no mode) only updates the index; --hard/--merge/--keep rewrite files.
        if os.path.basename(words[0]) == 'git' and words[1:2] == ['reset'] and not any(
                w in ('--hard', '--merge', '--keep') for w in words):
            continue
        # sh -n FILE (also bash, dash, zsh) only parses the script and runs nothing.
        if os.path.basename(words[0]) in ('sh', 'bash', 'dash', 'zsh') and any(
                w[:1] == '-' and w[1:2] != '-' and 'n' in w for w in words[1:]):
            continue
        # node --check FILE (or -c) only parses the script and runs nothing.
        if os.path.basename(words[0]) == 'node' and any(w in ('--check', '-c') for w in words[1:3]):
            continue
        # ffmpeg/ffprobe -i FILE only reads FILE; the output file is the last plain argument.
        if os.path.basename(words[0]) in ('ffmpeg', 'ffprobe'):
            words = [w for i, w in enumerate(words) if not (i and words[i - 1] == '-i')]
        # rm/rmdir/unlink only delete; a program that later recreates the file is not this command's write.
        if os.path.basename(words[0]) in ('rm', 'rmdir', 'unlink'):
            continue
        # agent-spawn/agent-resume ... --context-file FILE only hands FILE to the new agent; it is read, not written.
        if os.path.basename(words[0]) in ('agent-spawn', 'agent-resume'):
            words = [w for i, w in enumerate(words) if not (w == '--context-file' or words[i - 1:i] == ['--context-file'] and i)]
        # harness-memory sim.py ... --files FILE only records FILE's name in its log; FILE is not written.
        if any(os.path.basename(w) == 'sim.py' for w in words[:4]):
            words = [w for i, w in enumerate(words) if not (w == '--files' or words[i - 1:i] == ['--files'] and i)]
        # ln TARGET... LINK makes only the link; the files it points at are left as they were.
        if os.path.basename(words[0]) == 'ln':
            words = words[:1] + words[-1:]
        # cp/mv/rsync SRC... DST write only DST (mv's sources are gone, not written).
        if os.path.basename(words[0]) in ('cp', 'mv', 'rsync'):
            plain = [w for w in words[1:] if not re.match(r'^\d*[<>]', w)]
            words = words[:1] + plain[-1:]
        # python3 SCRIPT ... PROG.exe runs PROG.exe as the program under test: it is an argument, not a write.
        if re.match(r'python[\d.]*$', os.path.basename(words[0])):
            words = [w for w in words if not w.lower().endswith('.exe')]
        # sed without -i only prints the files it names; a redirect after them is the write.
        if os.path.basename(words[0]) == 'sed' and not any(
                w.startswith('--in-place') or (w[:1] == '-' and w[1:2] != '-' and 'i' in w) for w in words[1:]):
            words = words[:1] + [w for i, w in enumerate(words) if i and any(x.startswith('>') for x in words[1:i + 1])]
        for w in words[1:]:
            for part in w.split('='):
                if '/' in part and '$' not in part and not part.startswith('-'):
                    names.add(resolve(part, here))
    ignore = (STATE, PINS, TRANSCRIPTS, OUT, HOME + '/.claude/') + SKIP_PREFIXES
    # Windows' temp folder is scratch space like /tmp: a screenshot page there is never a file to list.
    return [n for n in names if not n.startswith(ignore) and not re.match(r'/mnt/c/Users/[^/]+/AppData/Local/Temp/', n, re.I)
            and os.path.isfile(n)]


def siblings(commands, command):
    # Paths claimed by the other commands of the same call: a code-mode call runs several
    # exec_command in one batch, so a file one wrote changes while the others (a script that
    # only reads it) run.
    return set().union(*(c['claimed'] for c in commands if c['id'] == command['id'] and c is not command))


def missed_writes(command, done, also=()):
    # Named files whose ctime falls inside the command's run although the parser did not
    # credit the command with them: a write it does not understand yet.
    out = []
    # A script the command runs is read, not written.
    ran = set(command.get('programs') or programs_run(command['command'], command['cwd']))
    for path in mentioned_files(command['command'], command['cwd']):
        if path in command['claimed'] or path in also or os.path.realpath(path) in ran:
            continue
        try:
            changed = os.stat(path).st_ctime
        except OSError:
            continue
        if command['when'] - SLACK <= changed <= done + SLACK:
            out.append(path)
    return out


def transcripts_of(session):
    # A chat's own transcript, the transcripts that continue it, and their subagents'
    # (<session>/subagents/agent-*.jsonl): what a background subagent writes is the chat's work too.
    # A Codex chat's is its rollout file, named by date and thread id (looked for only when
    # the id has no Claude transcript: the glob costs ~1 ms a chat).
    key = (TRANSCRIPTS, session)
    if key not in CHATS:
        files, folders = transcript_listing()
        claude = list(files.get(session, []))
        for transcript in list(claude):
            claude += continuations(transcript)
        own = [os.path.basename(t)[:-6] for t in claude]
        CHATS[key] = claude + [a for one in own for d in folders.get(one, [])
                                   for a in glob.glob(os.path.join(d, 'subagents', 'agent-*.jsonl'))] if claude else codex_rollouts(session)
    return list(CHATS[key])


CHATS = {}     # transcripts_of, once a run: a run asked ~870 times, each a glob over every project folder (12 s)
LISTING = {}   # TRANSCRIPTS: ({session: [transcript]}, {session: [its subagent folder's parent]}), once a run


def transcript_listing():
    if TRANSCRIPTS not in LISTING:
        files, folders = {}, {}
        try:
            projects = [e.path for e in os.scandir(TRANSCRIPTS) if e.is_dir()]
        except OSError:
            projects = []
        for project in projects:
            try:
                with os.scandir(project) as it:
                    for e in it:
                        if e.name.endswith('.jsonl') and not e.name.startswith('.'):
                            files.setdefault(e.name[:-6], []).append(e.path)
                        elif e.is_dir():
                            folders.setdefault(e.name, []).append(e.path)
            except OSError:
                pass
        LISTING[TRANSCRIPTS] = (files, folders)
    return LISTING[TRANSCRIPTS]


def pin_name(session):
    try:
        with open(os.path.join(PINS, session + '.json')) as f:
            return json.load(f).get('name') or ''
    except (OSError, ValueError):
        return ''


LINKS = {}  # continued.json of each STATE folder, loaded once a run


def continued(transcript):
    """(session id, unix time) of the transcript that continues this one, or None. A long
    chat goes on in a new transcript under a new session id (Claude Code, when a
    conversation is continued from its summary), while its pin and name stay with the first
    id. The old file then ends with a line that names the new one:
    {"type":"continued-in","continuedInSessionId":...,"timestamp":...}. Each transcript is
    searched for it once, then only what it grew by (continued.json keeps how far)."""
    links_file = os.path.join(STATE, 'continued.json')
    if links_file not in LINKS:
        try:
            with open(links_file) as f:
                LINKS[links_file] = {k: v for k, v in json.load(f).items() if isinstance(v, dict) and 'size' in v}
        except (OSError, ValueError):
            LINKS[links_file] = {}
    links = LINKS[links_file]
    link, size = links.get(transcript) or {'size': 0}, os.path.getsize(transcript)
    if 'next' not in link and link['size'] != size:
        with open(transcript, 'rb') as f:
            # From a little before where the last look ended: a line may have been half written then.
            f.seek(max(0, link['size'] - 4096) if link['size'] <= size else 0)
            for raw in f:
                if not (raw.startswith(b'{"type"') and b'"continued-in"' in raw[:40]):
                    continue
                try:
                    rec = json.loads(raw)
                except ValueError:
                    continue
                if isinstance(rec.get('continuedInSessionId'), str):
                    link = dict(link, next=rec['continuedInSessionId'], at=sessions.parse_time(rec.get('timestamp')) or 0)
                    break
        links[transcript] = dict(link, size=size)
        os.makedirs(STATE, exist_ok=True)
        with open(links_file + '.tmp', 'w') as f:
            json.dump(links, f)
        os.replace(links_file + '.tmp', links_file)
    link = links.get(transcript) or {}
    return (link['next'], link['at']) if 'next' in link else None


def continuations(transcript):
    # The transcripts that continue this one, in order. One whose pin has a name of its own
    # is its own chat, listed under that name.
    out, first = [], transcript
    while True:
        link = continued(transcript)
        transcript = os.path.join(os.path.dirname(transcript), link[0] + '.jsonl') if link else ''
        if not link or transcript in [first] + out or not os.path.isfile(transcript) or pin_name(link[0]):
            return out
        out.append(transcript)


def copied_until(transcript):
    """The time up to which a transcript's lines are copies: a transcript that continues
    another starts with that one's lines since its last compaction, written again under the
    new session id with their old times. They were counted in the first file. None for a
    transcript that continues nothing. (Looked up among the transcripts `continued` has
    seen this run, so the first file is asked for first: transcripts_of does.)"""
    folder, name = os.path.split(transcript)
    for earlier, link in LINKS.get(os.path.join(STATE, 'continued.json'), {}).items():
        if link.get('next') == name[:-6] and os.path.dirname(earlier) == folder:
            return link['at']
    return None


def codex_rollouts(session):
    # A Codex chat's rollout and those of the agents it spawned (their own threads).
    own = glob.glob(os.path.join(CODEX, '*', '*', '*', f'rollout-*-{session}.jsonl'))
    return own + sessions.codex_children(session) if own else []


def session_paths(session):
    # Paths one chat touched, kept between runs with the read offset per transcript.
    state_file = os.path.join(STATE, session + '.json')
    try:
        with open(state_file) as f:
            state = json.load(f)
    except (OSError, ValueError):
        state = {'offsets': {}, 'paths': {}, 'texts': {}}
    state.setdefault('texts', {})
    changed, gone = False, set()
    listed = transcripts_of(session)
    # whens[path][n]: when texts[path][n] was written, so the editor can give a line two
    # agents wrote to the first. A chat read before times were kept gets the time of its
    # first write to the file, until a rebuild.
    whens = state.setdefault('whens', {})
    for path, texts in state['texts'].items():
        times = whens.setdefault(path, [])
        del times[len(texts):]
        times += [state.get('first', {}).get(path, state['paths'].get(path, 0))] * (len(texts) - len(times))
    # A transcript read before that is no longer this chat's (a Codex fork pinned as its own
    # chat) takes its paths with it: the chat is read again from the start, once.
    if any(t not in listed and os.path.exists(t) for t in state['offsets']):
        state, changed = {'offsets': {}, 'paths': {}, 'texts': {}, 'whens': {}}, True
    for transcript in listed:
        offset = state['offsets'].get(transcript, 0)
        if os.path.getsize(transcript) < offset:
            offset = 0
        if os.path.getsize(transcript) == offset:
            continue
        # A run reads at most CHUNK of a transcript and stops starting new pieces past BUDGET: a 93 MB chat read
        # from the start never finished inside the run's 60 s cap, so its progress was never saved and every run
        # began again from zero (2026-11-29). The rest is read by the next runs.
        if time.time() - RUN_START > BUDGET:
            break
        own = set(state['paths'])
        found, state['offsets'][transcript], copies, missed, removed = touched(transcript, offset, own, copied_until(transcript), CHUNK)
        gone |= removed
        # A copy repeated (a backup made again and again) is kept once.
        kept = state.setdefault('copies', [])
        for c in map(list, copies):
            if c not in kept:
                kept.append(c)
        report_missed(session, missed)
        first = state.setdefault('first', {})
        for path, when, text in found:
            state['paths'][path] = max(when, state['paths'].get(path, 0))
            first[path] = min(when, first.get(path, when))
            if text:
                texts = state['texts'].setdefault(path, [])
                if text[:SNIPPET_MAX] in texts:       # a patch and Codex's record of it
                    continue
                texts.append(text[:SNIPPET_MAX])
                del texts[:-SNIPPETS_PER_FILE]
                times = state['whens'].setdefault(path, [])
                times.append(when)
                del times[:-SNIPPETS_PER_FILE]
        changed = True
        os.makedirs(STATE, exist_ok=True)   # saved after every piece, so a run stopped by a cap keeps it
        with open(state_file, 'w') as f:
            json.dump(state, f)
    # Chats indexed before copies were kept once still hold repeats.
    if 'copies' in state:
        unique = []
        for c in state['copies']:
            if c not in unique:
                unique.append(c)
        changed |= len(unique) != len(state['copies'])
        state['copies'] = unique
    if changed:
        os.makedirs(STATE, exist_ok=True)
        with open(state_file, 'w') as f:
            json.dump(state, f)
    # What the chat wrote in a folder that was later copied or moved belongs to the copy
    # too, with its first claim time: a move leaves the change times inside as they were.
    # A text already carried is not added again, and each file keeps SNIPPETS_PER_FILE:
    # a copy and its copy back (`cp a a.bak`, `cp a.bak a`) doubled the lists on every pass.
    texts = {p: list(t) for p, t in state['texts'].items()}
    whens = {p: list(state['whens'][p]) for p in texts}
    paths, first = dict(state['paths']), dict(state.get('first', {}))

    def carry(to, src):
        kept, times = texts.setdefault(to, []), whens.setdefault(to, [])
        for t, when in zip(list(texts[src]), list(whens[src])):
            if t not in kept:
                kept.append(t)
                times.append(when)
        del kept[:-SNIPPETS_PER_FILE]
        del times[:-SNIPPETS_PER_FILE]

    for src, dst in state.get('copies', []):
        for path in list(texts):
            if path == src:
                carry(dst, path)
            elif path.startswith(src + os.sep):
                carry(dst + path[len(src):], path)
        for path in list(paths):
            if path.startswith(src + os.sep):
                moved = dst + path[len(src):]
                paths[moved] = max(paths[path], paths.get(moved, 0))
                first[moved] = min(first.get(path, paths[path]), first.get(moved, paths[path]))
    return paths, first, texts, gone, whens


def claim_full_folders(paths):
    # `mkdir -p a/b/c` creates a and b too, which the command line does not say. A
    # folder whose every entry is the agent's counts as the agent's own.
    changed = True
    while changed:
        changed = False
        for parent in sorted({os.path.dirname(p) for p in paths}, key=len, reverse=True):
            if parent in paths or parent in ('/', HOME):
                continue
            try:
                entries = [os.path.join(parent, e) for e in os.listdir(parent)]
            except OSError:
                continue
            # Two or more, so a folder holding one file the agent only edited is not claimed.
            if len(entries) >= 2 and all(e in paths for e in entries):
                paths[parent] = max(paths[e] for e in entries)
                changed = True


class TimeBudget(Exception):
    # build_agent ran out of its share of the time; args[0] is its partial progress.
    pass


class Probe:
    # One lstat per path, and each folder's real location resolved once: on /mnt/c every
    # filesystem call crosses into Windows, so repeated checks are what make a run slow.
    def __init__(self, known=None, deadline=None, partial=None):
        # known: {path: [real path, is a folder]} from an earlier run, trusted as is.
        # deadline: when build_agent stops checking paths and hands back what it did (a
        # partial: the accepted paths, the rejected ones and the dropped notes), which the
        # next run takes up, so one agent with 40000 paths on /mnt/c finishes over a few runs.
        self.stats, self.dirs, self.known = {}, {}, dict(known or {})
        self.deadline, self.rejected, self.dropped, self.done = deadline, set(), [], {}
        if partial:
            self.known.update(partial.get('known', {}))
            self.rejected.update(partial.get('rejected', []))
            self.dropped = list(partial.get('dropped', []))

    def stat(self, path):
        if path not in self.stats:
            try:
                st = os.lstat(path)
                if stat.S_ISLNK(st.st_mode):
                    st = os.stat(path)
            except OSError:
                st = None
            self.stats[path] = st
        return self.stats[path]

    def forget(self, gone):
        # Paths a new command removed or moved away, and what was inside them, are checked
        # again instead of trusted.
        for path in [p for p in self.known if p in gone or any(p.startswith(g + os.sep) for g in gone)]:
            del self.known[path]

    def exists(self, path):
        return path in self.known or self.stat(path) is not None

    def isdir(self, path):
        if path in self.known:
            return self.known[path][1]
        st = self.stat(path)
        return st is not None and stat.S_ISDIR(st.st_mode)

    def changed_since(self, path, when):
        if path in self.known:
            return True
        st = self.stat(path)
        return st is not None and st.st_ctime >= when

    def isfile(self, path):
        if path in self.known:
            return not self.known[path][1]
        st = self.stat(path)
        return st is not None and stat.S_ISREG(st.st_mode)

    def real(self, path):
        if path in self.known:
            return self.known[path][0]
        parent, name = os.path.split(path)
        if parent not in self.dirs:
            self.dirs[parent] = os.path.realpath(parent)
        full = os.path.join(self.dirs[parent], name)
        return os.path.realpath(full) if os.path.islink(full) else full


def other_chats_file(path, own):
    # Another chat's pin file or index state: bookkeeping that belongs to that chat's agent even
    # when this one's command copied or fixed it (renaming pin-buddy copied every pin file).
    folder, base = os.path.split(path)
    return folder in (PINS, STATE) and re.fullmatch(r'[0-9a-f-]{36}\.json', base) is not None and base[:-5] not in own


def current_chat(chats):
    """Of the chats pinned under one agent name, (session, pin file, pin) of the one that ran last:
    its pin's color is the agent's color in every view. The first by session id was an older
    chat's color (steel in the Files view while the running chat was cherry, 2026-11-13)."""
    def last(chat):
        times = [os.path.getmtime(chat[1])] if os.path.exists(chat[1]) else [0]
        return max(times + [os.path.getmtime(t) for t in transcripts_of(chat[0]) if os.path.exists(t)])
    return max(chats, key=last)


def build_agent(name, chats, probe):
    # One agent's index entry, and its texts file rewritten when that changed.
    pin = current_chat(chats)[2]
    agent = {'sessions': [], 'tmux': [], 'paths': {}, 'texts': {}, 'whens': {}, 'color': pin.get('color', ''), 'mascot': pin.get('mascot', '')}
    dropped = list(probe.dropped)
    own = {session for session, _, _ in chats}
    for session, pin_file, pin in chats:
        agent['sessions'].append(session)
        # The chat's own pin file, which pinned-buddy writes for it, whole.
        agent['paths'][pin_file] = os.path.getmtime(pin_file)
        agent['texts'][pin_file], agent['whens'][pin_file] = [WHOLE], [agent['paths'][pin_file]]
        paths, first, texts, gone, whens = session_paths(session)
        probe.forget(gone)
        for path, when in paths.items():
            if path in probe.rejected or path.startswith(SKIP_PREFIXES) or other_chats_file(path, own):
                continue
            if probe.deadline and time.time() > probe.deadline:
                raise TimeBudget({'known': probe.done,
                                  'rejected': sorted(probe.rejected), 'dropped': dropped})
            if not probe.exists(path):
                probe.rejected.add(path)
                continue
            if not probe.changed_since(path, first.get(path, when) - SLACK):
                dropped.append(path)
                probe.rejected.add(path)
                continue
            agent['paths'][path] = max(when, agent['paths'].get(path, 0))
            if probe.deadline:
                # Worked out now, in the time budget: a stop saves it as progress.
                probe.done[path] = probe.known[path] = [probe.real(path), probe.isdir(path)]
        for path, written in texts.items():
            if path in agent['paths'] and probe.isfile(path):
                kept, times = agent['texts'].setdefault(path, []), agent['whens'].setdefault(path, [])
                for t, when in zip(written, whens[path]):
                    if t in kept:
                        times[kept.index(t)] = min(when, times[kept.index(t)])
                    else:
                        kept.append(t)
                        times.append(when)
    claim_full_folders(agent['paths'])
    note_dropped(name, dropped)
    # The text each agent wrote, per file, for the editor to mark those lines: one file
    # per agent, read by the view only when one of that agent's files is opened.
    # times-<name>.json holds when each of those texts was written, in the same order.
    resolved, times = {}, {}
    for p, t in agent['texts'].items():
        created = CREATED in t
        kept = [(x, w) for x, w in zip(t, agent['whens'][p]) if x not in (CREATED, REWRITTEN, REMOVED)]
        if created and REWRITTEN in t:
            kept.append((WHOLE, max(w for x, w in zip(t, agent['whens'][p]) if x == REWRITTEN)))
        if kept:
            resolved[win_path(probe.real(p))] = [x for x, _ in kept]
            times[win_path(probe.real(p))] = [w for _, w in kept]
    write_if_changed(os.path.join(OUT, f'times-{name}.json'), json.dumps(times))
    write_if_changed(os.path.join(OUT, f'texts-{name}.json'), json.dumps(resolved))
    checked = {p: [probe.real(p), probe.isdir(p)] for p in agent['paths']}

    def entry(p, when):
        e = {'path': win_path(probe.real(p)), 'isDir': probe.isdir(p), 'when': when}
        if not p.startswith('/mnt/') and os.path.islink(p):
            e['path'], e['opens'] = win_path(os.path.normpath(p)), e['path']
        return e
    return checked, {
        'sessions': agent['sessions'],
        'color': agent['color'],
        'mascot': agent['mascot'],
        'tmux': agent['tmux'],
        # A symlink the agent made in WSL is listed where it is, with `opens`, its real
        # location: Windows cannot follow a Linux symlink through \\wsl.localhost.
        'paths': sorted({e['path']: e for e in (entry(p, w) for p, w in sorted(agent['paths'].items(), key=lambda e: e[1]))}.values(),
                        key=lambda e: e['path']),
    }


def write_if_changed(target, text):
    # Unchanged files are not written, so the view does not redraw or re-mark for nothing.
    try:
        with open(target) as f:
            if f.read() == text:
                return
    except OSError:
        pass
    with open(target + '.tmp', 'w') as f:
        f.write(text)
    os.replace(target + '.tmp', target)


def note(lines):
    os.makedirs(os.path.dirname(FIXES_NOTE), exist_ok=True)
    new = not os.path.exists(FIXES_NOTE)
    with open(FIXES_NOTE, 'a') as f:
        if new:
            f.write('# Agent Files fixes\n\nWritten by the indexer and by agents that fix what it flags. Newest last.\n')
        f.write('\n' + '\n'.join(lines) + '\n')


def note_dropped(name, dropped):
    # Claims the ctime check removed, each logged once: kept per agent, all of them, as an
    # agent drops the same ones on every run (a cap on the list logged the rest again each run).
    logged_file = os.path.join(STATE, 'dropped-logged.json')
    try:
        with open(logged_file) as f:
            logged = json.load(f)
    except (OSError, ValueError):
        logged = {}
    if isinstance(logged, list):   # the list of every agent's, as it was kept before
        logged = {'': logged}
    fresh = sorted(set(dropped) - set(logged.get(name, [])) - set(logged.get('', [])))
    if not fresh:
        return
    # One line: how many, and the folder they share, which points at the rule that claimed them.
    where = os.path.commonpath(fresh) if len(fresh) > 1 else fresh[0]
    note([f"## {time.strftime('%Y-%m-%d %H:%M')} auto: {name}, {len(fresh)} false claim(s) removed under `{where}`", '',
          'Unchanged since the command that claimed them, so removed. A parser rule may be too broad.'])
    logged[name] = sorted(set(dropped))
    with open(logged_file, 'w') as f:
        json.dump(logged, f)


def read_resolved():
    try:
        with open(os.path.join(STATE, 'resolved.json')) as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def report_missed(session, missed):
    # Writes the parser did not credit, queued for an agent to fix (agent-files check).
    if not missed:
        return
    try:
        with open(ANOMALIES) as f:
            queue = json.load(f)
    except (OSError, ValueError):
        queue = []
    # An item an agent already handled (agent-files resolved) stays handled: the next rebuild
    # reads the same command again and would queue it a second time.
    have = {(a['id'], a['path']) for a in queue} | {tuple(r) for r in read_resolved()}
    queue += [dict(m, session=session) for m in missed if (m['id'], m['path']) not in have]
    os.makedirs(STATE, exist_ok=True)
    with open(ANOMALIES, 'w') as f:
        json.dump(queue, f, indent=1)


def live_tabs():
    # The tmux session each running pinned chat is in now: pinned-buddy sets the chat's id as
    # @chat on its tmux window (and clears it when the chat ends). A pin's own tmux name goes
    # stale when a restore or rename changes it.
    r = subprocess.run(['tmux', 'list-windows', '-a', '-F', '#{@chat} #{session_name}'], capture_output=True, text=True)
    return dict(line.split(' ', 1) for line in r.stdout.splitlines() if not line.startswith(' '))


CHUNK = 3 << 20          # bytes of one transcript read per run (about 10-15 s of parsing at worst)
BUDGET = 20              # seconds into a run after which no new piece is started (WALL_CAP is 60)
RUN_START = time.time()


def quick_names():
    """Every running named chat gets its name and mascot on its editor tab at once, before the slow part of
    the index. The full index reads every transcript and can stop at its time cap; the editor takes tab names
    from index.json, so a new agent's tab read just "claude" until a full run finished (2026-11-29, Mica).
    Cheap: one tmux call and the pin files, written only when something changed. Claude and Codex alike."""
    tabs = live_tabs()
    if not tabs:
        return
    try:
        with open(INDEX) as f:
            index = json.load(f)
    except (OSError, ValueError):
        index = {'agents': {}}
    agents = index.setdefault('agents', {})
    changed = False
    for pin_file in glob.glob(os.path.join(PINS, '*.json')):
        tab = tabs.get(os.path.basename(pin_file)[:-5])
        if not tab:
            continue
        try:
            with open(pin_file) as f:
                pin = json.load(f)
        except (OSError, ValueError):
            continue
        name = ' '.join(p for p in ((pin.get('name') or '').strip(), (pin.get('version') or '').strip()) if p)
        if not (pin.get('name') or '').strip():
            continue
        agent = agents.get(name)
        if agent is None:
            agent = agents[name] = {'sessions': [], 'tmux': [], 'paths': [], 'color': pin.get('color', ''), 'mascot': pin.get('mascot', '')}
            changed = True
        if tab not in agent.setdefault('tmux', []):
            for other in agents.values():   # a tab belongs to one agent: the one running in it now
                if tab in other.get('tmux', []):
                    other['tmux'].remove(tab)
            agent['tmux'].append(tab)
            changed = True
        for key in ('color', 'mascot'):
            if pin.get(key) and not agent.get(key):
                agent[key] = pin[key]
                changed = True
    if changed:
        write_if_changed(INDEX, json.dumps(index, indent=1))


def behind(chats):
    # Whether a transcript of these chats has lines the runs have not read yet.
    for session, _, _ in chats:
        try:
            with open(os.path.join(STATE, session + '.json')) as f:
                offsets = json.load(f).get('offsets', {})
        except (OSError, ValueError):
            offsets = {}
        for t in transcripts_of(session):
            try:
                if offsets.get(t, 0) < os.path.getsize(t):
                    return True
            except OSError:
                pass
    return False


def build(force_days=()):
    global RUN_START
    RUN_START = time.time()
    CHATS.clear()
    LISTING.clear()
    try:
        quick_names()
    except Exception:
        pass   # names are a courtesy; the full index below still runs
    chats_by_name = {}
    pinned = []  # every pinned chat, named or not: the Agent Sessions view lists them all
    for pin_file in glob.glob(os.path.join(PINS, '*.json')):
        try:
            with open(pin_file) as f:
                pin = json.load(f)
        except (OSError, ValueError):
            continue
        # An agent is a name and version, "Oliver v5.1": chats sharing both are one agent.
        name = ' '.join(p for p in ((pin.get('name') or '').strip(), (pin.get('version') or '').strip()) if p)
        if pin.get('mascot'):
            pinned.append((os.path.basename(pin_file)[:-5], pin_file, pin))
        if (pin.get('name') or '').strip():
            chats_by_name.setdefault(name, []).append((os.path.basename(pin_file)[:-5], pin_file, pin))
    # A transcript that continues a pinned chat has a pin of its own with no name: it is
    # that chat, not another row of the Agent Sessions view.
    absorbed = {os.path.basename(t)[:-6] for session, _, _ in pinned for t in transcripts_of(session)
                if os.path.basename(os.path.dirname(t)) != 'subagents'
                and os.path.basename(t) != session + '.jsonl'}
    pinned = [chat for chat in pinned if chat[0] not in absorbed]
    # Read apart: no saved progress (SEEN gone) must not lose the old entries.
    try:
        with open(INDEX) as f:
            previous = json.load(f).get('agents', {})
    except (OSError, ValueError):
        previous = {}
    try:
        with open(SEEN) as f:
            seen = json.load(f)
    except (OSError, ValueError):
        seen = {}
    # An agent whose chats have not changed since the last run keeps its entry, so old
    # chats cost one stat each. A changed agent checks only paths it has not seen
    # before. Once a day each agent is checked in full, which drops deleted files.
    now = time.time()
    agents = {}
    # A run that reaches TIME_BUDGET leaves the agents still to check as they were (their mark
    # in `seen` is unchanged, so the next run does them): a run stopped by the wall cap
    # saved nothing, and the daily full checks of every agent falling due together repeated
    # the same stop on every run (time cap, 2026-11-21).
    budget_end = now + WALL_CAP * (10 if FRESH_RUN else 1) * TIME_BUDGET
    sessions.DEADLINE = now + WALL_CAP * (10 if FRESH_RUN else 1) * 0.85  # file sizes: what is left of the cap
    for name, chats in sorted(chats_by_name.items()):
        mark = [[session, os.path.getmtime(pin_file),
                 [os.path.getsize(t) for t in sorted(transcripts_of(session))]]
                for session, pin_file, _ in sorted(chats)]
        last = seen.get(name, {})
        if name in previous and last.get('mark') == mark and now - last.get('checked', 0) < REBUILD_AFTER:
            agents[name] = previous[name]
            continue
        if time.time() > budget_end:
            # An agent with no saved progress (a rebuild or a first run) keeps its old entry if
            # it has one, else waits for the next run: the run still saves what it did.
            if name in previous:
                agents[name] = previous[name]
                if last:
                    seen[name] = last
            continue
        full = now - last.get('checked', 0) >= REBUILD_AFTER
        try:
            known, agents[name] = build_agent(name, sorted(chats), Probe(None if full else last.get('known'), budget_end, last.get('partial')))
        except TimeBudget as stop:
            if name in previous:
                agents[name] = previous[name]
            seen[name] = {**last, 'partial': stop.args[0]}
            continue
        # A chat read only part way (CHUNK, BUDGET) leaves no mark, so the next run goes on with it
        # even when it did not grow: an idle chat stopped at 59 of 99 MB stayed there (2026-11-30).
        seen[name] = {'mark': None if behind(chats) else mark, 'checked': now if full else last['checked'], 'known': known}
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(STATE, exist_ok=True)
    write_if_changed(SEEN, json.dumps({n: v for n, v in seen.items() if n in chats_by_name}))
    # Text files of agents that are gone (renamed, or a new version) go too.
    for stale in glob.glob(os.path.join(OUT, 'texts-*.json')) + glob.glob(os.path.join(OUT, 'times-*.json')):
        if os.path.basename(stale)[6:-5] not in agents:
            os.remove(stale)
    tabs = live_tabs()
    for agent in agents.values():
        agent['tmux'] = sorted({tabs[s] for s in agent['sessions'] if s in tabs})
    index = {'agents': agents}
    write_if_changed(INDEX, json.dumps(index, indent=1))
    # The Agent Sessions view: each pinned chat's minutes, tokens and context per day.
    # Open dots come from Claude Code's own process files, not tmux: a plugin reload or a
    # chat outside tmux does not lose them.
    sessions.update(pinned, transcripts_of, OUT, STATE, None, write_if_changed, agents, force_days, copied_until)
    return index


MEMORY_CAP = 2 << 30  # bytes: a run past this stops itself instead of starving WSL
CPU_CAP = 120  # seconds of CPU, the same for a run that never ends
WALL_CAP = 60  # seconds of wall time, for a run blocked on a read
TIME_BUDGET = 0.4  # share of WALL_CAP after which build() stops checking more agents and saves
FRESH_RUN = False  # set by guarded_build(fresh=True)
NOTE_MEMORY_CAP = ('Agent Files (the editor sidebar listing the files your chats changed) used too much '
                   '{}, so it stopped updating once to keep your PC safe. Nothing was lost: the sidebar '
                   'shows its last list. A fix starts in the background with your next message here; the '
                   'status at the bottom right says when it is fixed.')


VERIFY_EVERY = 3600  # seconds between background self-checks of the Agent Sessions numbers


def start_verify():
    # At most once an hour, the Agent Sessions self-check (verify.py) in the background at low
    # priority, so this run after a reply stays as fast as before.
    stamp = os.path.join(STATE, 'verify-last')
    try:
        if time.time() - os.path.getmtime(stamp) < VERIFY_EVERY:
            return
    except OSError:
        pass
    open(stamp, 'w').close()
    subprocess.Popen(['nice', '-n', '19', sys.executable, os.path.realpath(__file__), 'verify', '--auto'],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)


def queue_sessions_mismatch(day, session, label, field, panel, recount):
    # A number in the Agent Sessions view that the self-check counts differently: on the
    # `agent-files check` queue, for the chat itself when it runs, else another running chat.
    running = sessions.running_chats()
    pinned = {os.path.basename(p)[:-5] for p in glob.glob(os.path.join(PINS, '*.json'))}
    notify = session if session in running else next(iter(sorted(running & pinned)), session)
    report_missed(notify, [{'id': f'sessions-{day}-{session[:8]}-{field}', 'when': time.time(), 'cwd': HOME,
                            'command': f'agent-files verify {day}', 'kind': 'sessions mismatch',
                            'path': os.path.join(OUT, 'sessions', day + '.json'),
                            'text': f'{label}: {field} shows {panel}, recount {recount}'}])


def guarded_build(wait=False, fresh=False, force_days=()):
    """build() under the index lock and the caps, for every command that indexes. The run
    after a reply (wait=False) is skipped while another run holds the lock; a command whose
    answer needs the index (filter, flash, rebuild, verify) waits for it, up to WALL_CAP, and
    gets None only if it never frees. fresh: drop every chat's saved progress first, inside
    the lock (rebuild). A run stopped by a cap leaves a message in the box of the chat that
    started it (pinned-buddy-note) and an item for its fixer (agent-files check)."""
    import fcntl
    import resource
    os.makedirs(STATE, exist_ok=True)
    lock = open(os.path.join(STATE, 'index.lock'), 'w')
    deadline = time.time() + (WALL_CAP if wait else 0)
    while True:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except OSError:
            if time.time() >= deadline:
                return None
            time.sleep(0.2)
    global FRESH_RUN
    FRESH_RUN = fresh
    if fresh:
        for f in glob.glob(os.path.join(STATE, '*.json')):
            if os.path.basename(f) not in ('anomalies.json', 'dropped-logged.json', 'resolved.json'):
                os.remove(f)
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_CAP, resource.getrlimit(resource.RLIMIT_AS)[1]))
    # And CPU_CAP seconds of CPU or WALL_CAP seconds in all (a run takes under 2 s): a loop that
    # never ends or a read that never returns stops too, and the lock is released.
    import signal
    def out_of_time(*_):
        raise MemoryError('time')
    signal.signal(signal.SIGXCPU, out_of_time)
    signal.signal(signal.SIGALRM, out_of_time)
    # A rebuild re-reads every chat: ten times the time.
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_CAP * (10 if fresh else 1), resource.getrlimit(resource.RLIMIT_CPU)[1]))
    signal.alarm(WALL_CAP * (10 if fresh else 1))
    try:
        index = build(force_days=force_days)
        start_verify()
        return index
    except MemoryError as e:
        signal.alarm(0)                              # the note below may take a moment
        resource.setrlimit(resource.RLIMIT_AS, (resource.RLIM_INFINITY, resource.RLIM_INFINITY))
        resource.setrlimit(resource.RLIMIT_CPU, (resource.RLIM_INFINITY, resource.RLIM_INFINITY))
        cap = 'time cap' if e.args == ('time',) else 'memory cap'
        item = f"{cap.split()[0]}-{int(time.time())}"
        report_missed(os.environ.get('CLAUDE_CODE_SESSION_ID') or os.environ.get('CODEX_THREAD_ID', 'index'), [{'id': item, 'when': time.time(), 'cwd': HOME,
                                 'command': 'agent-files index', 'path': STATE, 'kind': cap}])
        # The chat whose reply started this run gets the message (its session id, which
        # Claude Code passes to the commands a chat runs), shown in the box beside its pin.
        # Posted as fixing…; the fixer sets it to fixed or not fixed (FIXING.md, step 6).
        try:
            subprocess.run(['pinned-buddy-note', '--id', item, '--status', 'fixing…',
                            '--button', f'Fix log={FIXES_NOTE}',
                            NOTE_MEMORY_CAP.format('memory' if cap == 'memory cap' else 'time')], capture_output=True)
        except OSError:
            pass
        sys.exit(1)
    finally:
        signal.alarm(0)


def main():
    args = sys.argv[1:] or ['index']
    if args[0] == 'who':   # which agent wrote a file, or which chat holds the user's words (agent_who.py)
        import agent_who
        return agent_who.main(args[1:])
    if args[0] == 'names':   # just the tab names of running chats (fast; also the first step of every index run)
        quick_names()
        return
    if args[0] == 'index':
        index = guarded_build() or {'agents': {}}
        if '--quiet' not in args:
            for name, agent in index['agents'].items():
                print(f"{name}: {len(agent['paths'])} paths")
    elif args[0] == 'filter' and len(args) == 2:
        index = guarded_build(wait=True) or sys.exit('agent-files: the index is busy; try again.')
        agent = None if args[1].lower() == 'off' else args[1]
        if agent and agent not in index['agents']:
            # "Oliver" picks "Oliver v5.1" when it is the only Oliver.
            match = ([n for n in index['agents'] if n.lower() == agent.lower()]
                     or [n for n in index['agents'] if n.lower().startswith(agent.lower() + ' ')])
            if len(match) != 1:
                sys.exit(f"{'Several' if match else 'No'} agents named {agent}. Agents: {', '.join(index['agents']) or 'none'}")
            agent = match[0]
        with open(os.path.join(OUT, 'filter.json'), 'w') as f:
            json.dump({'agent': agent}, f)
        print(f"Sidebar filter: {agent or 'off'}")
    elif args[0] == 'flash':
        # The view of the window holding this chat's tab shows the chat's agent and marks the
        # paths (flash.json). Indexed first, so a file written a moment ago is in the list.
        index = guarded_build(wait=True) or sys.exit('agent-files: the index is busy; try again.')
        session = os.environ.get('CLAUDE_CODE_SESSION_ID') or os.environ.get('CODEX_THREAD_ID', '')
        agent = next((n for n, a in index['agents'].items() if session in a['sessions']), None)
        paths = [win_path(os.path.abspath(p).rstrip('/') or '/') for p in args[1:]]
        listed = [p['path'].rstrip('\\').lower() for a in index['agents'].values() for p in a['paths']]
        # Shown: a listed path, a folder above one, or a path inside a listed folder.
        hidden = [p for p in paths if not any(p.lower() == l or p.lower().startswith(l + '\\') or l.startswith(p.lower() + '\\')
                                              for l in listed)]
        # The tab: the window named for this chat (@chat); $TMUX_PANE can be stale in Codex.
        tmux = live_tabs().get(session) or (subprocess.run(['tmux', 'display', '-p', '#S'], capture_output=True, text=True)
                                            .stdout.strip() if os.environ.get('TMUX') else '')
        with open(os.path.join(OUT, 'flash.json.tmp'), 'w') as f:
            json.dump({'paths': paths, 'agent': agent, 'tmux': tmux, 'at': int(time.time() * 1000)}, f)
        os.replace(os.path.join(OUT, 'flash.json.tmp'), os.path.join(OUT, 'flash.json'))
        print(f"Flashing {len(paths) or 'all'} path(s) of {agent or 'the shown agent'}."
              + (f" Not in the sidebar: {', '.join(hidden)}" if hidden else ''))
    elif args[0] == 'mark':
        # Marks that stay until removed (marks.json): `mark <path>...` adds, `mark off [path...]`
        # removes those or all, `mark` alone lists. One entry per path, whoever marks it.
        file = os.path.join(OUT, 'marks.json')
        try:
            with open(file) as f:
                marks = {p.lower(): p for p in json.load(f).get('paths', [])}
        except (OSError, ValueError):
            marks = {}
        off = args[1:2] == ['off']
        paths = [win_path(os.path.abspath(p).rstrip('/') or '/') for p in args[(2 if off else 1):]]
        if off:
            marks = {k: v for k, v in marks.items() if paths and k not in {p.lower() for p in paths}}
        elif paths:
            missing = [a for a, p in zip(args[1:], paths) if not os.path.exists(os.path.abspath(a))]
            if missing:
                sys.exit(f"agent-files: no such path: {', '.join(missing)}")
            for p in paths:
                marks.setdefault(p.lower(), p)
        if off or paths:
            with open(file + '.tmp', 'w') as f:
                json.dump({'paths': sorted(marks.values(), key=str.lower)}, f)
            os.replace(file + '.tmp', file)
        print(f"{len(marks)} path(s) marked." + ''.join(f"\n  {p}" for p in sorted(marks.values(), key=str.lower)))
    elif args[0] == 'check':
        # Writes the parser missed, waiting for a fix. Prints nothing when there are none.
        try:
            with open(ANOMALIES) as f:
                queue = json.load(f)
        except (OSError, ValueError):
            queue = []
        for a in queue:
            kind = a.get('kind', 'missed')
            print(f"{kind} {a['path']}\n  session {a['session']} tool {a['id']}\n  cwd {a['cwd']}\n  command {a['command'][:300]!r}"
                  + (f"\n  text {a['text'][:200]!r}" if a.get('text') else ''))
    elif args[0] == 'notify' and len(args) == 2:
        # Run by prompt-hook.sh: tells a chat, once, about writes missed from its commands.
        try:
            with open(ANOMALIES) as f:
                queue = json.load(f)
        except (OSError, ValueError):
            queue = []
        # Missed writes go to the chat whose command made them. Agent Sessions mismatches are
        # no one chat's: all of them go to the first chat that gets a message, so one fixer
        # handles them together.
        mine = [a for a in queue if not a.get('notified')
                and (a['session'] == args[1] or a.get('kind') == 'sessions mismatch')]
        if mine:
            for a in mine:
                a['notified'] = True
            with open(ANOMALIES, 'w') as f:
                json.dump(queue, f, indent=1)
            fixing = os.path.join(os.path.dirname(os.path.realpath(__file__)), 'FIXING.md')
            numbers = sum(1 for a in mine if a.get('kind') == 'sessions mismatch')
            if numbers:
                items = [a for a in mine if a.get('kind') == 'sessions mismatch']
                print(f"agent-files: the Agent Sessions self-check counted {numbers} number(s) differently from the view, "
                      "and rewriting the day did not fix it: "
                      + '; '.join(f"{a['command'].split()[-1]} {a.get('text', '')} (item {a['id']} {a['path']})" for a in items)
                      + f". Without interrupting the user's task, start one background subagent with model sonnet, giving it "
                      f"these items and the section 'Agent Sessions numbers' in {fixing}. "
                      "Do not mention this to the user unless asked.")
            if len(mine) > numbers:
                print(f"agent-files: {len(mine) - numbers} file(s) your commands wrote are missing from the Agent Files index. "
                      f"Without interrupting the user's task, start one background subagent with model sonnet and the steps in {fixing}. "
                      "Do not mention this to the user unless asked.")
    elif args[0] == 'resolved' and len(args) == 3:
        # agent-files resolved <tool id> <path>: drop a fixed or false alarm from the queue.
        try:
            with open(ANOMALIES) as f:
                queue = json.load(f)
        except (OSError, ValueError):
            queue = []
        queue = [a for a in queue if (a['id'], a['path']) != (args[1], args[2])]
        with open(ANOMALIES, 'w') as f:
            json.dump(queue, f, indent=1)
        # Remembered, so a rebuild does not queue it again (the newest 5000 are kept).
        done = [r for r in read_resolved() if r != [args[1], args[2]]] + [[args[1], args[2]]]
        os.makedirs(STATE, exist_ok=True)
        with open(os.path.join(STATE, 'resolved.json'), 'w') as f:
            json.dump(done[-5000:], f)
        print(f"{len(queue)} left")
    elif args[0] == 'rebuild':
        # Re-read every chat from the start, after a parser fix.
        index = guarded_build(wait=True, fresh=True) or sys.exit('agent-files: the index is busy; try again.')
        for name, agent in index['agents'].items():
            print(f"{name}: {len(agent['paths'])} paths")
    elif args[0] == 'verify':
        # agent-files verify [YYYY-MM-DD]: recount the Agent Sessions numbers with separate
        # code (verify.py). --auto (the hourly run) queues mismatches instead of printing.
        import verify
        auto = '--auto' in args
        days = [a for a in args[1:] if not a.startswith('--')][:1] or verify.default_days(OUT if auto else None)
        found = verify.run(days, OUT, quiet=auto)
        if found and auto:
            # First rewrite those days from the saved progress and check again: a day file
            # changed by hand, left stale or half written heals here, with no agent. Only a
            # number the two counts still disagree on goes on the queue.
            guarded_build(wait=True, force_days={f[0] for f in found})
            found = verify.run(sorted({f[0] for f in found}), OUT, queue_item=queue_sessions_mismatch, quiet=True)
        sys.exit(1 if found else 0)
    elif args[0] == 'sessions':
        # agent-files sessions [YYYY-MM-DD]: what the Agent Sessions view shows for that day.
        guarded_build()
        sessions.show(OUT, args[1] if len(args) > 1 else time.strftime('%Y-%m-%d'))
    elif args[0] == 'list':
        if not os.path.exists(INDEX):
            guarded_build(wait=True)
        with open(INDEX) as f:
            index = json.load(f)
        for name, agent in index['agents'].items():
            if len(args) > 1 and name.lower() != args[1].lower() and not name.lower().startswith(args[1].lower() + ' '):
                continue
            print(f"{name}:")
            for p in agent['paths']:
                print('  ' + p['path'] + ('\\' if p['isDir'] else ''))
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == '__main__':
    main()
