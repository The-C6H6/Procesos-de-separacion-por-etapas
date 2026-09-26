# Phase 4 McCabe–Thiele Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver a complete McCabe–Thiele module with ideal/nonideal equilibrium, auditable stepping, mobile Flet UI, vector PDF, hybrid native Excel, and file sharing.

**Architecture:** Add a feature-first `mccabe_thiele` package whose pure domain solver consumes a common equilibrium protocol implemented by thin ideal and nonideal adapters. A synchronous application use case owns SQLite lookups and orchestration; presentation and exporters consume one immutable result without recalculation.

**Tech Stack:** Python 3.13, Flet 1.0, flet-charts 1.0, SciPy `brentq`, SQLite `mode=ro`, fpdf2, openpyxl, pytest.

**Spec:** `docs/superpowers/specs/2026-09-26-phase-4-mccabe-thiele-design.md`

## Global Constraints

- Do not add or replace dependencies.
- Keep `src/data/propiedades.db` read-only and resolve it from `__file__`.
- Use `ln(Psat [kPa]) = A - B / (T [°C] + C)` everywhere.
- Use kmol/h, kPa, °C, kJ/(kmol·K), and kJ/kmol as the internal units.
- Use `GENERAL_TOL=1e-6`, `TEMP_TOL_C=1e-4`, `REFLUX_TOL=1e-6`, and `MAX_STAGES=500`.
- Do not reject calculations because a temperature is outside stored Antoine metadata ranges.
- Never recalculate the solver for UI, procedure, PDF, Excel, or sharing.
- Preserve all approved ideal and nonideal behavior, including special 101-point sampling for 1-propanol–water.
- Excel stores root/flash/stepping outputs as numeric values and expresses direct algebra as formulas.
- PDF charts are vector drawings; Excel charts are native scatter charts, not PNG captures.
- UI work is mobile-first and must retain native sharing with a download fallback.

## Review Focus

- A component pair may have Antoine but incomplete heat-capacity data: exclude it before calculation and raise a controlled property error if called directly (Task 6).
- Nonideal equilibrium can cross the diagonal inside the requested separation: reject stepping across that azeotropic barrier instead of looping (Task 5).
- `q` near one makes the q-line numerically singular: use the vertical-line branch within `TEMP_TOL_C`/`GENERAL_TOL` (Tasks 3 and 4).
- A stage can land exactly on the feed intersection or `xW`: count it once, assign a deterministic section/feed stage, and terminate without an extra step (Task 5).
- Flet inputs can contain empty, non-finite, or locale-style text: show a field/general error, stale the prior result, and keep exports disabled (Task 9).

---

### Task 1: Domain contracts, immutable models, and validation

**Files:**
- Create: `src/destilacion_playstore/features/mccabe_thiele/__init__.py`
- Create: `src/destilacion_playstore/features/mccabe_thiele/domain/__init__.py`
- Create: `src/destilacion_playstore/features/mccabe_thiele/domain/models.py`
- Create: `src/destilacion_playstore/features/mccabe_thiele/domain/validation.py`
- Modify: `src/destilacion_playstore/core/exceptions.py`
- Test: `tests/features/mccabe_thiele/domain/test_models.py`
- Test: `tests/features/mccabe_thiele/domain/test_validation.py`

**Interfaces:**
- Consumes: `Component`, `AntoineParameters`, `ThermophysicalProperties`, and `VanLaarPair` from `domain.components.models`.
- Produces: `EquilibriumKind`, `RefluxMode`, `ThermalState`, `McCabeInputs`, `McCabeEquilibriumPoint`, `FlashResult`, `OperatingLine`, `StageStep`, and `McCabeThieleResult`; `validate_inputs(inputs) -> McCabeInputs`.

- [ ] **Step 1: Write failing model and validation tests**

Assert frozen/slotted dataclasses, enum values `ideal/nonideal` and `direct/multiple`, acceptance of `F=100`, `P=101.325`, `xW=0.05`, `zF=0.50`, `xD=0.95`, and rejection of non-finite values, `F <= 0`, `P <= 0`, repeated components, and every violation of `0 <= xW < zF < xD <= 1`.

