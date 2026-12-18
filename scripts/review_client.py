"""Start a single opt-in document edit with a private, reviewed local verifier."""
import argparse
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'scripts' / 'review_stop.py'
STORE = Path.home() / '.local/share/ui-craft-skills/stop-v1'
ADAPTER = STORE / 'review_stop.py'
LAUNCHER = STORE / 'dispatch'
PYTHON = [sys.executable, '-I', '-B']
DISPATCH = 'if [ -z "${UI_REVIEW_TASK:-}" ]; then printf \'%s\\n\' \'{}\'; else exec /bin/sh "${HOME:?}/.local/share/ui-craft-skills/stop-v1/dispatch"; fi'


def require(test, message):
    if not test:
        raise ValueError(message)


def private_store():
    home = Path.home()
    require(home.is_absolute() and home.resolve() == home and home != ROOT,
            'Use a physical home directory.')
    require(ROOT not in STORE.parents and STORE not in ROOT.parents,
            'Keep private state outside the checkout.')
    for parent in (home, home / '.local', home / '.local/share', STORE.parent):
        if parent != home:
            parent.mkdir(mode=0o700, exist_ok=True)
        require(parent.is_dir() and not parent.is_symlink() and
                parent.stat().st_uid == os.getuid() and not parent.stat().st_mode & 0o022,
                'Use private, owned directories without links or third-party write access.')


def checked_json(args):
    result = subprocess.run(PYTHON + list(args), cwd=ROOT, stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=35, check=False)
    require(result.returncode == 0, 'The reviewed baseline or prerequisite check failed.')
    return json.loads(result.stdout)


def unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), 'Duplicate configuration key.')
    return data


def check_registration():
    expected = {'type': 'command', 'command': DISPATCH, 'timeout': 35}
    for name in ('.codex/hooks.json', '.claude/settings.json', '.claude/settings.local.json'):
        path = ROOT / name
        local = name.endswith('.local.json')
        if local and not path.exists() and not path.is_symlink():
            continue
        require(path.is_file() and path.resolve() == path and path.stat().st_size <= 262144,
                'An expected project configuration is missing or unsafe.')
        settings = json.loads(path.read_bytes(), object_pairs_hook=unique)
        entries = settings.get('hooks', {}).get('Stop', [])
        matches = [handler for group in entries for handler in group['hooks']
                   if 'ui-craft-skills/stop-v1/dispatch' in handler.get('command', '')]
        require(matches == ([] if local else [expected]) and
                (local or {'hooks': [expected]} in entries),
                'Review missing, modified or duplicate project Stop entries.')


def setup():
    require(Path.cwd().resolve() == ROOT and os.name == 'posix',
            'Start in the reviewed project root on macOS or Linux.')
    require(not os.environ.get('UI_REVIEW_TASK'), 'Finish the existing edit session first.')
    check_registration()
    private_store()
    command = shlex.join([*PYTHON, str(ADAPTER), 'stop'])
    launcher = 'exec ' + command + '\n'
    if not STORE.exists() and not STORE.is_symlink():
        snippet = checked_json([SOURCE, 'prepare', STORE])
        require(snippet['hooks']['Stop'][0]['hooks'][0]['command'] == command,
                'Unexpected verifier command.')
        with LAUNCHER.open('x', encoding='utf-8') as file:
            file.write(launcher)
    require(STORE.is_dir() and not STORE.is_symlink() and STORE.stat().st_uid == os.getuid()
            and not STORE.stat().st_mode & 0o077, 'Unsafe verifier folder.')
    for path in (LAUNCHER, ADAPTER, STORE / 'baseline.json'):
        require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1
                and path.stat().st_uid == os.getuid(), 'Unexpected private verifier file.')
    require(LAUNCHER.read_text() == launcher and ADAPTER.read_bytes() == SOURCE.read_bytes(),
            'The interpreter or verifier changed. Review before preparing a new baseline.')
    require(checked_json([ADAPTER, 'ready']) == {'status': 'ready'},
            'The project changed. Review it before preparing a new baseline.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('client', choices=['setup', 'codex', 'claude'])
    parser.add_argument('document', nargs='?')
    args = parser.parse_args()
    if args.client == 'setup':
        require(args.document is None, 'Setup takes no document.')
        setup()
        print('Local verifier ready. Review the project Stop entry in each client.')
        return 0
    require(args.document and re.fullmatch(r'skills/[a-z0-9-]+/SKILL\.md', args.document),
            'Select one existing skill document.')
    executable = shutil.which(args.client)
    require(executable and ROOT not in Path(executable).resolve().parents,
            'Install the official client outside this checkout first.')
    setup()
    task = checked_json([ADAPTER, 'arm', args.document])['task']
    require(re.fullmatch(r'[a-f0-9]{32}', task), 'Unexpected task identifier.')
    # The parent shell and other sessions never receive the task marker.
    env = dict(os.environ, UI_REVIEW_TASK=task)
    print('In scope for this edit:', args.document, flush=True)
    try:
        client_rc = subprocess.run([executable], cwd=ROOT, env=env, check=False).returncode
    except (KeyboardInterrupt, OSError):
        client_rc = 1
    result = subprocess.run(PYTHON + [ADAPTER, 'status'], cwd=ROOT, env=env,
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=10, check=False)
    state = json.loads(result.stdout)
    if client_rc:
        print(json.dumps({'status': 'incomplete', 'code': 'client_exit'}))
        return 2
    if result.returncode and state.get('status') == 'pass':
        print(json.dumps({'status': 'incomplete', 'code': 'status_exit'}))
        return 2
    print(json.dumps({key: state.get(key) for key in ('status', 'code', 'retries')}))
    if result.returncode or state.get('status') != 'pass':
        return 1 if state.get('status') == 'fail' else 2
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError, KeyboardInterrupt, subprocess.TimeoutExpired) as exc:
        print(str(exc) if type(exc) is ValueError else 'Local verification incomplete.', file=sys.stderr)
        raise SystemExit(2)
