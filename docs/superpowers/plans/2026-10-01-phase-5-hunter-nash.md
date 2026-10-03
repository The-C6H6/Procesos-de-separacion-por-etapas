# Phase 5 Liquid-Liquid Extraction and Hunter-Nash Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the complete Android-first ternary liquid-liquid extraction feature with shared experimental equilibrium data, visible single-stage and Hunter-Nash modes, auditable minimum solvent and integer stage results, a lazy interactive diagram, and active-mode PDF export.

**Architecture:** Add a feature-first `hunter_nash` module whose pure domain layer normalizes component roles, validates and orders paired experimental endpoints, and exposes one parametric equilibrium service shared by both solvers. Application services return immutable results; session state, procedure, diagram, Flet UI, and PDF consume those stored results without recalculation. Matplotlib and `python-ternary` remain behind a lazy renderer so importing and opening the application home screen do not load them.

**Tech Stack:** Python 3.13, SciPy PCHIP/`brentq`, Flet 1.0, `matplotlib==3.10.9`, `python-ternary`, fpdf2, pytest, uv.

**Spec:** `docs/superpowers/specs/2026-09-30-phase-5-hunter-nash-design.md`

## Global Constraints

- User-facing compositions are `% m/m`; internal compositions are immutable fractions whose three components sum to one within tolerance.
- Flows use `kg/h`; the module does not query or mutate `src/data/propiedades.db`.
- A/B/C are display identities only. Solute, extraction-solvent, and carrier roles are assigned one-to-one and normalized before every numerical operation.
- The user explicitly declares extract and raffinate endpoints. Automatic classification may warn but never swaps them.
- Start with three editable tie-line cards; allow dynamic add/delete but never fewer than three.
- In each composition editor, A and B are editable and C is read-only `100 - A - B`, updated on change with controlled inline validation.
- Single-stage and Hunter-Nash use the same ordered parametric `E(t) ↔ R(t)` equilibrium service.
- Use PCHIP only inside the experimental interval; use bounded linear endpoint continuation for controlled extrapolation and retain `experimental | interpolated | extrapolated` provenance.
- Accept an optional explicit plait point; otherwise estimate it and mark it `estimated`. Do not present an estimate as experimental.
- Hunter-Nash accepts only the requested target solute fraction in `R_N`; this target defines `Smin`. With feed and operating solvent fixed, a bounded shooting/fixed-point solve reconciles the full integer-stage cascade. The actual terminal composition is `achieved_raffinate`, and the selected cascade reaches/passes the target without an earlier penultimate crossing.
- Direct solvent requires `S > Smin`; multiple mode requires a factor greater than one.
- The binodal curve is always visible. Grid, experimental points, experimental tie-lines, labels, and Hunter-Nash stepping are independent presentation options and never trigger a solver.
- The enlarged diagram supports pinch zoom, pan, and reset; it has no tooltips, point selection, or direct editing.
- Phase 5 exports PDF only. The PDF contains only the active valid mode plus shared data and ignores temporary visibility switches.
- Session data are in memory only. Shared edits stale both results without clearing capture; mode-specific edits stale only that mode.
- Add `matplotlib==3.10.9` and `python-ternary`; add `[tool.flet.android] extract_packages = ["matplotlib"]`.
- Neither `matplotlib`, `ternary`, nor the Phase 5 renderer may be imported during application startup, home construction, input editing, or numerical calculation.
- Domain and application code do not import Flet, Matplotlib, `python-ternary`, fpdf2, or SQLite.
- Write every behavioral regression red before modifying its production behavior; keep commits atomic and run the task-focused tests before each commit.

## Review Focus

- Arbitrary tie-line order with two nearly equal continuation choices must be rejected as ambiguous instead of silently selecting a branch; Task 3 owns this regression.
- A requested line or target touching a branch endpoint or tangentially contacting it must be found and deduplicated without requiring a sign change; Task 4 owns this regression.
- Extrapolation that would leave the ternary simplex, reverse branch progress, or pass an unreliable plait estimate must fail specifically instead of returning clipped data; Task 4 owns this regression.
- Nearly parallel or coincident construction lines must produce controlled geometry errors rather than unstable coordinates or huge finite values; Tasks 2 and 6 own these regressions.
- Switching modes after editing shared data must never export or display a result or cached image from the other/stale mode; Tasks 9, 11, and 12 own this regression.

---

## File Map

### New domain files

- `src/destilacion_playstore/features/hunter_nash/domain/models.py`: immutable compositions, role maps, equilibrium audit, solver inputs/results, candidates, stages, and provenance enums.
- `src/destilacion_playstore/features/hunter_nash/domain/tolerances.py`: centralized composition, geometry, interpolation, balance, ordering, progress, and stage-limit tolerances.
- `src/destilacion_playstore/features/hunter_nash/domain/validation.py`: composition, names, roles, tie-line, flow, target, and solvent-mode validation.
- `src/destilacion_playstore/features/hunter_nash/domain/geometry.py`: pure ternary/Cartesian transforms, intersections, containment, residuals, and lever-rule operations.
- `src/destilacion_playstore/features/hunter_nash/domain/ordering.py`: deterministic joint extract/raffinate tie-line ordering and ambiguity audit.
- `src/destilacion_playstore/features/hunter_nash/domain/equilibrium.py`: PCHIP branches, controlled extrapolation, plait handling, branch intersections, target lookup, and equilibrium-line resolution.
- `src/destilacion_playstore/features/hunter_nash/domain/single_stage.py`: one-stage balance and phase split.
- `src/destilacion_playstore/features/hunter_nash/domain/minimum_solvent.py`: audited `Smin` candidate discovery, rejection, and controller selection.
- `src/destilacion_playstore/features/hunter_nash/domain/hunter_nash.py`: operating solvent, `M/E1/P`, integer stepping, stage-flow reconstruction, and balance audit.

### New application and presentation files

- `src/destilacion_playstore/features/hunter_nash/application/prepare_equilibrium.py`
- `src/destilacion_playstore/features/hunter_nash/application/calculate_single_stage.py`
- `src/destilacion_playstore/features/hunter_nash/application/calculate_hunter_nash.py`
- `src/destilacion_playstore/features/hunter_nash/presentation/state.py`
- `src/destilacion_playstore/features/hunter_nash/presentation/chart_data.py`
- `src/destilacion_playstore/features/hunter_nash/presentation/chart_renderer.py`
- `src/destilacion_playstore/features/hunter_nash/presentation/procedure.py`
- `src/destilacion_playstore/features/hunter_nash/presentation/composition_controls.py`
- `src/destilacion_playstore/features/hunter_nash/presentation/view.py`
- `src/destilacion_playstore/features/hunter_nash/presentation/export_controller.py`
- `src/destilacion_playstore/features/hunter_nash/infrastructure/pdf_exporter.py`

### Modified integration files

