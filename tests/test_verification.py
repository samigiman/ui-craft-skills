"""Exercise the verification command in disposable project copies."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MARKER = "UNTRUSTED_FIXTURE_DIAGNOSTIC_53917"
FILES = (
    "scripts/check.py", "scripts/validate.py", "scripts/install.py", "tests/test_tools.py",
    "requirements-dev.txt", "README.md", "README.az.md", "CONTRIBUTING.md", "LICENSE",
    "docs/examples.md", "docs/validation.md", "docs/assets/banner.svg",
)


class VerificationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name)
        for relative in FILES:
            target = self.project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)
        shutil.copytree(
            ROOT / "skills", self.project / "skills",
            ignore=shutil.ignore_patterns(".git", ".venv", "venv", "*cache*", "*.pyc", ".env*"),
        )
        self.suite = self.project / "tests/test_tools.py"

    def check_result(self, exit_code, status, code=None):
        result = subprocess.run(
            [sys.executable, "-I", "-B", "scripts/check.py"],
            cwd=self.project, capture_output=True, timeout=45,
        )
        self.assertFalse(MARKER.encode() in result.stdout + result.stderr, "Leaked fixture output")
        self.assertFalse(result.stderr, "Unexpected diagnostic output on stderr")
        self.assertEqual(result.returncode, exit_code)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], status)
        self.assertIsInstance(report["code"], str)
        self.assertTrue(report["code"].strip())
        if code is not None:
            self.assertEqual(report["code"], code)

    def test_valid_project(self):
        self.check_result(0, "pass", "ok")

    def test_invalid_frontmatter(self):
        skill = self.project / "skills/product-ui-direction/SKILL.md"
        skill.write_text(f"---\nname: invalid: {MARKER}\n---\n", encoding="utf-8")
        self.check_result(1, "fail", "validation")

    def test_broken_local_link(self):
        with (self.project / "README.md").open("a", encoding="utf-8") as readme:
            readme.write(f"\n[Missing document](docs/{MARKER}.md)\n")
        self.check_result(1, "fail", "validation")

    def test_duplicate_metadata(self):
        doc = self.project / "skills/ui-deslop/SKILL.md"
        text = doc.read_text(encoding="utf-8")
        doc.write_text(text.replace("name: ui-deslop", "name: other\nname: ui-deslop"), encoding="utf-8")
        self.check_result(1, "fail", "validation")

    def test_existing_file_outside_project(self):
        with tempfile.NamedTemporaryFile() as external:
            with (self.project / "README.md").open("a", encoding="utf-8") as readme:
                readme.write(f"\n[Outside]({external.name})\n")
            self.check_result(1, "fail", "validation")

    def test_missing_validator(self):
        (self.project / "scripts/validate.py").unlink()
        self.check_result(2, "incomplete")

    def test_missing_required_suite(self):
        self.suite.unlink()
        self.check_result(2, "incomplete")

    def test_empty_suite(self):
        self.suite.write_text(f"print({MARKER!r})\n", encoding="utf-8")
        self.check_result(2, "incomplete")

    def test_skipped_test_among_passing_tests(self):
        original = self.suite.read_text(encoding="utf-8")
        self.suite.write_text(
            "import unittest\n\n"
            "class RequiredCheck(unittest.TestCase):\n"
            f"    @unittest.skip({MARKER!r})\n"
            "    def test_required(self):\n"
            "        pass\n\n" + original, encoding="utf-8",
        )
        self.check_result(2, "incomplete")


if __name__ == "__main__":
    unittest.main()
