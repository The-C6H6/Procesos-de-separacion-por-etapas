# Phase 2 Ideal Module Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the complete binary ideal-equilibrium workflow: pure solver, Flet catalog and laboratory UI, charts, procedure, formula-driven Excel, PDF, and immediate native sharing.

**Architecture:** Use a feature-first layered slice. Pure Antoine and equilibrium code returns immutable data; the application use case owns repository orchestration; presentation builders, Flet controls, and exporters consume the same result without rerunning the solver. Keep SQLite read-only and keep all UI/platform calls outside the domain.

**Tech Stack:** Python 3.13, Flet 1.0.0, flet-charts 1.0.0, sqlite3, openpyxl, fpdf2, pytest, pathlib.

**Spec:** `docs/superpowers/specs/2026-09-21-phase-2-ideal-module-design.md`

## Global Constraints

- Do not add dependencies.
- Keep `src/data/propiedades.db` unchanged and open it only through the Phase 1 read-only connection.
- Resolve SQLite from `__file__`; never from the current working directory.
- Use `ln(Psat [kPa]) = A - B / (T [°C] + C)`.
- Use a nominal temperature step of exactly `5.0 °C` and include both pure-component boiling endpoints.
- For the ideal module, use stored Antoine constants even outside their recorded `t_min_c` and `t_max_c` ranges, as explicitly directed by the user.
- Solvers are synchronous, pure, and independent from Flet.
- Procedure, charts, PDF, and Excel consume an existing result; they do not invoke the solver.
- Excel calculated cells contain formulas and both charts are native `ScatterChart` objects, never PNG images.
- PDF charts are PNG captures supplied by the presentation layer.
- Export actions generate bytes and immediately invoke Flet native sharing.
- UI copy is Spanish; source code, docstrings, comments, and commits are English.
- Design mobile-first for Android and retain web execution for development.

## File Structure

```text
src/destilacion_playstore/
├── core/
│   ├── exceptions.py                         # add calculation/export errors
│   └── theme.py                              # approved color/type tokens
├── domain/thermodynamics/
│   ├── __init__.py
│   └── antoine.py                            # pure Antoine functions
├── features/ideal/
│   ├── __init__.py
│   ├── domain/
│   │   ├── __init__.py
│   │   ├── models.py                         # immutable inputs/results
│   │   ├── validation.py                     # physical bounds and tolerance
│   │   └── solver.py                         # ideal-equilibrium algorithm
│   ├── application/
│   │   ├── __init__.py
│   │   └── calculate_ideal_equilibrium.py    # repository orchestration
│   ├── presentation/
│   │   ├── __init__.py
│   │   ├── state.py                          # stale/current result state
│   │   ├── procedure.py                      # Markdown + LaTeX
│   │   ├── chart_data.py                     # Flet-independent series data
│   │   ├── charts.py                         # flet-charts controls
│   │   ├── export_controller.py              # capture/generate/share flow
│   │   └── view.py                           # laboratory controls
│   └── infrastructure/
│       ├── __init__.py
│       ├── excel_exporter.py                  # formula workbook
│       └── pdf_exporter.py                    # fpdf2 report
├── presentation/
│   ├── __init__.py
│   ├── app.py                                # app composition/navigation
│   └── home/
│       ├── __init__.py
│       └── view.py                            # method catalog
└── main.py                                    # thin Flet entry point

tests/
├── domain/thermodynamics/test_antoine.py
├── features/ideal/domain/test_solver.py
├── features/ideal/application/test_calculate_ideal_equilibrium.py
├── features/ideal/presentation/
│   ├── test_state.py
│   ├── test_procedure.py
│   ├── test_chart_data.py
│   ├── test_export_controller.py
│   └── test_view.py
├── features/ideal/infrastructure/
│   ├── test_excel_exporter.py
│   └── test_pdf_exporter.py
└── presentation/
    ├── test_app.py
    └── home/test_view.py
```

## Global Interfaces