- `src/destilacion_playstore/core/exceptions.py`
- `src/destilacion_playstore/presentation/home/view.py`
- `src/destilacion_playstore/presentation/app.py`
- `pyproject.toml`
- `uv.lock`
- `NOTES.md`

### New test tree

- `tests/features/hunter_nash/conftest.py`
- `tests/features/hunter_nash/domain/test_models.py`
- `tests/features/hunter_nash/domain/test_validation.py`
- `tests/features/hunter_nash/domain/test_geometry.py`
- `tests/features/hunter_nash/domain/test_ordering.py`
- `tests/features/hunter_nash/domain/test_equilibrium.py`
- `tests/features/hunter_nash/domain/test_single_stage.py`
- `tests/features/hunter_nash/domain/test_minimum_solvent.py`
- `tests/features/hunter_nash/domain/test_hunter_nash.py`
- `tests/features/hunter_nash/application/test_use_cases.py`
- `tests/features/hunter_nash/presentation/test_state.py`
- `tests/features/hunter_nash/presentation/test_chart_data.py`
- `tests/features/hunter_nash/presentation/test_chart_renderer.py`
- `tests/features/hunter_nash/presentation/test_procedure.py`
- `tests/features/hunter_nash/presentation/test_composition_controls.py`
- `tests/features/hunter_nash/presentation/test_view.py`
- `tests/features/hunter_nash/presentation/test_export_controller.py`
- `tests/features/hunter_nash/infrastructure/test_pdf_exporter.py`
- `tests/features/hunter_nash/application/test_academic_regressions.py`

## Public Domain Interfaces

The completed feature exposes these stable interfaces:

```python
def build_equilibrium_system(
    inputs: TernarySystemInputs,
) -> TernaryEquilibriumSystem: ...

class TernaryEquilibriumModel:
    system: TernaryEquilibriumSystem

    def tie_line_through(
        self,
        point: TernaryComposition,
        query: TieLineQuery,
    ) -> ResolvedTieLine: ...

    def branch_intersections(
        self,
        line: TernaryLine,
        branch: BinodalBranch,
        *,
        infinite: bool,
    ) -> tuple[BranchIntersection, ...]: ...

    def composition_at_role_fraction(
        self,
        branch: BinodalBranch,
        role: ComponentRole,
        fraction: float,
    ) -> TernaryComposition: ...

def solve_single_stage(
    model: TernaryEquilibriumModel,
    inputs: SingleStageInputs,
) -> SingleStageResult: ...

def calculate_minimum_solvent(
    model: TernaryEquilibriumModel,
    inputs: HunterNashInputs,
    target_raffinate: TernaryComposition,
) -> MinimumSolventResult: ...

def solve_hunter_nash(
    model: TernaryEquilibriumModel,
    inputs: HunterNashInputs,
) -> HunterNashResult: ...
```

The immutable contracts use these cross-task field names consistently:

```python
@dataclass(frozen=True, slots=True)
class TernarySystemInputs:
    names: ComponentNames
    roles: ComponentRoleMap
    tie_lines: tuple[ExperimentalTieLine, ...]
    explicit_plait_point: TernaryComposition | None

@dataclass(frozen=True, slots=True)
class TernaryEquilibriumSystem:
    inputs: TernarySystemInputs
    ordered_tie_lines: tuple[ExperimentalTieLine, ...]
    ordering_audit: TieLineOrderingAudit
    plait_point: PlaitPoint | None
    warnings: tuple[str, ...]

@dataclass(frozen=True, slots=True)
class SingleStageResult:
    inputs: SingleStageInputs
    system: TernaryEquilibriumSystem
    mixture: TernaryComposition
    equilibrium_line: ResolvedTieLine
    extract_flow_kg_h: float
    raffinate_flow_kg_h: float
    global_balance_residual: float
    component_balance_residuals: tuple[float, float, float]
    warnings: tuple[str, ...]

@dataclass(frozen=True, slots=True)
class MinimumSolventResult:
    candidates: tuple[MinimumSolventCandidate, ...]
    controlling_kg_h: float
    controlling_candidate_index: int

@dataclass(frozen=True, slots=True)
class HunterNashResult:
    inputs: HunterNashInputs
    system: TernaryEquilibriumSystem
    target_raffinate: TernaryComposition
    minimum_solvent: MinimumSolventResult
    operating_solvent_kg_h: float
    mixture: TernaryComposition
    first_extract: TernaryComposition
    operating_point: CartesianPoint
    stages: tuple[HunterNashStage, ...]
    warnings: tuple[str, ...]

    @property
    def stage_count(self) -> int: ...

    @property
    def achieved_raffinate(self) -> TernaryComposition: ...
```

`target_raffinate` is the requested design endpoint and remains the basis for
`Smin`. `achieved_raffinate` is a property returning the actual composition
of the last complete balanced stage, avoiding a duplicate stored value. UI,
chart, procedure, and PDF distinguish the two; if they
are exactly equal they may display a single `R_N`. Smin geometry uses the
target, while operational `M`, `E1`, `P`, and stepping use the achieved
raffinate.

---

### Task 1: Immutable contracts, tolerances, and input validation

**Files:**
- Create: `src/destilacion_playstore/features/hunter_nash/__init__.py`
- Create: `src/destilacion_playstore/features/hunter_nash/domain/__init__.py`
- Create: `src/destilacion_playstore/features/hunter_nash/domain/models.py`
- Create: `src/destilacion_playstore/features/hunter_nash/domain/tolerances.py`
- Create: `src/destilacion_playstore/features/hunter_nash/domain/validation.py`
- Modify: `src/destilacion_playstore/core/exceptions.py`
- Create: `tests/features/hunter_nash/__init__.py`
- Create: `tests/features/hunter_nash/conftest.py`
- Create: `tests/features/hunter_nash/domain/__init__.py`
- Create: `tests/features/hunter_nash/domain/test_models.py`
- Create: `tests/features/hunter_nash/domain/test_validation.py`

**Interfaces:**
- Consumes: no Phase 5 production interface.
- Produces: `ComponentKey`, `ComponentRole`, `BinodalBranch`, `TieLineOrigin`, `PlaitPointOrigin`, `TieLineQuery`, `SolventMode`, `CandidateStatus`, `CandidateRejectionReason`, `TernaryComposition`, `ComponentNames`, `ComponentRoleMap`, `ExperimentalTieLine`, `PlaitPoint`, `TernarySystemInputs`, `TernaryEquilibriumSystem`, `TernaryLine`, `ResolvedTieLine`, `BranchIntersection`, `SingleStageInputs`, `SingleStageResult`, `MinimumSolventCandidate`, `MinimumSolventResult`, `HunterNashInputs`, `HunterNashStage`, `HunterNashResult`; `composition_from_percentages(...)`; and Phase 5 controlled exceptions.

- [ ] **Step 1: Write failing model and validation tests**

Add named tests asserting:

