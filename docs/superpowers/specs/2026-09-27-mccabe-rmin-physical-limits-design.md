# Physical Minimum Reflux Design for McCabe–Thiele

## Objective

Replace the current single-intersection interpretation of minimum reflux with
an auditable domain calculation that finds the physically applicable lower
bounds on reflux, rejects mathematically valid but physically impossible
candidates, and selects the controlling constraint for the requested binary
separation.

The correction remains inside the McCabe–Thiele domain. It continues to use
the existing `BinaryEquilibriumModel` adapters and must not duplicate Antoine,
Raoult, Van Laar, SQLite properties, feed thermodynamics, or stage counting.

## Regression Anchor

The principal regression is nonideal 2-propanol–water at 101.325 kPa with:

```text
F = 100 kmol/h       zF = 0.4       tF = 90 °C
xD = 0.6             xW = 0.1       factor = 1.5
D = 60 kmol/h        W = 40 kmol/h
q = -0.0043457066
```

The full-domain feed-line search finds:

```text
x = 0.0425149340
y = 0.3984531967
R = 0.5662409030
```

That feed-pinch candidate is retained for audit but rejected because it gives
`V_bar = -6.46011649 kmol/h`. The controlling physical lower bound is:

```text
Rmin_flow = Rmin_effective = 0.6739095111
constraint = internal_stripping_vapor_flow
Rop = 1.5 * Rmin_effective = 1.0108642667
```

The stage count and feed stage are not specified in advance. They are accepted
only after the corrected operating lines and stepping have been verified
numerically.

## Scope

The work includes:

1. full-domain feed-line/equilibrium root discovery;
2. rectifying and stripping tangency discovery;
3. internal-flow reflux limits;
4. physical candidate classification and rejection reasons;
5. effective minimum-reflux selection;
6. independent azeotropic-barrier validation;
7. separation of minimum reflux, operating reflux, and operating internal
   flows in the result model;
8. propagation of the corrected stored result to existing consumers;
9. domain and integration regression tests.

The work excludes visual redesign, database changes, thermodynamic equation
changes, NET/NPT convention changes, and new dependencies.

## Domain Model

### Enums

`MinimumRefluxCandidateKind` identifies how a geometric candidate was found:

```text
feed_pinch
rectifying_tangency
stripping_tangency
```

`MinimumRefluxConstraint` identifies the controlling lower bound:

```text
feed_pinch
rectifying_tangency
stripping_tangency
internal_rectifying_liquid_flow
internal_rectifying_vapor_flow
internal_stripping_liquid_flow
internal_stripping_vapor_flow
```

`CandidateRejectionReason` provides stable audit values instead of parsing
Spanish error text:

```text
nonfinite_value
coordinate_out_of_domain
negative_reflux
negative_rectifying_liquid_flow
negative_rectifying_vapor_flow
negative_stripping_liquid_flow
negative_stripping_vapor_flow
invalid_feed_intersection
invalid_rectifying_geometry
invalid_stripping_geometry
wrong_section
azeotropic_barrier
```

### Candidate record

`MinimumRefluxCandidate` is immutable and contains:

```text
kind: MinimumRefluxCandidateKind
section: str
r_value: float
x: float | None
y: float | None
is_applicable: bool
rejection_reason: CandidateRejectionReason | None
```

Coordinates are optional because not every lower bound is represented by an
equilibrium point. Every discovered geometric candidate remains in the result,
including rejected candidates.

### Internal flows and flow limits

`InternalFlows` is immutable:

```text
liquid_rectifying_kmol_h
vapor_rectifying_kmol_h
liquid_stripping_kmol_h
vapor_stripping_kmol_h
```

`RefluxFlowLimits` contains the four algebraic limits, the nonnegative
applicable maximum, and its controlling constraint:

```text
r_liquid_rectifying
r_vapor_rectifying
r_liquid_stripping
r_vapor_stripping
r_min_flow
controlling_constraint
```

### Minimum and operating reflux

`MinimumRefluxResult` contains only minimum-reflux information:

```text
candidates: tuple[MinimumRefluxCandidate, ...]
r_min_pinch: float | None
r_min_tangency: float | None
r_min_flow: float
r_min_effective: float
controlling_constraint: MinimumRefluxConstraint
minimum_line: OperatingLine
flow_limits: RefluxFlowLimits
```

`OperatingRefluxResult` contains only:

```text
r_operating: float
```

`McCabeThieleResult` stores these separately:

```text
minimum_reflux: MinimumRefluxResult
operating_reflux: OperatingRefluxResult
internal_flows_at_operating_reflux: InternalFlows
operating_lines: OperatingLines
```

The former combined `RefluxResult` is removed rather than retained as a second
source of truth. Presentation and exporters read the new stored fields.

## Function Boundaries

### Numerical discovery

The focused domain module exposes private helpers and these testable public
operations:

```python
find_feed_pinch_candidates(
    model: BinaryEquilibriumModel,
    feed_line: OperatingLine,
) -> tuple[MinimumRefluxCandidate, ...]

find_tangency_candidates(
    model: BinaryEquilibriumModel,
    inputs: McCabeInputs,
    feed_line: OperatingLine,
) -> tuple[MinimumRefluxCandidate, ...]
```

### Flows and minimum reflux

```python
calculate_internal_flows(
    *,
    feed_flow_kmol_h: float,
    distillate_flow_kmol_h: float,
    q: float,
    reflux: float,
) -> InternalFlows

calculate_reflux_flow_limits(
    *,
    feed_flow_kmol_h: float,
    distillate_flow_kmol_h: float,
    q: float,
) -> RefluxFlowLimits

calculate_minimum_reflux(
    model: BinaryEquilibriumModel,
    inputs: McCabeInputs,
    feed_line: OperatingLine,
    distillate_flow_kmol_h: float,
) -> MinimumRefluxResult

resolve_operating_reflux(
    inputs: McCabeInputs,
    minimum: MinimumRefluxResult,
) -> OperatingRefluxResult

build_operating_lines(
    inputs: McCabeInputs,
    q: float,
    operating: OperatingRefluxResult,
) -> OperatingLines
```

`calculate_minimum_reflux()` receives the existing material-balance result. It
must validate `D > 0` and never recompute `D`, `W`, component properties, or
feed thermodynamics.

## Numerical Tolerances

McCabe numerical constants move to
`features/mccabe_thiele/domain/tolerances.py`:

```text
GENERAL_TOL = 1e-6
REFLUX_TOL = 1e-6
ROOT_RESIDUAL_TOL = 1e-7
TANGENCY_RESIDUAL_TOL = 1e-6
FLOW_TOL_KMOL_H = 1e-8
COORDINATE_TOL = 1e-9
DIAGONAL_TOL = 1e-6
DERIVATIVE_STEP = 1e-5
ROOT_SCAN_STEPS = 1000
```

Existing behavior that relies on `GENERAL_TOL` or `REFLUX_TOL` keeps those
values. Tests use approximate comparisons and do not duplicate implementation
formulas as their only assertion.

## Feed-Pinch Root Discovery

For a regular feed line, define:

```text
f(x) = equilibrium_y(x) - feed_line.y(x)
```

The algorithm:

1. samples the closed domain `[0,1]` using `ROOT_SCAN_STEPS`;
2. records endpoints whose residual is within `ROOT_RESIDUAL_TOL`;
3. refines every sign-change bracket with `scipy.optimize.brentq`;
4. detects stationary residual points by bracketing changes in a centered
   finite-difference derivative and refining them with `brentq`;
5. accepts a stationary point as a tangential root only when its original
   residual is within `ROOT_RESIDUAL_TOL`;
6. deduplicates roots within `COORDINATE_TOL`;
7. evaluates `x`, `y`, and the reflux line through `(xD,xD)` without assuming
   monotonicity or uniqueness.

For `q≈1`, the feed line remains vertical. The only feed-pinch coordinate is
`x=zF`, with `y=equilibrium_y(zF)`, subject to the same physical validation.

## Tangency Discovery

The equilibrium interface supplies values, not analytic derivatives. A
centered finite difference with `DERIVATIVE_STEP` is therefore used only by
McCabe geometry.