- `saturation_pressure_kpa(temperature_c: float, parameters: AntoineParameters) -> float`
- `boiling_temperature_c(pressure_kpa: float, parameters: AntoineParameters) -> float`
- `IdealEquilibriumPoint(temperature_c, psat_a_kpa, psat_b_kpa, x_a, y_a, alpha)` is a frozen, slotted dataclass.
- `IdealEquilibriumResult(component_a, component_b, antoine_a, antoine_b, pressure_kpa, boiling_a_c, boiling_b_c, nominal_step_c, points, warnings=())` is a frozen, slotted dataclass; `points` is `tuple[IdealEquilibriumPoint, ...]`.
- `solve_ideal_equilibrium(component_a: Component, component_b: Component, antoine_a: AntoineParameters, antoine_b: AntoineParameters, pressure_kpa: float, nominal_step_c: float = 5.0) -> IdealEquilibriumResult`
- `CalculateIdealEquilibrium.list_components() -> tuple[Component, ...]`
- `CalculateIdealEquilibrium.execute(component_a: int | str, component_b: int | str, pressure_kpa: float) -> IdealEquilibriumResult`
- `build_procedure(result: IdealEquilibriumResult) -> str`
- `build_chart_data(result: IdealEquilibriumResult) -> IdealChartData`
- `export_excel(result: IdealEquilibriumResult) -> bytes`
- `export_pdf(result: IdealEquilibriumResult, procedure: str, xy_chart_png: bytes, txy_chart_png: bytes) -> bytes`

## Review Focus

- A temperature outside a recorded Antoine range must still calculate from the stored constants so the complete binary curve retains both pure endpoints.
- Nearly equal saturation pressures must raise a controlled degenerate-equilibrium error rather than divide by a tiny number.
- Editing any input after a successful calculation must mark the state stale and prevent exporting the old result.
- The final non-multiple-of-five temperature endpoint must appear exactly once in the solver result and in the Excel formula table.
- Native sharing cancellation or unavailability must preserve the generated file and return a user-facing fallback state.

---

### Task 1: Pure Antoine functions and calculation errors

**Files:**
- Modify: `src/destilacion_playstore/core/exceptions.py`
- Create: `src/destilacion_playstore/domain/thermodynamics/__init__.py`
- Create: `src/destilacion_playstore/domain/thermodynamics/antoine.py`
- Test: `tests/domain/thermodynamics/test_antoine.py`

**Interfaces:**
- Consumes: `AntoineParameters` from `domain.components.models`.
- Produces: `saturation_pressure_kpa()`, `boiling_temperature_c()`, `InvalidPressureError`, `AntoineRangeError`, and `DegenerateEquilibriumError`.

- [ ] **Step 1: Write failing Antoine tests**

```python
import math
import pytest

from destilacion_playstore.core.exceptions import AntoineRangeError, InvalidPressureError
from destilacion_playstore.domain.components.models import AntoineParameters
from destilacion_playstore.domain.thermodynamics.antoine import (
    boiling_temperature_c,
    saturation_pressure_kpa,
)

BENZENE = AntoineParameters(1, 13.7819, 2726.81, 217.572, 6.0, 104.0, 80.1, 30.72, True)

def test_saturation_pressure_uses_project_ln_convention() -> None:
    expected = math.exp(BENZENE.a - BENZENE.b / (80.0 + BENZENE.c))
    assert saturation_pressure_kpa(80.0, BENZENE) == pytest.approx(expected)

def test_boiling_temperature_inverts_antoine() -> None:
    temperature = boiling_temperature_c(101.325, BENZENE)
    assert saturation_pressure_kpa(temperature, BENZENE) == pytest.approx(101.325)

@pytest.mark.parametrize("pressure", [0.0, -1.0, float("nan"), float("inf")])
def test_boiling_temperature_rejects_invalid_pressure(pressure: float) -> None:
    with pytest.raises(InvalidPressureError):
        boiling_temperature_c(pressure, BENZENE)

def test_saturation_pressure_rejects_temperature_outside_range() -> None:
    with pytest.raises(AntoineRangeError):
        saturation_pressure_kpa(BENZENE.t_max_c + 0.01, BENZENE)
```

- [ ] **Step 2: Run the tests and verify RED**

Run: `uv run pytest tests/domain/thermodynamics/test_antoine.py -q`

Expected: collection fails because the module and exceptions do not exist.

- [ ] **Step 3: Implement the minimal functions and exceptions**

```python
# antoine.py
import math

def saturation_pressure_kpa(temperature_c, parameters):
    if not math.isfinite(temperature_c) or not parameters.t_min_c <= temperature_c <= parameters.t_max_c:
        raise AntoineRangeError("Temperature is outside the Antoine validity range")
    return math.exp(parameters.a - parameters.b / (temperature_c + parameters.c))

def boiling_temperature_c(pressure_kpa, parameters):
    if not math.isfinite(pressure_kpa) or pressure_kpa <= 0:
        raise InvalidPressureError("Pressure must be finite and positive")
    denominator = parameters.a - math.log(pressure_kpa)
    if math.isclose(denominator, 0.0, abs_tol=1e-12):
        raise DegenerateEquilibriumError("Antoine inversion denominator is zero")
    temperature = parameters.b / denominator - parameters.c
    if not parameters.t_min_c <= temperature <= parameters.t_max_c:
        raise AntoineRangeError("Boiling temperature is outside the Antoine validity range")
    return temperature
```