```python
def test_composition_requires_finite_nonnegative_fractions_summing_to_one(): ...
def test_percentages_convert_to_internal_fractions():
    assert composition_from_percentages(20.0, 30.0, 50.0) == TernaryComposition(0.2, 0.3, 0.5)
def test_role_map_is_one_to_one_and_round_trips_abc_order(): ...
def test_declared_extract_and_raffinate_endpoints_are_never_swapped(): ...
def test_candidate_status_and_rejection_reason_are_consistent(): ...
def test_single_stage_and_hunter_nash_results_are_distinct_immutable_types(): ...
def test_three_complete_tie_lines_are_the_minimum(): ...
def test_nonnumeric_negative_and_over_100_capture_is_rejected(): ...
def test_flow_target_and_solvent_modes_reject_nonfinite_or_nonpositive_values(): ...
```

The shared fixtures define one synthetic smooth ternary system, one shuffled copy, and reusable A/B/C role permutations. Academic fixture values are added only in Task 13.

- [ ] **Step 2: Run the new tests and verify red**

Run: `uv run pytest tests/features/hunter_nash/domain/test_models.py tests/features/hunter_nash/domain/test_validation.py -q -p no:cacheprovider`

Expected: collection fails because the Phase 5 domain types do not exist.

- [ ] **Step 3: Add the immutable models and centralized tolerances**

Use frozen slotted dataclasses. `TernaryComposition` fields are `a`, `b`, `c`; `ComponentRoleMap` fields are `solute`, `extraction_solvent`, `carrier`; every result retains original A/B/C compositions and warnings. Centralize these initial numerical policies: composition/coordinate `1e-9`, root/geometric residual `1e-9`, ordering ambiguity `1e-8`, balance relative `1e-8`, balance absolute `1e-7 kg/h`, progress `1e-8`, cycle coordinate `1e-7`, at most one normalized experimental-parameter span of extrapolation per side, and at most 100 Hunter-Nash stages. Tests may justify a later centralized adjustment, but no algorithm may introduce a private competing tolerance.

Add specific subclasses of `CalculationError`: `TernaryValidationError`, `TernaryGeometryError`, `TernaryEquilibriumError`, `UnreachableRaffinateTargetError`, `InsufficientSolventError`, and `HunterNashStageLimitError`.

- [ ] **Step 4: Implement validation functions**

Provide exact signatures:

```python
def composition_from_percentages(a: float, b: float, c: float) -> TernaryComposition: ...
def validate_system_inputs(inputs: TernarySystemInputs) -> None: ...
def validate_single_stage_inputs(inputs: SingleStageInputs) -> None: ...
def validate_hunter_nash_inputs(inputs: HunterNashInputs) -> None: ...
```

Validation checks values but does not reorder endpoints, construct interpolation, or solve balances.

- [ ] **Step 5: Run the focused tests and verify green**

Run: `uv run pytest tests/features/hunter_nash/domain/test_models.py tests/features/hunter_nash/domain/test_validation.py -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/destilacion_playstore/core/exceptions.py src/destilacion_playstore/features/hunter_nash tests/features/hunter_nash
git commit -m "feat: add ternary extraction domain contracts"
```

### Task 2: Pure ternary geometry and lever rule

**Files:**
- Create: `src/destilacion_playstore/features/hunter_nash/domain/geometry.py`
- Create: `tests/features/hunter_nash/domain/test_geometry.py`

**Interfaces:**
- Consumes: `TernaryComposition`, `TernaryLine`, and centralized tolerances from Task 1.
- Produces: `CartesianPoint`; `ternary_to_cartesian(...)`; `cartesian_to_ternary(...)`; `line_intersection(...)`; `collinearity_residual(...)`; `point_on_segment(...)`; `line_parameter(...)`; and `lever_rule_flows(...)`.

- [ ] **Step 1: Write failing geometry tests**

Add exact named regressions for A/B/C vertices, round trips, an interior line intersection, an intersection outside finite segments, collinearity, segment containment, a valid lever split, a point outside the phase segment, degenerate endpoints, and nearly parallel/coincident lines. Assert nearly parallel or coincident input raises `TernaryGeometryError`, never a huge coordinate.

- [ ] **Step 2: Run the geometry tests and verify red**

Run: `uv run pytest tests/features/hunter_nash/domain/test_geometry.py -q -p no:cacheprovider`

Expected: FAIL because `geometry.py` is absent.

- [ ] **Step 3: Implement pure geometry**

Use the conventional equilateral-triangle mapping with one documented vertex assignment and map back to original A/B/C order. Implement:

```python
def ternary_to_cartesian(value: TernaryComposition) -> CartesianPoint: ...
def cartesian_to_ternary(point: CartesianPoint) -> TernaryComposition: ...
def line_intersection(first: TernaryLine, second: TernaryLine) -> TernaryComposition: ...
def lever_rule_flows(
    total_flow_kg_h: float,
    mixture: TernaryComposition,
    extract: TernaryComposition,
    raffinate: TernaryComposition,
) -> tuple[float, float]: ...
```

Validate the reconstructed global and three component balances before returning phase flows.

- [ ] **Step 4: Run the focused tests and verify green**

Run: `uv run pytest tests/features/hunter_nash/domain/test_geometry.py -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/features/hunter_nash/domain/geometry.py tests/features/hunter_nash/domain/test_geometry.py
git commit -m "feat: add ternary extraction geometry"
```

### Task 3: Automatic paired tie-line ordering and system preparation

**Files:**
- Create: `src/destilacion_playstore/features/hunter_nash/domain/ordering.py`
- Create: `tests/features/hunter_nash/domain/test_ordering.py`
- Modify: `src/destilacion_playstore/features/hunter_nash/domain/models.py`
- Modify: `tests/features/hunter_nash/conftest.py`

**Interfaces:**
- Consumes: validated `ExperimentalTieLine` tuples, optional explicit plait point, geometry, and ordering tolerances.
- Produces: `TieLineOrderingAudit` and `order_tie_lines(lines, plait_point) -> TieLineOrderingAudit` with ordered intact pairs, source row indices, direction, joint distances, and warnings.

- [ ] **Step 1: Write failing ordering tests**

Cover ordered, shuffled, and fully reversed rows producing the same paired order; role permutations not affecting geometric order; extract/raffinate endpoints staying paired; orientation toward explicit plait point; orientation by minimum branch separation when plait is absent; crossed tie-lines; branch self-intersection; duplicated rows; and two nearly equal materially different paths. The ambiguous-path regression must assert `TernaryEquilibriumError` rather than any guessed ordering.

- [ ] **Step 2: Run the ordering tests and verify red**

Run: `uv run pytest tests/features/hunter_nash/domain/test_ordering.py -q -p no:cacheprovider`

Expected: FAIL because ordering is not implemented.

- [ ] **Step 3: Implement deterministic joint ordering**

Use the approved joint distance:

```text
d(i, j) = ||E_i - E_j||₂ + ||R_i - R_j||₂
```

