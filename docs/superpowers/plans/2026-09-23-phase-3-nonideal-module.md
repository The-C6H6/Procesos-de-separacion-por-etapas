# Phase 3 Nonideal Module Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the complete binary nonideal-equilibrium module with dependent component selection, Van Laar coefficients, bracketed saturation-temperature roots, Flet presentation, vector PDF, hybrid formula-driven Excel, and native sharing.

**Architecture:** Add an independent `features/nonideal` vertical slice with pure domain functions and immutable results. The application layer composes the existing read-only repositories; charts, procedures, UI, and exporters reuse the resulting object without recalculation. Integrate it through the current catalog and shell without modifying the approved ideal visuals.

**Tech Stack:** Python 3.12, Flet 1.0.0, flet-charts, SciPy `brentq`, SQLite, openpyxl, fpdf2, pytest.

**Spec:** `docs/superpowers/specs/2026-09-23-phase-3-nonideal-module-design.md`

## Global Constraints

- Do not add or replace dependencies.
- Keep `src/data/propiedades.db` read-only and use the existing connection layer.
- Use `ln(Psat [kPa]) = A - B / (T [°C] + C)`.
- Solve interior temperatures with `brentq` only inside the common Antoine interval; never extrapolate.
- Generate exactly `x_A = 0.0, 0.1, ..., 1.0`; abort the full calculation if one interior root fails.
- Assign A to the lower normal boiling point and B to the higher one; preserve selection order for a tie.
- Request Van Laar data in A/B order so `InteractionRepository` orients `A12/A21` in memory.
- Keep thermodynamics out of Flet callbacks, charts, procedures, and exporters.
- Preserve the current ideal-module visual changes.
- Draw PDF charts as vectors from the structured result.
- Store `brentq` temperatures as Excel values, direct calculations as formulas, and use two native scatter charts.
- PDF and Excel immediately use `ShareFile.from_bytes()` and `Share.share_files()` with fallback saving.
- Code, comments, docstrings, and commits are English; UI copy is Spanish.

## Review Focus

- A reverse-stored ready pair must appear as compatible and swap `A12/A21`; Task 3 tests this.
- Equal normal boiling points must preserve Component 1/Component 2 order; Task 3 tests this.
- Missing sign change in the common interval must raise an error without a partial result; Task 2 tests this.
- Changing Component 1 must clear an incompatible Component 2, stale the result, and disable exports; Task 9 tests this.
- A non-successful share must preserve the exact PDF/XLSX bytes for fallback saving; Task 8 tests this.

---

## File Map

Create the following focused modules:

```text
src/destilacion_playstore/features/nonideal/
├── domain/{models.py,validation.py,van_laar.py,solver.py}
├── application/calculate_nonideal_equilibrium.py
├── presentation/{state.py,chart_data.py,charts.py,procedure.py,export_controller.py,view.py}
└── infrastructure/{excel_exporter.py,pdf_exporter.py}
```

Add matching tests under `tests/features/nonideal/`. Modify only
`core/exceptions.py`, `presentation/home/view.py`, `presentation/app.py`, their
tests, and `NOTES.md` outside this feature.

---

### Task 1: Result models, validation, and Van Laar

**Files:**
- Create: `src/destilacion_playstore/features/nonideal/__init__.py`
- Create: `src/destilacion_playstore/features/nonideal/domain/__init__.py`
- Create: `src/destilacion_playstore/features/nonideal/domain/models.py`
- Create: `src/destilacion_playstore/features/nonideal/domain/validation.py`
- Create: `src/destilacion_playstore/features/nonideal/domain/van_laar.py`
- Modify: `src/destilacion_playstore/core/exceptions.py`
- Test: `tests/features/nonideal/domain/test_van_laar.py`

