"""Offline quick check. Use a reviewed checkout and an isolated Python environment."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {
    "ScannerTests.test_candidates_and_source_integrity",
    "ScannerTests.test_ordinary_style_is_not_a_quality_verdict",
    "ScannerTests.test_excluded_paths_and_symlinks",
    "ScannerTests.test_limits_are_explicit",
    "ScannerTests.test_missing_source_is_an_error",
    "InstallerTests.test_dry_run_does_not_create_destination",
    "InstallerTests.test_selected_install_matches_source",
    "InstallerTests.test_conflict_preflight_preserves_all_existing_content",
    "InstallerTests.test_unknown_or_traversing_names_are_rejected",
    "InstallerTests.test_all_skills_install_and_repeat_refuses",
}
OUTCOMES = {10: (0, "pass", "ok"), 11: (1, "fail", "validation"),
            12: (1, "fail", "behavior"), 13: (2, "incomplete", "missing_evidence"),
            14: (2, "incomplete", "missing_dependency"), 15: (2, "incomplete", "timeout")}


def module(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / file)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from cases(item)
        else:
            yield item


def worker():
    import yaml
    if yaml.__version__ != "6.0.3":
        return 14
    for name in ("scripts/validate.py", "scripts/install.py", "tests/test_tools.py",
                 "skills/ui-deslop/scripts/scan_ui_candidates.py"):
        path = ROOT / name
        if not path.is_file() or path.resolve() != path:
            return 13
    if any(p.is_symlink() for p in (ROOT / "skills").rglob("*")):
        return 13
    validator = module("structure", "scripts/validate.py")
    if validator.validate(ROOT) != []:
        return 11
    tests = module("behavior", "tests/test_tools.py")
    suite = unittest.TestLoader().loadTestsFromModule(tests)
    names = [test.id().removeprefix("behavior.") for test in cases(suite)]
    if not REQUIRED.issubset(names) or len(names) != len(set(names)):
        return 13
    result = unittest.TestResult()
    suite.run(result)
    if result.skipped or result.expectedFailures or result.testsRun != len(names):
        return 13
    return 10 if result.wasSuccessful() else 12


def main():
    # An absent worker, an ordinary zero exit, or a crash cannot certify a run.
    try:
        with tempfile.TemporaryDirectory(prefix="ui-check-") as scratch:
            env = {"HOME": scratch, "TMPDIR": scratch, "TMP": scratch, "TEMP": scratch,
                   "LANG": "C.UTF-8"}
            if os.name == "nt":
                env["SystemRoot"] = os.environ["SystemRoot"]
            code = subprocess.run(
                [sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--worker"],
                cwd=ROOT, env=env, timeout=20, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
            ).returncode
    except subprocess.TimeoutExpired:
        code = 15
    except (OSError, KeyError):
        code = 13
    rc, status, reason = OUTCOMES.get(code, OUTCOMES[13])
    print(json.dumps({"status": status, "code": reason}))
    return rc


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        try:
            raise SystemExit(worker())
        except ImportError:
            raise SystemExit(14)
    if len(sys.argv) != 1:
        print(json.dumps({"status": "incomplete", "code": "usage"}))
        raise SystemExit(2)
    raise SystemExit(main())