- [ ] **Step 4: Run targeted and existing tests**

Run: `uv run pytest tests/domain/thermodynamics/test_antoine.py tests/infrastructure/database -q`

Expected: all tests pass.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/core src/destilacion_playstore/domain/thermodynamics tests/domain/thermodynamics
git commit -m "feat: add Antoine thermodynamic functions"
```

### Task 2: Immutable ideal-equilibrium solver

**Files:**
- Create: `src/destilacion_playstore/features/ideal/__init__.py`
- Create: `src/destilacion_playstore/features/ideal/domain/__init__.py`
- Create: `src/destilacion_playstore/features/ideal/domain/models.py`
- Create: `src/destilacion_playstore/features/ideal/domain/validation.py`
- Create: `src/destilacion_playstore/features/ideal/domain/solver.py`
- Test: `tests/features/ideal/domain/test_solver.py`

**Interfaces:**
- Consumes: `Component`, `AntoineParameters`, and Task 1 Antoine functions.
- Produces: `IdealEquilibriumPoint`, `IdealEquilibriumResult`, and `solve_ideal_equilibrium(component_a, component_b, antoine_a, antoine_b, pressure_kpa, nominal_step_c=5.0)`.

- [ ] **Step 1: Write failing model and regression tests**

```python
def test_benzene_toluene_regression_anchor() -> None:
    result = solve_ideal_equilibrium(BENZENE_COMPONENT, TOLUENE_COMPONENT, BENZENE, TOLUENE, 101.325)
    assert result.boiling_a_c == pytest.approx(80.1, abs=0.5)
    assert result.boiling_b_c == pytest.approx(110.6, abs=0.5)
    assert result.points[0].temperature_c == pytest.approx(min(result.boiling_a_c, result.boiling_b_c))
    assert result.points[-1].temperature_c == pytest.approx(max(result.boiling_a_c, result.boiling_b_c))
    assert (result.points[0].x_a, result.points[0].y_a) == pytest.approx((1.0, 1.0), abs=1e-8)
    assert (result.points[-1].x_a, result.points[-1].y_a) == pytest.approx((0.0, 0.0), abs=1e-8)

def test_non_multiple_endpoint_is_included_once() -> None:
    result = solve_ideal_equilibrium(BENZENE_COMPONENT, TOLUENE_COMPONENT, BENZENE, TOLUENE, 101.325)
    temperatures = [point.temperature_c for point in result.points]
    assert temperatures.count(result.boiling_b_c) == 1

def test_repeated_components_are_rejected() -> None:
    with pytest.raises(InvalidComponentSelectionError):
        solve_ideal_equilibrium(BENZENE_COMPONENT, BENZENE_COMPONENT, BENZENE, BENZENE, 101.325)

def test_nearly_equal_saturation_pressures_are_rejected(monkeypatch) -> None:
    monkeypatch.setattr(solver_module, "saturation_pressure_kpa", lambda *_: 100.0)
    with pytest.raises(DegenerateEquilibriumError):
        solve_ideal_equilibrium(BENZENE_COMPONENT, TOLUENE_COMPONENT, BENZENE, TOLUENE, 101.325)
```

Also test invalid step (`<= 0`, NaN), a non-atmospheric valid pressure, frozen dataclasses, all point fields, and every accepted `x_a`/`y_a` in `[0, 1]`.

- [ ] **Step 2: Run the solver tests and verify RED**

Run: `uv run pytest tests/features/ideal/domain/test_solver.py -q`

Expected: collection fails because the feature does not exist.

- [ ] **Step 3: Implement immutable models and validation helpers**

```python
@dataclass(frozen=True, slots=True)
class IdealEquilibriumPoint:
    temperature_c: float
    psat_a_kpa: float
    psat_b_kpa: float
    x_a: float
    y_a: float
    alpha: float

@dataclass(frozen=True, slots=True)
class IdealEquilibriumResult:
    component_a: Component
    component_b: Component
    antoine_a: AntoineParameters
    antoine_b: AntoineParameters
    pressure_kpa: float
    boiling_a_c: float
    boiling_b_c: float
    nominal_step_c: float
    points: tuple[IdealEquilibriumPoint, ...]
    warnings: tuple[str, ...] = ()
