"""Exercise both registered project commands without external services or live clients."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = ('.claude/settings.json', '.codex/hooks.json')
DOCUMENT = 'skills/ui-deslop/SKILL.md'


class ClientTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='client test ')
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.home = base / 'example user'
        self.home.mkdir(mode=0o700)
        self.env = {'HOME': str(self.home), 'PATH': os.defpath, 'LANG': 'C.UTF-8'}
        self.root = base / 'project'
        shutil.copytree(ROOT, self.root, ignore=shutil.ignore_patterns(
            '.git', '.venv', '.env*', '*cache*', '*.pyc', '*.local.json', 'node_modules'))
        self.doc = self.root / DOCUMENT
        self.adapter = self.home / '.local/share/ui-craft-skills/stop-v1/review_stop.py'

    def invoke(self, *args, expected=0):
        run = subprocess.run([sys.executable, '-I', '-B', *args], cwd=self.root,
                             env=self.env, capture_output=True, timeout=40)
        self.assertEqual(run.returncode, expected)
        return run.stdout

    def command(self, config):
        data = json.loads((self.root / config).read_text())
        self.assertEqual(set(data), {'hooks'})
        self.assertEqual(set(data['hooks']), {'Stop'})
        return data['hooks']['Stop'][0]['hooks'][0]['command']

    def dispatch(self, config, active=False):
        event = {'hook_event_name': 'Stop', 'cwd': str(self.root), 'session_id': 'fixture',
                 'stop_hook_active': active}
        run = subprocess.run(['/bin/sh', '-c', self.command(config)], env=self.env,
                             cwd=self.root, input=json.dumps(event).encode(),
                             capture_output=True, timeout=40)
        self.assertEqual(run.returncode, 0)
        return json.loads(run.stdout)

    def exercise(self, config):
        self.invoke('scripts/review_client.py', 'setup')
        self.invoke('scripts/review_client.py', 'setup')
        task = json.loads(self.invoke(self.adapter, 'arm', DOCUMENT))['task']
        self.env['UI_REVIEW_TASK'] = task
        original = self.doc.read_text()
        self.doc.write_text(original + '\n[Missing](missing.md)\n')
        self.assertEqual(self.dispatch(config)['decision'], 'block')
        self.doc.write_text(original + '\nChecked fixture.\n')
        self.assertEqual(self.dispatch(config, True), {})
        status = json.loads(self.invoke(self.adapter, 'status'))
        self.assertEqual(status['status'], 'pass')
        self.assertEqual(status['retries'], 1)
        self.assertEqual([row['code'] for row in status['events']], ['validation', 'ok'])
        del self.env['UI_REVIEW_TASK']
        self.invoke('scripts/review_client.py', 'setup', expected=2)

    def test_claude_stop(self):
        self.exercise(CONFIGS[0])

    def test_codex_stop(self):
        self.exercise(CONFIGS[1])

    def test_unarmed(self):
        for config in CONFIGS:
            self.assertEqual(self.dispatch(config), {})
        self.assertFalse(self.adapter.exists())

    def test_missing_registration(self):
        (self.root / CONFIGS[1]).unlink()
        self.invoke('scripts/review_client.py', 'setup', expected=2)
        self.assertFalse(self.adapter.exists())

    def test_duplicate_registration(self):
        shutil.copyfile(self.root / CONFIGS[0], self.root / '.claude/settings.local.json')
        self.invoke('scripts/review_client.py', 'setup', expected=2)
        self.assertFalse(self.adapter.exists())

    def test_failing_client_cannot_report_success(self):
        # A stand-in for a client that exits abnormally after a passing Stop.
        client = self.home / 'codex'
        client.write_text('#!/bin/sh\n' +
                          'echo "\\nChecked fixture." >> ' + DOCUMENT + '\n' +
                          'printf \'{"hook_event_name":"Stop","cwd":"%s","session_id":"test",'
                          '"stop_hook_active":false}\\n\' "$PWD" | ( ' +
                          self.command(CONFIGS[1]) + ' )\nexit 1\n')
        client.chmod(0o700)
        self.env['PATH'] = str(self.home) + os.pathsep + os.defpath
        output = self.invoke('scripts/review_client.py', 'codex', DOCUMENT, expected=2)
        self.assertEqual(json.loads(output.splitlines()[-1])['code'], 'client_exit')
        records = list(self.adapter.parent.glob('*/state.json'))
        self.assertEqual(len(records), 1)
        self.assertEqual(json.loads(records[0].read_bytes())['status'], 'pass')
