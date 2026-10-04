# Phase 5 Independent Solubility-Curve Data Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an independent editable solubility-point dataset that becomes the sole source of the ternary binodal while retaining tie-lines as validated extract/raffinate correspondences.

**Architecture:** Extend the immutable shared system contract with raw and ordered solubility points. Build two PCHIP binodal branches from those points, then project declared tie-line endpoints onto their named branches and interpolate only the branch-to-branch correspondence. Both extraction modes continue consuming the same equilibrium model; UI, chart, procedure, and PDF consume stored system data without recalculation.

**Tech Stack:** Python 3.13, SciPy PCHIP/`brentq`, Flet 1.0, Matplotlib 3.10.9, python-ternary, fpdf2, pytest, uv.

**Spec:** `docs/superpowers/specs/2026-09-30-phase-5-hunter-nash-design.md`

## Global Constraints

- Solubility points and tie-lines are independent required datasets with a minimum of three complete records each.
- Solubility points are the only primary binodal source; never append tie-line endpoints silently.
- A/B are editable percentages, C is read-only `100 - A - B`, and invalid rows never reach the domain.
- Solubility-point input order must not affect the ordered curve; ambiguous, duplicate, branching, or self-intersecting paths fail explicitly.
- The component-role map orients the ordered curve from the extraction-solvent-rich side toward the carrier-rich side.
- A supplied plait point remains optional and explicit; an estimate remains marked estimated.
- Declared extract and raffinate endpoints retain their user-assigned roles and must agree with the corresponding binodal branch within a centralized tolerance; never swap or silently project invalid data.
- PCHIP models each binodal branch. Tie-line interpolation models only the correspondence between branch parameters.
- Single-stage, `Smin`, and Hunter-Nash continue using the shared equilibrium service and stored immutable results.
- The UI must distinguish `Curva de Solubilidad` from `Líneas de reparto` by headings, helper copy, spacing, and a divider, not color alone.
- The chart switch `Puntos experimentales` controls solubility points; `Líneas experimentales` controls declared tie-line segments and endpoints.
- PDF includes separate solubility-point and tie-line tables for the active valid mode only; no Excel export is introduced.
- No new dependency, SQLite access, persistence, tooltip, chart editing, or unrelated production change.
- Write every behavioral regression red before changing its production behavior; keep commits atomic.

## Review Focus

- Three points that form a geometric path but leave one physical branch without an interval must fail as insufficient branch coverage; Task 2 owns this regression.
- Two materially equal point orders must fail as ambiguous instead of depending on input row order; Task 2 owns this regression.
- A tie-line endpoint near a branch within tolerance is accepted without mutating the original composition, while one outside tolerance fails specifically; Task 3 owns this regression.
- Shuffling only solubility rows must not change single-stage, minimum-solvent, or Hunter-Nash results; Tasks 3 and 6 own this regression.
- Editing, adding, or deleting a solubility row must invalidate both mode results and diagram caches without clearing either experimental editor; Task 4 owns this regression.

---

## File Map

### New files

- `src/destilacion_playstore/features/hunter_nash/domain/binodal_ordering.py`: deterministic solubility-point path, orientation, split, and audit.
- `tests/features/hunter_nash/domain/test_binodal_ordering.py`: point-order, ambiguity, split, and coverage regressions.

### Modified domain and application files

- `src/destilacion_playstore/features/hunter_nash/domain/models.py`
- `src/destilacion_playstore/features/hunter_nash/domain/tolerances.py`
- `src/destilacion_playstore/features/hunter_nash/domain/validation.py`
- `src/destilacion_playstore/features/hunter_nash/domain/ordering.py`
- `src/destilacion_playstore/features/hunter_nash/domain/equilibrium.py`
- `src/destilacion_playstore/features/hunter_nash/application/prepare_equilibrium.py`
- domain/application tests and `tests/features/hunter_nash/conftest.py`