**Interfaces:**
- Consumes: `Component`, `AntoineParameters`, `VanLaarPair`.
- Produces: `NonidealEquilibriumPoint`, `NonidealEquilibriumResult`, `activity_coefficients(x_a, a12, a21)`, fraction/closure/residual validators, `RootNotBracketedError`, and `ConvergenceError`.

- [ ] **Step 1: Write failing tests for limits and invalid input**

```python
@pytest.mark.parametrize(
    ("x_a", "expected"),
    [(0.0, (math.exp(1.2), 1.0)), (1.0, (1.0, math.exp(0.8)))],
)
def test_van_laar_limits(x_a, expected):
    assert activity_coefficients(x_a, 1.2, 0.8) == pytest.approx(expected)


def test_van_laar_rejects_degenerate_denominator():
    with pytest.raises(DegenerateEquilibriumError, match="denominador"):
        activity_coefficients(0.5, 0.0, 0.0)
```

Also parametrize `nan`, `inf`, out-of-range compositions, and nonpositive/nonfinite results.

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/features/nonideal/domain/test_van_laar.py -q`

Expected: collection failure because the module does not exist.

- [ ] **Step 3: Implement the models and pure calculation**

```python
@dataclass(frozen=True, slots=True)
class NonidealEquilibriumPoint:
    x_a: float
    x_b: float
    gamma_a: float
    gamma_b: float
    temperature_c: float
    psat_a_kpa: float
    psat_b_kpa: float
    y_a: float
    y_b: float
    residual_kpa: float
```

`NonidealEquilibriumResult` stores original selections, ordered A/B components,
both Antoine records, oriented `VanLaarPair`, pressure, common temperature
limits, points, and warnings. Implement:

```python
def activity_coefficients(x_a: float, a12: float, a21: float) -> tuple[float, float]:
    x_a = physical_fraction(x_a, name="x_A")
    x_b = 1.0 - x_a
    denominator = a12 * x_a + a21 * x_b
    if not all(math.isfinite(v) for v in (a12, a21)) or math.isclose(denominator, 0.0, abs_tol=1e-12):
        raise DegenerateEquilibriumError("El denominador de Van Laar es degenerado")
    return (
        math.exp(a12 * (a21 * x_b / denominator) ** 2),
        math.exp(a21 * (a12 * x_a / denominator) ** 2),
    )
```

- [ ] **Step 4: Verify GREEN**

Run: `uv run pytest tests/features/nonideal/domain/test_van_laar.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/core/exceptions.py src/destilacion_playstore/features/nonideal tests/features/nonideal/domain/test_van_laar.py
git commit -m "feat: add nonideal equilibrium domain foundation"
```

---

### Task 2: Eleven-point solver with bracketed roots

**Files:**
- Create: `src/destilacion_playstore/features/nonideal/domain/solver.py`
- Create: `tests/features/nonideal/conftest.py`
- Test: `tests/features/nonideal/domain/test_solver.py`

**Interfaces:**
- Consumes: ordered components, Antoine data, oriented `VanLaarPair`, pressure, and Task 1 helpers.
- Produces: `solve_nonideal_equilibrium(...) -> NonidealEquilibriumResult`.

- [ ] **Step 1: Write failing complete-curve tests**

```python
def test_solver_returns_eleven_closed_points(ready_inputs):
    result = solve_nonideal_equilibrium(**ready_inputs)
    assert tuple(p.x_a for p in result.points) == pytest.approx(tuple(i / 10 for i in range(11)))
    assert all(p.y_a + p.y_b == pytest.approx(1.0, abs=1e-8) for p in result.points)
    assert all(abs(p.residual_kpa) <= 1e-7 for p in result.points[1:-1])


def test_solver_builds_analytical_endpoints(ready_inputs):
    result = solve_nonideal_equilibrium(**ready_inputs)
    first, last = result.points[0], result.points[-1]
    assert (first.x_a, first.y_a, first.gamma_b) == pytest.approx((0, 0, 1))
    assert first.gamma_a == pytest.approx(math.exp(result.van_laar.a12))
    assert (last.x_a, last.y_a, last.gamma_a) == pytest.approx((1, 1, 1))
    assert last.gamma_b == pytest.approx(math.exp(result.van_laar.a21))