```

Use `FLOAT_TOLERANCE = 1e-9`, reject deviations larger than the tolerance, and clamp only values within that tolerance to `0.0` or `1.0`.

- [ ] **Step 4: Implement inclusive temperatures and the solver**

Build temperatures from `min(boiling_a_c, boiling_b_c)` by repeated `+ nominal_step_c`; append the exact upper endpoint only when it is not already within tolerance. For each temperature calculate both saturation pressures, reject `abs(psat_a - psat_b) <= 1e-12`, then calculate and validate `x_a`, `y_a`, and `alpha`.

- [ ] **Step 5: Run tests and commit**

Run: `uv run pytest tests/features/ideal/domain tests/domain/thermodynamics -q`

Expected: all tests pass.

```bash
git add src/destilacion_playstore/features/ideal tests/features/ideal/domain
git commit -m "feat: add ideal equilibrium solver"
```

### Task 3: Application use case over Phase 1 repositories

**Files:**
- Create: `src/destilacion_playstore/features/ideal/application/__init__.py`
- Create: `src/destilacion_playstore/features/ideal/application/calculate_ideal_equilibrium.py`
- Test: `tests/features/ideal/application/test_calculate_ideal_equilibrium.py`

**Interfaces:**
- Consumes: `ComponentRepository.list(ideal_only=True)`, `ComponentRepository.get()`, `PropertyRepository.get_antoine()`, and Task 2 solver.
- Produces: `CalculateIdealEquilibrium.list_components()` and `.execute()` with the signatures in Global Interfaces.

- [ ] **Step 1: Write failing use-case tests**

```python
from unittest.mock import Mock

def test_list_components_only_returns_ideal_capable_components(connection) -> None:
    use_case = build_use_case(connection)
    components = use_case.list_components()
    assert components
    assert all(build_components(connection).get_capabilities(c.id).ideal_equilibrium_available for c in components)

def test_execute_loads_properties_and_returns_regression_result(connection) -> None:
    result = build_use_case(connection).execute("benzene", "toluene", 101.325)
    assert result.component_a.slug == "benzene"
    assert result.component_b.slug == "toluene"
    assert result.points[0].x_a == pytest.approx(1.0)

def test_execute_rejects_same_component_before_property_lookup() -> None:
    components = Mock()
    properties = Mock()
    use_case = CalculateIdealEquilibrium(components, properties)
    with pytest.raises(InvalidComponentSelectionError):
        use_case.execute("benzene", "benzene", 101.325)
    properties.get_antoine.assert_not_called()
```

Do not add `pytest-mock`; use `unittest.mock.Mock` because no new dependencies are allowed.

- [ ] **Step 2: Run tests and verify RED**

Run: `uv run pytest tests/features/ideal/application/test_calculate_ideal_equilibrium.py -q`

- [ ] **Step 3: Implement constructor injection and orchestration**

```python
class CalculateIdealEquilibrium:
    def __init__(self, components: ComponentRepository, properties: PropertyRepository) -> None:
        self._components = components
        self._properties = properties

    def list_components(self) -> tuple[Component, ...]:
        return self._components.list(ideal_only=True)

    def execute(self, component_a, component_b, pressure_kpa):
        if component_a == component_b:
            raise InvalidComponentSelectionError("Select two different components")
        first = self._components.get(component_a)
        second = self._components.get(component_b)
        return solve_ideal_equilibrium(
            first, second,
            self._properties.get_antoine(first.id),
            self._properties.get_antoine(second.id),
            pressure_kpa,
        )
```

- [ ] **Step 4: Verify integration and read-only behavior**

Run: `uv run pytest tests/features/ideal/application tests/infrastructure/database -q`

Expected: all tests pass, including write rejection in Phase 1 connection tests.

- [ ] **Step 5: Commit**

```bash
git add src/destilacion_playstore/features/ideal/application tests/features/ideal/application
git commit -m "feat: add ideal equilibrium use case"
```

### Task 4: Reusable presentation state, procedure, and chart data

**Files:**
- Create: `src/destilacion_playstore/features/ideal/presentation/__init__.py`
- Create: `src/destilacion_playstore/features/ideal/presentation/state.py`
- Create: `src/destilacion_playstore/features/ideal/presentation/procedure.py`
- Create: `src/destilacion_playstore/features/ideal/presentation/chart_data.py`
- Test: `tests/features/ideal/presentation/test_state.py`
- Test: `tests/features/ideal/presentation/test_procedure.py`
- Test: `tests/features/ideal/presentation/test_chart_data.py`

**Interfaces:**
- Consumes: `IdealEquilibriumResult`.
- Produces: `IdealModuleState`, `build_procedure(result) -> str`, `IdealChartData`, and `build_chart_data(result)`.

- [ ] **Step 1: Write failing state tests**

```python
def test_input_change_marks_calculated_state_stale(result) -> None:
    state = IdealModuleState()
    state.accept_result(("benzene", "toluene", 101.325), result)
    state.update_inputs(("benzene", "toluene", 90.0))
    assert state.is_stale
    assert not state.can_export

