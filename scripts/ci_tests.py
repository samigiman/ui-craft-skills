"""Run discovery in CI. Treat any missing, skipped or suppressed check as incomplete."""
from pathlib import Path
import sys
import unittest


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


def main():
    root = Path(__file__).resolve().parents[1]
    suite = unittest.defaultTestLoader.discover(str(root / "tests"))
    names = [test.id() for test in flatten(suite)]
    required = {
        "test_clients.ClientTests.test_claude_stop",
        "test_clients.ClientTests.test_codex_stop",
        "test_clients.ClientTests.test_unarmed",
        "test_clients.ClientTests.test_missing_registration",
        "test_clients.ClientTests.test_duplicate_registration",
        "test_clients.ClientTests.test_failing_client_cannot_report_success",
        "test_stop.StopHookTests.test_unchanged_checkout_does_not_block",
        "test_stop.StopHookTests.test_missing_task_does_not_activate",
        "test_stop.StopHookTests.test_identical_failure_stops_without_a_second_retry",
        "test_stop.StopHookTests.test_four_distinct_failures_allow_only_three_retries",
        "test_stop.StopHookTests.test_corrected_change_passes",
        "test_stop.StopHookTests.test_new_edit_invalidates_pass",
        "test_stop.StopHookTests.test_empty_skill_directory_invalidates_pass",
        "test_stop.StopHookTests.test_changed_session_cannot_continue",
        "test_stop.StopHookTests.test_modified_validator_cannot_run_or_certify",
        "test_tools.ScannerTests.test_candidates_and_source_integrity",
        "test_tools.ScannerTests.test_ordinary_style_is_not_a_quality_verdict",
        "test_tools.ScannerTests.test_excluded_paths_and_symlinks",
        "test_tools.ScannerTests.test_limits_are_explicit",
        "test_tools.ScannerTests.test_missing_source_is_an_error",
        "test_tools.InstallerTests.test_dry_run_does_not_create_destination",
        "test_tools.InstallerTests.test_selected_install_matches_source",
        "test_tools.InstallerTests.test_conflict_preflight_preserves_all_existing_content",
        "test_tools.InstallerTests.test_unknown_or_traversing_names_are_rejected",
        "test_tools.InstallerTests.test_all_skills_install_and_repeat_refuses",
        "test_verification.VerificationTests.test_valid_project",
        "test_verification.VerificationTests.test_invalid_frontmatter",
        "test_verification.VerificationTests.test_broken_local_link",
        "test_verification.VerificationTests.test_duplicate_metadata",
        "test_verification.VerificationTests.test_existing_file_outside_project",
        "test_verification.VerificationTests.test_missing_validator",
        "test_verification.VerificationTests.test_missing_required_suite",
        "test_verification.VerificationTests.test_empty_suite",
        "test_verification.VerificationTests.test_skipped_test_among_passing_tests",
    }
    if len(set(names)) != len(names) or not required.issubset(names):
        return 2
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if result.skipped or result.expectedFailures or result.testsRun != len(names):
        return 2
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