Build the complete joint-distance graph and its deterministic minimum-spanning tree. Accept it as an ordering only when it has exactly two endpoints, every node degree is at most two, and no alternative edge within ordering tolerance creates a materially different path; otherwise reject it as ambiguous. Traverse the resulting path, then validate continuity independently on both branches, tie-line crossing, and direction toward the plait region. This keeps ordering polynomial for dynamically added rows and never alters the user-declared phase labels.

- [ ] **Step 4: Run the ordering tests and verify green**

Run: `uv run pytest tests/features/hunter_nash/domain/test_ordering.py -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/features/hunter_nash/domain/models.py src/destilacion_playstore/features/hunter_nash/domain/ordering.py tests/features/hunter_nash/conftest.py tests/features/hunter_nash/domain/test_ordering.py
git commit -m "feat: order experimental ternary tie lines"
```

### Task 4: Shared binodal and parametric equilibrium service

**Files:**
- Create: `src/destilacion_playstore/features/hunter_nash/domain/equilibrium.py`
- Create: `tests/features/hunter_nash/domain/test_equilibrium.py`
- Modify: `src/destilacion_playstore/features/hunter_nash/domain/models.py`
- Modify: `src/destilacion_playstore/features/hunter_nash/domain/tolerances.py`

**Interfaces:**
- Consumes: Task 3 ordering audit, Task 2 geometry, SciPy `PchipInterpolator` and `brentq`.
- Produces: `build_equilibrium_system(inputs) -> TernaryEquilibriumSystem` and `TernaryEquilibriumModel` with the exact public methods listed above.

- [ ] **Step 1: Write failing system and interpolation tests**

Assert normalized joint cumulative-arc parameterization, exact reproduction of experimental endpoints, dense PCHIP samples inside the simplex, explicit plait preservation, estimated-plait provenance/residual, and graceful continuation of strictly in-range queries when plait estimation is unreliable.

- [ ] **Step 2: Run those tests and verify red**

Run: `uv run pytest tests/features/hunter_nash/domain/test_equilibrium.py -k "system or interpolation or plait" -q -p no:cacheprovider`

Expected: FAIL because the equilibrium service does not exist.

- [ ] **Step 3: Implement system construction and in-range PCHIP branches**

Create one common parameter `t` from normalized cumulative joint extract/raffinate arc length. Interpolate only two independent components per branch and reconstruct the third from unity. Dense post-construction validation must reject any nonphysical branch, crossing, or nonfinite value.

- [ ] **Step 4: Implement explicit and estimated plait handling**

Store `PlaitPointOrigin.EXPERIMENTAL` for capture and `ESTIMATED` for constrained continuation. An unreliable estimate remains an audit warning until a query actually requires that continuation, when it raises `TernaryEquilibriumError`.

- [ ] **Step 5: Run the system tests and verify green**

Run: `uv run pytest tests/features/hunter_nash/domain/test_equilibrium.py -k "system or interpolation or plait" -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 6: Write failing extrapolation and root-discovery tests**

Cover experimental, interpolated, and extrapolated tie-line origins; linear endpoint trends; simplex-boundary stop; reversal and self-intersection rejection; unavailable plait continuation; unique, multiple, close, tangential, and endpoint roots; absent roots; `segment` versus `infinite_line`; branch intersections; and target-role lookup. The endpoint/tangency tests must not depend on a sign change.

- [ ] **Step 7: Run the root tests and verify red**

Run: `uv run pytest tests/features/hunter_nash/domain/test_equilibrium.py -k "extrapolat or root or intersection or target or tie_line" -q -p no:cacheprovider`

Expected: FAIL because query behavior is incomplete.

- [ ] **Step 8: Implement controlled extrapolation and adaptive root discovery**

Use linear continuation from the nearest physical endpoint trend and stop before the first configured physical boundary. Discover roots with adaptive subdivision, sign brackets refined by `brentq`, stationary residual candidates for tangencies, original-residual validation, and coordinate-tolerance deduplication. Return multiple physical roots to the caller; do not silently select one.

- [ ] **Step 9: Run the complete equilibrium tests**

Run: `uv run pytest tests/features/hunter_nash/domain/test_equilibrium.py -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 10: Commit**

```bash
git add src/destilacion_playstore/features/hunter_nash/domain tests/features/hunter_nash/domain/test_equilibrium.py
git commit -m "feat: model ternary liquid equilibrium"
```

### Task 5: Single-stage extraction solver

**Files:**
- Create: `src/destilacion_playstore/features/hunter_nash/domain/single_stage.py`
- Create: `tests/features/hunter_nash/domain/test_single_stage.py`

**Interfaces:**
- Consumes: `TernaryEquilibriumModel`, `SingleStageInputs`, Task 2 lever rule, and Task 1 validation.
- Produces: `solve_single_stage(model, inputs) -> SingleStageResult`.

- [ ] **Step 1: Write failing single-stage tests**

Assert the weighted mixing point for configurable ternary solvent, exact total flow, one physical segment tie-line through `M`, extract/raffinate flows, global and all three component residuals, provenance retention, a controlled extrapolation warning, outside-two-phase rejection, ambiguous tie-line rejection, negative-flow rejection, and no mutation of the equilibrium system.

- [ ] **Step 2: Run the tests and verify red**

Run: `uv run pytest tests/features/hunter_nash/domain/test_single_stage.py -q -p no:cacheprovider`

Expected: FAIL because `solve_single_stage` is missing.

- [ ] **Step 3: Implement the single-stage solver**

Use the exact signature from the Interfaces block. Calculate `M` by component mass balance, request one `TieLineQuery.SEGMENT` solution, calculate phase flows by lever rule, and validate stored residuals. Do not call chart or presentation code.

- [ ] **Step 4: Run the tests and verify green**

Run: `uv run pytest tests/features/hunter_nash/domain/test_single_stage.py -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/features/hunter_nash/domain/single_stage.py tests/features/hunter_nash/domain/test_single_stage.py
git commit -m "feat: solve single-stage liquid extraction"
```

### Task 6: Minimum-solvent candidates and operating-solvent resolution

**Files:**
- Create: `src/destilacion_playstore/features/hunter_nash/domain/minimum_solvent.py`
- Create: `tests/features/hunter_nash/domain/test_minimum_solvent.py`
- Modify: `src/destilacion_playstore/features/hunter_nash/domain/models.py`

**Interfaces:**
- Consumes: `TernaryEquilibriumModel`, `HunterNashInputs`, target `R_N`, geometry, and validation.
- Produces: `calculate_minimum_solvent(...) -> MinimumSolventResult` and `resolve_operating_solvent(inputs, minimum) -> float`.

- [ ] **Step 1: Write failing candidate-discovery tests**

Cover one physical `Emax`, several candidates, wrong extension direction, no intersection, negative lever flow, outside-simplex `Mmin`, duplicate candidates, and nearly parallel/coincident `Emax-R_N` with `F-S`. Assert every discovered candidate becomes applicable or rejected with a reason and the greatest applicable positive `Smin` controls.

- [ ] **Step 2: Run candidate tests and verify red**

