# Physical Minimum Reflux Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Calculate an auditable, physically controlling McCabe–Thiele minimum reflux from applicable feed pinches, tangencies, and internal-flow limits.

**Architecture:** Add a focused minimum-reflux domain module behind the existing equilibrium protocol. Separate immutable minimum-reflux, operating-reflux, and operating-flow results; make the solver orchestrate them in physical order and let presentation/export layers consume stored effective values.

**Tech Stack:** Python 3.13, SciPy `brentq`, pytest, existing ideal/nonideal equilibrium adapters, Flet, fpdf2, openpyxl.

**Spec:** `docs/superpowers/specs/2026-09-27-mccabe-rmin-physical-limits-design.md`

## Global Constraints

- Do not add dependencies or modify SQLite.
- Do not duplicate Antoine, Raoult, Van Laar, feed thermodynamics, or material balances.
- Preserve the NET/NPT and feed-stage conventions.
- Discover roots over `[0,1]`; do not hardcode any component pair.
- Keep rejected candidates for audit but exclude them from effective selection.
- Treat flow limits as open operational boundaries and require `Rop > Rmin_effective`.
- Write and run each regression in red before changing its production behavior.
- Presentation and exporters consume the stored result and never select `Rmin` again.

## Review Focus

- A candidate with a flow equal to zero must be attributed to the flow limit, not accepted as an ordinary geometric pinch; covered in Task 3.
- A tangential root without a sign change must survive grid resolution and deduplication; covered in Task 2.
- Multiple constraints equal within `REFLUX_TOL` need deterministic attribution; covered in Task 3.
- A diagonal crossing at an endpoint must not be mistaken for an interior azeotropic barrier; covered in Task 4.
- Direct `Rop` only slightly above `Rmin` must produce positive flows or fail before line construction; covered in Task 4.

---

## File Map

### New files

- `src/destilacion_playstore/features/mccabe_thiele/domain/tolerances.py`: centralized McCabe numerical tolerances.
- `src/destilacion_playstore/features/mccabe_thiele/domain/minimum_reflux.py`: root discovery, tangencies, flow limits, candidate validation, and effective selection.
- `tests/features/mccabe_thiele/domain/test_minimum_reflux.py`: pure candidate and selector tests.

### Modified domain files

- `src/destilacion_playstore/core/exceptions.py`: controlled invalid-operating-flow exception.
- `src/destilacion_playstore/features/mccabe_thiele/domain/models.py`: audit enums and separated immutable result models.
- `src/destilacion_playstore/features/mccabe_thiele/domain/operating_lines.py`: feed line, operating reflux, and operational line construction only.
- `src/destilacion_playstore/features/mccabe_thiele/domain/equilibrium.py`: consume centralized diagonal tolerance if required; no thermodynamic equation changes.
- `src/destilacion_playstore/features/mccabe_thiele/domain/solver.py`: corrected orchestration order and stored operating flows.

### Modified consumers

- `src/destilacion_playstore/features/mccabe_thiele/presentation/chart_data.py`
- `src/destilacion_playstore/features/mccabe_thiele/presentation/procedure.py`
- `src/destilacion_playstore/features/mccabe_thiele/presentation/view.py`
- `src/destilacion_playstore/features/mccabe_thiele/infrastructure/pdf_exporter.py`
- `src/destilacion_playstore/features/mccabe_thiele/infrastructure/excel_exporter.py`
- corresponding tests and fixtures under `tests/features/mccabe_thiele/`
- `NOTES.md`

## Interfaces

The implementation establishes these exact public domain interfaces:

```python
def find_feed_pinch_candidates(
    model: BinaryEquilibriumModel,
    feed_line: OperatingLine,
    inputs: McCabeInputs,
) -> tuple[MinimumRefluxCandidate, ...]: ...

def find_tangency_candidates(
    model: BinaryEquilibriumModel,
    feed_line: OperatingLine,
    inputs: McCabeInputs,
) -> tuple[MinimumRefluxCandidate, ...]: ...

def calculate_internal_flows(
    *,
    feed_flow_kmol_h: float,
    distillate_flow_kmol_h: float,
    q: float,
    reflux: float,
) -> InternalFlows: ...

def calculate_reflux_flow_limits(
    *,
    feed_flow_kmol_h: float,
    distillate_flow_kmol_h: float,
    q: float,
) -> RefluxFlowLimits: ...

def calculate_minimum_reflux(
    model: BinaryEquilibriumModel,
    inputs: McCabeInputs,
    feed_line: OperatingLine,
    distillate_flow_kmol_h: float,
) -> MinimumRefluxResult: ...

def resolve_operating_reflux(
    inputs: McCabeInputs,
    minimum: MinimumRefluxResult,
) -> OperatingRefluxResult: ...

def build_operating_lines(
    inputs: McCabeInputs,
    q: float,
    operating: OperatingRefluxResult,
) -> OperatingLines: ...
```

