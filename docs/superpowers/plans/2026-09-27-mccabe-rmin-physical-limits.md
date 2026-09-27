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
- Prove global operating-line feasibility immediately above the selected limit and at `Rop`.
- Pass the solver's calculated `q` explicitly into minimum-reflux calculation; never infer it from LA.
- Search global feasibility in bounded `u=R/(R+1)` space; do not introduce an arbitrary `R_MAX`.
- Write and run each regression in red before changing its production behavior.
- Presentation and exporters consume the stored result and never select `Rmin` again.
- Store `L`, `V`, `L_bar`, and `V_bar`, but do not add visual cards for them in this task.

## Review Focus

- A candidate with a flow equal to zero must be attributed to the flow limit, not accepted as an ordinary geometric pinch; covered in Task 3.
- Close, tangential, and endpoint roots must survive adaptive refinement and one-sided derivatives; covered in Task 2.
- Multiple constraints equal within `REFLUX_TOL` need deterministic attribution; covered in Task 3.
- A nontrivial azeotrope at `xW`/`xD` blocks while pure-component equalities at global `0`/`1` do not; covered in Task 4.
- Direct `Rop` only slightly above `Rmin` must produce positive flows or fail before line construction; covered in Task 4.
- An algebraic flow bound without globally feasible lines must raise `NoPhysicalSeparationError`; covered in Task 3.
- A boundary near total reflux must terminate by `u`/margin tolerances and distinguish finite feasibility from feasibility only at `u=1`; covered in Task 3.

---

## File Map

### New files

- `src/destilacion_playstore/features/mccabe_thiele/domain/tolerances.py`: centralized McCabe numerical tolerances.
- `src/destilacion_playstore/features/mccabe_thiele/domain/minimum_reflux.py`: root discovery, tangencies, flow limits, candidate validation, and effective selection.
- `tests/features/mccabe_thiele/domain/test_minimum_reflux.py`: pure candidate and selector tests.

### Modified domain files

- `src/destilacion_playstore/core/exceptions.py`: controlled invalid-flow and physically infeasible-separation exceptions.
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

def evaluate_operating_geometry(
    model: BinaryEquilibriumModel,
    inputs: McCabeInputs,
    feed_line: OperatingLine,
    reflux: float,
) -> OperatingGeometryAssessment: ...

