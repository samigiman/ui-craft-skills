# What validation establishes

| Check | Establishes | Does not establish |
| --- | --- | --- |
| `scripts/validate.py` | Six expected skill folders, valid frontmatter, consistent UI metadata and resolvable local links. | Good visual judgement or complete agent compatibility. |
| Scanner behavior tests | Read-only source triage, bounded output, exclusions and no quality verdict. | Detection of AI authorship or all visual problems. |
| Installer tests | Correct copying, visible dry run, explicit selection, no overwrite and preflight conflict handling. | Automatic skill discovery in every agent/version. |
| CI | Those automated checks passed for the tested commit/runtime. | A real application's accessibility, responsiveness or client approval. |

The instructions call for rendered comparison and actual task-state checks when
used on a project. This repository does not bundle an independent evaluation of
model design quality or claim measurable conversion improvements.

The examples are generalized instructional cases. No client assets, private
conversation exports, account identifiers or local machine audit manifests are
included in this public collection.

Installation and helper execution use only the Python standard library. Structural
validation needs the development dependency in `requirements-dev.txt`.

## Offline project check

Use a clean reviewed checkout and the development dependency pinned in
`requirements-dev.txt`. From the root run `python3 -I -B scripts/check.py`.
Exit 0 means structure and the ten required behavior tests passed. Exit 1
indicates a defect. Exit 2 is incomplete evidence, including an unavailable
dependency, timeout, missing case or skipped test. The command suppresses
child diagnostics. Inspect failures separately in a trusted environment.
The checker is for reviewed code. Python isolation and temporary directories
do not restrict network or filesystem privileges.

CI repeats this command and runs `python3 -I -B scripts/ci_tests.py` on the
full suite. The final Required verification job accepts a successful matrix
only. A job definition is insufficient to protect a branch. Verify both
runtime results on the exact PR revision and configure the required status
separately after observing a passing PR and a controlled failing example.
Treat absent, cancelled, neutral and skipped evidence as unverified.
Require independent review of the workflow, permission settings, scripts,
tests and dependency pins. Do not allow a change to these files to establish
its own approval. Use a separate trusted review process when working alone.

## Optional Stop adapter

Use a reviewed, clean, disposable checkout on macOS or Linux. The adapter
supports a single existing skill document in an explicitly authorized edit.
No local hook is enabled by checkout. Do not install hooks from an unreviewed
pull request. The adapter records digests, time, codes and a hashed session
reference outside the project. It never edits the document. On eligible
validation failures it asks the editing agent for one correction and then
tests the new bytes. A task permits up to three requests, lasts an hour and
stops earlier on repeated state, changed control files or uncertain evidence.
The local record is advisory. An independent environment must check the
submitted bytes before accepting any change.

1. Review the code and chosen project. Run the offline command and full
   suite. Keep the Python environment outside the project or in .venv.
2. Run `python3 -I -B scripts/review_stop.py snippet /absolute/new-private-dir`
   using a new path outside the checkout. Review the printed JSON. Merge the
   new Stop entry into the intended local client configuration before preparing
   the baseline. Codex uses .codex/hooks.json and Claude Code supports
   .claude/settings.local.json. Keep these machine-specific settings local.
   Preserve existing entries. Then run
   `python3 -I -B scripts/review_stop.py prepare /absolute/new-private-dir`
   with the same interpreter and path. Compare the output with the reviewed
   definition. Only enable it after client review and trust. A configuration
   change requires a fresh baseline.
3. Run `python3 -I -B /absolute/new-private-dir/review_stop.py arm skills/ui-deslop/SKILL.md`
   from the project root, substituting the authorized skill. Pass the returned
   task token as UI_REVIEW_TASK to that edit session only. Start in the project
   root. Do not arm a review-only session. Each Stop event must supply the
   same root and session. Pending or missing evidence cannot certify success.
4. With that token in the environment, run
   `python3 -I -B /absolute/new-private-dir/review_stop.py status`.
   Only a zero exit for the unchanged checked tree means pass. Check each
   new task against a fresh reviewed baseline. Unset UI_REVIEW_TASK at the
   end. To remove, unregister only the added hook and archive the private
   evidence. No repository access token or deployment credential is needed.