def test_generated_file_is_preserved_when_share_is_unavailable(result) -> None:
    state = IdealModuleState()
    state.accept_result(("benzene", "toluene", 101.325), result)
    state.preserve_export("equilibrio.xlsx", b"xlsx")
    assert state.pending_export == ("equilibrio.xlsx", b"xlsx")
```

- [ ] **Step 2: Write failing procedure and chart-data tests**

Assert the Markdown contains pressure, both Antoine coefficient sets, both boiling calculations, all three equations, and exactly one heading `Iteración de ejemplo`. Assert chart data contains the `y=x` endpoints and copies every result point into both equilibrium and `T-x-y` series.

- [ ] **Step 3: Run tests and verify RED**

Run: `uv run pytest tests/features/ideal/presentation/test_state.py tests/features/ideal/presentation/test_procedure.py tests/features/ideal/presentation/test_chart_data.py -q`

- [ ] **Step 4: Implement focused presentation models**

```python
@dataclass(frozen=True, slots=True)
class XYPoint:
    x: float
    y: float

@dataclass(frozen=True, slots=True)
class IdealChartData:
    equilibrium: tuple[XYPoint, ...]
    diagonal: tuple[XYPoint, ...]
    liquid_temperature: tuple[XYPoint, ...]  # composition, temperature
    vapor_temperature: tuple[XYPoint, ...]
```

`IdealModuleState` owns current input signature, result, stale flag, busy flags, and optional pending export. It must not import Flet. `build_procedure()` formats values from the result only.

- [ ] **Step 5: Run tests and commit**

Run: `uv run pytest tests/features/ideal/presentation/test_state.py tests/features/ideal/presentation/test_procedure.py tests/features/ideal/presentation/test_chart_data.py -q`

```bash
git add src/destilacion_playstore/features/ideal/presentation tests/features/ideal/presentation
git commit -m "feat: add ideal result presentation models"
```

### Task 5: Formula-driven Excel workbook with native charts

**Files:**
- Create: `src/destilacion_playstore/features/ideal/infrastructure/__init__.py`
- Create: `src/destilacion_playstore/features/ideal/infrastructure/excel_exporter.py`
- Test: `tests/features/ideal/infrastructure/test_excel_exporter.py`

**Interfaces:**
- Consumes: `IdealEquilibriumResult` only for inputs, constants, endpoint count, and metadata.
- Produces: `export_excel(result) -> bytes`.

- [ ] **Step 1: Write failing workbook structure and formula tests**

```python
def load_export(result):
    return load_workbook(BytesIO(export_excel(result)), data_only=False)

def test_workbook_contains_formula_table_and_recalculation(result) -> None:
    workbook = load_export(result)
    sheet = workbook["Cálculo"]
    assert [sheet.cell(11, col).value for col in range(1, 7)] == [
        "T [°C]", "P_A° [kPa]", "P_B° [kPa]", "x_A [-]", "y_A [-]", "alpha [-]"
    ]
    assert sheet["B12"].value.startswith("=EXP(")
    assert sheet["D12"].value.startswith("=(")
    assert sheet["F12"].value == "=B12/C12"
    assert workbook.calculation.fullCalcOnLoad is True
    assert workbook.calculation.forceFullCalc is True

def test_workbook_has_two_native_smoothed_scatter_charts(result) -> None:
    sheet = load_export(result)["Cálculo"]
    assert len(sheet._charts) == 2
    assert all(isinstance(chart, ScatterChart) for chart in sheet._charts)
    assert all(series.smooth for chart in sheet._charts for series in chart.ser)
    assert all(series.marker.symbol != "none" for chart in sheet._charts for series in chart.ser)
