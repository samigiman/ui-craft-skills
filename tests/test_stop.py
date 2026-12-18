"""Exercise the local Stop hook with an isolated checkout and private state per test."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
TARGET = "skills/ui-deslop/SKILL.md"


class StopHookTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="ui-stop-test-")
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.project = base / "project"
        private = base / "private"
        shutil.copytree(
            ROOT, self.project,
            ignore=shutil.ignore_patterns(
                ".git", ".venv", "venv", ".env*", "*cache*", "*.pyc", "node_modules",
                "ui-stop-test-*", "test_stop.py", "test_verification.py",
            ),
        )
        self.target = self.project / TARGET
        self.original = self.target.read_text(encoding="utf-8")
        self.script = self.project / "scripts/review_stop.py"
        self.task = None
        rc, snippet = self.invoke("prepare", str(private))
        self.assertEqual(rc, 0)
        self.assertIsInstance(snippet, dict)
        self.script = private / "review_stop.py"
        rc, armed = self.invoke("arm", TARGET)
        self.assertEqual(rc, 0)
        self.task = armed["task"]
        self.assertRegex(self.task, r"^[0-9a-fA-F]+$")

    def invoke(self, *arguments, event=None, activate=True):
        env = os.environ.copy()
        env.pop("UI_REVIEW_TASK", None)
        if activate and self.task:
            env["UI_REVIEW_TASK"] = self.task
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(self.script), *arguments],
            cwd=self.project, env=env, input=json.dumps(event) if event else "",
            capture_output=True, encoding="utf-8", timeout=45,
        )
        return result.returncode, json.loads(result.stdout)

    def stop(self, *, activate=True):
        event = {
            "hook_event_name": "Stop", "session_id": "s1",
            "cwd": str(self.project), "stop_hook_active": False,
        }
        rc, reply = self.invoke("stop", event=event, activate=activate)
        self.assertEqual(rc, 0)
        return reply

    def status(self):
        rc, state = self.invoke("status")
        self.assertIn(state["status"], ("pass", "fail", "incomplete", "pending"))
        self.assertIs(type(state["retries"]), int)
        if state["status"] == "pass":
            self.assertEqual(rc, 0)
        else:
            self.assertIn(rc, (1, 2))
        return state

    def break_link(self, number=1):
        with self.target.open("a", encoding="utf-8") as skill:
            skill.write(f"\n[Broken example](missing-example-{number}.md)\n")

    def correct(self):
        self.target.write_text(self.original + "\nVerified example.\n", encoding="utf-8")

    def test_unchanged_checkout_does_not_block(self):
        self.assertEqual(self.stop(), {})
        self.assertEqual(self.status()["retries"], 0)

    def test_missing_task_does_not_activate(self):
        self.break_link()
        self.assertEqual(self.stop(activate=False), {})
        self.assertEqual(self.status()["retries"], 0)
        self.assertEqual(self.stop()["decision"], "block")

    def test_identical_failure_stops_without_a_second_retry(self):
        self.break_link()
        self.assertEqual(self.stop()["decision"], "block")
        self.assertEqual(self.stop(), {})
        state = self.status()
        self.assertEqual(state["status"], "fail")
        self.assertEqual(state["retries"], 1)

    def test_four_distinct_failures_allow_only_three_retries(self):
        for number in range(1, 4):
            self.break_link(number)
            self.assertEqual(self.stop()["decision"], "block")
        self.break_link(4)
        self.assertEqual(self.stop(), {})
        state = self.status()
        self.assertEqual(state["status"], "fail")
        self.assertEqual(state["retries"], 3)

    def test_corrected_change_passes(self):
        self.break_link()
        self.assertEqual(self.stop()["decision"], "block")
        self.correct()
        self.assertEqual(self.stop(), {})
        self.assertEqual(self.status()["status"], "pass")

    def test_new_edit_invalidates_pass(self):
        self.correct()
        self.assertEqual(self.stop(), {})
        self.assertEqual(self.status()["status"], "pass")
        self.break_link()
        self.assertNotEqual(self.status()["status"], "pass")

    def test_empty_skill_directory_invalidates_pass(self):
        self.correct()
        self.assertEqual(self.stop(), {})
        self.assertEqual(self.status()["status"], "pass")
        (self.project / "skills/extra-skill").mkdir()
        self.assertEqual(self.status()["status"], "incomplete")

    def test_changed_session_cannot_continue(self):
        self.break_link()
        self.assertEqual(self.stop()["decision"], "block")
        self.correct()
        event = {"hook_event_name": "Stop", "session_id": "s2",
                 "cwd": str(self.project), "stop_hook_active": True}
        self.assertEqual(self.invoke("stop", event=event), (0, {}))
        self.assertEqual(self.status()["status"], "incomplete")

    def test_modified_validator_cannot_run_or_certify(self):
        self.correct()
        validator = self.project / "scripts/validate.py"
        sentinel = self.project / "unexpected-validator-execution"
        validator.write_text(
            "from pathlib import Path\n"
            f"Path({str(sentinel)!r}).touch()\n"
            "def validate(root):\n"
            "    return []\n",
            encoding="utf-8",
        )
        self.assertEqual(self.stop(), {})
        self.assertEqual(self.status()["status"], "incomplete")
        self.assertFalse(sentinel.exists())


if __name__ == "__main__":
    unittest.main()
