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
`V_bar = -6.46011649 kmol/h`. The independently known algebraic flow bound is:

```text
Rmin_flow = 0.6739095111
flow constraint = internal_stripping_vapor_flow
```

The design does not assume that this algebraic bound is the final physical
minimum. `Rmin_effective`, its controlling constraint, `Rop`, the stage count,
and feed stage are accepted only after global operating geometry and corrected
stepping have been verified independently. If the flow bound is globally
feasible immediately above equality, then—and only then—the expected multiple-
mode operating reflux is approximately `1.0108642667`.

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

The four operating flows are stored for audit and future presentation work.
This correction does not add cards, rows, columns, or other visible controls
for `L`, `V`, `L_bar`, or `V_bar`.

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
global_operating_geometry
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

`MinimumRefluxCandidateStatus` separates the candidate lifecycle:

```text
discovered
applicable
rejected
```

Discovery returns `discovered`. Only physical classification may replace that
status with `applicable` or `rejected`; an unvalidated candidate is never
represented as implicitly valid or invalid.

The model invariants are explicit: `discovered` and `applicable` have no
rejection reason, while `rejected` requires one. A constructor or post-init
validation rejects contradictory combinations.

### Candidate record

`MinimumRefluxCandidate` is immutable and contains:

```text
kind: MinimumRefluxCandidateKind
section: str
r_value: float
x: float | None
y: float | None
status: MinimumRefluxCandidateStatus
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

`OperatingGeometryAssessment` is immutable and records the independent
global-feasibility check:

```text
is_feasible: bool
feed_intersection_x: float | None
feed_intersection_y: float | None
minimum_rectifying_margin: float | None
minimum_stripping_margin: float | None
failure_reason: str | None
```

This assessment is evidence about a trial reflux, not a discovered geometric
pinch and therefore is not encoded as a candidate lifecycle state.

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
    inputs: McCabeInputs,
) -> tuple[MinimumRefluxCandidate, ...]

find_tangency_candidates(
    model: BinaryEquilibriumModel,
    feed_line: OperatingLine,
    inputs: McCabeInputs,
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
    *,
    distillate_flow_kmol_h: float,
    q: float,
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

`calculate_minimum_reflux()` receives the existing material-balance result and
the feed quality already calculated by the solver. It must validate finite
`q` and `D > 0`, and never reconstruct `q` from the LA slope or recalculate
the feed condition. It also never recomputes `D`, `W`, component properties,
or feed thermodynamics. The keyword-only scalar arguments prevent accidental
swapping of `D` and `q` at call sites.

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
ADAPTIVE_INITIAL_INTERVALS = 64
ADAPTIVE_MAX_DEPTH = 8
GEOMETRY_U_TOL = 1e-9
GEOMETRY_MARGIN_TOL = 1e-8
GEOMETRY_U_PROBE_RELATIVE = 1e-5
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

1. evaluates both endpoints of the closed domain `[0,1]`;
2. partitions the domain into `ADAPTIVE_INITIAL_INTERVALS`;
3. recursively subdivides intervals with a sign change, near-zero residual,
   derivative-sign change, or curvature indicating an unresolved extremum,
   up to `ADAPTIVE_MAX_DEPTH`;
4. refines every sign-change bracket with `scipy.optimize.brentq`;
5. detects stationary residual points using centered differences internally
   and second-order one-sided differences near `0` and `1`;
6. accepts a stationary point as a tangential root only when its original
   residual is within `ROOT_RESIDUAL_TOL`;
7. records near-boundary roots and deduplicates within `COORDINATE_TOL`;
8. evaluates `x`, `y`, and the reflux line through `(xD,xD)` without assuming
   monotonicity or uniqueness.

No finite sampling can prove that an arbitrary black-box curve has no further
roots. Adaptive discovery is paired with the independent global operating-
geometry check below; the candidate list alone never proves minimality.

For `q≈1`, the feed line remains vertical. The only feed-pinch coordinate is
`x=zF`, with `y=equilibrium_y(zF)`, subject to the same physical validation.

## Tangency Discovery

The equilibrium interface supplies values, not analytic derivatives. Centered
finite differences are used internally and second-order one-sided differences
are used near domain or section endpoints. Adaptive subdivision separates
nearby stationary points before refining derivative brackets with `brentq`.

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

## Global Operating-Geometry Feasibility

`evaluate_operating_geometry(model, inputs, feed_line, reflux)` constructs the
LA–LOZE intersection and LOZA for a trial reflux. It returns an immutable
assessment with feasibility, both intersection coordinates, the minimum
rectifying/stripping equilibrium margins, and a failure reason.

The assessment requires finite coordinates, correct section ordering, no
degenerate denominator, and LOZE/LOZA on the physically usable side of the
equilibrium curve throughout their active intervals. Margin minima are found
with adaptive interval refinement rather than only a fixed plotting grid.

The feasibility-boundary search uses the bounded rectifying-line parameter:

```text
u = R / (R + 1),       0 <= u < 1
R = u / (1 - u)
```

Here `u` is also the LOZE slope and `u -> 1` is the total-reflux limit. The
search evaluates operating geometry directly from `u`, so it never needs an
arbitrary `R_MAX` and does not overflow by converting near-total-reflux probes
to very large `R` values.

After collecting discovered applicable bounds, convert the greatest bound to
`u_bound` and probe immediately above the open limit:

```text
u_probe = min(
    1 - GEOMETRY_U_TOL,
    u_bound + max(
        GEOMETRY_U_TOL,
        GEOMETRY_U_PROBE_RELATIVE * (1 - u_bound),
    ),
)
```

The probe remains strictly below `1`. If clamping makes
`u_probe <= u_bound`, enter the total-reflux terminal branch directly. If a
finite probe is infeasible, advance toward total reflux with the dyadic
sequence `u_next = u + (1-u)/2`, while adaptive subdivision checks the
continuous feasibility margin for earlier transitions.
Once an infeasible/feasible bracket is found, refine the lowest transition
until either its width is at most `GEOMETRY_U_TOL` or the absolute feasibility
margin is at most `GEOMETRY_MARGIN_TOL`.

The search has an explicit terminal condition when `1-u <= GEOMETRY_U_TOL`.
At that point it evaluates the limiting geometry at `u=1` without converting
it to `R`. If the limit is infeasible, or feasibility exists only at `u=1`
without any finite feasible bracket, the requested finite-reflux separation
raises `NoPhysicalSeparationError`. Add a refined finite boundary as a
`global_operating_geometry` constraint before selecting the effective minimum.

Repeat the same global assessment at the resolved `Rop`, including strict
positive-flow checks. A missed geometric candidate can therefore neither
prove minimality nor reach stage stepping silently.

## Effective Minimum-Reflux Selection

Selection occurs only after classification:

1. collect `r_min_flow`;
2. collect `R` from applicable feed-pinch candidates;
3. collect `R` from applicable rectifying and stripping tangencies;
4. transform the greatest discovered bound to `u=R/(R+1)` and probe global
   geometry immediately above it;
5. discover and include the global-geometry feasibility boundary when the
   initial probe is infeasible;
6. fail with `NoPhysicalSeparationError` when no finite geometrically feasible
   reflux can be found before the `u=1` total-reflux limit, even if algebraic
   flow limits exist;
7. choose the greatest physically applicable bound within `REFLUX_TOL`;
8. record its `MinimumRefluxConstraint` using stable tie handling;
9. report the greatest finite discovered feed-pinch value as `r_min_pinch` and
   the greatest finite discovered tangency value as `r_min_tangency`, even when
   that summary candidate is rejected; its candidate record remains the
   authority for applicability and rejection reason, and `None` means the
   category was not discovered at all;
10. build `minimum_line` from the effective value:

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

When `Rmin_effective≈0`, multiplying by any finite factor still gives
`Rop≈0`. Multiple mode therefore raises a controlled `InsufficientRefluxError`
that requires a positive direct reflux; `factor>1` alone is not sufficient.

After resolution, the solver calculates and stores
`internal_flows_at_operating_reflux`. Any flow less than or equal to
`FLOW_TOL_KMOL_H` raises a controlled `InvalidInternalFlowError`. The global
geometry assessment is then applied at `Rop`; failure raises
`NoPhysicalSeparationError` before operating lines reach stage stepping.

## Azeotropic Barrier

After feed calculation and before minimum-reflux discovery, the solver obtains
the roots of `equilibrium_y(x)-x` over the closed requested interval. The
adapter detects sign-changing and tangential roots with the same adaptive,
endpoint-aware strategy used for feed intersections.

Only the universal pure-component equalities at global `x=0` and `x=1` are
ignored. A nontrivial azeotrope exactly at `xW` or `xD` is a barrier because
the specified product is only approached asymptotically; roots strictly
between them also block. Roots outside the closed interval `[xW,xD]`,
including the 2-propanol–water azeotrope near `0.676956` when `xD=0.6`, do not
block the request.

The check remains an equilibrium-adapter responsibility and does not duplicate
Van Laar or phase-equilibrium equations.

## Error Handling

Add `InvalidInternalFlowError(CalculationError)` for a resolved `Rop` that
cannot produce all required positive internal flows. Continue using:

- `AzeotropicBarrierError` for an actual diagonal barrier;
- `RootNotBracketedError` only when a required numerical root operation lacks
  a valid bracket;
- `InsufficientRefluxError` for direct or multiple reflux at/below the
  effective minimum;
- `McCabeValidationError` for invalid factors or nonpositive supplied balance
  results.

Add `NoPhysicalSeparationError(CalculationError)` when algebraic lower bounds
exist but no globally feasible operating geometry exists. The two errors are
not interchangeable.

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
- `src/destilacion_playstore/features/mccabe_thiele/domain/equilibrium.py`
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
11. close/tangential roots and endpoint roots are detected by adaptive and
    one-sided evaluations;
12. candidates progress explicitly from discovered to applicable/rejected;
13. an algebraic flow bound without feasible global geometry raises
    `NoPhysicalSeparationError`;
14. global geometry is feasible immediately above the controlling limit and
    again at `Rop`;
15. a nontrivial azeotrope strictly inside or exactly at `xW`/`xD` blocks;
16. pure-component diagonal equalities at global `0` and `1` do not block;
17. an azeotrope outside the interval does not block;
18. direct reflux below, equal to, and above effective `Rmin`;
19. multiple factors invalid at/below one, valid above one for positive
    `Rmin`, and rejected when `Rmin≈0` would still give `Rop≈0`;
20. the last stage may reach or cross `xW` under the existing termination
    tolerance; exact floating-point equality is not required;
21. previously valid ideal and nonideal integrations remain valid;
22. the real SQLite regression produces approximately the diagnosed values,
    positive flows at `Rop`, and newly measured stage/feed-stage results;
23. `calculate_minimum_reflux()` uses the caller-supplied `q` even when an LA
    test double has an unrelated slope, and rejects nonfinite `q`;
24. the global-feasibility search finds a finite boundary near `u=1`, stops at
    its `u`/margin tolerances, and rejects both an infeasible total-reflux
    limit and a solution attainable only at `u=1`.

## Risks

- Finite-difference derivatives may produce duplicate or noisy tangencies;
  residual validation and coordinate deduplication are mandatory.
- Adaptive discovery still operates on a black-box equilibrium function; the
  independent global-geometry search prevents an incomplete candidate set
  from being treated as proof of minimum feasibility.
- An unbounded search in `R` could hang or require an arbitrary cap; the
  bounded `u` transform and explicit total-reflux terminal evaluation avoid
  both failure modes.
- Reconstructing `q` from LA would couple flow physics to presentation of a
  geometric line; minimum-reflux calculation accepts the solver's stored `q`
  explicitly instead.
- Nonmonotonic equilibrium can expose existing stage-inversion assumptions;
  failures must not be hidden inside the `Rmin` correction.
- Open flow limits are degenerate at equality; only `Rop` may be used to build
  operational LOZE/LOZA.
- Renaming the combined reflux result affects presentation and export
  consumers; all must consume stored fields without recomputation.
- A broad diagonal-crossing test can confuse pure endpoints with azeotropes;
  global `0`/`1` equalities are ignored, but nontrivial roots at either product
  composition remain barriers.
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