### Modified presentation and export files

- `src/destilacion_playstore/features/hunter_nash/presentation/composition_controls.py`
- `src/destilacion_playstore/features/hunter_nash/presentation/view.py`
- `src/destilacion_playstore/features/hunter_nash/presentation/chart_data.py`
- `src/destilacion_playstore/features/hunter_nash/presentation/procedure.py`
- `src/destilacion_playstore/features/hunter_nash/infrastructure/pdf_exporter.py`
- corresponding tests under `tests/features/hunter_nash/presentation/` and `tests/features/hunter_nash/infrastructure/`
- `NOTES.md`

## Domain Interfaces

```python
@dataclass(frozen=True, slots=True)
class BinodalOrderingAudit:
    original_to_ordered_indices: tuple[int, ...]
    ordered_points: tuple[TernaryComposition, ...]
    extract_branch_points: tuple[TernaryComposition, ...]
    raffinate_branch_points: tuple[TernaryComposition, ...]
    split_index: int
    direction: str
    source_row_indices: tuple[int, ...]
    warnings: tuple[str, ...] = ()

@dataclass(frozen=True, slots=True)
class TernarySystemInputs:
    names: ComponentNames
    roles: ComponentRoleMap
    solubility_points: tuple[TernaryComposition, ...]
    tie_lines: tuple[ExperimentalTieLine, ...]
    explicit_plait_point: TernaryComposition | None = None

def order_solubility_points(
    points: tuple[TernaryComposition, ...],
    roles: ComponentRoleMap,
    ordered_tie_lines: tuple[ExperimentalTieLine, ...],
    plait_point: PlaitPoint | None,
) -> BinodalOrderingAudit: ...

```

`ProjectedTieLine` is an internal immutable record in `equilibrium.py` containing the original `ExperimentalTieLine`, extract/raffinate branch parameters, and both geometric residuals. The original record remains available for audit and experimental chart/PDF layers; resolved equilibrium lines use the corresponding evaluated binodal points.

---

### Task 1: Migrate the immutable shared-input contract

**Files:**
- Modify: `src/destilacion_playstore/features/hunter_nash/domain/models.py`
- Modify: `src/destilacion_playstore/features/hunter_nash/domain/validation.py`
- Modify: `tests/features/hunter_nash/domain/test_models.py`
- Modify: `tests/features/hunter_nash/domain/test_validation.py`
- Modify: `tests/features/hunter_nash/conftest.py`
- Modify: existing Hunter-Nash tests that construct `TernarySystemInputs` directly.

**Interfaces:**
- Produces: `BinodalOrderingAudit`, required `TernarySystemInputs.solubility_points`, and `TernaryEquilibriumSystem.binodal_ordering_audit`.
- Preserves: all existing solver result contracts and `TernarySystemInputs.tie_lines`.

- [ ] **Step 1: Write failing contract and validation tests**

Add tests named `test_system_inputs_require_three_solubility_points`, `test_system_inputs_reject_duplicate_solubility_points`, and `test_equilibrium_system_retains_raw_and_ordered_solubility_audit`. Assert fewer than three, duplicates within `COORDINATE_TOL`, and nonphysical compositions fail with controlled `TernaryEquilibriumError`.

- [ ] **Step 2: Run the focused tests and verify red**

Run: `uv run pytest tests/features/hunter_nash/domain/test_models.py tests/features/hunter_nash/domain/test_validation.py -q -p no:cacheprovider`

Expected: FAIL because the new fields and audit type do not exist.

- [ ] **Step 3: Add the immutable fields and validation**

Make `solubility_points` a required tuple before `tie_lines`. Validate both independent three-record minimums and duplicates without changing the tie-line validation rules.

- [ ] **Step 4: Migrate all test fixtures mechanically**

For existing paired datasets, list both declared extract and raffinate endpoints explicitly in `solubility_points`; this preserves test intent without production code silently deriving them. Do not change expected solver values in this task.