- [ ] **Step 2: Run the focused tests and verify failure**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_models.py tests/features/mccabe_thiele/domain/test_validation.py -q`

Expected: FAIL because the package and contracts do not exist.

- [ ] **Step 3: Implement the contracts and specific exceptions**

Add `McCabeValidationError`, `FlashConvergenceError`, `AzeotropicBarrierError`, `InsufficientRefluxError`, and `StageLimitError`. Define exact result fields required by the spec, including `StageStep(start_x, start_y, equilibrium_x, equilibrium_y, operating_y, section, operating_line, residual, is_feed_stage, is_final, is_reboiler)`.

- [ ] **Step 4: Run the focused tests and verify pass**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_models.py tests/features/mccabe_thiele/domain/test_validation.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/core/exceptions.py src/destilacion_playstore/features/mccabe_thiele tests/features/mccabe_thiele/domain
git commit -m "feat: add McCabe-Thiele domain contracts"
```

### Task 2: Common ideal and nonideal equilibrium adapters

**Files:**
- Create: `src/destilacion_playstore/features/mccabe_thiele/domain/equilibrium.py`
- Modify: `src/destilacion_playstore/features/ideal/domain/solver.py`
- Modify: `src/destilacion_playstore/features/nonideal/domain/solver.py`
- Test: `tests/features/mccabe_thiele/domain/test_equilibrium.py`
- Test: `tests/features/ideal/domain/test_solver.py`
- Test: `tests/features/nonideal/domain/test_solver.py`

**Interfaces:**
- Consumes: existing `solve_ideal_equilibrium`, `solve_nonideal_equilibrium`, Antoine helpers, and Van Laar `activity_coefficients`.
- Produces: `BinaryEquilibriumModel` protocol with `profile`, `equilibrium_y(x_a)`, `bubble_temperature(x_a)`, `dew_temperature(y_a)`, and `k_values(x_a, temperature_c)`; `IdealEquilibriumModel` and `NonidealEquilibriumModel` implementations.

- [ ] **Step 1: Write failing adapter tests**

Cover pure endpoints `(0,0)` and `(1,1)`, monotonic bencene–toluene ideal evaluation, ethanol–water Van Laar evaluation, bubble/dew roots with pressure residual below `1e-7 kPa`, and orientation by pure boiling temperatures at the requested pressure rather than dropdown order.

- [ ] **Step 2: Run tests and verify failure**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_equilibrium.py -q`

Expected: FAIL because the adapters are missing.

- [ ] **Step 3: Expose reusable point solvers in the existing equilibrium modules**

Add `solve_ideal_point_at_composition(...) -> IdealEquilibriumPoint` and `solve_nonideal_point_at_composition(...) -> NonidealEquilibriumPoint`, preserving existing range/extrapolation and sampling behavior. Refactor the existing curve solvers to call these functions so McCabe does not duplicate thermodynamic equations.

- [ ] **Step 4: Implement the protocol and adapters**

Use bracketed `brentq` for composition/temperature inversion, explicit endpoint branches, finite checks, and an azeotrope-crossing query used later by the stage solver. The adapter's `profile` must retain the source module's original result order.

- [ ] **Step 5: Run adapter and regression tests**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_equilibrium.py tests/features/ideal/domain/test_solver.py tests/features/nonideal/domain/test_solver.py -q`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/destilacion_playstore/features/mccabe_thiele/domain/equilibrium.py src/destilacion_playstore/features/ideal/domain/solver.py src/destilacion_playstore/features/nonideal/domain/solver.py tests/features/mccabe_thiele/domain/test_equilibrium.py tests/features/ideal/domain/test_solver.py tests/features/nonideal/domain/test_solver.py
git commit -m "feat: add reusable binary equilibrium adapters"
```

### Task 3: Material balance, thermal state, and model-consistent flash

**Files:**
- Create: `src/destilacion_playstore/features/mccabe_thiele/domain/feed.py`
- Test: `tests/features/mccabe_thiele/domain/test_feed.py`

**Interfaces:**
- Consumes: `BinaryEquilibriumModel`, `McCabeInputs`, and both components' `ThermophysicalProperties`.
- Produces: `solve_material_balance(inputs) -> tuple[float, float]`, `classify_thermal_state(...) -> ThermalState`, `solve_flash(...) -> FlashResult`, and `calculate_feed_condition(...) -> FeedCondition` containing bubble/dew temperatures, `hlf`, `Hvf`, `hf`, and `q`.

- [ ] **Step 1: Write failing balance and five-state tests**

Assert `D=50` and `W=50` for `F=100`, `zF=0.5`, `xD=0.95`, `xW=0.05`; cover subcooled liquid, saturated liquid, two-phase, saturated vapor, and superheated vapor at the exact `TEMP_TOL_C` boundaries.

- [ ] **Step 2: Write failing flash tests**

Test Rachford–Rice closure for an ideal pair and coupled composition/activity closure for a nonideal pair; assert `x_A+x_B` and `y_A+y_B` within `1e-8`, `0 < beta < 1`, and controlled failure for a materially invalid closure.

- [ ] **Step 3: Run tests and verify failure**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_feed.py -q`