```

Also assert the final endpoint row appears once, the diagonal is native worksheet data, titles and axes exist, formula cells are formulas rather than copied floats, and opening bytes with `data_only=False` succeeds.

- [ ] **Step 2: Run tests and verify RED**

Run: `uv run pytest tests/features/ideal/infrastructure/test_excel_exporter.py -q`

- [ ] **Step 3: Implement workbook inputs and formulas**

Use an `Entradas` sheet for pressure, component metadata, Antoine constants, boiling formulas, and nominal step. In `Cálculo`, use:

```text
A12 = =MIN(Entradas!$B$12,Entradas!$B$13)
A13 = =MIN(A12+Entradas!$B$14,MAX(Entradas!$B$12,Entradas!$B$13))
B12 = =EXP(Entradas!$B$4-Entradas!$B$5/(A12+Entradas!$B$6))
C12 = =EXP(Entradas!$E$4-Entradas!$E$5/(A12+Entradas!$E$6))
D12 = =(Entradas!$B$2-C12)/(B12-C12)
E12 = =B12*D12/Entradas!$B$2
F12 = =B12/C12
```

Generate exactly `len(result.points)` formula rows. Set automatic/full calculation flags supported by the installed openpyxl version.

- [ ] **Step 4: Add both native ScatterChart objects**

Create one chart for `x_A`/`y_A` plus a worksheet diagonal series, and one chart with composition as x-values and temperature as y-values for liquid and vapor. Set `scatterStyle = "smoothMarker"`, `series.smooth = True`, visible markers, titles, axis titles, legend, and approved series colors.

- [ ] **Step 5: Run tests and commit**

Run: `uv run pytest tests/features/ideal/infrastructure/test_excel_exporter.py -q`

```bash
git add src/destilacion_playstore/features/ideal/infrastructure tests/features/ideal/infrastructure/test_excel_exporter.py
git commit -m "feat: export formula-driven ideal workbook"
```

### Task 6: PDF report from existing result and chart captures

**Files:**
- Create: `src/destilacion_playstore/features/ideal/infrastructure/pdf_exporter.py`
- Test: `tests/features/ideal/infrastructure/test_pdf_exporter.py`

**Interfaces:**
- Consumes: `IdealEquilibriumResult`, procedure Markdown, and two non-empty PNG byte strings.
- Produces: `export_pdf(result, procedure, xy_chart_png, txy_chart_png) -> bytes` and `ExportError` for invalid resources.

- [ ] **Step 1: Write failing PDF tests**

```python
def test_pdf_export_is_valid_and_contains_multiple_pages(result, png_bytes) -> None:
    payload = export_pdf(result, build_procedure(result), png_bytes, png_bytes)
    assert payload.startswith(b"%PDF-")
    assert b"/Type /Page" in payload

@pytest.mark.parametrize("xy,txy", [(b"", b"png"), (b"png", b"")])
def test_pdf_rejects_missing_chart_capture(result, xy, txy) -> None:
    with pytest.raises(ExportError):
        export_pdf(result, build_procedure(result), xy, txy)