---

### Task 1: Central tolerances and auditable result models

**Files:**
- Create: `src/destilacion_playstore/features/mccabe_thiele/domain/tolerances.py`
- Modify: `src/destilacion_playstore/features/mccabe_thiele/domain/models.py`
- Modify: `src/destilacion_playstore/core/exceptions.py`
- Test: `tests/features/mccabe_thiele/domain/test_models.py`

**Interfaces:**
- Produces: `MinimumRefluxCandidateKind`, `MinimumRefluxConstraint`, `CandidateRejectionReason`, `MinimumRefluxCandidate`, `InternalFlows`, `RefluxFlowLimits`, `MinimumRefluxResult`, `OperatingRefluxResult`, and `InvalidInternalFlowError`.
- Consumes: no new production interfaces.

- [ ] **Step 1: Write failing immutable-model tests**

Add tests asserting that an accepted candidate has no rejection reason, a rejected candidate retains its reason, and minimum and operating reflux are distinct types. Keep the existing combined result contract temporarily so this commit remains suite-safe.

- [ ] **Step 2: Run the model tests and verify red**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_models.py -q`

Expected: FAIL because the new types do not exist.

- [ ] **Step 3: Add centralized tolerances and immutable types**

Use the exact constants and fields from the spec. Do not yet change
`McCabeThieleResult` or remove the combined `RefluxResult`; the atomic contract
migration belongs to Task 4.

- [ ] **Step 4: Run the model tests and verify green**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_models.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/core/exceptions.py src/destilacion_playstore/features/mccabe_thiele/domain/models.py src/destilacion_playstore/features/mccabe_thiele/domain/tolerances.py tests/features/mccabe_thiele/domain/test_models.py
git commit -m "refactor: separate McCabe reflux results"
```

### Task 2: Full-domain roots and geometric tangencies

**Files:**
- Create: `src/destilacion_playstore/features/mccabe_thiele/domain/minimum_reflux.py`
- Create: `tests/features/mccabe_thiele/domain/test_minimum_reflux.py`

**Interfaces:**
- Consumes: `BinaryEquilibriumModel`, `OperatingLine`, `McCabeInputs`, and Task 1 candidate types/tolerances.
- Produces: `find_feed_pinch_candidates(...)` and `find_tangency_candidates(...)`.

- [ ] **Step 1: Write failing feed-root tests**

Add real-behavior stubs for: a root below `xW`, multiple nonmonotonic roots, an endpoint root, a tangential root without sign change, no root, and vertical LA at `q≈1`. Assert all roots are unique, ordered, and retain physical coordinates.

- [ ] **Step 2: Run feed-root tests and verify red**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py -k "feed or root" -q`

Expected: FAIL because discovery functions are missing.

- [ ] **Step 3: Implement full-domain feed-root discovery**

Sample `[0,1]`, refine sign brackets with `brentq`, refine stationary residual points with finite-difference derivative brackets and `brentq`, validate the original residual, and deduplicate with `COORDINATE_TOL`. Preserve the vertical-LA branch.

- [ ] **Step 4: Run feed-root tests and verify green**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py -k "feed or root" -q`

Expected: PASS.

- [ ] **Step 5: Write failing tangency tests**

Add synthetic curves with one controlling rectifying tangency, one rejected wrong-section tangency, one stripping tangency, and no tangency. Assert coordinates, section, and implied reflux independently.

- [ ] **Step 6: Run tangency tests and verify red**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py -k tangency -q`

Expected: FAIL because tangency discovery is missing.

- [ ] **Step 7: Implement rectifying and stripping tangency discovery**

Use the chord/derivative equations from the spec, centered differences, bracketed `brentq`, finite checks, and residual validation. Do not select a controller in these functions.

- [ ] **Step 8: Run the complete discovery tests**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py -q`