- [ ] **Step 5: Run all model and validation tests**

Run: `uv run pytest tests/features/hunter_nash/domain/test_models.py tests/features/hunter_nash/domain/test_validation.py -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/destilacion_playstore/features/hunter_nash/domain/models.py src/destilacion_playstore/features/hunter_nash/domain/validation.py tests/features/hunter_nash
git commit -m "refactor: add independent solubility inputs"
```

### Task 2: Order and split the solubility curve deterministically

**Files:**
- Create: `src/destilacion_playstore/features/hunter_nash/domain/binodal_ordering.py`
- Create: `tests/features/hunter_nash/domain/test_binodal_ordering.py`
- Modify: `src/destilacion_playstore/features/hunter_nash/domain/tolerances.py`
- Modify: `src/destilacion_playstore/features/hunter_nash/domain/models.py`

**Interfaces:**
- Consumes: Task 1 compositions, roles, ordered tie-lines, and explicit/estimated plait point.
- Produces: `order_solubility_points(...) -> BinodalOrderingAudit`.

- [ ] **Step 1: Write failing path-order tests**

Cover ordered, reversed, and shuffled inputs; a duplicate cloud; a branching nearest-neighbor graph; a self-intersecting candidate; and two equal-cost orders within `ORDERING_AMBIGUITY_TOL`. Assert identical ordered paths and source-row audit for valid permutations, and specific controlled errors otherwise.

- [ ] **Step 2: Write failing orientation and split tests**

Cover every A/B/C role permutation, explicit plait near a sampled point, estimated plait between samples, and the three-point minimum. Assert extraction-solvent-rich orientation, a shared physical branch boundary, at least two points per branch after inclusion of the plait boundary, and rejection when either branch lacks an interval.

- [ ] **Step 3: Run the ordering tests and verify red**

Run: `uv run pytest tests/features/hunter_nash/domain/test_binodal_ordering.py -q -p no:cacheprovider`

Expected: FAIL because the module is absent.

- [ ] **Step 4: Implement deterministic path and split selection**

Use Cartesian distances and an auditable minimum-spanning path. Reject degree greater than two, equal alternatives within tolerance, repeated points, and segment crossings. Orient by role richness; select the split using explicit plait distance when present or the unique minimum joint residual to the ordered tie-line endpoints otherwise. Do not use input order as a tie-breaker.

- [ ] **Step 5: Run the ordering tests and verify green**

Run: `uv run pytest tests/features/hunter_nash/domain/test_binodal_ordering.py -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/destilacion_playstore/features/hunter_nash/domain/binodal_ordering.py src/destilacion_playstore/features/hunter_nash/domain/models.py src/destilacion_playstore/features/hunter_nash/domain/tolerances.py tests/features/hunter_nash/domain/test_binodal_ordering.py
git commit -m "feat: order ternary solubility points"
```

### Task 3: Decouple binodal interpolation from tie-line correspondence

**Files:**
- Modify: `src/destilacion_playstore/features/hunter_nash/domain/equilibrium.py`
- Modify: `src/destilacion_playstore/features/hunter_nash/domain/ordering.py`
- Modify: `src/destilacion_playstore/features/hunter_nash/domain/tolerances.py`
- Modify: `src/destilacion_playstore/features/hunter_nash/application/prepare_equilibrium.py`
- Modify: `tests/features/hunter_nash/domain/test_equilibrium.py`
- Modify: `tests/features/hunter_nash/domain/test_ordering.py`
- Modify: `tests/features/hunter_nash/application/test_use_cases.py`

**Interfaces:**
- Consumes: Tasks 1–2 audits.
- Produces: binodal branch PCHIPs from solubility points and a tie-line correspondence PCHIP from validated branch parameters.
- Preserves: `build_equilibrium_system`, `TernaryEquilibriumModel.tie_line_through`, `tie_lines_through`, `branch_intersections`, and `composition_at_role_fraction` public signatures.

