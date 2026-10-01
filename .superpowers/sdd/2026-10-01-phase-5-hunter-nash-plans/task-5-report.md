# Task 5 report — Single-stage extraction solver

## Outcome

Implemented `solve_single_stage(model, inputs)` using the shared equilibrium model's physical-segment tie-line query and the existing lever-rule geometry. The solver retains the exact equilibrium system, stores global and per-component residuals, verifies each against the configured balance tolerance, and reports controlled extrapolation in warnings. No UI, chart, SQLite, or mutation behavior was introduced.

## TDD evidence

- RED: before `single_stage.py` existed, the focal suite failed with 10 expected `ModuleNotFoundError` failures for the missing solver.
- GREEN: the focal suite passed, 10 tests.
- Hunter–Nash domain suite: 119 passed.
- Full suite: 443 passed, using cache disabled and a fresh external pytest base directory.
- `git diff --check`: passed for tracked content; staged-content check is run before commit.

Coverage includes weighted mixing, phase flow split, total and component residuals, interpolated/extrapolated provenance, warning generation, out-of-segment and ambiguous line failures, invalid and zero flows, and preservation of the immutable equilibrium system. Zero total flow is rejected by the existing positive-flow validation before geometric lever-rule evaluation; phase endpoints remain supported by the shared lever rule.

## Files

- `src/destilacion_playstore/features/hunter_nash/domain/single_stage.py`
- `tests/features/hunter_nash/domain/test_single_stage.py`
- `.superpowers/sdd/2026-10-01-phase-5-hunter-nash-plans/task-5-report.md`

## Concerns

No Task 5 contract blocker. The worktree already contained unrelated untracked pytest temporary directories; they were left untouched and excluded from the commit.

## Review fix — round 1/5

Strengthened the weighted-mixing regression to use 120 kg/h feed at the extract endpoint and 80 kg/h solvent at the raffinate endpoint. The test now asserts the component-wise weighted mixture, the recovered 120/80 kg/h extract/raffinate flows, and exactly one call to the real `tie_line_through` implementation with that mixture and `TieLineQuery.SEGMENT`. The method is wrapped for observation and still performs the actual equilibrium resolution.

Verification: focal single-stage tests 10 passed; Hunter–Nash domain tests 119 passed; full suite 443 passed (cache disabled, fresh external basetemp).