```

Use a committed test helper containing a tiny valid PNG byte fixture, not a new image dependency. Also test that table pagination completes with every point and that temporary image files are removed in `finally`.

- [ ] **Step 2: Run tests and verify RED**

Run: `uv run pytest tests/features/ideal/infrastructure/test_pdf_exporter.py -q`

- [ ] **Step 3: Implement the report**

Build title, input/constant tables, boiling temperatures, result table with repeated header, both chart images, and a plain-text-safe summary of the procedure. Use `tempfile.TemporaryDirectory()` and `pathlib.Path` for the two PNG files because `fpdf2.image()` accepts paths reliably.

- [ ] **Step 4: Run tests and commit**

Run: `uv run pytest tests/features/ideal/infrastructure/test_pdf_exporter.py -q`

```bash
git add src/destilacion_playstore/features/ideal/infrastructure/pdf_exporter.py tests/features/ideal/infrastructure/test_pdf_exporter.py
git commit -m "feat: export ideal equilibrium PDF"
```

### Task 7: Theme, navigation, and method catalog

**Files:**
- Create: `src/destilacion_playstore/core/theme.py`
- Create: `src/destilacion_playstore/presentation/__init__.py`
- Create: `src/destilacion_playstore/presentation/home/__init__.py`
- Create: `src/destilacion_playstore/presentation/home/view.py`
- Test: `tests/presentation/home/test_view.py`

**Interfaces:**
- Consumes: approved `Column on paper` tokens.
- Produces: `build_home_view(on_open_ideal: Callable[[], None]) -> ft.Control` and shared theme constants.

- [ ] **Step 1: Write failing catalog tests**

Instantiate the view and recursively inspect controls. Assert six method cards exist, `Equilibrio ideal` is enabled and invokes the callback, the remaining five contain `Próximamente` and have no click handler, and the dark header/light work-surface colors match the approved tokens.

- [ ] **Step 2: Run tests and verify RED**

Run: `uv run pytest tests/presentation/home/test_view.py -q`

- [ ] **Step 3: Implement tokens and responsive catalog**

```python
MIDNIGHT_COLUMN = "#061827"
PROCESS_BLUE = "#087CA4"
VAPOR_CYAN = "#20C9D2"
HEAT_AMBER = "#F0A33A"
LAB_PAPER = "#F7FBFC"
GRAPHITE = "#173240"
```

Build a mobile single-column catalog using semantic Spanish copy. Use a wrapping responsive layout for wide screens. Keep disabled cards visible and inert. Construct the header curve with Flet-native shapes/containers; do not add image assets or dependencies.

- [ ] **Step 4: Run tests and commit**

Run: `uv run pytest tests/presentation/home/test_view.py -q`

```bash
git add src/destilacion_playstore/core/theme.py src/destilacion_playstore/presentation tests/presentation/home
git commit -m "feat: add method catalog interface"
```

### Task 8: Ideal charts and laboratory view

**Files:**
- Create: `src/destilacion_playstore/features/ideal/presentation/charts.py`
- Create: `src/destilacion_playstore/features/ideal/presentation/view.py`
- Test: `tests/features/ideal/presentation/test_view.py`

**Interfaces:**
- Consumes: `CalculateIdealEquilibrium`, `IdealModuleState`, Task 4 builders, Task 7 tokens.
- Produces: `IdealView(ft.Column)` with `xy_screenshot` and `txy_screenshot` controls and a back callback.

- [ ] **Step 1: Write failing chart-control tests**

Assert both charts are `flet_charts.LineChart` controls built from `IdealChartData`, the equilibrium chart includes a diagonal series, the `T-x-y` chart includes liquid-blue and vapor-red series, axes have titles, and each chart is wrapped in `ft.Screenshot` for PDF capture.

- [ ] **Step 2: Write failing laboratory interaction tests**

Instantiate the view with a fake use case. Assert dropdowns are populated, pressure defaults to `101.325`, calculate calls `.execute()` once, summary/table/procedure derive from the returned result, editing pressure makes state stale, stale state disables both export buttons, and known domain exceptions become Spanish field/banner messages without traceback text.

- [ ] **Step 3: Run tests and verify RED**

Run: `uv run pytest tests/features/ideal/presentation/test_view.py -q`

- [ ] **Step 4: Implement chart builders**

Use `flet_charts` line-series controls and only `IdealChartData`. Set explicit axes, bounds `0..1` for equilibrium, legends, markers, tooltips, and responsive containers. Do not calculate thermodynamic quantities here.

- [ ] **Step 5: Implement the continuous-laboratory layout**

Build inputs, calculate action, `Resumen | Gráficas | Tabla` tabs, horizontally scrollable data table, expandable `ft.Markdown` procedure, and disabled export actions until a current result exists. Keep callbacks limited to parsing input, invoking the use case, updating state, and rebuilding controls.

- [ ] **Step 6: Run tests and commit**

Run: `uv run pytest tests/features/ideal/presentation/test_view.py tests/features/ideal/presentation/test_chart_data.py -q`

```bash
git add src/destilacion_playstore/features/ideal/presentation tests/features/ideal/presentation/test_view.py
git commit -m "feat: add ideal equilibrium laboratory UI"
```

### Task 9: Export capture and immediate native sharing

**Files:**
- Create: `src/destilacion_playstore/features/ideal/presentation/export_controller.py`
- Modify: `src/destilacion_playstore/features/ideal/presentation/view.py`
- Test: `tests/features/ideal/presentation/test_export_controller.py`

**Interfaces:**
- Consumes: current state, `ft.Screenshot.capture()`, `export_pdf()`, `export_excel()`, `ft.Share.share_files()`.
- Produces: `ExportController.export_pdf_and_share()` and `.export_excel_and_share()` async methods plus `ExportOutcome`.

- [ ] **Step 1: Write failing controller tests with fakes**

```python
async def test_excel_generation_immediately_invokes_share(result) -> None:
    share = AsyncMock()
    share.share_files.return_value = ShareResult(ShareResultStatus.SUCCESS, "ok")
    controller = ExportController(share=share, excel_exporter=lambda _: b"xlsx", pdf_exporter=Mock())
    outcome = await controller.export_excel_and_share(result)
    shared = share.share_files.await_args.args[0][0]
    assert shared.name.endswith(".xlsx")
    assert shared.data == b"xlsx"
    assert shared.mime_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert outcome.shared