Expected: discovery tests PASS; selector tests added later may remain absent, not skipped.

- [ ] **Step 9: Commit**

```bash
git add src/destilacion_playstore/features/mccabe_thiele/domain/minimum_reflux.py tests/features/mccabe_thiele/domain/test_minimum_reflux.py
git commit -m "feat: discover McCabe minimum reflux candidates"
```

### Task 3: Flow limits, candidate classification, and effective selection

**Files:**
- Modify: `src/destilacion_playstore/features/mccabe_thiele/domain/minimum_reflux.py`
- Modify: `tests/features/mccabe_thiele/domain/test_minimum_reflux.py`

**Interfaces:**
- Consumes: Task 2 raw candidates and the material-balance `D` supplied by the caller.
- Produces: `calculate_internal_flows(...)`, `calculate_reflux_flow_limits(...)`, and `calculate_minimum_reflux(...)`.

- [ ] **Step 1: Write failing internal-flow tests**

Assert all four flows for the diagnosed values, all four reflux bounds, `D<=0` rejection, `q≈0`, `q<0`, and `q>1`. Assert the 2-propanol regression flow limit is approximately `0.6739095111` and is attributed to stripping vapor.

- [ ] **Step 2: Run flow tests and verify red**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py -k flow -q`

Expected: FAIL because flow functions are missing.

- [ ] **Step 3: Implement internal flows and flow limits**

Calculate directly from supplied `F`, `D`, `q`, and `R`; never call the material-balance solver. Apply deterministic tie priority and validate finite inputs plus `D>0`.

- [ ] **Step 4: Run flow tests and verify green**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py -k flow -q`

Expected: PASS.

- [ ] **Step 5: Write failing classification and selection tests**

Cover: negative stripping vapor rejection, physically valid feed pinch control, tangency control, flow control, coincident/tied limits, multiple accepted/rejected candidates, wrong section, no physical constraint, and a zero-flow geometric candidate attributed to the flow constraint.

- [ ] **Step 6: Run selector tests and verify red**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py -k "candidate or effective or controlling" -q`

Expected: FAIL because classification/selection is missing.

- [ ] **Step 7: Implement classification and effective selection**

Validate each raw candidate in isolation, retain rejection metadata, build the applicable-bound set, select its maximum within tolerance, and construct `minimum_line` from `r_min_effective` rather than a synthetic pinch.

- [ ] **Step 8: Run all minimum-reflux tests**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py -q`

Expected: PASS.

- [ ] **Step 9: Commit**

```bash
git add src/destilacion_playstore/features/mccabe_thiele/domain/minimum_reflux.py tests/features/mccabe_thiele/domain/test_minimum_reflux.py
git commit -m "feat: select physical McCabe minimum reflux"
```

### Task 4: Atomic result-contract migration and solver integration

**Files:**
- Modify: `src/destilacion_playstore/features/mccabe_thiele/domain/operating_lines.py`
- Modify: `src/destilacion_playstore/features/mccabe_thiele/domain/equilibrium.py`
- Modify: `src/destilacion_playstore/features/mccabe_thiele/domain/solver.py`
- Modify: `src/destilacion_playstore/features/mccabe_thiele/presentation/chart_data.py`
- Modify: `src/destilacion_playstore/features/mccabe_thiele/presentation/procedure.py`
- Modify: `src/destilacion_playstore/features/mccabe_thiele/presentation/view.py`
- Modify: `src/destilacion_playstore/features/mccabe_thiele/infrastructure/pdf_exporter.py`
- Modify: `src/destilacion_playstore/features/mccabe_thiele/infrastructure/excel_exporter.py`
- Modify: `tests/features/mccabe_thiele/domain/test_operating_lines.py`
- Modify: `tests/features/mccabe_thiele/domain/test_solver.py`
- Modify: existing McCabe presentation and exporter tests only where the result fixture contract changes.

**Interfaces:**
- Consumes: `MinimumRefluxResult` and Task 3 flow calculator.
- Produces: `OperatingRefluxResult`, positive stored operating flows, operational LOZE/LOZA, and corrected solver ordering.

- [ ] **Step 1: Write failing operating-reflux tests**

Assert direct mode below/equal/above effective minimum, multiple factor below/equal/above one, and use of `r_min_effective` rather than any rejected pinch value.