Run: `uv run pytest tests/features/hunter_nash/domain/test_minimum_solvent.py -k "candidate or minimum or parallel" -q -p no:cacheprovider`

Expected: FAIL because minimum-solvent discovery is absent.

- [ ] **Step 3: Implement candidate discovery and selection**

Query the shared equilibrium service in `TieLineQuery.INFINITE_LINE` mode, construct every physical `Emax`, calculate `Mmin`, validate the lever rule and balances, retain rejected candidates for audit, deduplicate geometrically, and select the largest applicable lower bound.

- [ ] **Step 4: Write failing operating-solvent tests**

Assert direct mode rejects below/equal and accepts above `Smin`; multiple mode rejects factors below/equal to one and accepts above one; nonfinite values fail; and the output is exactly the operating `S`, not a recomputed minimum.

- [ ] **Step 5: Implement and verify operating-solvent resolution**

Run before implementation: `uv run pytest tests/features/hunter_nash/domain/test_minimum_solvent.py -k operating -q -p no:cacheprovider`

Implement:

```python
def resolve_operating_solvent(
    inputs: HunterNashInputs,
    minimum: MinimumSolventResult,
) -> float: ...
```

Then run: `uv run pytest tests/features/hunter_nash/domain/test_minimum_solvent.py -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/destilacion_playstore/features/hunter_nash/domain/minimum_solvent.py src/destilacion_playstore/features/hunter_nash/domain/models.py tests/features/hunter_nash/domain/test_minimum_solvent.py
git commit -m "feat: calculate Hunter-Nash minimum solvent"
```

### Task 7: Hunter-Nash stepping and countercurrent flow audit

**Files:**
- Create: `src/destilacion_playstore/features/hunter_nash/domain/hunter_nash.py`
- Create: `tests/features/hunter_nash/domain/test_hunter_nash.py`
- Modify: `src/destilacion_playstore/features/hunter_nash/domain/models.py`

**Interfaces:**
- Consumes: Tasks 2, 4, and 6 plus `HunterNashInputs`.
- Produces: `locate_target_raffinate(...)`, `reconstruct_stage_flows(...)`, and `solve_hunter_nash(model, inputs) -> HunterNashResult`.

- [ ] **Step 1: Write failing target and construction tests**

Cover unique target solute lookup on the raffinate branch, endpoint target, no target, two physical targets, wrong extraction direction, `M`, `E1`, and fixed `P`, plus nearly parallel `S-target` and `F-E1`. Assert `target_raffinate` remains the Smin endpoint. Cover a unique physical extract-branch intersection on the infinite `R_i-P` line when its parameter is below 1 and controlled ambiguity for multiple distinct intersections. Ambiguous targets and degenerate constructions must use specific controlled errors.

- [ ] **Step 2: Run construction tests and verify red**

Run: `uv run pytest tests/features/hunter_nash/domain/test_hunter_nash.py -k "target or construction or operating_point" -q -p no:cacheprovider`

Expected: FAIL because the Hunter-Nash solver is absent.

- [ ] **Step 3: Implement target lookup and initial construction**

Normalize the target role through `ComponentRoleMap`, retain the resulting A/B/C composition, calculate target-based `Smin` and operating `S`, then form a target-based geometric staircase estimate using domain geometry only. The reconciled shooting trials must rebuild operational `M`, `E1`, and `P` from each candidate terminal raffinate.

- [ ] **Step 4: Write failing stepping and shooting tests**

Assert each full stage records `E_i`, equilibrium `R_i`, the infinite `R_i-P` construction, tie-line origin/parameter, and residuals. Cover exact target, crossing target, extrapolated stage, progress loss, repeated point, cycle, absent or multiple distinct next intersections, and maximum-stage safeguard. Add shooting regressions proving that with fixed `F` and operating `S`, each integer-count trial rebuilds the operational construction using its candidate terminal raffinate, solves final-raffinate self-consistency, chooses the first cascade reaching/passing the objective, and rejects a cascade whose penultimate raffinate already reaches it. Cover adaptive bounds, rootless/no-cascade termination, and exhaustion of the global 64-candidate evaluation budget. Assert target remains the Smin design endpoint, achieved composition comes from the last full balanced stage, and neither composition clamping nor a fractional stage is reported.

- [ ] **Step 5: Implement bounded integer shooting and stage stepping**

Use one complete equilibrium pair per stage. Seed the integer count from the geometric staircase, then adaptively bracket/refine the terminal-raffinate shooting fixed point for each relevant count. Keep feed `F` and operating `S` fixed, rebuild `M/E1/P` from each candidate terminal raffinate, and select the first self-consistent cascade reaching/passing the requested objective whose penultimate raffinate has not already reached it. Bound the search globally to 64 candidate cascades and return a controlled error on no solution or exhausted budget. Deduplicate points with the centralized cycle tolerance and enforce the centralized stage maximum. Never clamp the achieved composition to the target or create a fractional stage.

- [ ] **Step 6: Write failing countercurrent-flow tests**

Cover a two-stage hand calculation, global balance, every component balance, boundary streams `R_0 = F` and `E_(N+1) = S`, nonnegative finite flows, singular balance systems, and a geometrically plausible sequence whose flow solution is nonphysical.

- [ ] **Step 7: Implement flow reconstruction and final result audit**

Implement:

```python
def reconstruct_stage_flows(
    inputs: HunterNashInputs,
    operating_solvent_kg_h: float,
    stages: tuple[HunterNashStage, ...],
) -> tuple[HunterNashStage, ...]: ...
```

Return new immutable stage records with flows/residuals. Reject rather than clip nonphysical flows.

- [ ] **Step 8: Run the complete solver tests**