Expected: FAIL because feed calculations are missing.

- [ ] **Step 4: Implement balance, enthalpy, flash, and q calculations**

Use the equations and meanings of `hlf`, `Hvf`, `hf`, `hL`, and `hV` fixed in `agents/McCabeThiele/mccabe_thiele_v1.md`. Normalize closure only inside composition tolerance; otherwise raise `FlashConvergenceError`.

- [ ] **Step 5: Run tests and verify pass**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_feed.py -q`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/destilacion_playstore/features/mccabe_thiele/domain/feed.py tests/features/mccabe_thiele/domain/test_feed.py
git commit -m "feat: calculate McCabe-Thiele feed condition"
```

### Task 4: Pinch, minimum reflux, and operating lines

**Files:**
- Create: `src/destilacion_playstore/features/mccabe_thiele/domain/operating_lines.py`
- Test: `tests/features/mccabe_thiele/domain/test_operating_lines.py`

**Interfaces:**
- Consumes: `BinaryEquilibriumModel`, `McCabeInputs`, `FeedCondition`, `RefluxMode`.
- Produces: `FeedLine`, `RefluxResult`, and `OperatingLines`; `build_feed_line(q, z_f)`, `calculate_minimum_reflux(...)`, `resolve_operating_reflux(...)`, and `build_operating_lines(...)`.

- [ ] **Step 1: Write failing q-line and pinch tests**

Assert the regular q-line equation, a vertical `x=zF` branch for `q≈1`, physical root filtering to `[xW,xD]`, deterministic selection when multiple roots exist, and controlled no-root failure.

- [ ] **Step 2: Write failing reflux and line tests**

Assert `Rop=k*Rmin` with default `k=1.5`, direct `Rop`, distinct messages for `Rop<Rmin` and `Rop≈Rmin`, and LOZE/LOZA passing through their required endpoints and shared feed intersection.

- [ ] **Step 3: Run tests and verify failure**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_operating_lines.py -q`

Expected: FAIL because line construction is missing.

- [ ] **Step 4: Implement pinch and operating-line calculations**

Use `brentq` only on bracketed physical intervals and preserve vertical q-line data without evaluating `q/(q-1)`.

- [ ] **Step 5: Run tests and verify pass**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_operating_lines.py -q`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/destilacion_playstore/features/mccabe_thiele/domain/operating_lines.py tests/features/mccabe_thiele/domain/test_operating_lines.py
git commit -m "feat: calculate McCabe-Thiele operating lines"
```

### Task 5: Auditable McCabe–Thiele stage solver

**Files:**
- Create: `src/destilacion_playstore/features/mccabe_thiele/domain/solver.py`
- Test: `tests/features/mccabe_thiele/domain/test_solver.py`

**Interfaces:**
- Consumes: `BinaryEquilibriumModel`, validated inputs, `FeedCondition`, `RefluxResult`, and `OperatingLines`.
- Produces: `step_stages(...) -> tuple[StageStep, ...]` and `solve_mccabe_thiele(...) -> McCabeThieleResult`.

- [ ] **Step 1: Write failing nominal stepping tests**

Assert each horizontal endpoint lies on equilibrium, each vertical endpoint lies on the named operating line, residual magnitude is within `1e-6`, stages are sequential, `NET=len(steps)`, `NPT=NET-1`, the final step reaches `xW`, and exactly one deterministic `feed_stage` is marked.

- [ ] **Step 2: Write failing boundary and protection tests**

Cover a step exactly on the feed intersection, a final step exactly on `xW`, a reboiler counted in `NET` but not `NPT`, repeated-state detection, non-finite evaluation, an azeotropic barrier between `xW` and `xD`, and `MAX_STAGES=500`.

- [ ] **Step 3: Run tests and verify failure**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_solver.py -q`