- [ ] **Step 1: Write failing independent-binodal tests**

Assert `composition_at_role_fraction` and branch intersections follow solubility points even when tie-line endpoints differ slightly. Assert changing a valid solubility point changes the binodal while changing only a tie-line correspondence does not create a second curve.

- [ ] **Step 2: Write failing endpoint-agreement tests**

Add `BINODAL_ENDPOINT_DISTANCE_TOL = 5e-3` centrally. Test exact endpoints, endpoints at `0.9 * tolerance`, endpoints at `1.1 * tolerance`, wrong declared branch, and endpoints near a branch endpoint. Assert accepted inputs preserve the original `ExperimentalTieLine` for audit while resolved lines evaluate the binodal at the accepted projected parameters.

- [ ] **Step 3: Write failing correspondence tests**

Assert experimental tie-lines reproduce their stored endpoints within tolerance; interpolation returns points on both independent branches; shuffled solubility rows and shuffled tie-lines give invariant results; extrapolation retains existing provenance and physical guards.

- [ ] **Step 4: Run equilibrium tests and verify red**

Run: `uv run pytest tests/features/hunter_nash/domain/test_binodal_ordering.py tests/features/hunter_nash/domain/test_ordering.py tests/features/hunter_nash/domain/test_equilibrium.py tests/features/hunter_nash/application/test_use_cases.py -q -p no:cacheprovider`

Expected: FAIL against the paired-endpoint implementation.

- [ ] **Step 5: Implement two independent binodal PCHIPs**

Parameterize each audited branch by normalized Cartesian arc length and include the explicit/estimated plait boundary only as audited closure data. Preserve physical-simplex, self-intersection, and controlled continuation checks.

- [ ] **Step 6: Implement endpoint projection and correspondence**

Find the nearest branch parameter for each declared endpoint with bounded scalar minimization plus endpoint checks. Reject residuals above tolerance. Order pairs monotonically on both branches, then interpolate extract and raffinate branch parameters against the existing common tie-family parameter.

- [ ] **Step 7: Run all domain and application tests**

Run: `uv run pytest tests/features/hunter_nash/domain tests/features/hunter_nash/application/test_use_cases.py -q -p no:cacheprovider`

Expected: PASS, except academic numeric expectations intentionally deferred to Task 6.

- [ ] **Step 8: Commit**

```bash
git add src/destilacion_playstore/features/hunter_nash/domain src/destilacion_playstore/features/hunter_nash/application tests/features/hunter_nash/domain tests/features/hunter_nash/application/test_use_cases.py
git commit -m "feat: source binodal from solubility data"
```

### Task 4: Add the mobile solubility-point editor and shared invalidation

**Files:**
- Modify: `src/destilacion_playstore/features/hunter_nash/presentation/composition_controls.py`
- Modify: `src/destilacion_playstore/features/hunter_nash/presentation/view.py`
- Modify: `tests/features/hunter_nash/presentation/test_composition_controls.py`
- Modify: `tests/features/hunter_nash/presentation/test_view.py`

**Interfaces:**
- Consumes: required `TernarySystemInputs.solubility_points`.
- Produces: `SolubilityPointEditor.capture() -> tuple[TernaryComposition, ...]` and the approved `Datos experimentales` layout.

- [ ] **Step 1: Write failing editor tests**

Assert three initial numbered rows; labels `A %`, `B %`, `C %`; C read-only; complement updates; inline errors for empty partial, nonnumeric, nonfinite, negative, over-100, and impossible sums; dynamic add; delete only above three; renumbering; duplicate-point feedback; and capture excludes invalid rows.

- [ ] **Step 2: Run editor tests and verify red**

Run: `uv run pytest tests/features/hunter_nash/presentation/test_composition_controls.py -q -p no:cacheprovider`

Expected: FAIL because the solubility editor is absent.

