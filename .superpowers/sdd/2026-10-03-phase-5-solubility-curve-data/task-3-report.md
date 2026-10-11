# Task 3 report — Solubility-sourced Hunter–Nash binodal

## Status

Implemented and committed as `feat: source binodal from solubility data`.

## Red evidence

Before production changes, added `test_equilibrium_system_stores_independent_solubility_and_projection_audits` and ran the required red command:

```text
uv run pytest tests/features/hunter_nash/domain/test_binodal_ordering.py tests/features/hunter_nash/domain/test_ordering.py tests/features/hunter_nash/domain/test_equilibrium.py tests/features/hunter_nash/application/test_use_cases.py -q -p no:cacheprovider --basetemp=.tmp/pytest-phase5-task3-red
```

Result: 77 passed, 1 failed. The expected failure was `system.binodal_ordering_audit is None`, demonstrating that equilibrium preparation did not yet use the solubility audit.

## Numerical architecture and audit

- `build_equilibrium_system()` keeps paired ordering and plait handling, orders `inputs.solubility_points`, and stores that `BinodalOrderingAudit`.
- Each branch uses its own normalized Cartesian arc-length parameter and a PCHIP built only from its solubility branch points. The common experimental tie-family parameter maps to independent branch parameters with PCHIP correspondence.
- Experimental endpoints are projected onto their declared branch by bounded scalar minimization on each interval plus explicit checks of every branch node. Cartesian residuals over `BINODAL_ENDPOINT_DISTANCE_TOL` are rejected with `TernaryEquilibriumError`.
- `TieLineProjectionAudit` preserves each original `ExperimentalTieLine`, both branch parameters, and both residuals. Projection order must be strict on each branch and must remain monotonic through an available plait continuation.
- Existing branch and tie-family safeguards remain active. The near-plait root-search bound was widened enough to avoid evaluating numerically degenerate tie lines at the closure itself.
- Synthetic smooth and academic fixtures gained independent fold samples. The part 3 case retains its prior assertion unchanged; its academic numeric mismatch is recorded below for Task 6.

## Files changed

- `equilibrium.py`: binodal construction from solubility data, endpoint projection audit, branch correspondence and continuation.
- `models.py`: immutable slotted `TieLineProjectionAudit` and stored system audit tuple.
- `tolerances.py`: centralized `BINODAL_ENDPOINT_DISTANCE_TOL = 5e-3`.
- `binodal_ordering.py`: estimated plait ties between nearest samples resolve deterministically; experimental plait ambiguity still rejects.
- `tests/features/hunter_nash/conftest.py`: independent fold samples for smooth, part 2, and part 3 academic data.
- `tests/features/hunter_nash/domain/test_equilibrium.py`: audit, tolerance, wrong-branch, endpoint-check, and updated branch-sourced assertions.
- `tests/features/hunter_nash/domain/test_single_stage.py`: consistent solubility data for its synthetic continuation case.

## Verification

Required focused command after implementation:

```text
uv run pytest tests/features/hunter_nash/domain/test_binodal_ordering.py tests/features/hunter_nash/domain/test_ordering.py tests/features/hunter_nash/domain/test_equilibrium.py tests/features/hunter_nash/application/test_use_cases.py -q -p no:cacheprovider --basetemp=.tmp/pytest-phase5-task3
```

Result: **80 passed**.

Broader diagnostic command:

```text
uv run pytest tests/features/hunter_nash/domain tests/features/hunter_nash/application/test_use_cases.py -q --tb=no -p no:cacheprovider --basetemp=.tmp/pytest-phase5-task3
```

Result: **207 passed, 1 failed**. The remaining failure is the pre-existing academic pinned assertion in `test_part3_integer_cascade_is_reconciled_before_flow_reconstruction`: the solubility-sourced curve produces minimum solvent `462.5529451168801`, while the older paired-endpoint regression expects `462.008086`. The brief explicitly defers repinning academic outputs to Task 6, so that assertion was not changed.