Expected: FAIL because the solver is missing.

- [ ] **Step 4: Implement horizontal inversion, section transition, and termination**

Invert `equilibrium_y(x)-y_current` with `brentq`; record the complete `StageStep` before applying termination. Use LOZE above the feed intersection, LOZA below it, and the approved transition convention inside tolerance.

- [ ] **Step 5: Assemble the immutable result without recomputation**

Populate all thermal, line, equilibrium, stage, and summary fields from the already computed inputs to the solver.

- [ ] **Step 6: Run tests and verify pass**

Run: `uv run pytest tests/features/mccabe_thiele/domain/test_solver.py -q`

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add src/destilacion_playstore/features/mccabe_thiele/domain/solver.py tests/features/mccabe_thiele/domain/test_solver.py
git commit -m "feat: solve auditable McCabe-Thiele stages"
```

### Task 6: Application use case and dynamic capability filtering

**Files:**
- Create: `src/destilacion_playstore/features/mccabe_thiele/application/__init__.py`
- Create: `src/destilacion_playstore/features/mccabe_thiele/application/calculate_mccabe_thiele.py`
- Modify: `src/destilacion_playstore/infrastructure/database/component_repository.py`
- Modify: `src/destilacion_playstore/infrastructure/database/interaction_repository.py`
- Test: `tests/features/mccabe_thiele/application/test_calculate_mccabe_thiele.py`
- Test: `tests/infrastructure/database/test_component_repository.py`
- Test: `tests/infrastructure/database/test_interaction_repository.py`

**Interfaces:**
- Consumes: component/property/interaction repositories and Tasks 1–5.
- Produces: `CalculateMcCabeThiele.list_components(kind)`, `list_compatible_components(kind, component_1)`, and `execute(inputs) -> McCabeThieleResult`.

- [ ] **Step 1: Write failing catalog tests**

Assert ideal mode returns only `mccabe_full_available` components, nonideal mode returns only ready Van Laar pairs with complete thermophysical data, and a direct request for an incomplete pair raises `PropertyNotAvailableError` without running the solver.

- [ ] **Step 2: Write failing orchestration tests**

Assert both dropdown orders produce A/B ordered by pure boiling point at the requested pressure, the Van Laar pair is reoriented in memory, and ideal/nonideal executions use their corresponding adapters for curve, temperatures, flash, pinch, and steps.

- [ ] **Step 3: Run tests and verify failure**

Run: `uv run pytest tests/features/mccabe_thiele/application/test_calculate_mccabe_thiele.py tests/infrastructure/database/test_component_repository.py tests/infrastructure/database/test_interaction_repository.py -q`

Expected: FAIL because the use case/catalog queries do not exist.

- [ ] **Step 4: Add read-only capability queries and implement the use case**

Keep SQL parameterized and reuse the existing connection. Do not add a second data source or hardcoded component lists.

- [ ] **Step 5: Run tests and verify pass**

Run: `uv run pytest tests/features/mccabe_thiele/application/test_calculate_mccabe_thiele.py tests/infrastructure/database/test_component_repository.py tests/infrastructure/database/test_interaction_repository.py -q`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/destilacion_playstore/features/mccabe_thiele/application src/destilacion_playstore/infrastructure/database/component_repository.py src/destilacion_playstore/infrastructure/database/interaction_repository.py tests/features/mccabe_thiele/application tests/infrastructure/database/test_component_repository.py tests/infrastructure/database/test_interaction_repository.py
git commit -m "feat: orchestrate McCabe-Thiele calculations"
```

### Task 7: Presentation projections, procedure, and stale state