- [ ] **Step 2: Run operating-line tests and verify red**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_operating_lines.py -q`

Expected: FAIL against the old combined result contract.

- [ ] **Step 3: Implement separated operating reflux and line signatures**

Keep the existing Spanish error distinction for below versus equality. `build_operating_lines()` accepts only the resolved operating result and must never build LOZA at an open minimum-flow limit.

- [ ] **Step 4: Write failing solver-order tests**

Assert an interior azeotrope fails before minimum-reflux discovery, endpoint/outside crossings do not block, nonpositive operating flow raises `InvalidInternalFlowError`, and the result stores minimum, operating, and flows separately.

- [ ] **Step 5: Run solver tests and verify red**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_solver.py -q`

Expected: FAIL because orchestration still uses the combined reflux result and late azeotrope check.

- [ ] **Step 6: Implement corrected orchestration**

Use this exact order: validate → balance → feed → azeotrope → LA → minimum reflux with supplied `D` → operating reflux → operating flows → flow positivity → operating lines → stages. Remove the duplicate azeotropic check from `step_stages()` only after the solver-order regression protects it.

- [ ] **Step 7: Migrate the result contract and consumers atomically**

Replace `RefluxResult` and `McCabeThieleResult.reflux` with the separated fields,
then mechanically update chart, procedure, view, PDF, Excel, and their fixtures
to read stored effective/operating values. Do not add presentation behavior in
this step.

- [ ] **Step 8: Run focused and consumer tests**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py tests/features/mccabe_thiele/domain/test_operating_lines.py tests/features/mccabe_thiele/domain/test_solver.py tests/features/mccabe_thiele/presentation tests/features/mccabe_thiele/infrastructure -q`

Expected: PASS.

- [ ] **Step 9: Run the complete suite before the contract commit**

Run: `uv run pytest -q`

Expected: PASS; no intermediate consumer may still depend on `result.reflux`.

- [ ] **Step 10: Commit**

```bash
git add src/destilacion_playstore/features/mccabe_thiele src/destilacion_playstore/core/exceptions.py tests/features/mccabe_thiele
git commit -m "fix: apply physical McCabe reflux constraints"
```

### Task 5: Real SQLite regression and corrected stage expectations

**Files:**
- Modify: `tests/features/mccabe_thiele/application/test_calculate_mccabe_thiele.py`
- Modify: `tests/features/mccabe_thiele/conftest.py` if a reusable regression fixture is justified.

**Interfaces:**
- Consumes: the completed domain solver through `CalculateMcCabeThiele`.
- Produces: verified real-system values and newly measured stages/feed stage.

- [ ] **Step 1: Add the real 2-propanol–water regression**

Assert `q≈-0.0043457066`, retained rejected feed pinch `R≈0.5662409030` with `negative_stripping_vapor_flow`, `r_min_flow≈r_min_effective≈0.6739095111`, controlling stripping-vapor constraint, `Rop≈1.0108642667`, and all four operating flows greater than `FLOW_TOL_KMOL_H`.

- [ ] **Step 2: Run the regression and inspect stage outputs**

Run: `uv run pytest tests/features/mccabe_thiele/application/test_calculate_mccabe_thiele.py -k two_propanol -vv`

Expected before final assertions: FAIL only on not-yet-recorded stage/feed-stage expectations, while printed diagnostic values remain physically consistent. Do not encode the old four-stage result.

- [ ] **Step 3: Validate and pin corrected stage expectations**

Confirm every stage equilibrium residual, every vertical point against its named operating line, final reach of `xW`, one reboiler, and one feed transition. Then assert the observed `NET`, `NPT`, and feed stage.

- [ ] **Step 4: Add ideal and existing nonideal integration regressions**

Preserve current benzene–toluene and ethanol–water results within their existing tolerances, and assert their controlling constraint is physically classified.

- [ ] **Step 5: Run application and domain suites**

Run: `uv run pytest tests/features/mccabe_thiele/domain tests/features/mccabe_thiele/application -q`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add tests/features/mccabe_thiele/application/test_calculate_mccabe_thiele.py tests/features/mccabe_thiele/conftest.py
git commit -m "test: cover physical McCabe reflux regression"
```

### Task 6: Explain the controlling constraint without visual redesign