```

Also test PDF captures both screenshots before export, correct PDF MIME, cancellation, unavailable result, exporter exception, stale-state rejection, busy reset in `finally`, and preservation of `(filename, bytes)` for fallback download.

- [ ] **Step 2: Run tests and verify RED**

Run: `uv run pytest tests/features/ideal/presentation/test_export_controller.py -q`

- [ ] **Step 3: Implement controller and wire view actions**

Use `ft.ShareFile.from_bytes(data, mime_type=mime_type, name=filename)`, then immediately await `share.share_files([file], title="Compartir resultado")`. Map `SUCCESS`, `DISMISSED`, and `UNAVAILABLE` to explicit outcomes. On non-success, retain bytes in `IdealModuleState.pending_export`; the fallback action calls `await ft.FilePicker().save_file(file_name=filename, src_bytes=data)`.

- [ ] **Step 4: Run tests and commit**

Run: `uv run pytest tests/features/ideal/presentation/test_export_controller.py tests/features/ideal/presentation/test_view.py -q`

```bash
git add src/destilacion_playstore/features/ideal/presentation tests/features/ideal/presentation
git commit -m "feat: share ideal exports natively"
```

### Task 10: Application composition, entry point, and full verification

**Files:**
- Create: `src/destilacion_playstore/presentation/app.py`
- Modify: `src/main.py`
- Modify: `NOTES.md`
- Test: `tests/presentation/test_app.py`

**Interfaces:**
- Consumes: Phase 1 connection/repositories, home view, `IdealView`, `ft.Share`.
- Produces: `build_app(page: ft.Page) -> None` and thin `main.py` entry point.

- [ ] **Step 1: Write failing composition tests**

Assert `build_app()` configures title/theme/background, mounts home first, opening Ideal replaces content without opening another SQLite database, back returns home, and the connection closes when the page disconnects. Patch only composition boundaries, not Flet internals.

- [ ] **Step 2: Run tests and verify RED**

Run: `uv run pytest tests/presentation/test_app.py -q`

- [ ] **Step 3: Implement the composition root**

```python
def build_app(page: ft.Page) -> None:
    connection = get_connection()
    components = ComponentRepository(connection)
    properties = PropertyRepository(connection, components)
    use_case = CalculateIdealEquilibrium(components, properties)
    share = ft.Share()
    # Configure page, define home/ideal navigation callbacks, and mount home.
```

Keep `src/main.py` limited to importing Flet and calling `ft.run(build_app, assets_dir="assets")` using the Flet 1.0.0 signature verified from the installed package.

- [ ] **Step 4: Update persistent project notes**

Record only stable interfaces, Excel formula/chart requirements, and verified Flet share/capture behavior. Do not record temporary test commands.

- [ ] **Step 5: Run the complete automated verification**

Run:

```powershell
uv run pytest -q -p no:cacheprovider --basetemp=.pytest_tmp
$env:PYTHONPATH='src'; uv run python -m compileall -q src tests
git diff --check
```

Expected: all tests pass, compileall succeeds, and `git diff --check` emits no errors.

- [ ] **Step 6: Run the web smoke test and visual review**

Run: `uv run flet run --web --port 8501 src/main.py`

Verify at narrow and wide viewport sizes:

- home catalog and `Próximamente` states;
- home → Ideal → home navigation;
- benzene/toluene calculation at `101.325 kPa`;
- summary, both charts, table, and procedure;
- stale result behavior after editing pressure;
- PDF and Excel generation paths;
- no traceback displayed in expected error states.

- [ ] **Step 7: Commit application integration**

```bash
git add src/main.py src/destilacion_playstore/presentation/app.py tests/presentation/test_app.py NOTES.md
git commit -m "feat: integrate ideal module application"
```

## Final Verification

- [ ] Run the full pytest suite from a clean tree.
- [ ] Run `compileall` over `src` and `tests`.
- [ ] Confirm `git diff --check` is clean.
- [ ] Confirm `src/data/propiedades.db` has no diff and production SQL contains no mutation statements.
- [ ] Inspect an exported workbook with `data_only=False`: calculated cells are formulas and exactly two native scatter charts exist.
- [ ] Inspect an exported PDF: both charts and all table pages are legible.
- [ ] Confirm a real Android/native run opens the share sheet for both export types when that target is available; record web fallback separately.
- [ ] Run the final independent code review required by the selected execution workflow.