**Files:**
- Create: `src/destilacion_playstore/features/mccabe_thiele/presentation/__init__.py`
- Create: `src/destilacion_playstore/features/mccabe_thiele/presentation/chart_data.py`
- Create: `src/destilacion_playstore/features/mccabe_thiele/presentation/procedure.py`
- Create: `src/destilacion_playstore/features/mccabe_thiele/presentation/state.py`
- Test: `tests/features/mccabe_thiele/presentation/test_chart_data.py`
- Test: `tests/features/mccabe_thiele/presentation/test_procedure.py`
- Test: `tests/features/mccabe_thiele/presentation/test_state.py`

**Interfaces:**
- Consumes: `McCabeThieleResult` only.
- Produces: `McCabeChartData`, `TxyChartData`, `build_chart_data(result)`, `build_procedure(result)`, `build_pdf_procedure(result)`, and `McCabeModuleState`.

- [ ] **Step 1: Write failing projection tests**

Assert independent plot ordering, full McCabe series, stage coordinates and metadata, complete T-x-y series, and no mutation of equilibrium/stage table order.

- [ ] **Step 2: Write failing procedure and state tests**

Assert all nine approved procedure sections, explicit `NPT=NET-1`/reboiler convention, one representative stage, stale state after any signature change, and disabled export while stale or exporting.

- [ ] **Step 3: Run tests and verify failure**

Run: `uv run pytest tests/features/mccabe_thiele/presentation/test_chart_data.py tests/features/mccabe_thiele/presentation/test_procedure.py tests/features/mccabe_thiele/presentation/test_state.py -q`

Expected: FAIL because presentation projections are missing.

- [ ] **Step 4: Implement pure projections and state transitions**

The procedure and chart builders must consume only stored result fields. The input signature includes model, both components, `P`, `F`, `zF`, `tF`, `xD`, `xW`, reflux mode, and reflux value.

- [ ] **Step 5: Run tests and verify pass**

Run: `uv run pytest tests/features/mccabe_thiele/presentation/test_chart_data.py tests/features/mccabe_thiele/presentation/test_procedure.py tests/features/mccabe_thiele/presentation/test_state.py -q`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/destilacion_playstore/features/mccabe_thiele/presentation tests/features/mccabe_thiele/presentation/test_chart_data.py tests/features/mccabe_thiele/presentation/test_procedure.py tests/features/mccabe_thiele/presentation/test_state.py
git commit -m "feat: project McCabe-Thiele results for presentation"
```

### Task 8: Flet charts and enlarged McCabe view

**Files:**
- Create: `src/destilacion_playstore/features/mccabe_thiele/presentation/charts.py`
- Test: `tests/features/mccabe_thiele/presentation/test_charts.py`

**Interfaces:**
- Consumes: Task 7 chart data.
- Produces: `build_mccabe_chart(data, *, expanded=False) -> ft.Control`, `build_txy_chart(data) -> ft.Control`, and `build_expanded_chart_dialog(data) -> ft.AlertDialog`.

- [ ] **Step 1: Write failing chart-construction tests**

Assert named/color-distinct series for equilibrium, diagonal, q-line, `Rmin`, LOZE, LOZA, and steps; axis titles and `[0,1]` domains; T-axis labels; tooltip coordinates/stage number; and a larger chart inside the expanded dialog using the same data object.

- [ ] **Step 2: Run tests and verify failure**

Run: `uv run pytest tests/features/mccabe_thiele/presentation/test_charts.py -q`

Expected: FAIL because chart builders are missing.

- [ ] **Step 3: Implement responsive Flet charts**

Follow existing `flet-charts` patterns, keep step segments straight, and do not infer numeric values from rendered controls.

- [ ] **Step 4: Run tests and verify pass**

Run: `uv run pytest tests/features/mccabe_thiele/presentation/test_charts.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/features/mccabe_thiele/presentation/charts.py tests/features/mccabe_thiele/presentation/test_charts.py
git commit -m "feat: render McCabe-Thiele charts"
```

### Task 9: Mobile Flet laboratory view

**Files:**
- Create: `src/destilacion_playstore/features/mccabe_thiele/presentation/view.py`
- Test: `tests/features/mccabe_thiele/presentation/test_view.py`

**Interfaces:**
- Consumes: `CalculateMcCabeThiele`, `McCabeModuleState`, chart/procedure builders, and optional `ExportController`.
- Produces: `McCabeThieleView.control`, dependent-selector callbacks, one calculation callback, four result tabs, enlarged chart dialog, and export callbacks.

- [ ] **Step 1: Write failing input and selector tests**

Assert three expansion sections contain inputs only, model/Component 1 changes refresh Component 2 and clear invalid values, exactly one calculate button exists, multiple/direct reflux fields switch correctly, and empty/non-finite/locale-style text produces a controlled message and disabled export.

- [ ] **Step 2: Write failing results-layout tests**

Assert tabs `Resumen`, `McCabe`, `T-x-y`, and `Tabla`; summary rows include `Rmin/Rop/q`, `NET/NPT/feed_stage`, and `D/W`; Table contains equilibrium and auditable stages; procedure/export controls follow the tabs; changing any input stales the result.

- [ ] **Step 3: Run tests and verify failure**

Run: `uv run pytest tests/features/mccabe_thiele/presentation/test_view.py -q`

Expected: FAIL because the view is missing.

- [ ] **Step 4: Implement the approved mobile-first layout**

Use current theme tokens, horizontal scrolling for tables, one global calculation action, and a non-recalculating `⛶` dialog action.

- [ ] **Step 5: Run tests and verify pass**

Run: `uv run pytest tests/features/mccabe_thiele/presentation/test_view.py -q`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/destilacion_playstore/features/mccabe_thiele/presentation/view.py tests/features/mccabe_thiele/presentation/test_view.py
git commit -m "feat: add McCabe-Thiele mobile laboratory"
```