**Files:**
- Modify: `src/destilacion_playstore/features/mccabe_thiele/presentation/chart_data.py`
- Modify: `src/destilacion_playstore/features/mccabe_thiele/presentation/procedure.py`
- Modify: `src/destilacion_playstore/features/mccabe_thiele/presentation/view.py`
- Modify: `src/destilacion_playstore/features/mccabe_thiele/infrastructure/pdf_exporter.py`
- Modify: `src/destilacion_playstore/features/mccabe_thiele/infrastructure/excel_exporter.py`
- Modify: related tests under `tests/features/mccabe_thiele/presentation/` and `tests/features/mccabe_thiele/infrastructure/`

**Interfaces:**
- Consumes: the already migrated stored result fields from Task 4.
- Produces: unchanged visual/report structure with an updated procedure explanation of the controlling constraint.

- [ ] **Step 1: Write failing consumer tests**

Assert the procedure names the controlling constraint and the summary, chart,
PDF, and Excel remain structurally unchanged while displaying the effective
stored minimum and operating reflux.

- [ ] **Step 2: Run consumer tests and verify red**

Run: `uv run pytest tests/features/mccabe_thiele/presentation tests/features/mccabe_thiele/infrastructure -q`

Expected: FAIL only because the procedure does not yet explain the controlling
constraint; contract migration tests already pass from Task 4.

- [ ] **Step 3: Update consumers mechanically**

Add the controlling-constraint explanation to the procedure and any existing
textual report section that already explains `Rmin`. Do not add selection
logic, equilibrium calls, new cards, columns, chart series, or visual styles.

- [ ] **Step 4: Run consumer tests and verify green**

Run: `uv run pytest tests/features/mccabe_thiele/presentation tests/features/mccabe_thiele/infrastructure -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/features/mccabe_thiele/presentation src/destilacion_playstore/features/mccabe_thiele/infrastructure tests/features/mccabe_thiele/presentation tests/features/mccabe_thiele/infrastructure
git commit -m "refactor: consume effective McCabe reflux"
```

### Task 7: Full verification and persistent decision

**Files:**
- Modify: `NOTES.md`

**Interfaces:**
- Consumes: all previous tasks.
- Produces: verified branch and persistent architecture note.

- [ ] **Step 1: Update persistent project decisions**

Record the separated minimum/operating reflux contract, full-domain candidate audit, internal-flow controller, and pre-Rmin azeotropic validation.

- [ ] **Step 2: Run all McCabe tests**

Run: `uv run pytest tests/features/mccabe_thiele -q`

Expected: PASS.

- [ ] **Step 3: Run the complete suite**

Run: `uv run pytest -q`

Expected: all tests PASS.

- [ ] **Step 4: Run compile and dependency verification**

Run: `uv run python -m compileall -q src tests`

Expected: exit code 0.

Run: `uv lock --check`

Expected: exit code 0 with no lockfile mutation.

- [ ] **Step 5: Run diff and branch checks**

Run: `git diff --check`

Expected: no whitespace errors.

Run: `git status --short`

Expected: only the intended `NOTES.md` change before the final task commit.

- [ ] **Step 6: Commit**

```bash
git add NOTES.md
git commit -m "docs: record physical McCabe reflux model"
```

- [ ] **Step 7: Perform the final regression report**

Report: original root cause, implemented strategy, pinch/tangency/flow/effective limits, controlling constraint, `Rop`, all four operating flows, corrected NET/NPT/feed stage, tests added, commands executed, suite result, and modified files.

## Exact Implementation Order

```text
1. tolerances and immutable contracts
2. full-domain roots
3. tangencies
4. internal-flow limits
5. candidate classification
6. effective selection
7. operating reflux and operating flows
8. early azeotropic validation
9. solver orchestration
10. real SQLite regression and corrected stages
11. presentation/export consumers
12. full verification and persistent notes
```

## Final Flow

```text
inputs
  ↓
global material balance
  ↓
q
  ↓
azeotropic barrier
  ↓
geometric Rmin candidates
  ↓
internal-flow limits
  ↓
physical validation and classification
  ↓
physically applicable constraints
  ↓
Rmin_effective + controlling_constraint
  ↓
resolve_operating_reflux()
  ↓
Rop
  ↓
internal flows at Rop
  ↓
operating lines
  ↓
stage stepping
  ↓
McCabe result
```