Rectifying tangencies solve:

```text
y_eq'(x) = (y_eq(x) - xD) / (x - xD)
```

inside the requested separation interval, excluding the singular endpoint
`xD`. Each sign-change bracket is refined with `brentq`. The resulting chord
through `(xD,xD)` supplies the candidate reflux.

Stripping tangencies solve:

```text
y_eq'(x) = (y_eq(x) - xW) / (x - xW)
```

excluding `xW`. The tangent line through `(xW,xW)` is intersected with LA;
that intersection and `(xD,xD)` determine the implied rectifying reflux.

Tangencies are candidates only. Section membership, finite geometry, internal
flows, and the complete operating-line envelope determine applicability.

## Internal-Flow Limits

With the established project convention:

```text
L     = R D
V     = (R + 1) D
L_bar = L + q F
V_bar = V - (1 - q) F
```

the limiting reflux values are:

```text
R_L    = 0
R_V    = -1
R_Lbar = -q F / D
R_Vbar = (1 - q) F / D - 1
```

Only nonnegative lower bounds apply to `Rmin`. `r_min_flow` is the maximum of
zero and the four limits. The enum records which bound controls; ties use a
stable priority from stripping vapor, stripping liquid, rectifying liquid,
then rectifying vapor because downstream-section feasibility is the more
restrictive audit explanation.

The equality is a limiting value, not an operating point. A zero flow within
`FLOW_TOL_KMOL_H` is acceptable while identifying the bound, but all four
flows evaluated at `Rop` must be strictly greater than that tolerance.

## Candidate Validation

Each geometric candidate is classified independently:

1. require finite `x`, `y`, and `R`;
2. require coordinates inside `[0,1]` within `COORDINATE_TOL`;
3. require `R >= -REFLUX_TOL`;
4. calculate all four internal flows at its limiting `R`;
5. reject a materially negative flow and retain the precise reason;
6. construct LA–LOZE and the implied LOZA when nondegenerate;
7. require a physical feed intersection and correct section membership;
8. require operating-line geometry to remain on the physically usable side of
   equilibrium over the active section;
9. retain, but do not select, every rejected candidate.

A zero flow that coincides with an independently calculated flow bound is not
a normal geometric pinch. The flow constraint, rather than the geometric
candidate, owns that limiting explanation.

## Effective Minimum-Reflux Selection

Selection occurs only after classification:

1. collect `r_min_flow`;
2. collect `R` from applicable feed-pinch candidates;
3. collect `R` from applicable rectifying and stripping tangencies;
4. fail with a controlled physical-solution error if no finite nonnegative
   bound exists;
5. choose the greatest applicable bound within `REFLUX_TOL`;
6. record its `MinimumRefluxConstraint` using stable tie handling;
7. report the greatest finite discovered feed-pinch value as `r_min_pinch` and
   the greatest finite discovered tangency value as `r_min_tangency`, even when
   that summary candidate is rejected; its candidate record remains the
   authority for applicability and rejection reason, and `None` means the
   category was not discovered at all;
8. build `minimum_line` from the effective value:

```text
m = Rmin_effective / (Rmin_effective + 1)
b = xD / (Rmin_effective + 1)
```

No synthetic equilibrium pinch is created when a flow constraint controls.

## Operating Reflux and Flows

`resolve_operating_reflux()` remains the only authority:

- multiple mode requires `factor > 1` within `REFLUX_TOL` and calculates
  `Rop = factor * Rmin_effective`;
- direct mode requires `Rop > Rmin_effective`;
- equality within `REFLUX_TOL` raises the existing finite-stage limit error;
- a smaller value raises the existing insufficient-reflux error.

After resolution, the solver calculates and stores
`internal_flows_at_operating_reflux`. Any flow less than or equal to
`FLOW_TOL_KMOL_H` raises a controlled `InvalidInternalFlowError`; it never
reaches operating-line construction or stepping.

## Azeotropic Barrier