- [ ] **Step 3: Implement reusable percentage-row behavior and editor**

Extract only the existing display parsing/complement behavior needed by both editors. Keep domain validation authoritative. Use compact equal-width fields, cyan equilibrium accent, and `Añadir punto`; retain current tie-line cards and process-blue labels.

- [ ] **Step 4: Write failing view-layout and invalidation tests**

Assert the order `Curva de Solubilidad` → helper copy → point rows → `Añadir punto` → labeled divider → `Líneas de reparto` → helper copy → cards. Assert mobile spacing, no horizontal table, common capture includes both datasets, and every point edit/add/delete invalidates both results and chart caches without erasing either editor.

- [ ] **Step 5: Implement view integration**

Place both editors inside `Datos experimentales`. Update `_common_inputs()` and the shared signature to use captured solubility points and tie-lines. Calculation remains disabled/controlled until both independent minimums are complete.

- [ ] **Step 6: Run presentation capture tests**

Run: `uv run pytest tests/features/hunter_nash/presentation/test_composition_controls.py tests/features/hunter_nash/presentation/test_view.py tests/features/hunter_nash/presentation/test_state.py -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add src/destilacion_playstore/features/hunter_nash/presentation/composition_controls.py src/destilacion_playstore/features/hunter_nash/presentation/view.py tests/features/hunter_nash/presentation/test_composition_controls.py tests/features/hunter_nash/presentation/test_view.py tests/features/hunter_nash/presentation/test_state.py
git commit -m "feat: capture ternary solubility points"
```

### Task 5: Project independent experimental data to chart, procedure, and PDF

**Files:**
- Modify: `src/destilacion_playstore/features/hunter_nash/presentation/chart_data.py`
- Modify: `src/destilacion_playstore/features/hunter_nash/presentation/procedure.py`
- Modify: `src/destilacion_playstore/features/hunter_nash/infrastructure/pdf_exporter.py`
- Modify: `tests/features/hunter_nash/presentation/test_chart_data.py`
- Modify: `tests/features/hunter_nash/presentation/test_chart_renderer.py`
- Modify: `tests/features/hunter_nash/presentation/test_procedure.py`
- Modify: `tests/features/hunter_nash/infrastructure/test_pdf_exporter.py`

**Interfaces:**
- Consumes: stored raw/ordered solubility points, binodal branch points, and original tie-lines.
- Produces: unchanged `TernaryChartData`, Markdown procedure, and PDF bytes with corrected layer/table semantics.

- [ ] **Step 1: Write failing chart projection tests**

Assert binodal branches use the stored solubility-sourced branch points; `experimental_points` contains only raw solubility points; `experimental_tie_lines` contains the original pairs and endpoints; switches remain independent; and the curve stays visible when both optional layers are hidden.

- [ ] **Step 2: Write failing procedure and PDF tests**

Assert procedure separately documents solubility ordering/binodal construction and tie-line ordering/agreement. Assert PDF has distinct `Curva de solubilidad experimental` and `Líneas de reparto experimentales` tables, includes every stored row once, and retains active-mode-only behavior.

- [ ] **Step 3: Run consumer tests and verify red**

Run: `uv run pytest tests/features/hunter_nash/presentation/test_chart_data.py tests/features/hunter_nash/presentation/test_chart_renderer.py tests/features/hunter_nash/presentation/test_procedure.py tests/features/hunter_nash/infrastructure/test_pdf_exporter.py -q -p no:cacheprovider`

Expected: FAIL because consumers still derive the binodal and experimental points from tie-line endpoints.

- [ ] **Step 4: Update consumers without equilibrium recalculation**

Read only stored system audits and results. Do not instantiate a solver or rebuild PCHIP in chart, procedure, renderer, or PDF code.

- [ ] **Step 5: Run all presentation and infrastructure tests**