```

Add tests for invalid pressure, duplicate components, empty common interval,
pure endpoint outside its Antoine range, nonfinite parameters, closure failure,
and `brentq` failure. Pin all-or-nothing behavior:

```python
def test_missing_bracket_aborts_without_partial_result(monkeypatch, ready_inputs):
    monkeypatch.setattr(solver, "_has_bracket", lambda *_: False)
    with pytest.raises(RootNotBracketedError, match="x_A=0.1"):
        solve_nonideal_equilibrium(**ready_inputs)
```

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/features/nonideal/domain/test_solver.py -q`

Expected: FAIL because the solver is missing.

- [ ] **Step 3: Implement endpoints and interior roots**

Use `COMPOSITIONS = tuple(i / 10 for i in range(11))`. Compute the common
interval before any point. For each interior composition, calculate gammas,
evaluate the residual at both limits, require a sign change, call `brentq`, and
then calculate Psat/y/residual. Validate every point before appending it.

```python
def residual(temperature_c):
    return (
        gamma_a * x_a * saturation_pressure_kpa(temperature_c, antoine_a)
        + gamma_b * (1 - x_a) * saturation_pressure_kpa(temperature_c, antoine_b)
        - pressure_kpa
    )

if not _has_bracket(residual(lower), residual(upper)):
    raise RootNotBracketedError(f"No existe una raíz física para x_A={x_a:.1f}")
temperature_c = brentq(residual, lower, upper)
```

Do not catch and skip a failed point. Endpoints use pure boiling formulas and
the Task 1 Van Laar limits without `brentq`.

- [ ] **Step 4: Verify GREEN**

Run: `uv run pytest tests/features/nonideal/domain -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/features/nonideal/domain/solver.py tests/features/nonideal/conftest.py tests/features/nonideal/domain/test_solver.py
git commit -m "feat: solve nonideal equilibrium with brent roots"
```

---

### Task 3: Use case and dependent choices

**Files:**
- Create: `src/destilacion_playstore/features/nonideal/application/__init__.py`
- Create: `src/destilacion_playstore/features/nonideal/application/calculate_nonideal_equilibrium.py`
- Test: `tests/features/nonideal/application/test_calculate_nonideal_equilibrium.py`

**Interfaces:**
- Consumes: `ComponentRepository`, `PropertyRepository`, `InteractionRepository.list_ready_pairs()`, `get_van_laar_pair()`, and Task 2 solver.
- Produces: `list_components()`, `list_compatible_components(component_1)`, and `execute(component_1, component_2, pressure_kpa)`.

- [ ] **Step 1: Write failing use-case tests with repository fakes**

```python
def test_reverse_stored_pair_is_compatible(use_case):
    assert [item.id for item in use_case.list_compatible_components(3)] == [1]


def test_execute_orders_and_orients_parameters(use_case, solver_spy):
    use_case.execute("heavy", "light", 101.325)
    assert solver_spy.component_a.slug == "light"
    assert (solver_spy.van_laar.a12, solver_spy.van_laar.a21) == (0.8, 1.2)


def test_equal_boiling_points_preserve_selection_order(tied_use_case, solver_spy):
    tied_use_case.execute("first", "second", 101.325)
    assert solver_spy.component_a.slug == "first"
```

