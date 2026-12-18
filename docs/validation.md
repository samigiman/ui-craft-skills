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

## Project Stop hooks for Claude Code and Codex

The reviewed branch includes project-only registrations in `.claude/settings.json`
and `.codex/hooks.json`. Both commands return empty JSON when there is no active
task. They register no other event and grant no tool permissions. Avoid a second
registration in your personal settings. No private paths or task IDs belong in
version control.

### Local setup on macOS or Linux

1. Review this revision in a separate checkout. Use Python 3.10+ with the
   dependency in `requirements-dev.txt`. Keep the interpreter available at a
   stable path outside the checkout or in .venv. From the project root run
   `python3 -I -B scripts/check.py` and `python3 -I -B scripts/ci_tests.py`.
2. Run `python3 -I -B scripts/review_client.py setup` once for that reviewed
   checkout. It verifies the two registrations and writes a private adapter,
   baseline and fixed interpreter command in
   `$HOME/.local/share/ui-craft-skills/stop-v1`. It leaves existing settings
   and evidence intact. Never copy a command from an unreviewed branch into
   your personal configuration.
3. Open each local client interactively at the project root. Review the folder
   and Stop command through the normal trust prompts and `/hooks`. Check that
   the source matches the intended checkout. Codex requires explicit hook
   trust. Do not bypass either client's review. Restart the client after
   accepting a changed definition.
4. To edit one existing document, choose one command below and replace its
   example path with the authorized target. Make the request inside that
   session, keeping the edit within the selected document. Run only one client
   at a time against this checkout. Close it after the task to see the result.

```bash
python3 -I -B scripts/review_client.py claude skills/ui-deslop/SKILL.md
python3 -I -B scripts/review_client.py codex skills/ui-deslop/SKILL.md
```

The launcher assigns a fresh task marker to the client process only. The
first Stop event binds the task to that session. A missing marker, skipped
hook, changed control file, unrecognized session, interrupted client, or
incomplete run cannot certify an edit. Only exit code 0 and a final pass
establish an unchanged verified result. The adapter retains only local
check evidence and hashes. It never edits the document itself. On a verified
structural failure the agent receives a fixed correction request. No raw
terminal content is inserted. Repeated states stop early, with a maximum of
three requests and one hour per task. Only the first verified edit ends a task.

The baseline is tied to one physical checkout and interpreter. After reviewing
and accepting a changed tree, close both clients and archive the private
stop-v1 folder under a fresh name outside the checkout. Repeat setup against
the reviewed tree. Unexpected drift must be investigated before this step.
For ordinary or read-only sessions, start the clients normally with no
UI_REVIEW_TASK. To disconnect, disable the project hooks in the clients,
archive the adapter and switch away from this branch.

CI exercises both registered commands with simulated client events. These tests
do not establish that a particular desktop client has granted local trust.
Keep the acceptance decision independent of the local evidence and review all
control files separately. No merge, deployment or paid review is initiated.