Run: `uv run pytest tests/features/hunter_nash/presentation tests/features/hunter_nash/infrastructure -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/destilacion_playstore/features/hunter_nash/presentation src/destilacion_playstore/features/hunter_nash/infrastructure tests/features/hunter_nash/presentation tests/features/hunter_nash/infrastructure
git commit -m "refactor: present independent ternary datasets"
```

### Task 6: Revalidate solvers, academic cases, and the complete application

**Files:**
- Modify: `tests/features/hunter_nash/conftest.py`
- Modify: `tests/features/hunter_nash/application/test_academic_regressions.py`
- Modify: solver tests only where independently validated geometry changes expectations.
- Modify: `NOTES.md`

**Interfaces:**
- Consumes: completed independent-binodal model and both existing solvers.
- Produces: audited numerical regressions, durable project context, and a clean verified branch.

- [ ] **Step 1: Add permutation invariance integrations**

For single-stage and Hunter-Nash, shuffle only solubility rows and then only tie-lines. Assert identical physical results, provenance, stage count, and residuals. Add a controlled no-solution integration for inconsistent datasets.

- [ ] **Step 2: Run academic regressions and inspect outputs**

Run: `uv run pytest tests/features/hunter_nash/application/test_academic_regressions.py -vv -p no:cacheprovider`

Expected before final assertions: balance, physicality, and provenance assertions pass; previously pinned paired-endpoint values may fail because the binodal source changed.

- [ ] **Step 3: Independently validate and pin corrected academic outputs**

Check every declared tie endpoint against its stored branch residual, every calculated composition against the simplex, each single-stage/global/component balance, every `Smin` candidate, every Hunter-Nash equilibrium/operating residual, target crossing, penultimate-stage rule, and integer stage count. Record the resulting values without forcing the previous paired-endpoint outputs.

- [ ] **Step 4: Update persistent context**

Record in `NOTES.md` that Phase 5 binodals come only from explicit solubility points, tie-lines model correspondence and are validated against the curve, and both datasets are independently editable and required.

- [ ] **Step 5: Run all Phase 5 tests**

Run: `uv run pytest tests/features/hunter_nash -q -p no:cacheprovider`

Expected: PASS.

- [ ] **Step 6: Run the complete suite**

Run: `uv run pytest -q -p no:cacheprovider --basetemp=.tmp/pytest-phase5-solubility-final`

Expected: all tests PASS.

- [ ] **Step 7: Run compile, dependency, and diff verification**

```bash
uv run python -m compileall -q src tests
uv lock --check
git diff --check
```

Expected: every command exits 0; no dependency or lockfile change.

- [ ] **Step 8: Run the web smoke test**

Run: `uv run flet run --web --port 8501 src/main.py`

Verify both experimental editors, minimum-row guards, C complements, errors, visual separation, result invalidation, one valid calculation per mode, lazy diagram layers, procedure, and PDF. Stop the service afterward.

- [ ] **Step 9: Commit**

```bash
git add tests/features/hunter_nash NOTES.md
git commit -m "test: validate solubility-sourced extraction"
```

## Exact Implementation Order

```text
1. immutable solubility-point contract and fixture migration
2. deterministic solubility path, orientation, and branch split
3. independent binodal PCHIPs
4. tie-line endpoint agreement and branch correspondence
5. shared mobile capture and invalidation
6. chart, procedure, and PDF projections
7. independent academic revalidation
8. full suite, Android-oriented web smoke, and persistent notes
```

## Final Runtime Flow

```text
component names + roles
        +
editable solubility points ──→ order/split ──→ extract/raffinate binodal PCHIPs
        +                                             ↑
editable tie-line pairs ─────→ order ──→ endpoint agreement ──→ correspondence
                                                      ↓
                                         shared equilibrium model
                                           ↙                 ↘
                                  single-stage            Hunter-Nash
                                           ↘                 ↙
                                          immutable result
                                       ↙       ↓        ↘
                                     UI    diagram     PDF
```