## Self-review and concerns

- Accepted experimental endpoints remain unchanged in the stored records; interpolated/model endpoints are evaluated on the solubility branches and reproduce them within the configured Cartesian tolerance.
- Projection checks include actual branch nodes, so an endpoint at a branch terminus is not missed by bounded minimization.
- The test fixtures now represent a shared fold independently from tie-line observations. The revised academic minimum solvent value requires review alongside other pinned academic outputs in Task 6.
- Only the deferred academic numeric regression remains red in the broader diagnostic suite; the exact focused verification requested by this task is green.

## Fix round 1

### Red evidence

Added integrated regressions for solubility-driven geometry, correspondence independence, plait continuity, exact projection tolerance, and invariance under shuffled inputs. Before changing production code, ran the focused domain/application command. Result: **82 passed, 1 failed**. The expected failure was `test_initial_extrapolation_is_sourced_from_solubility_branch`: moving experimental endpoints within the accepted projection tolerance changed the pre-first-line branch composition while solubility data stayed fixed.

### Changes

- Endpoint projection now samples 17 deterministic points in every PCHIP interval, refines each sampled local minimum, always includes branch nodes, and raises a controlled domain error if any refinement fails.
- Pre-start continuation evaluates the solubility PCHIP geometry; tie-line data only supplies the correspondence mapping.
- Plait continuation now proceeds from the final projected branch composition along the solubility PCHIP to its terminal solubility node, then closes continuously to the explicit or estimated plait composition. The exact closure composition matches the left limit numerically.
- Extrapolation bounds no longer derive coordinate limits from experimental tie-line endpoints. Tie-line root searches reduce their upper bound when paired branches become numerically degenerate near closure.
- Added integrated tests for changed solubility, changed correspondence with fixed curve geometry, exact tolerance acceptance, branch continuity, and shuffled solubility/tie-line invariance.

### Verification

Focused command:

```text
uv run pytest tests/features/hunter_nash/domain/test_binodal_ordering.py tests/features/hunter_nash/domain/test_ordering.py tests/features/hunter_nash/domain/test_equilibrium.py tests/features/hunter_nash/application/test_use_cases.py -q -p no:cacheprovider --basetemp=.tmp/pytest-phase5-task3-fix1
```

Result: **86 passed**.

Broad command:

```text
uv run pytest tests/features/hunter_nash/domain tests/features/hunter_nash/application/test_use_cases.py -q -p no:cacheprovider --basetemp=.tmp/pytest-phase5-broad-final
```

Result: **213 passed, 1 failed**. The sole failure remains `test_part3_integer_cascade_is_reconciled_before_flow_reconstruction`: the solubility-sourced result is `462.5529451168801`, while its deferred academic pinned value is `462.008086` (Task 6). No pinned value was changed.

### Files and commit

- `src/destilacion_playstore/features/hunter_nash/domain/equilibrium.py`
- `tests/features/hunter_nash/domain/test_equilibrium.py`
- This report.

Commit: `fix: preserve solubility binodal continuity`.

### Remaining concern

The academic minimum-solvent pinned result remains deferred to Task 6. The broader suite therefore is not fully green. Per the task plan, acceptance for this unit is the green focused domain/application suite; the academic value remains reported for independent Task 6 review and was not repinned.

## Fix round 2

### Red evidence

Added regressions for a nonterminal plait with continuity across the intermediate join and exact closure, active initial-continuation validation, closure crossing against nonadjacent branch geometry, and a narrow cubic projection minimum. Against the pre-fix round-2 code, the initial guard and plait tests failed because those routes were not validated; the projection test could not use an exhaustive stationary-point solver.

### Changes