Run: `uv run pytest tests/features/hunter_nash/domain/test_hunter_nash.py -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 9: Commit**

```bash
git add src/destilacion_playstore/features/hunter_nash/domain/hunter_nash.py src/destilacion_playstore/features/hunter_nash/domain/models.py tests/features/hunter_nash/domain/test_hunter_nash.py
git commit -m "feat: solve countercurrent Hunter-Nash stages"
```

### Task 8: Application use cases and reusable prepared equilibrium

**Files:**
- Create: `src/destilacion_playstore/features/hunter_nash/application/__init__.py`
- Create: `src/destilacion_playstore/features/hunter_nash/application/prepare_equilibrium.py`
- Create: `src/destilacion_playstore/features/hunter_nash/application/calculate_single_stage.py`
- Create: `src/destilacion_playstore/features/hunter_nash/application/calculate_hunter_nash.py`
- Create: `tests/features/hunter_nash/application/__init__.py`
- Create: `tests/features/hunter_nash/application/test_use_cases.py`

**Interfaces:**
- Consumes: all completed domain interfaces.
- Produces: `PrepareTernaryEquilibrium.execute(inputs) -> TernaryEquilibriumModel`; `CalculateSingleStage.execute(model, inputs) -> SingleStageResult`; `CalculateHunterNash.execute(model, inputs) -> HunterNashResult`.

- [ ] **Step 1: Write failing orchestration tests**

Assert preparation validates once and creates the shared model; both calculation use cases receive the same model object; results retain the same system audit; no use case accesses SQLite, Flet, chart rendering, procedure, or export; expected domain errors pass through unchanged.

- [ ] **Step 2: Run and verify red**

Run: `uv run pytest tests/features/hunter_nash/application/test_use_cases.py -q -p no:cacheprovider`

Expected: FAIL because application services do not exist.

- [ ] **Step 3: Implement thin synchronous use cases**

Keep constructors dependency-free and `execute()` synchronous. Do not add repositories or database connection parameters.

- [ ] **Step 4: Run and verify green**

Run: `uv run pytest tests/features/hunter_nash/application/test_use_cases.py -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/features/hunter_nash/application tests/features/hunter_nash/application/test_use_cases.py
git commit -m "feat: add liquid extraction use cases"
```

### Task 9: Session state, chart projections, and academic procedure

**Files:**
- Create: `src/destilacion_playstore/features/hunter_nash/presentation/__init__.py`
- Create: `src/destilacion_playstore/features/hunter_nash/presentation/state.py`
- Create: `src/destilacion_playstore/features/hunter_nash/presentation/chart_data.py`
- Create: `src/destilacion_playstore/features/hunter_nash/presentation/procedure.py`
- Create: `tests/features/hunter_nash/presentation/__init__.py`
- Create: `tests/features/hunter_nash/presentation/test_state.py`
- Create: `tests/features/hunter_nash/presentation/test_chart_data.py`
- Create: `tests/features/hunter_nash/presentation/test_procedure.py`

**Interfaces:**
- Consumes: shared system plus immutable single-stage/Hunter-Nash results.
- Produces: `ExtractionMode`, `DiagramOptions`, `ChartCacheKey`, `HunterNashModuleState`, `TernaryChartData`, `build_single_stage_chart_data(...)`, `build_hunter_nash_chart_data(...)`, `build_procedure(...)`, and `build_pdf_procedure(...)`.

- [ ] **Step 1: Write failing state tests**

Assert shared capture/model acceptance, per-mode signatures/results, shared edit staling both modes without clearing raw capture, mode edit staling only its mode, mode switching preserving both captures/results, active-mode `can_export`, pending PDF fallback, chart cache keyed by active result identity plus options, visual options clearing only image cache, and stale cached bytes never crossing modes.

- [ ] **Step 2: Run state tests and verify red**

Run: `uv run pytest tests/features/hunter_nash/presentation/test_state.py -q -p no:cacheprovider`

Expected: FAIL because the state model is absent.

- [ ] **Step 3: Implement in-memory state and invalidation**

Do not persist to SQLite, preferences, or files. `can_export` is true only when the active mode has a non-stale result and export is idle.

- [ ] **Step 4: Write failing projection and procedure tests**

Assert original A/B/C labels after role normalization; binodal always present; optional layers match `DiagramOptions`; single-stage points/lines; Hunter-Nash target and achieved raffinate separately projected and labeled (one `R_N` label only when compositions are exactly equal); Smin geometry ends at target while operating constructions use achieved raffinate; every Hunter-Nash equilibrium and infinite-line operating construction; stepping unavailable without a valid Hunter-Nash result; provenance/warnings; and complete Markdown sections for common system, ordering, plait, interpolation/extrapolation, balances, target-based `Smin`, achieved-raffinate-based `M/E1/P`, stages, shooting reconciliation, and integer stopping convention.

- [ ] **Step 5: Implement pure projections**

Neither builder imports Flet, Matplotlib, `python-ternary`, fpdf2, nor calls a solver. `build_pdf_procedure()` uses stored audit fields and canonical academic visibility rather than current screen switches.

- [ ] **Step 6: Run presentation projection tests**

Run: `uv run pytest tests/features/hunter_nash/presentation/test_state.py tests/features/hunter_nash/presentation/test_chart_data.py tests/features/hunter_nash/presentation/test_procedure.py -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add src/destilacion_playstore/features/hunter_nash/presentation/state.py src/destilacion_playstore/features/hunter_nash/presentation/chart_data.py src/destilacion_playstore/features/hunter_nash/presentation/procedure.py tests/features/hunter_nash/presentation
git commit -m "feat: project ternary extraction results"
```

### Task 10: Lazy Matplotlib/python-ternary renderer and Android packaging

**Files:**
- Modify: `pyproject.toml`
- Modify: `uv.lock`
- Create: `src/destilacion_playstore/features/hunter_nash/presentation/chart_renderer.py`
- Create: `tests/features/hunter_nash/presentation/test_chart_renderer.py`

**Interfaces:**
- Consumes: `TernaryChartData` and `DiagramOptions` from Task 9.
- Produces: `render_ternary_chart(data, options, *, dpi=160) -> bytes` returning PNG bytes; no module-level Matplotlib or `ternary` import.

- [ ] **Step 1: Write failing lazy-import and rendering tests**

Use an isolated subprocess to assert importing `destilacion_playstore.presentation.app`, Phase 5 application/domain modules, and `chart_data` does not add `matplotlib`, `matplotlib.pyplot`, `ternary`, or `chart_renderer` to `sys.modules`. Add renderer tests asserting PNG signature, original A/B/C vertex labels, binodal always drawn, each optional layer independently present/absent, no tooltip/picker callbacks, canonical Hunter-Nash stage paths, and figure closure after success or failure.

- [ ] **Step 2: Run and verify red**

Run: `uv run pytest tests/features/hunter_nash/presentation/test_chart_renderer.py -q -p no:cacheprovider`

Expected: FAIL because dependencies/configuration and renderer are missing.

- [ ] **Step 3: Add the approved dependencies and Android extraction config**

Run:

```bash
uv add "matplotlib==3.10.9" python-ternary
```

Add exactly:

```toml
[tool.flet.android]
extract_packages = ["matplotlib"]
```

Do not add an Excel dependency or any alternative chart package.

- [ ] **Step 4: Implement the lazy renderer**

Import Matplotlib and `ternary` inside `render_ternary_chart()` only. Use `Agg`, deterministic colors/line styles, a mobile-readable square canvas, no interactive callbacks, `BytesIO`, and `finally: pyplot.close(figure)`.

- [ ] **Step 5: Run renderer and dependency checks**

Run:

```bash
uv run pytest tests/features/hunter_nash/presentation/test_chart_renderer.py -q -p no:cacheprovider
uv lock --check
```

Expected: tests PASS and lock check exits 0.

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml uv.lock src/destilacion_playstore/features/hunter_nash/presentation/chart_renderer.py tests/features/hunter_nash/presentation/test_chart_renderer.py
git commit -m "feat: render lazy ternary diagrams"
```

### Task 11: Mobile Flet capture, modes, results, and lazy navigation