The solver checks `model.crosses_diagonal(xW, xD)` after feed calculation and
before minimum-reflux discovery. The adapter detects sign-changing and
tangential interior roots of `equilibrium_y(x)-x`; pure-component endpoint
equalities are excluded. A root strictly inside the requested separation
interval raises `AzeotropicBarrierError` with an actionable message. Roots
outside `[xW,xD]`, including the 2-propanol–water azeotrope at approximately
`0.676956` when `xD=0.6`, do not block the request.

The check remains an equilibrium-adapter responsibility and does not duplicate
Van Laar or phase-equilibrium equations.

## Error Handling

Add `InvalidInternalFlowError(CalculationError)` for a resolved `Rop` that
cannot produce all required positive internal flows. Continue using:

- `AzeotropicBarrierError` for an actual diagonal barrier;
- `RootNotBracketedError` when no physical minimum-reflux constraint can be
  constructed;
- `InsufficientRefluxError` for direct or multiple reflux at/below the
  effective minimum;
- `McCabeValidationError` for invalid factors or nonpositive supplied balance
  results.

No traceback or internal enum name is shown directly to the user.

## Files

### Create

- `src/destilacion_playstore/features/mccabe_thiele/domain/tolerances.py`
- `src/destilacion_playstore/features/mccabe_thiele/domain/minimum_reflux.py`
- `tests/features/mccabe_thiele/domain/test_minimum_reflux.py`

### Modify

- `src/destilacion_playstore/core/exceptions.py`
- `src/destilacion_playstore/features/mccabe_thiele/domain/models.py`
- `src/destilacion_playstore/features/mccabe_thiele/domain/operating_lines.py`
- `src/destilacion_playstore/features/mccabe_thiele/domain/solver.py`
- `src/destilacion_playstore/features/mccabe_thiele/presentation/chart_data.py`
- `src/destilacion_playstore/features/mccabe_thiele/presentation/procedure.py`
- `src/destilacion_playstore/features/mccabe_thiele/presentation/view.py`
- `src/destilacion_playstore/features/mccabe_thiele/infrastructure/pdf_exporter.py`
- `src/destilacion_playstore/features/mccabe_thiele/infrastructure/excel_exporter.py`
- relevant McCabe domain, application, presentation, and exporter tests
- `NOTES.md`

No SQLite, ideal-equilibrium, nonideal-equilibrium, or general UI layout file
changes are required.

## Test Matrix

Tests assert physical outcomes rather than copying implementation formulas:

1. feed pinch below `xW` is discovered;
2. negative `V_bar` rejects an otherwise mathematical candidate;
3. stripping-vapor flow controls the 2-propanol–water regression;
4. a valid feed pinch controls a conventional ideal case;
5. a rectifying tangency controls a synthetic nonideal curve;
6. vertical LA for `q≈1` remains stable;
7. saturated vapor `q≈0` produces correct bounds;
8. superheated vapor `q<0` produces correct bounds;
9. subcooled liquid `q>1` produces correct bounds;
10. multiple full-domain intersections are all retained and classified;
11. a tangential LA root is detected without a sign change;
12. no physical candidate or bound raises a controlled error;
13. an azeotrope inside `[xW,xD]` blocks before `Rmin`;
14. an azeotrope outside the interval does not block;
15. direct reflux below, equal to, and above effective `Rmin`;
16. multiple factors invalid at/below one and valid above one;
17. previously valid ideal and nonideal integrations remain valid;
18. the real SQLite regression produces approximately the diagnosed values,
    positive flows at `Rop`, and newly measured stage/feed-stage results.

## Risks

- Finite-difference derivatives may produce duplicate or noisy tangencies;
  residual validation and coordinate deduplication are mandatory.
- Nonmonotonic equilibrium can expose existing stage-inversion assumptions;
  failures must not be hidden inside the `Rmin` correction.
- Open flow limits are degenerate at equality; only `Rop` may be used to build
  operational LOZE/LOZA.
- Renaming the combined reflux result affects presentation and export
  consumers; all must consume stored fields without recomputation.
- A broad diagonal-crossing test can falsely block endpoint equality; only an
  interior barrier within the requested separation interval is invalid.
- Native Excel formulas and chart ranges must keep using the effective stored
  `Rmin`, not recreate candidate selection.

## Result Flow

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