- Endpoint projection now minimizes the squared Cartesian distance globally on each PCHIP interval by forming its degree-at-most-five stationary polynomial, retaining in-range real roots with centralized tolerances, and checking all roots and interval endpoints. Polynomial solve failures raise `TernaryEquilibriumError`.
- Initial continuation now validates monotone mapped branch progress; when it actually extrapolates beyond the PCHIP domain it also checks its path against nonadjacent solubility geometry. `_extrapolation_lower()` continues to probe through this same active validation.
- Plait closure validation checks each branch path for self-intersection, each bridge against nonadjacent segments of the opposite solubility branch, bridge/bridge overlap, and nonincreasing phase separation. Exact closure is validated at the closure parameter, including calls snapped from its left neighborhood.
- The nonterminal-plait fixture removes the shared terminal sample so that it exercises the intermediate branch-to-bridge join rather than a plait already present at the branch endpoint.

### Verification

Focal command:

```text
uv run pytest tests/features/hunter_nash/domain/test_binodal_ordering.py tests/features/hunter_nash/domain/test_ordering.py tests/features/hunter_nash/domain/test_equilibrium.py tests/features/hunter_nash/application/test_use_cases.py -q -p no:cacheprovider --basetemp=.tmp/pytest-phase5-task3-fix2
```

An initial run exposed a missing test import (**90 passed, 1 failed**, `NameError: TernaryEquilibriumError` in `test_initial_continuation_uses_active_no_reversal_validation`). After restoring it and applying the final validation-bound cache, the focal command completed: **91 passed** in 131.36 seconds.

Broad command:

```text
uv run pytest tests/features/hunter_nash/domain tests/features/hunter_nash/application/test_use_cases.py -q -p no:cacheprovider --basetemp=.tmp/pytest-phase5-broad-fix2
```

The known deferred academic mismatch remains unchanged: `test_part3_integer_cascade_is_reconciled_before_flow_reconstruction` expects `462.008086`, while the approved solubility-sourced result is `462.5529451168801`. This is reserved for Task 6; it is not xfailed, omitted, or repinned.

Final broad result after the closure tolerance and validation caching changes: **218 passed, 1 failed** in 182.58 seconds. The only failure is exactly `test_part3_integer_cascade_is_reconciled_before_flow_reconstruction`, with actual `462.5529451168801` versus pinned `462.008086`.

The first broad diagnostic run reached **218 passed, 1 failed** because a zero-length closure at a plait coincident with the terminal node was classified as collinear overlap; the check now requires nonzero vectors and uses a scale-aware angular tolerance. The academic test then completed and reached only its unchanged pinned-value assertion.

### Performance profile

The academic case initially took **614.97 s**. A 15-second faulthandler snapshot localized the hot path to `_roots → _extrapolation_lower → _composition → _continues_before_start`; a second snapshot showed repeated `_segments_cross` checks from `branch_intersections → brentq → _line_residual → _composition`. Endpoint bounds are now cached per branch, and continuations inside the validated lower-bound interval reuse that validation certificate while still entering the guard. The isolated academic test then completed in **5.30 s**, reaching only the deferred value mismatch (`462.5529451168801` vs `462.008086`).

### Concerns

- The existing academic pinned expectation is intentionally still the only known broad-suite failure and remains assigned to Task 6.

## Fix round 3

### Red evidence

Added regressions for geometric join allocation/invariance, deterministic zero-length limits, finite and degenerate projection polynomials (including a repeated and almost-real root), and rejection of a bridge crossing the third opposing chord from the terminal. Before implementation, the targeted run produced **3 failures**: NaN coefficients were not rejected, join allocation was still the scalar `0.25` rule, and the opposing-branch check was not directly exercised through its implementation helper.

### Changes