**Files:**
- Create: `src/destilacion_playstore/features/hunter_nash/presentation/composition_controls.py`
- Create: `src/destilacion_playstore/features/hunter_nash/presentation/view.py`
- Modify: `src/destilacion_playstore/presentation/home/view.py`
- Modify: `src/destilacion_playstore/presentation/app.py`
- Create: `tests/features/hunter_nash/presentation/test_composition_controls.py`
- Create: `tests/features/hunter_nash/presentation/test_view.py`
- Modify: `tests/presentation/home/test_home_view.py`
- Modify: `tests/presentation/test_app.py`

**Interfaces:**
- Consumes: Tasks 8–10 and an optional PDF export controller protocol.
- Produces: `CompositionEditor`, `TieLineCard`, `HunterNashView`, enabled home route `hunter_nash`, and `ApplicationShell.show_hunter_nash()` with imports local to that method.

- [ ] **Step 1: Write failing composition-control tests**

Assert three initial expandable cards, extract/refined blocks, A/B editable, C read-only, `C=100-A-B` on every change, numeric formatting, empty/nonnumeric/negative/over-100 inline errors, invalid rows excluded from domain capture, dynamic add, deletion above three, and delete disabled at three. Assert explicit endpoint labels remain unchanged when advisory classification warns.

- [ ] **Step 2: Run and verify red**

Run: `uv run pytest tests/features/hunter_nash/presentation/test_composition_controls.py -q -p no:cacheprovider`

Expected: FAIL because controls do not exist.

- [ ] **Step 3: Implement reusable mobile composition controls**

Follow current Flet 1.0 patterns and project colors. Helpers parse display text only; domain validation remains authoritative.

- [ ] **Step 4: Write failing view and state-flow tests**

Cover the approved common sections, free-text component names, one-to-one role dropdowns, optional plait editor, two visible mode selectors, single-stage and Hunter-Nash inputs, configurable ternary solvent, active-mode calculation, generator loading state, controlled error restoration, shared/mode invalidation, preserved capture on mode switch, summaries/tables/procedure, grouped diagram switches, always-visible binodal, stepping switch availability, and PDF-only buttons.

Add asynchronous chart tests asserting calculation does not render; first diagram request uses `asyncio.to_thread(render_ternary_chart, ...)`, blocks duplicate requests, caches bytes, option changes re-render only, failures restore controls, and the enlarged `InteractiveViewer` supports pan/scale/reset/close with no tooltip or selection handlers.

- [ ] **Step 5: Implement the mobile view**

Keep numerical calculation synchronous using the existing generator-yield loading pattern. Only chart rendering may use a worker thread because it consumes immutable in-memory projections and no SQLite connection.

- [ ] **Step 6: Write failing navigation/startup tests**

Update home tests so active cards are `ideal`, `nonideal`, `mccabe`, and `hunter_nash`. Update app tests to navigate to/from `hunter_nash` while retaining the one existing SQLite connection. Add an isolated startup test proving home construction does not import `destilacion_playstore.features.hunter_nash.presentation.view`, `chart_renderer`, `matplotlib`, or `ternary`; invoking `show_hunter_nash()` may import the view but still must not import plotting packages before a diagram request.

- [ ] **Step 7: Implement lazy route integration**

Add the fourth callback to `build_home_view(...)`. In `ApplicationShell.show_hunter_nash()`, import Phase 5 use cases, view, exporter, and controller locally, then mount a fresh session view. Do not pass the SQLite connection to Phase 5.

- [ ] **Step 8: Run focused UI and shell tests**

Run:

```bash
uv run pytest tests/features/hunter_nash/presentation/test_composition_controls.py tests/features/hunter_nash/presentation/test_view.py tests/presentation/home/test_home_view.py tests/presentation/test_app.py -q -p no:cacheprovider
```

Expected: PASS.

- [ ] **Step 9: Commit**

```bash
git add src/destilacion_playstore/features/hunter_nash/presentation/composition_controls.py src/destilacion_playstore/features/hunter_nash/presentation/view.py src/destilacion_playstore/presentation/home/view.py src/destilacion_playstore/presentation/app.py tests/features/hunter_nash/presentation/test_composition_controls.py tests/features/hunter_nash/presentation/test_view.py tests/presentation/home/test_home_view.py tests/presentation/test_app.py
git commit -m "feat: add mobile liquid extraction interface"
```

### Task 12: Active-mode academic PDF and native sharing

**Files:**
- Create: `src/destilacion_playstore/features/hunter_nash/infrastructure/__init__.py`
- Create: `src/destilacion_playstore/features/hunter_nash/infrastructure/pdf_exporter.py`
- Create: `src/destilacion_playstore/features/hunter_nash/presentation/export_controller.py`
- Create: `tests/features/hunter_nash/infrastructure/__init__.py`
- Create: `tests/features/hunter_nash/infrastructure/test_pdf_exporter.py`
- Create: `tests/features/hunter_nash/presentation/test_export_controller.py`
- Modify: `src/destilacion_playstore/features/hunter_nash/presentation/view.py`
- Modify: `src/destilacion_playstore/presentation/app.py`

**Interfaces:**
- Consumes: active valid mode/system/result, canonical chart projection, `render_ternary_chart`, and stored procedure.
- Produces: `export_pdf(report: TernaryPdfReport) -> bytes` and `ExportController.export_pdf_and_share(state) -> ExportOutcome`.

- [ ] **Step 1: Write failing PDF content tests**

For each mode assert `%PDF-` bytes, common component/role/tie-line data, explicit/estimated plait origin, active inputs/results, warnings, complete procedure, high-resolution canonical ternary image, and appropriate result tables. Assert Hunter-Nash PDF distinguishes target and achieved raffinate (or deduplicates exact equality), draws target-based Smin geometry and achieved-raffinate-based operational geometry, and documents the shooting reconciliation and integer-stage audit. Assert single-stage PDF contains no Hunter-Nash result and Hunter-Nash PDF contains no stale single-stage result. Assert canonical PDF includes academic layers even when screen switches hide them.

- [ ] **Step 2: Run and verify red**

Run: `uv run pytest tests/features/hunter_nash/infrastructure/test_pdf_exporter.py -q -p no:cacheprovider`

Expected: FAIL because the exporter is absent.

- [ ] **Step 3: Implement report assembly and fpdf2 export**

Define `TernaryPdfReport` as an immutable presentation DTO containing the shared system, active mode/result, procedure, canonical chart data, and warnings. The exporter may render the canonical PNG but may not rebuild equilibrium or call a solver.

- [ ] **Step 4: Write failing export-controller tests**

Assert export disabled without an active valid result, stale active mode rejected even when the other mode is valid, filename identifies the active mode, PDF MIME/bytes passed to `ShareFile.from_bytes`, successful native sharing, fallback preservation/save, duplicate export lockout, and no Excel method/button/control.

- [ ] **Step 5: Implement controller and wire the view**

