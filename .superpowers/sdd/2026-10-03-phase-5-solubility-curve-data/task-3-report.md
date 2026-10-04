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
