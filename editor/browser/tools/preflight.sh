#!/usr/bin/env bash
# Read-only install gate. No build, process control, editor launch, or file writes.
set -euo pipefail
exec python3 -I - "$0" "$@" <<'PY'
import argparse
import json
from pathlib import Path
import re
import sys

script = Path(sys.argv[1]).resolve()
repo = script.parents[2]
parser = argparse.ArgumentParser(description='Read-only checks on a working-edition staged editor before installation.')
parser.add_argument('stage', nargs='?', type=Path, default=Path.home()/'agent-editor/build/stage-source')
args = parser.parse_args(sys.argv[2:])
stage = args.stage.expanduser().resolve()
app = stage/'resources/app'
config_path = repo/'build/config.json'
sources = {
    'local.agent-browser': repo/'browser/extension',
    'local.colony': repo.parent/'claude code/pinned-buddy/colony/extension',
}
required = ('local.agent-browser', 'local.colony', 'local.agent-files', 'local.agent-tabs',
            'local.agent-roster', 'local.voice-library', 'local.dictations')
results, documents = [], {}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    if path not in documents:
        require(not path.is_symlink(), f'symlink is not a staged JSON file: {path}')
        value = json.loads(path.read_text(encoding='utf-8'))
        require(isinstance(value, dict), f'expected JSON object: {path}')
        documents[path] = value
    return documents[path]


def check(name, inspect):
    try:
        evidence = inspect()
        status = 'PASS'
    except (OSError, ValueError, KeyError, TypeError) as error:
        evidence = ' '.join(str(error).split())
        status = 'FAIL'
    results.append(status)
    print(f'{status} {name}: {evidence}', flush=True)


def extension(ident):
    folder = app/'extensions'/ident
    require(folder.is_dir() and not folder.is_symlink(), f'missing extension directory or symlink: {folder}')
    package = read_json(folder/'package.json')
    require(f"{package.get('publisher')}.{package.get('name')}" == ident, f'package identity mismatch: {folder}/package.json')
    main = package.get('main')
    require(isinstance(main, str) and bool(main.strip()), f'package has no main: {folder}/package.json')
    entry = folder/main
    require(not entry.is_symlink(), f'main is a symlink: {entry}')
    require(entry.resolve().is_relative_to(folder.resolve()), f'main escapes extension folder: {main}')
    require(entry.is_file(), f'main is missing: {entry}')
    return f'{folder}/package.json parses; main {main} exists'


def files(folder):
    require(folder.is_dir() and not folder.is_symlink(), f'missing directory or symlink: {folder}')
    found = {}
    for path in folder.rglob('*'):
        require(not path.is_symlink(), f'symlink prevents standalone stage verification: {path}')
        if path.is_file():
            found[path.relative_to(folder).as_posix()] = path
        else:
            require(path.is_dir(), f'not a regular file or directory: {path}')
    require(bool(found), f'no files: {folder}')
    return found


def identical(ident):
    source = files(sources[ident])
    target = files(app/'extensions'/ident)
    missing, extra = sorted(source.keys() - target.keys()), sorted(target.keys() - source.keys())
    require(not missing and not extra, f'file inventory differs; missing={missing}; extra={extra}')
    mismatches = []
    for name, original in source.items():
        with original.open('rb') as left, target[name].open('rb') as right:
            while True:
                chunk = left.read(1024 * 1024)
                other = right.read(1024 * 1024)
                if chunk != other:
                    mismatches.append(name)
                    break
                if not chunk:
                    break
    require(not mismatches, f'byte differences: {mismatches}')
    return f'{len(source)} files byte-identical, exact file inventory; source {sources[ident]}'


product_path = app/'product.json'


def product_field(key, expected):
    actual = read_json(product_path).get(key)
    require(actual == expected, f'{key}={actual!r}; required {expected!r} (working edition)')
    return f'{key}={actual!r}'


def proposal():
    enabled = read_json(product_path).get('extensionEnabledApiProposals', {})
    require(isinstance(enabled, dict), 'extensionEnabledApiProposals must be an object')
    browser = enabled.get('local.agent-browser')
    require(isinstance(browser, list) and 'browser' in browser, "local.agent-browser must list proposal 'browser'")
    return 'local.agent-browser includes browser'


bundle_path = app/'out/vs/workbench/workbench.desktop.main.js'


def bundle():
    if bundle_path not in documents:
        documents[bundle_path] = bundle_path.read_bytes()
    return documents[bundle_path]


def marker(value):
    require(value.encode() in bundle(), f'{value!r} missing from {bundle_path}')
    return f'{value!r} in {bundle_path}'


def page_list():
    pattern = rb'''\[\s*["']voiceLibrary["']\s*,\s*["']agentRoster["']\s*,\s*["']dictations["']\s*,\s*["']colony["']\s*\]'''
    match = re.search(pattern, bundle())
    require(match is not None, f'page list voiceLibrary/agentRoster/dictations/colony missing from {bundle_path}')
    return match[0].decode()


def working_identity():
    expected = read_json(config_path).get('product')
    require(isinstance(expected, dict), 'build config product must be an object')
    keys = ('nameLong', 'applicationName', 'win32MutexName', 'win32AppUserModelId',
            'win32DirName', 'win32NameVersion', 'win32RegValueName', 'urlProtocol', 'tunnelApplicationName')
    product = read_json(product_path)
    differences = []
    for key in keys:
        require(isinstance(expected.get(key), str) and bool(expected[key]), f'working identity missing from build config: {key}')
        if product.get(key) != expected[key]:
            differences.append(f'{key}={product.get(key)!r}, required {expected[key]!r}')
    require(not differences, '; '.join(differences))
    return ', '.join(f'{key}={product[key]!r}' for key in keys)


def browser_config():
    entries = read_json(config_path).get('builtin_extensions')
    require(isinstance(entries, list), 'builtin_extensions must be a list')
    expected = sources['local.agent-browser'].resolve()
    matches = [entry for entry in entries if isinstance(entry, dict) and isinstance(entry.get('src'), str)
               and Path(entry['src']).expanduser().resolve() == expected]
    require(len(matches) == 1, f'builtin_extensions must list browser source once: {expected}; found {len(matches)}')
    return f'builtin_extensions lists {expected}'


print(f'Stage: {stage}\nSource config: {config_path}', flush=True)
for ident in required:
    check(ident + ' package and main', lambda ident=ident: extension(ident))
for ident in sources:
    check(ident + ' source integrity', lambda ident=ident: identical(ident))
check('product.json parses', lambda: f'{product_path}: {len(read_json(product_path))} keys')
check('browser proposed API', proposal)
check('working editor name', lambda: product_field('nameShort', 'Agent Editor'))
check('working editor data folder', lambda: product_field('dataFolderName', '.agent-editor'))
check('working editor identity', working_identity)
check('browser command patch', lambda: marker('agentEditor.browser.open'))
check('lite-mode patch', lambda: marker('AgentEditor.setLiteMode'))
check('page list contains Colony', page_list)
check('build/config.json parses', lambda: f'{config_path}: {len(read_json(config_path))} keys')
check('browser extension configured', browser_config)
passed = results.count('PASS')
print(f'{passed}/{len(results)} passed')
sys.exit(0 if passed == len(results) else 1)
PY