### Task 10: Vector PDF report

**Files:**
- Create: `src/destilacion_playstore/features/mccabe_thiele/infrastructure/__init__.py`
- Create: `src/destilacion_playstore/features/mccabe_thiele/infrastructure/pdf_exporter.py`
- Test: `tests/features/mccabe_thiele/infrastructure/test_pdf_exporter.py`

**Interfaces:**
- Consumes: `McCabeThieleResult` and PDF procedure text.
- Produces: `export_pdf(result, procedure) -> bytes`.

- [ ] **Step 1: Write failing PDF tests**

Assert `%PDF` signature, required headings/units, summary values, equilibrium and stage tables, procedure, complete vector McCabe/T-x-y domains, and no image XObject used for either chart.

- [ ] **Step 2: Run tests and verify failure**

Run: `uv run pytest tests/features/mccabe_thiele/infrastructure/test_pdf_exporter.py -q`

Expected: FAIL because the exporter is missing.

- [ ] **Step 3: Implement the paginated vector report**

Reuse the established fpdf2 drawing conventions while adding clipped line/step series and repeated table headers. Consume stored result order for tables and independent chart projections for plots.

- [ ] **Step 4: Run tests and verify pass**

Run: `uv run pytest tests/features/mccabe_thiele/infrastructure/test_pdf_exporter.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/features/mccabe_thiele/infrastructure tests/features/mccabe_thiele/infrastructure/test_pdf_exporter.py
git commit -m "feat: export McCabe-Thiele vector PDF"
```

### Task 11: Hybrid Excel workbook and native sharing

**Files:**
- Create: `src/destilacion_playstore/features/mccabe_thiele/infrastructure/excel_exporter.py`
- Create: `src/destilacion_playstore/features/mccabe_thiele/presentation/export_controller.py`
- Test: `tests/features/mccabe_thiele/infrastructure/test_excel_exporter.py`
- Test: `tests/features/mccabe_thiele/presentation/test_export_controller.py`

**Interfaces:**
- Consumes: `McCabeThieleResult`, procedure text, Flet `Share`, and optional `FilePicker` fallback.
- Produces: `export_excel(result) -> bytes`; `ExportController.export_pdf_and_share`, `export_excel_and_share`, and `save_pending_export`.

- [ ] **Step 1: Write failing workbook-structure tests**

Assert input/result sheets, formulas for `D`, `W`, enthalpy algebra, `q`, `Rop`, LOZE, and LOZA; numeric root/flash/stage cells; complete equilibrium/stage tables; automatic recalculation; and exactly two native `ScatterChart` objects.

- [ ] **Step 2: Write failing native-series tests**

Assert the McCabe chart contains equilibrium, diagonal, q-line, `Rmin`, LOZE, LOZA, and step series with markers/lines, and the T-x-y chart contains independently ordered liquid/vapor series. No chart may contain an image.