Also test unique/alphabetical first choices, alphabetical compatible choices,
unknown components, and rejecting a partner absent from the ready-pair set.

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/features/nonideal/application/test_calculate_nonideal_equilibrium.py -q`

Expected: FAIL because the use case is missing.

- [ ] **Step 3: Implement orchestration from existing APIs**

Derive ready IDs from `list_ready_pairs()` in either stored direction. Resolve
IDs with `ComponentRepository.get`; do not add SQL. In `execute`, load Antoine,
stable-sort `(component, Antoine)` by normal boiling point, then call
`get_van_laar_pair(component_a.id, component_b.id)` and the solver with both
original selections and ordered inputs.

- [ ] **Step 4: Verify GREEN and repository regression**

Run: `uv run pytest tests/features/nonideal/application tests/infrastructure/database/test_interaction_repository.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/features/nonideal/application tests/features/nonideal/application
git commit -m "feat: add nonideal equilibrium use case"
```

---

### Task 4: State, chart data, and procedures

**Files:**
- Create: `src/destilacion_playstore/features/nonideal/presentation/__init__.py`
- Create: `src/destilacion_playstore/features/nonideal/presentation/state.py`
- Create: `src/destilacion_playstore/features/nonideal/presentation/chart_data.py`
- Create: `src/destilacion_playstore/features/nonideal/presentation/procedure.py`
- Test: `tests/features/nonideal/presentation/test_state.py`
- Test: `tests/features/nonideal/presentation/test_chart_data.py`
- Test: `tests/features/nonideal/presentation/test_procedure.py`

**Interfaces:**
- Consumes: `NonidealEquilibriumResult`.
- Produces: `NonidealModuleState`, `NonidealChartData`, `build_chart_data`, `build_procedure`, and `build_pdf_procedure`.

- [ ] **Step 1: Write failing pure-presentation tests**

```python
def test_changed_input_stales_result_and_blocks_export(nonideal_result):
    state = NonidealModuleState()
    state.accept_result(("one", "two", 101.325), nonideal_result)
    state.update_inputs(("one", "two", 90.0))
    assert state.is_stale and not state.can_export


def test_chart_data_projects_liquid_and_vapor_coordinates(nonideal_result):
    data = build_chart_data(nonideal_result)
    assert data.equilibrium[0] == XYPoint(0, 0)
    assert data.equilibrium[-1] == XYPoint(1, 1)
    assert data.liquid_temperature[3].x == nonideal_result.points[3].x_a
    assert data.vapor_temperature[3].x == nonideal_result.points[3].y_a


def test_procedure_contains_ordering_equations_root_and_endpoints(nonideal_result):
    text = build_procedure(nonideal_result)
    for fragment in ("Componente 1", "Componente A", "A_{12}", "brentq", "intervalo común", "x_A=0", "x_A=1"):
        assert fragment in text
```

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/features/nonideal/presentation/test_state.py tests/features/nonideal/presentation/test_chart_data.py tests/features/nonideal/presentation/test_procedure.py -q`

Expected: FAIL because these modules are missing.

- [ ] **Step 3: Implement pure transformations**

Use `InputSignature = tuple[str, str, float]` and the proven ideal state
semantics, but type it to `NonidealEquilibriumResult`. Chart data contains
equilibrium, diagonal, liquid-temperature, and vapor-temperature tuples.
Procedures show original/ordered components, pressure, Antoine ranges, common
range, oriented parameters, equations, one middle interior result/residual,
and both analytical endpoints. They must not import the solver.

- [ ] **Step 4: Verify GREEN**

Run: `uv run pytest tests/features/nonideal/presentation/test_state.py tests/features/nonideal/presentation/test_chart_data.py tests/features/nonideal/presentation/test_procedure.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/features/nonideal/presentation tests/features/nonideal/presentation/test_state.py tests/features/nonideal/presentation/test_chart_data.py tests/features/nonideal/presentation/test_procedure.py
git commit -m "feat: transform nonideal results for presentation"
```

---

### Task 5: Flet charts

**Files:**
- Create: `src/destilacion_playstore/features/nonideal/presentation/charts.py`
- Test: `tests/features/nonideal/presentation/test_charts.py`

**Interfaces:**
- Consumes: `NonidealChartData`.
- Produces: `build_xy_chart(data) -> ft.Screenshot` and `build_txy_chart(data) -> ft.Screenshot`.