def calculate_minimum_reflux(
    model: BinaryEquilibriumModel,
    inputs: McCabeInputs,
    feed_line: OperatingLine,
    *,
    distillate_flow_kmol_h: float,
    q: float,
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

### Task 0: Reproduce the real SQLite failure before production changes

**Files:**
- Modify: `tests/features/mccabe_thiele/application/test_calculate_mccabe_thiele.py`

**Interfaces:**
- Consumes: the current `CalculateMcCabeThiele` behavior and read-only SQLite repositories.
- Produces: the principal failing regression that remains active through Tasks 1–4.

- [ ] **Step 1: Write the desired real-system regression first**

Create `test_two_propanol_water_uses_physical_effective_minimum_reflux` with
the approved inputs. Assert successful execution, `q≈-0.0043457066`, the
retained rejected feed candidate, and the independently known algebraic bound
`r_min_flow≈0.6739095111` attributed to stripping vapor. Assert
`r_min_effective >= r_min_flow`, `Rop≈1.5*r_min_effective`, feasible global
geometry at `Rop`, and positive operating flows. Do not preselect the final
controller or assert NET/feed stage yet.

- [ ] **Step 2: Run it against current production and verify the original red**

Run: `uv run pytest tests/features/mccabe_thiele/application/test_calculate_mccabe_thiele.py::test_two_propanol_water_uses_physical_effective_minimum_reflux -q`

Expected: FAIL with the current controlled error `La línea de alimentación no tiene un pinch físico`, proving the regression predates production changes.

- [ ] **Step 3: Keep the failing regression uncommitted until Task 4 turns it green**

Do not weaken, skip, mark xfail, or temporarily assert the old exception. No
production commit is allowed while the required regression remains red.

### Task 1: Central tolerances and auditable result models

**Files:**
- Create: `src/destilacion_playstore/features/mccabe_thiele/domain/tolerances.py`
- Modify: `src/destilacion_playstore/features/mccabe_thiele/domain/models.py`
- Modify: `src/destilacion_playstore/core/exceptions.py`
- Test: `tests/features/mccabe_thiele/domain/test_models.py`

**Interfaces:**
- Produces: `MinimumRefluxCandidateKind`, `MinimumRefluxCandidateStatus`, `MinimumRefluxConstraint`, `CandidateRejectionReason`, `MinimumRefluxCandidate`, `InternalFlows`, `RefluxFlowLimits`, `OperatingGeometryAssessment`, `MinimumRefluxResult`, `OperatingRefluxResult`, `InvalidInternalFlowError`, and `NoPhysicalSeparationError`.
- Consumes: no new production interfaces.

- [ ] **Step 1: Write failing immutable-model tests**

Add tests asserting separate `discovered`, `applicable`, and `rejected` candidate states; only rejected candidates may carry a rejection reason. Assert minimum and operating reflux are distinct types. Keep the existing combined result contract temporarily.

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

- [ ] **Step 5: Preserve the red integration regression**

Run the Task 0 test again. Expected: the same original failure. Do not commit
yet; the domain correction is one atomic unit completed in Task 4.

### Task 2: Full-domain roots and geometric tangencies

**Files:**
- Create: `src/destilacion_playstore/features/mccabe_thiele/domain/minimum_reflux.py`
- Create: `tests/features/mccabe_thiele/domain/test_minimum_reflux.py`

**Interfaces:**
- Consumes: `BinaryEquilibriumModel`, `OperatingLine`, `McCabeInputs`, and Task 1 candidate types/tolerances.
- Produces: `find_feed_pinch_candidates(...)` and `find_tangency_candidates(...)`.

- [ ] **Step 1: Write failing feed-root tests**

Add real-behavior stubs for: a root below `xW`, multiple close nonmonotonic
roots, roots near both global endpoints, a tangential root without sign change,
no root, and vertical LA at `q≈1`. Assert all returned candidates are unique,
ordered, retain coordinates, and have status `discovered` rather than an
applicability boolean.

- [ ] **Step 2: Run feed-root tests and verify red**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py -k "feed or root" -q`

Expected: FAIL because discovery functions are missing.

- [ ] **Step 3: Implement full-domain feed-root discovery**

Adaptively subdivide `[0,1]` using residual, derivative, and curvature signals;
refine sign brackets with `brentq`; use centered derivatives internally and
second-order one-sided derivatives near endpoints; validate stationary roots
against the original residual; deduplicate with `COORDINATE_TOL`; preserve the
vertical-LA branch.

- [ ] **Step 4: Run feed-root tests and verify green**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py -k "feed or root" -q`

Expected: PASS.

- [ ] **Step 5: Write failing tangency tests**

Add synthetic curves with one controlling rectifying tangency, one rejected wrong-section tangency, one stripping tangency, and no tangency. Assert coordinates, section, and implied reflux independently.

- [ ] **Step 6: Run tangency tests and verify red**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py -k tangency -q`

Expected: FAIL because tangency discovery is missing.

- [ ] **Step 7: Implement rectifying and stripping tangency discovery**

Use the chord/derivative equations from the spec, adaptive refinement,
centered/one-sided differences, bracketed `brentq`, finite checks, and residual
validation. Do not validate applicability or select a controller here.

- [ ] **Step 8: Run the complete discovery tests**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py -q`

Expected: discovery tests PASS; selector tests added later may remain absent, not skipped.

- [ ] **Step 9: Preserve the red integration regression**

Run the Task 0 regression again. Expected: it remains red because discovery is
not yet wired into the solver. Do not commit partial behavior.

### Task 3: Flow limits, candidate classification, and effective selection

**Files:**
- Modify: `src/destilacion_playstore/features/mccabe_thiele/domain/minimum_reflux.py`
- Modify: `tests/features/mccabe_thiele/domain/test_minimum_reflux.py`

**Interfaces:**
- Consumes: Task 2 raw candidates, material-balance `D`, and the solver's
  already calculated `q`, supplied explicitly by the caller.
- Produces: `calculate_internal_flows(...)`, `calculate_reflux_flow_limits(...)`, `evaluate_operating_geometry(...)`, and `calculate_minimum_reflux(...)`.

- [ ] **Step 1: Write failing internal-flow tests**

Assert all four flows for the diagnosed values, all four reflux bounds, `D<=0`
rejection, nonfinite `q` rejection, `q≈0`, `q<0`, and `q>1`. Add
`test_calculate_minimum_reflux_uses_supplied_q_without_reconstructing_it` with
a deliberately unrelated LA slope; assert the flow limits use the explicit
`q`. Assert the 2-propanol regression flow limit is approximately
`0.6739095111` and is attributed to stripping vapor.

- [ ] **Step 2: Run flow tests and verify red**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py -k flow -q`

Expected: FAIL because flow functions are missing.

- [ ] **Step 3: Implement internal flows and flow limits**

Calculate directly from supplied `F`, `D`, `q`, and `R`; never call the material-balance solver. Apply deterministic tie priority and validate finite inputs plus `D>0`.

- [ ] **Step 4: Run flow tests and verify green**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py -k flow -q`

Expected: PASS.

- [ ] **Step 5: Write failing classification and selection tests**

Cover: discovered-to-applicable/rejected transitions, negative stripping vapor
rejection, physically valid feed-pinch control, tangency control, flow control,
coincident/tied limits, multiple accepted/rejected candidates, wrong section,
and a zero-flow geometric candidate attributed to the flow constraint.

- [ ] **Step 6: Run selector tests and verify red**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py -k "candidate or effective or controlling" -q`

Expected: FAIL because classification/selection is missing.

- [ ] **Step 7: Implement classification and effective selection**

Validate each discovered candidate in isolation, retain rejection metadata,
build the applicable-bound set, and calculate the provisional maximum. Do not
yet claim it is globally minimal.

- [ ] **Step 8: Write failing global-geometry tests**

Cover a flow-controlled limit that is feasible immediately above the open
boundary, an incomplete candidate set whose provisional maximum remains
geometrically infeasible, a higher global-geometry boundary that restores
feasibility, and a case where no feasible operating geometry exists at any
searched reflux. The last case must raise `NoPhysicalSeparationError`, not
`RootNotBracketedError`. Add regressions that:

- `test_global_geometry_search_converges_near_total_reflux_in_u` locates a
  finite boundary very near total reflux without any `R_MAX`;
- `test_global_geometry_search_stops_at_u_or_margin_tolerance` proves the
  bracket terminates at `GEOMETRY_U_TOL` or `GEOMETRY_MARGIN_TOL`;
- `test_global_geometry_rejects_infeasible_total_reflux_limit` raises
  `NoPhysicalSeparationError` when geometry is infeasible at `u=1`;
- `test_global_geometry_rejects_total_reflux_only_solution` raises the same
  error when only `u=1` is feasible and no finite `u<1` satisfies geometry.

- [ ] **Step 9: Run global-geometry tests and verify red**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py -k geometry -q`

Expected: FAIL because global feasibility probing/search is missing.

- [ ] **Step 10: Implement geometry assessment and final selection**

Evaluate the equilibrium margins over both active sections with adaptive local
refinement. Transform the provisional bound using `u=R/(R+1)`, probe above it,
and advance with `u_next=u+(1-u)/2`. Refine the lowest finite transition until
the `u`-width or margin tolerance is met. Evaluate the limiting geometry
directly at `u=1` when `1-u <= GEOMETRY_U_TOL`; do not define `R_MAX` or
convert `u=1` back to reflux. Add `global_operating_geometry` as a controlling
constraint when a higher finite boundary is found, then construct
`minimum_line` from the final effective value.

- [ ] **Step 11: Run all minimum-reflux tests**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py -q`

Expected: PASS.

- [ ] **Step 12: Preserve the red integration regression**

Run the Task 0 regression again. Expected: still red until Task 4 integrates
the new domain path. Do not commit partial behavior.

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

Assert direct mode below/equal/above effective minimum, multiple factor
below/equal/above one, and use of `r_min_effective` rather than any rejected
pinch value. Add the `r_min_effective≈0` regression: multiple mode must reject
the zero operating reflux produced by any finite factor, while a positive
direct reflux may proceed to flow and geometry validation.

- [ ] **Step 2: Run operating-line tests and verify red**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_operating_lines.py -q`

Expected: FAIL against the old combined result contract.

- [ ] **Step 3: Implement separated operating reflux and line signatures**

Keep the existing Spanish error distinction for below versus equality. `build_operating_lines()` accepts only the resolved operating result and must never build LOZA at an open minimum-flow limit.

- [ ] **Step 4: Write failing solver-order tests**

Assert that a nontrivial azeotrope strictly between the products or exactly at
`xW`/`xD` fails before minimum-reflux discovery. Assert that only the trivial
global pure-component equalities at `0` and `1`, plus diagonal crossings
outside the requested closed interval, do not block. Also assert that a
nonpositive operating flow raises `InvalidInternalFlowError`, globally
infeasible operating lines at `Rop` raise `NoPhysicalSeparationError`, and the
result stores minimum, operating, and flows separately.

- [ ] **Step 5: Run solver tests and verify red**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_solver.py -q`

Expected: FAIL because orchestration still uses the combined reflux result and late azeotrope check.

- [ ] **Step 6: Implement corrected orchestration**

Use this exact order: validate → balance → feed → azeotrope → LA → minimum
reflux with supplied `D`, explicit previously calculated `q`, and the bounded
`u` global-feasibility search →
operating reflux → operating flows → flow positivity → global geometry at
`Rop` → operating lines → stages. Remove the duplicate azeotropic check from
`step_stages()` only after the solver-order regression protects it.

- [ ] **Step 7: Protect the existing stage termination convention**

Add a stepping assertion that the last equilibrium liquid composition reaches
or crosses the bottoms specification:

```text
last_stage.equilibrium_x <= xW + COORDINATE_TOL
```

Do not require floating-point equality with `xW`, change NET/NPT conventions,
or clamp the final stage artificially.

- [ ] **Step 8: Migrate the result contract and consumers atomically**

Replace `RefluxResult` and `McCabeThieleResult.reflux` with the separated fields,
then mechanically update chart, procedure, view, PDF, Excel, and their fixtures
to read stored effective/operating values. Do not add presentation behavior in
this step. Store all four operating flows, but do not add cards or any other
visible presentation for them.

- [ ] **Step 9: Run focused and consumer tests**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_minimum_reflux.py tests/features/mccabe_thiele/domain/test_operating_lines.py tests/features/mccabe_thiele/domain/test_solver.py tests/features/mccabe_thiele/presentation tests/features/mccabe_thiele/infrastructure -q`

Expected: PASS.

- [ ] **Step 10: Turn the Task 0 SQLite regression green**

Run: `uv run pytest tests/features/mccabe_thiele/application/test_calculate_mccabe_thiele.py::test_two_propanol_water_uses_physical_effective_minimum_reflux -q`

Expected: PASS for the domain values asserted in Task 0. Stage counts remain
unpinned until their independent validation in Task 5.

- [ ] **Step 11: Run the complete suite before the contract commit**

Run: `uv run pytest -q`

Expected: PASS; no intermediate consumer may still depend on `result.reflux`.

- [ ] **Step 12: Commit the atomic correction, including the pre-existing regression**

```bash
git add src/destilacion_playstore/features/mccabe_thiele src/destilacion_playstore/core/exceptions.py tests/features/mccabe_thiele
git commit -m "fix: apply physical McCabe reflux constraints"
```

### Task 5: Independently validate and pin corrected stage expectations

**Files:**
- Modify: `tests/features/mccabe_thiele/application/test_calculate_mccabe_thiele.py`
- Modify: `tests/features/mccabe_thiele/conftest.py` if a reusable regression fixture is justified.

**Interfaces:**
- Consumes: the completed domain solver through `CalculateMcCabeThiele`.
- Produces: independently validated stages and feed stage for the real-system
  regression introduced before production in Task 0.

- [ ] **Step 1: Re-run the existing real 2-propanol–water regression verbosely**

Confirm the Task 0 assertions remain green: `q≈-0.0043457066`, retained
rejected feed pinch `R≈0.5662409030` with
`negative_stripping_vapor_flow`,
`r_min_flow≈0.6739095111`, `r_min_effective >= r_min_flow`,
`Rop≈1.5*r_min_effective`, feasible global geometry, and all four operating
flows greater than `FLOW_TOL_KMOL_H`. Record the measured effective controller
instead of assuming that the algebraic flow bound controls.

- [ ] **Step 2: Run the regression and inspect stage outputs**

Run: `uv run pytest tests/features/mccabe_thiele/application/test_calculate_mccabe_thiele.py -k two_propanol -vv`

Expected: PASS for all already asserted physical values and emit the newly
observed stage records for independent validation. Do not encode the old
four-stage result or infer correctness solely from the solver completing.

- [ ] **Step 3: Validate and pin corrected stage expectations**

Confirm every stage equilibrium residual and every vertical point against its
named operating line. Assert that the last equilibrium liquid composition
reaches or crosses `xW` within tolerance, rather than requiring equality.
Confirm one reboiler and one feed transition, then assert the independently
observed `NET`, `NPT`, and feed stage.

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
stored minimum and operating reflux. Assert explicitly that no visible cards,
rows, columns, or controls for `L`, `V`, `L_bar`, or `V_bar` are introduced.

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

Record the separated minimum/operating reflux contract, explicit candidate
lifecycle, adaptive full-domain candidate audit, internal-flow and global-
geometry controllers, product-endpoint azeotropic validation, and the fact
that operating flows are stored without new visual controls.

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
1. failing real SQLite regression
2. tolerances and immutable contracts
3. adaptive full-domain roots and endpoint handling
4. adaptive tangencies and one-sided derivatives
5. internal-flow algebraic limits
6. candidate lifecycle and classification
7. bounded-u global operating-geometry feasibility boundary
8. effective physical selection or explicit no-solution error
9. operating reflux, zero-minimum handling, and operating flows
10. early closed-interval azeotropic validation
11. solver orchestration and geometry validation at Rop
12. independent stage validation and corrected expectations
13. presentation/export consumers without flow cards
14. full verification and persistent notes
```

## Final Flow

```text
inputs
  ↓
global material balance
  ↓
q calculated once and passed explicitly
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
bounded-u global geometry immediately above greatest bound
  ↓
lowest globally feasible boundary or explicit no-solution error
  ↓
Rmin_effective + controlling_constraint
  ↓
resolve_operating_reflux()
  ↓
Rop
  ↓
internal flows at Rop
  ↓
positive-flow and global-geometry validation at Rop
  ↓
operating lines
  ↓
stage stepping
  ↓
McCabe result
```