- [ ] **Step 3: Write failing sharing tests**

Assert PDF/Excel MIME types, filenames, `ShareFile.from_bytes`, immediate `share_files`, cancellation, unavailable sharing, preserved fallback bytes, and rejection of stale/missing results.

- [ ] **Step 4: Run tests and verify failure**

Run: `uv run pytest tests/features/mccabe_thiele/infrastructure/test_excel_exporter.py tests/features/mccabe_thiele/presentation/test_export_controller.py -q`

Expected: FAIL because exporter/controller are missing.

- [ ] **Step 5: Implement the hybrid workbook and sharing controller**

Use hidden helper ranges where native charts require independently ordered data. Never ask openpyxl to evaluate formulas during tests.

- [ ] **Step 6: Run tests and verify pass**

Run: `uv run pytest tests/features/mccabe_thiele/infrastructure/test_excel_exporter.py tests/features/mccabe_thiele/presentation/test_export_controller.py -q`

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add src/destilacion_playstore/features/mccabe_thiele/infrastructure/excel_exporter.py src/destilacion_playstore/features/mccabe_thiele/presentation/export_controller.py tests/features/mccabe_thiele/infrastructure/test_excel_exporter.py tests/features/mccabe_thiele/presentation/test_export_controller.py
git commit -m "feat: export and share McCabe-Thiele workbook"
```

### Task 12: Catalog integration, regression verification, and persistent notes

**Files:**
- Modify: `src/destilacion_playstore/presentation/home/view.py`
- Modify: `src/destilacion_playstore/presentation/app.py`
- Modify: `tests/presentation/home/test_home_view.py`
- Modify: `tests/presentation/test_app.py`
- Modify: `NOTES.md`

**Interfaces:**
- Consumes: completed use case, view, exporters, repositories, and existing application shell.
- Produces: enabled McCabe card, `ApplicationShell.show_mccabe()`, one shared read-only connection, and a documented Phase 4 architecture.

- [ ] **Step 1: Write failing catalog and navigation tests**

Assert McCabe is enabled, remaining future modules stay disabled, the callback mounts screen `mccabe`, and returning home preserves the shell connection.

- [ ] **Step 2: Run tests and verify failure**

Run: `uv run pytest tests/presentation/home/test_home_view.py tests/presentation/test_app.py -q`

Expected: FAIL because the card and route are not wired.

- [ ] **Step 3: Wire repositories, use case, exporters, view, and route**

Keep `main.py` free of business logic and close the existing connection only from the application shell disconnect callback.

- [ ] **Step 4: Update persistent project decisions**

Record the common adapter boundary, audit-stage contract, reflux modes, Excel hybrid rule, enlarged chart behavior, and final regression commands in `NOTES.md`.

- [ ] **Step 5: Run focused integration tests**

Run: `uv run pytest tests/presentation/home/test_home_view.py tests/presentation/test_app.py tests/features/mccabe_thiele -q`

Expected: PASS.

- [ ] **Step 6: Run the complete suite**

Run: `uv run pytest -q`

Expected: all tests PASS; the pre-existing pytest cache permission warning may remain but no test may fail.

- [ ] **Step 7: Run compile and dependency checks**

Run: `uv run python -m compileall -q src tests`

Expected: exit code 0.

Run: `uv lock --check`

Expected: exit code 0 and no lockfile mutation.

- [ ] **Step 8: Perform web and mobile-width smoke verification**

Run: `uv run flet run --web --port 8501 src/main.py`

Verify catalog navigation, both equilibrium modes, calculation, four tabs, expanded chart, stale-state behavior, PDF, Excel, and sharing fallback at mobile and wide widths.

- [ ] **Step 9: Commit**

```bash
git add src/destilacion_playstore/presentation/home/view.py src/destilacion_playstore/presentation/app.py tests/presentation/home/test_home_view.py tests/presentation/test_app.py NOTES.md
git commit -m "feat: integrate McCabe-Thiele module"
```

- [ ] **Step 10: Confirm final branch state**

Run: `git status --short`

Expected: no tracked modifications; preserve and report any pre-existing ignored or user-owned artifacts.