- [ ] **Step 1: Write failing chart structure tests**

```python
def test_xy_chart_has_complete_domain_grid_tooltips_and_legend(chart_data):
    screenshot = build_xy_chart(chart_data)
    chart = _line_chart(screenshot)
    assert (chart.min_x, chart.max_x, chart.min_y, chart.max_y) == (0, 1, 0, 1)
    assert chart.horizontal_grid_lines and chart.vertical_grid_lines
    assert all(point.tooltip for series in chart.data_series for point in series.points)


def test_txy_chart_has_explicit_temperature_labels(chart_data):
    chart = _line_chart(build_txy_chart(chart_data))
    assert chart.bottom_axis.title.value == "x_A, y_A [-]"
    assert chart.left_axis.title.value == "T (°C)"
    assert len(chart.left_axis.labels) == 5
```

Assert cyan liquid, red vapor, diagonal, two legends, and padded T limits.

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/features/nonideal/presentation/test_charts.py -q`

Expected: FAIL because the builders are missing.

- [ ] **Step 3: Implement charts without editing ideal charts**

Use `aspect_ratio=1.45`, explicit composition ticks, five explicit temperature
labels from padded limits, grid lines, circle markers, point tooltips, and
legends below the controls. Use `x_A, y_A [-]` and `T (°C)` exactly.

- [ ] **Step 4: Verify GREEN**

Run: `uv run pytest tests/features/nonideal/presentation/test_charts.py tests/features/nonideal/presentation/test_chart_data.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/features/nonideal/presentation/charts.py tests/features/nonideal/presentation/test_charts.py
git commit -m "feat: add nonideal equilibrium charts"
```

---

### Task 6: Hybrid Excel export

**Files:**
- Create: `src/destilacion_playstore/features/nonideal/infrastructure/__init__.py`
- Create: `src/destilacion_playstore/features/nonideal/infrastructure/excel_exporter.py`
- Test: `tests/features/nonideal/infrastructure/test_excel_exporter.py`

**Interfaces:**
- Consumes: `NonidealEquilibriumResult`.
- Produces: `export_excel(result) -> bytes`.

- [ ] **Step 1: Write failing workbook tests**

```python
def test_workbook_is_hybrid(nonideal_result):
    book = load_workbook(BytesIO(export_excel(nonideal_result)), data_only=False)
    sheet = book["Cálculo"]
    assert isinstance(sheet["E13"].value, float)  # interior brentq T
    assert sheet["B13"].value == "=1-A13"
    assert sheet["C13"].value.startswith("=EXP(")
    assert sheet["F13"].value.startswith("=EXP(")
    assert sheet["H13"].value.startswith("=")


def test_workbook_has_note_recalculation_and_native_charts(nonideal_result):
    book = load_workbook(BytesIO(export_excel(nonideal_result)), data_only=False)
    assert "regenerar" in book["Entradas"]["A16"].value.lower()
    assert book.calculation.fullCalcOnLoad
    charts = book["Cálculo"]._charts
    assert len(charts) == 2
    assert all(isinstance(chart, ScatterChart) for chart in charts)
    assert all(series.smooth and series.marker.symbol == "circle" for chart in charts for series in chart.series)
```

Also test exact headers/units, eleven rows, absolute references, endpoint
temperature formulas, axis titles, and diagonal series.

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/features/nonideal/infrastructure/test_excel_exporter.py -q`

Expected: FAIL because the exporter is missing.

- [ ] **Step 3: Implement workbook with fixed table layout**

Use columns:

```text
A x_A | B x_B | C gamma_A | D gamma_B | E T [°C]
F Psat_A | G Psat_B | H y_A | I y_B | J residual [kPa]
```