Generate PDF bytes in `asyncio.to_thread` because the operation is CPU-bound and uses no SQLite. Preserve existing native share/fallback semantics and restore UI state in `finally`.

- [ ] **Step 6: Run PDF and controller tests**

Run:

```bash
uv run pytest tests/features/hunter_nash/infrastructure/test_pdf_exporter.py tests/features/hunter_nash/presentation/test_export_controller.py tests/features/hunter_nash/presentation/test_view.py tests/presentation/test_app.py -q -p no:cacheprovider
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add src/destilacion_playstore/features/hunter_nash/infrastructure src/destilacion_playstore/features/hunter_nash/presentation/export_controller.py src/destilacion_playstore/features/hunter_nash/presentation/view.py src/destilacion_playstore/presentation/app.py tests/features/hunter_nash/infrastructure tests/features/hunter_nash/presentation/test_export_controller.py tests/features/hunter_nash/presentation/test_view.py tests/presentation/test_app.py
git commit -m "feat: export active liquid extraction result"
```

### Task 13: Academic regressions, full verification, and persistent decisions

**Files:**
- Modify: `tests/features/hunter_nash/conftest.py`
- Create: `tests/features/hunter_nash/application/test_academic_regressions.py`
- Modify: `NOTES.md`

**Interfaces:**
- Consumes: the completed Phase 5 feature and academic references under `agents/Hunter_Nash/references/`.
- Produces: independently validated regression anchors and persistent architecture context.

- [ ] **Step 1: Add the academic fixtures before pinning outputs**

Transcribe the mass-percentage feed, solvent, and paired experimental equilibrium values used by `Ext liq liq part2 v1.pdf` and `Ext liq liq part3 v10.pdf` into test fixtures with comments naming the source page/section. Preserve declared extract/raffinate endpoints and do not put this data in production. The Part 2 tie-line used by the regression is `INTERPOLATED` under the exact paired-endpoint model; preserve the material's graphical/extrapolated reading as an audited discrepancy, not as required provenance.

- [ ] **Step 2: Write the single-stage academic regression**

Use the published `45 kg` feed and `22.75 kg` water treatment case. Assert total/component balances tightly, `INTERPOLATED` tie-line provenance under the exact paired-endpoint model, and phase compositions/flows within tolerances justified by the graphical source. Record the source's graphical/extrapolation reading as a discrepancy rather than requiring extrapolated provenance.

- [ ] **Step 3: Write the Hunter-Nash academic regression**

Assert the full audit, physical balances, requested objective versus actual achieved terminal raffinate, integer stages, and exact paired-endpoint PCHIP outputs:

```python
assert result.target_raffinate.a == pytest.approx(0.10)
assert result.minimum_solvent.controlling_kg_h == pytest.approx(462.0080863923127, abs=1e-9)
assert result.operating_solvent_kg_h == pytest.approx(693.012129588469, abs=1e-9)
assert result.stage_count == 4
assert result.achieved_raffinate.a == pytest.approx(0.083883819, abs=2e-8)
```

The slide readings near `Smin ≈ 233 kg/h`, `S ≈ 350 kg/h`, and 5 stages
remain an audited graphical discrepancy, not normative assertions to force.
Independently recompute all stage and overall balances. Assert Part 2's
`INTERPOLATED` provenance and record why it differs from the graphical
extrapolation/reading in the source material.

- [ ] **Step 4: Run all Phase 5 tests**

Run: `uv run pytest tests/features/hunter_nash -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 5: Run the complete suite**

Run: `uv run pytest -q -p no:cacheprovider --basetemp=.tmp/pytest-phase5-final`

Expected: all tests PASS with no regression in ideal, nonideal, McCabe-Thiele, database, home, or application shell behavior.

- [ ] **Step 6: Run compile, dependency, diff, and startup verification**

Run:

```bash
uv run python -m compileall -q src tests
uv lock --check
git diff --check
uv run python -c "import sys; import destilacion_playstore.presentation.app; assert 'matplotlib' not in sys.modules and 'ternary' not in sys.modules"
```

Expected: every command exits 0.

- [ ] **Step 7: Run the web smoke test**

Run: `uv run flet run --web --port 8501 src/main.py`

Verify home startup, the enabled extraction card, common capture, mode switching, one valid calculation per mode, lazy first diagram render, enlarge/pan/zoom/reset, option-only redraw, procedure, active-mode PDF export state, and controlled invalid input. Stop the service after the smoke test.

- [ ] **Step 8: Update persistent decisions**

Record only durable Phase 5 contracts in `NOTES.md`: role normalization, paired parametric equilibrium, controlled extrapolation/provenance, visible shared solvers, integer stages, session invalidation, lazy plotting/Android packaging, and PDF-only active-mode export.

- [ ] **Step 9: Commit**

```bash
git add tests/features/hunter_nash/conftest.py tests/features/hunter_nash/application/test_academic_regressions.py NOTES.md
git commit -m "test: cover academic Hunter-Nash workflows"
```

- [ ] **Step 10: Final branch report**

Report dependencies/version, architecture, academic results and tolerances, interpolation/extrapolation provenance, `Smin`, operating `S`, stage count, balance residuals, UI/PDF behavior, commands executed, suite result, commits, modified files, and that `feat/hunter-nash` is the branch to merge before removing the worktree.

## Exact Implementation Order

```text
1. immutable models, tolerances, validation, and controlled errors
2. pure ternary geometry and lever rule
3. paired tie-line ordering
4. PCHIP branches, plait handling, extrapolation, and roots
5. single-stage extraction
6. Smin candidates and operating solvent
7. Hunter-Nash construction, integer stepping, and stage flows
8. synchronous application use cases
9. session invalidation, chart projections, and procedure
10. approved plotting dependencies, lazy renderer, and Android extraction
11. mobile capture, modes, results, diagram interaction, and lazy route
12. active-mode PDF and native sharing
13. academic regressions, full verification, and NOTES.md
```

## Final Runtime Flow

```text
shared raw A/B/C capture
        ↓ validate names, roles, percentages, declared phase endpoints
ordered paired experimental tie-lines + explicit/estimated plait
        ↓
shared TernaryEquilibriumModel: E(t) ↔ R(t)
        ├──────────── single stage: F + S → M → E + R
        └──────────── Hunter-Nash requested objective R_N
                                      ↓ defines
                                    Smin
                                      ↓ with fixed F, select operating S
                         integer-count shooting / fixed-point search
                         ├─ candidate terminal raffinate per stage count
                         ├─ rebuild M/E1/P and step the full cascade
                         └─ accept first consistent count; penultimate > target
                                      ↓
                              achieved R_N = stages[-1].raffinate
                                      ↓
                         final M/E1/P and balanced cascade
                                      ↓
                              immutable active result
                         ┌───────────┼────────────┐
                         UI       procedure    chart data
                                                 ↓ on demand
                                      lazy Matplotlib/python-ternary
                                      PNG cache / zoomable viewer
                                                 ↓ active valid mode only
                                         canonical academic PDF
```