- Replaced the fixed join fraction with one common split derived from the sum of both Cartesian PCHIP remaining arc lengths and both terminal-to-plait chord lengths. Both branches reach their terminal nodes at the same join and close together. A zero-total-length path deterministically assigns the join to closure; zero branch/bridge lengths take their natural limiting fractions.
- Projection now rejects non-finite input/transformed polynomial coefficients and deduplicates close roots with the centralized interval tolerance. The exhaustive degree-five root search remains unchanged; no fixed sampling grid was introduced.
- Extracted the opposing-branch bridge check and expressed the excluded neighborhood as exactly the final two chords. The new regression crosses the third chord from the terminal and is rejected.
- The sampled nonincreasing phase-separation guard remains active along with per-branch no-reversal/self-intersection and opposing-branch/bridge-crossing checks.

### Verification

Focused command:

```text
uv run pytest tests/features/hunter_nash/domain/test_binodal_ordering.py tests/features/hunter_nash/domain/test_ordering.py tests/features/hunter_nash/domain/test_equilibrium.py tests/features/hunter_nash/application/test_use_cases.py -q -p no:cacheprovider --basetemp=.tmp/pytest-phase5-task3-fix3-final
```

Final result with the common geometric join: **97 passed** in 152.91 seconds. An intermediate per-branch join experiment also passed 97/97 before the final ruling changed the join formula; the final run above is authoritative.

Broad command:

```text
uv run pytest tests/features/hunter_nash/domain tests/features/hunter_nash/application/test_use_cases.py -q -p no:cacheprovider --basetemp=.tmp/pytest-phase5-broad-fix3-final
```

The isolated academic test took **6.51 seconds** and still has the unchanged expected/actual mismatch (`462.008086` vs `462.5529451168801`); it remains deferred to Task 6 and was not xfailed, omitted, or repinned.

The final broad run completed with **224 passed, 1 failed** in 203.11 seconds. The only failure is the same deferred academic pinned-value assertion (`462.008086` expected vs `462.5529451168801` obtained).

## Fix round 4

### Red evidence

The join regression now computes branch arc length independently in the Cartesian ternary metric. Before the implementation change it failed with a normalized join fraction of `0.6994670071` versus the independently integrated Cartesian expectation `0.6371588141`. New root-projection regressions also exercise a solver-generated multiplicity-five endpoint root, a small ill-conditioned near-multiple root, and an integrated difficult-cubic projection against a dense-bracketed high-precision reference; these do not monkeypatch the polynomial root solver.

### Changes

- `_branch_arc_length()` now integrates `hypot(-0.5*a' - b', sqrt(3)*a'/2)`, matching the exact Cartesian transform `x = 1 - a/2 - b`, `y = sqrt(3)*a/2`.
- The join test derives expected length directly from branch PCHIP derivatives and the Cartesian transform, then integrates with SciPy independently of `_branch_arc_length()`.
- Added solver-generated repeated/near-multiple root coverage and an integrated endpoint projection test against a high-precision reference. No fixed production sampling grid or additional root guard was needed.

### Verification

Focused regression selection: **5 passed**.

Focal domain/application command:

```text
uv run pytest tests/features/hunter_nash/domain/test_binodal_ordering.py tests/features/hunter_nash/domain/test_ordering.py tests/features/hunter_nash/domain/test_equilibrium.py tests/features/hunter_nash/application/test_use_cases.py -q -p no:cacheprovider --basetemp=.tmp/pytest-phase5-task3-fix4
```

Result: **100 passed** in 142.24 seconds.

Broad domain/application command:

```text
uv run pytest tests/features/hunter_nash/domain tests/features/hunter_nash/application/test_use_cases.py -q -p no:cacheprovider --basetemp=.tmp/pytest-phase5-task3-fix4-broad
```

Result: **227 passed, 1 failed** in 193.43 seconds. The only failure remains the deferred academic pinned-value mismatch: expected `462.008086`, obtained `462.5529451168801` in `test_part3_integer_cascade_is_reconciled_before_flow_reconstruction`.

### Concerns

- The academic pinned expectation remains deferred to Task 6; this change does not alter or repin it.

Commit message: `fix: use cartesian binodal arc length`.