Write interior T as result values. Write formulas for all direct calculations,
for example `=1-A13`, `=EXP(...)`, `=C13*A13*F13/Entradas!$B$2`, and the
pressure residual. Endpoint T cells use pure Antoine formulas. Add the visible
regeneration note, auto/full recalculation flags, diagonal helper cells, and
two smoothed native `ScatterChart` objects with markers and legends.

- [ ] **Step 4: Verify GREEN**

Run: `uv run pytest tests/features/nonideal/infrastructure/test_excel_exporter.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/features/nonideal/infrastructure tests/features/nonideal/infrastructure/test_excel_exporter.py
git commit -m "feat: export nonideal results to hybrid Excel"
```

---

### Task 7: Vector PDF export

**Files:**
- Create: `src/destilacion_playstore/features/nonideal/infrastructure/pdf_exporter.py`
- Test: `tests/features/nonideal/infrastructure/test_pdf_exporter.py`

**Interfaces:**
- Consumes: `NonidealEquilibriumResult` and plain PDF procedure text.
- Produces: `export_pdf(result, procedure) -> bytes`.

- [ ] **Step 1: Write failing PDF tests**

```python
def test_pdf_contains_inputs_table_and_procedure(nonideal_result):
    procedure = build_pdf_procedure(nonideal_result)
    data = export_pdf(nonideal_result, procedure)
    assert data.startswith(b"%PDF-")
    assert data.count(b"/Type /Page") >= 4
    for fragment in ("A12", "A21", "gamma_A", "PROCEDIMIENTO DE CALCULO"):
        assert fragment in procedure


def test_pdf_draws_full_vector_domains(monkeypatch, nonideal_result):
    mapped = []
    monkeypatch.setattr(pdf_exporter, "_draw_series", lambda _pdf, points, **kwargs: mapped.append(tuple(points)))
    export_pdf(nonideal_result, build_pdf_procedure(nonideal_result))
    assert ((0.0, 0.0), (1.0, 1.0)) in mapped
    assert any(series[0][0] == 0 and series[-1][0] == 1 for series in mapped)
```

Also verify page count, ten table headers/units, both axis titles, numeric T
ticks, and that plot bounds fit inside A4 margins.

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/features/nonideal/infrastructure/test_pdf_exporter.py -q`

Expected: FAIL because the exporter is missing.

- [ ] **Step 3: Implement paginated report and vector plots**

Use only fpdf2 primitives (`line`, `ellipse`, `rect`, `cell`) for plots. Give
each plot its own A4 page, use explicit `x_min=0`, `x_max=1`, padded limits
from all eleven temperatures, labels, and legends. Fit the ten-column table by
using compact widths or two readable column groups. Wrap failures in
`ExportError("No se pudo generar el PDF")`.

- [ ] **Step 4: Verify GREEN**

Run: `uv run pytest tests/features/nonideal/infrastructure/test_pdf_exporter.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/features/nonideal/infrastructure/pdf_exporter.py tests/features/nonideal/infrastructure/test_pdf_exporter.py
git commit -m "feat: export nonideal vector PDF report"
```

---

### Task 8: Native sharing and fallback saving

**Files:**
- Create: `src/destilacion_playstore/features/nonideal/presentation/export_controller.py`
- Test: `tests/features/nonideal/presentation/test_export_controller.py`

**Interfaces:**
- Consumes: nonideal state, Excel/PDF callables, `ft.Share`, and `ft.FilePicker`-compatible objects.
- Produces: `ExportOutcome`, `export_excel_and_share`, `export_pdf_and_share`, and `save_pending_export`.

- [ ] **Step 1: Write failing async tests**

```python
@pytest.mark.asyncio
async def test_excel_shares_correct_name_mime_and_bytes(state, share):
    controller = ExportController(share=share, excel_exporter=lambda _: b"xlsx", pdf_exporter=lambda *_: b"pdf")
    outcome = await controller.export_excel_and_share(state)
    assert outcome.shared
    assert share.files[0].name.startswith("equilibrio_no_ideal_")
    assert share.files[0].mime_type.endswith("spreadsheetml.sheet")


@pytest.mark.asyncio
async def test_cancelled_share_preserves_exact_bytes(state, cancelled_share):
    controller = ExportController(share=cancelled_share, excel_exporter=lambda _: b"xlsx", pdf_exporter=lambda *_: b"pdf")
    outcome = await controller.export_excel_and_share(state)
    assert not outcome.shared
    assert state.pending_export[1] == b"xlsx"
```

Repeat fallback coverage for PDF; test stale rejection, exception wrapping,
busy reset in `finally`, and `save_file(file_name=..., src_bytes=...)`.

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/features/nonideal/presentation/test_export_controller.py -q`

Expected: FAIL because the controller is missing.

- [ ] **Step 3: Implement sharing**

Mirror the existing ideal behavior with nonideal result types and filenames
`equilibrio_no_ideal_<a>_<b>.xlsx/.pdf`. Construct `ShareFile.from_bytes`,
immediately await `share_files`, preserve bytes for every non-success result,
and always reset `is_exporting`.

- [ ] **Step 4: Verify GREEN**

Run: `uv run pytest tests/features/nonideal/presentation/test_export_controller.py -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/features/nonideal/presentation/export_controller.py tests/features/nonideal/presentation/test_export_controller.py
git commit -m "feat: share nonideal PDF and Excel exports"
```

---

### Task 9: Flet laboratory and dependent dropdowns

**Files:**
- Create: `src/destilacion_playstore/features/nonideal/presentation/view.py`
- Test: `tests/features/nonideal/presentation/test_view.py`

**Interfaces:**
- Consumes: use case, state, chart/procedure builders, optional export controller.
- Produces: `NonidealView.control`, `component_1_changed()`, `inputs_changed()`, `calculate()`, and async export handlers.

- [ ] **Step 1: Write failing UI behavior tests**

```python
def test_second_selector_starts_empty_and_disabled(view):
    assert view.component_2.value is None
    assert view.component_2.options == []
    assert view.component_2.disabled


def test_first_selection_filters_second(view):
    view.component_1.value = "benzene"
    view.component_1_changed()
    assert [option.key for option in view.component_2.options] == ["ethanol", "toluene"]


def test_changed_first_clears_incompatible_second_and_disables_exports(calculated_view):
    calculated_view.component_1.value = "water"
    calculated_view.component_1_changed()
    assert calculated_view.component_2.value is None
    assert calculated_view.state.is_stale
    assert calculated_view.export_pdf_button.disabled
    assert calculated_view.export_excel_button.disabled
```

Also test clearing Component 1, invalid pressure, controlled root messages,
eleven rows, visible A/B assignment, charts/procedure, and export callbacks.

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/features/nonideal/presentation/test_view.py -q`

Expected: FAIL because the view is missing.

- [ ] **Step 3: Implement the laboratory**

Populate Component 1 from `list_components`. Initialize Component 2 empty and
disabled. On Component 1 change, call `list_compatible_components`, replace
options, clear a value not in the allowed slug set, update stale state, and
sync export buttons. Render summary, responsive charts, horizontally scrollable
ten-column table, collapsible Markdown, both share buttons, and fallback save.
Catch controlled `ValueError`/`LookupError` as Spanish banner messages.

- [ ] **Step 4: Verify GREEN**

Run: `uv run pytest tests/features/nonideal/presentation -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/features/nonideal/presentation/view.py tests/features/nonideal/presentation/test_view.py
git commit -m "feat: add nonideal equilibrium laboratory"
```

---

### Task 10: Catalog and application integration

**Files:**
- Modify: `src/destilacion_playstore/presentation/home/view.py`
- Modify: `src/destilacion_playstore/presentation/app.py`
- Test: `tests/presentation/home/test_home_view.py`
- Test: `tests/presentation/test_app.py`

**Interfaces:**
- Consumes: all Phase 3 modules.
- Produces: enabled nonideal card, route, shell-owned use case/controller, and the existing one-connection lifetime.

- [ ] **Step 1: Update tests first**

```python
def test_home_enables_only_ideal_and_nonideal():
    cards = _method_cards(build_home_view(Mock(), Mock()))
    assert [card.data for card in cards if not card.disabled] == ["ideal", "nonideal"]


def test_nonideal_card_uses_its_callback():
    on_nonideal = Mock()
    card = _card(build_home_view(Mock(), on_nonideal), "nonideal")
    card.on_click(None)
    on_nonideal.assert_called_once_with()


def test_shell_mounts_nonideal(page, connection):
    shell = ApplicationShell(page, connection)
    shell.show_nonideal()
    assert shell.current_screen == "nonideal"
```

Retain tests for disabled later methods and closing the one connection.

- [ ] **Step 2: Verify RED**

Run: `uv run pytest tests/presentation/home/test_home_view.py tests/presentation/test_app.py -q`

Expected: FAIL because the callback and route are absent.

- [ ] **Step 3: Wire the feature**

Change `build_home_view` to accept ideal and nonideal callbacks; make each
enabled card receive its own callback. In the shell, construct one
`InteractionRepository`, `CalculateNonidealEquilibrium`, nonideal export
controller, and `show_nonideal()`. Keep connection ownership unchanged.

- [ ] **Step 4: Verify GREEN and ideal regressions**

Run: `uv run pytest tests/presentation tests/features/nonideal tests/features/ideal -q`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/presentation tests/presentation
git commit -m "feat: integrate nonideal equilibrium module"
```

---

### Task 11: Full verification and durable notes

**Files:**
- Modify: `NOTES.md`
- Modify only when a verification exposes a covered defect: its owning source file and regression test.

**Interfaces:**
- Consumes: complete Phase 3.
- Produces: a verified, reviewable branch.

- [ ] **Step 1: Run syntax and full tests**

Run: `$env:PYTHONPATH='src'; uv run python -m compileall -q src tests`

Expected: exit 0.

Run: `uv run pytest -q`

Expected: all existing 81 tests and all new tests PASS.

- [ ] **Step 2: Verify dependency/database invariants**

Run: `uv lock --check`

Expected: exit 0 with no lockfile change.

Run: `git diff -- src/data/propiedades.db pyproject.toml uv.lock`

Expected: no output.

- [ ] **Step 3: Launch and visually smoke-test**

Run: `uv run flet run --web --port 8501 src/main.py`

At mobile and wide sizes verify dependent clearing, eleven rows, visible A/B,
complete axes/ticks/tooltips/legends, readable procedure, navigation, immediate
sharing, and fallback saving. Confirm the ideal module still matches the user's
current visuals.

- [ ] **Step 4: Inspect real PDF and XLSX artifacts**

Confirm the PDF has no clipped table/chart/procedure and uses vector charts.
Confirm the workbook has numeric interior T values, direct formulas, automatic
recalculation, the regeneration note, and two native scatter charts.

- [ ] **Step 5: Update durable context**

Record only verified Phase 3 implementation facts in `NOTES.md`: feature path,
dependent choices, strict common interval, all-or-nothing roots, and hybrid
Excel behavior. Do not record temporary ports or test counts.

- [ ] **Step 6: Final checks and documentation commit**

Run: `git diff --check`

Expected: no output.

Run: `git status --short`

Expected: only intentional verified changes.

```bash
git add NOTES.md
git commit -m "docs: record phase 3 implementation decisions"
```

Commit any verification repair and its regression test separately with `fix:`
before this documentation commit.

- [ ] **Step 7: Request whole-branch review**

Use `superpowers:requesting-code-review` for the complete Phase 3 commit range.
Require review of Van Laar orientation, bracket errors, physical closure,
spreadsheet formulas, PDF bounds, async sharing, and ideal-module regressions.
