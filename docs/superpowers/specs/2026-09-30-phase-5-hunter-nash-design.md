# Phase 5 Liquid-Liquid Extraction and Hunter-Nash Design

## Objective

Implement the complete ternary liquid-liquid extraction module for Android-first
use. The phase covers shared experimental equilibrium data, an explicit
single-stage extraction mode, a countercurrent Hunter-Nash mode, minimum
solvent, auditable stage stepping, a mobile Flet interface, a ternary diagram,
the calculation procedure, and PDF export.

The module is educational. It must show how balances, binodal branches,
tie-lines, the mixing point, the operating point, and equilibrium stages relate
without making the chart the source of numerical results.

## Scope

Phase 5 includes:

1. enabling the `Hunter-Nash` home card under the broader title
   `Extracción líquido-líquido`;
2. free-text component names A, B, and C;
3. one-to-one assignment of solute, extraction-solvent, and carrier/diluent
   roles to A, B, and C;
4. separate shared editable datasets for solubility-curve points and
   experimental tie-lines;
5. an optional explicit plait point and a controlled estimated fallback;
6. numerical binodal branches sourced from the solubility points and a
   parametric tie-line family validated against those branches;
7. controlled interpolation and extrapolation of tie-lines;
8. a visible single-stage extraction solver;
9. a visible countercurrent Hunter-Nash solver;
10. minimum and operating solvent calculation;
11. auditable integer stage stepping and stream-flow reconstruction;
12. mobile UI, lazy ternary rendering, enlarged zoomable chart, and procedure;
13. PDF export and native sharing for the currently selected valid mode;
14. unit, integration, presentation, PDF, performance, and regression tests.

The following are outside this phase:

- importing equilibrium data from CSV, Excel, or another file;
- Excel export;
- persistent storage of user-entered ternary data;
- reading ternary systems from `propiedades.db`;
- interactive point selection or editing on the diagram;
- chart tooltips;
- fractional final stages;
- FUG and the standalone bubble/dew module.

## Approved Dependencies and Android Packaging

Phase 5 may add:

```text
matplotlib==3.10.9
python-ternary
```

`uv` selects and locks the compatible `python-ternary` release. No additional
runtime dependency is added without a separate technical reason and approval.

Android packaging adds:

```toml
[tool.flet.android]
extract_packages = ["matplotlib"]
```

Matplotlib and `python-ternary` must not be imported when the application
starts or when the home screen is created. The application lazily imports the
Phase 5 view from its navigation callback. The chart renderer imports the two
plotting packages only when a ternary image is first requested or a PDF needs
its academic chart.

## Architecture

The module follows the existing feature-first separation:

```text
src/destilacion_playstore/features/hunter_nash/
├── domain/
│   ├── models.py
│   ├── tolerances.py
│   ├── validation.py
│   ├── geometry.py
│   ├── equilibrium.py
│   ├── single_stage.py
│   └── hunter_nash.py
├── application/
│   ├── calculate_single_stage.py
│   └── calculate_hunter_nash.py
├── presentation/
│   ├── view.py
│   ├── state.py
│   ├── chart_data.py
│   ├── chart_renderer.py
│   ├── procedure.py
│   └── export_controller.py
└── infrastructure/
    └── pdf_exporter.py
```

Exact file splitting may change in the implementation plan when a focused
responsibility benefits from its own module. These boundaries do not change:

- the domain does not import Flet, Matplotlib, `python-ternary`, SQLite, or the
  PDF exporter;
- application use cases validate and orchestrate pure domain services;
- the presentation projects stored results and never solves equilibrium;
- the plotting adapter consumes chart data and returns image bytes;
- the PDF exporter consumes a valid stored result and procedure;
- single-stage and Hunter-Nash use the same equilibrium service.

## Shared Data Flow

```text
component names + role assignment + solubility points + tie-lines + optional plait
                                   ↓
                     validated normalized ternary system
                                   ↓
             ordered binodal points + ordered paired tie-lines
                         ↙                         ↘
                 binodal branches       tie-line correspondence
                         ↘                         ↙
                 shared ternary equilibrium service
                         ↙                         ↘
              SingleStageSolver             HunterNashSolver
                         ↓                         ↓
                  immutable result           immutable result
                         ├──────── UI ────────────┤
                         ├──── procedure ─────────┤
                         ├──── diagram PNG ───────┤
                         └──────── PDF ───────────┘
```

Changing shared inputs invalidates both mode results without erasing any user
capture. Changing an input belonging to one mode invalidates only that mode.
Changing display options never changes calculation state.

## Composition Basis and Component Roles

All user-facing compositions are mass percentages. All flows use `kg/h`.
Internally, compositions are immutable fractions that satisfy:

```text
0 <= w_i <= 1
w_A + w_B + w_C = 1
```

The user supplies free-text names for A, B, and C. The module does not query
SQLite for those names or properties.

The user assigns exactly one of these roles to every component:

- solute;
- extraction solvent;
- carrier/diluent.

Every role is assigned once. A `ComponentRoleMap` converts display order A/B/C
to canonical role order before Hunter-Nash operations and maps every result
back to the original A/B/C order for UI, tables, diagrams, procedures, and PDF.
The numerical method never assumes a fixed letter for a role.

## Editable Experimental Data

The `Datos experimentales` section contains two visually and semantically
separate editors. A labeled divider prevents solubility points from being
mistaken for paired equilibrium phases:

```text
Curva de Solubilidad
Puntos que definen la curva binodal
  Punto 1: A [editable] B [editable] C [calculated]
  Punto 2: A [editable] B [editable] C [calculated]
  Punto 3: A [editable] B [editable] C [calculated]
  [ + Añadir punto ]

----------------------------------------

Líneas de reparto
Pares Extracto ↔ Refinado en equilibrio
  Línea de reparto 1 ...
  Línea de reparto 2 ...
  Línea de reparto 3 ...
  [ + Añadir línea ]
```

Both editors start with three blank records. Three complete solubility points
and three complete tie-lines are independent minimums; deletion is disabled at
each minimum. Users may add and delete records dynamically above the minimum.

Every solubility row contains:

```text
Punto N:  A [editable]  B [editable]  C [calculated]
```

On every A or B change, `C = 100 - A - B`. C is read-only. Empty,
nonnumeric, nonfinite, negative, greater-than-100, duplicate, or nonphysical
combinations show an inline controlled error. Invalid or incomplete rows are
never sent to the domain.

Solubility points are the sole primary dataset used to construct the binodal.
Tie-line endpoints are not silently appended to that dataset. The endpoints
must instead agree with the corresponding binodal branches within centralized
experimental-geometry tolerances; disagreement produces a specific error.

Every card is explicitly divided into:

```text
Extracto:  A [editable]  B [editable]  C [calculated]
Refinado:  A [editable]  B [editable]  C [calculated]
```

On every tie-line endpoint A or B change:

```text
C = 100 - A - B
```

The C control is read-only. Empty, nonnumeric, negative, greater-than-100, or
nonphysical combinations show an inline controlled error. An invalid row is
never sent to the domain. Incomplete data disable calculation without raising
a traceback.

The user explicitly identifies extract and raffinate endpoints. Automatic
classification is advisory only: the UI may warn when the declared extract is
not relatively solvent-rich, but it does not silently swap endpoints.

The two editors use distinct section titles, helper text, and restrained accent
colors from the existing `Column on paper` palette: the solubility editor uses
the cyan equilibrium accent, while tie-lines use process blue. The distinction
is encoded primarily by wording and structure, not color alone, and remains
clear on narrow Android screens.

The optional plait-point editor uses the same A/B/C behavior. A supplied point
is stored with origin `experimental`. If omitted, the domain attempts to
estimate it and stores origin `estimated`.

## Automatic Solubility-Point Ordering

Solubility points may be entered in any row order. The domain converts them to
ternary Cartesian coordinates and attempts a deterministic continuous path
through the experimental cloud. It evaluates both path orientations, rejects
duplicate or self-intersecting paths, and rejects materially different orders
that are equal within ordering tolerance rather than guessing.

The role map orients the physical path from the extraction-solvent-rich side
toward the carrier-rich side. The explicit plait point, when supplied, marks
the branch meeting region. Otherwise, the domain estimates the branch split
from local branch convergence, the ordered tie-line endpoints, and the
continuous solubility path. At least one usable interval must exist on each
side of the split; three entered points are the UI minimum but do not bypass
this physical coverage validation.

Reversing or shuffling the input rows must not change the ordered binodal or
solver results. The ordered points and all ordering warnings are retained for
audit.

## Automatic Tie-Line Ordering

Tie-lines may be entered in any order. The domain attempts deterministic
ordering without breaking the extract/raffinate pairing.

Each tie-line is represented jointly by its extract and raffinate endpoints.
The ordering algorithm builds a geometric-neighborhood path using the combined
distance:

```text
d(i, j) = ||E_i - E_j||_2 + ||R_i - R_j||_2
```

Each endpoint is first matched to its declared independent binodal branch.
The candidate order must preserve monotonic progression on both branch
arc-length parameters. Both path orientations are evaluated. The end that
approaches the explicit plait point, or otherwise has the smallest physical
branch separation, is oriented toward the plait point.

The result is rejected as ambiguous instead of guessed when any of these hold:

- the geometric neighborhood branches rather than forming one credible path;
- two materially different orders are equal within ordering tolerance;
- an order reverses or loops on either independent binodal branch;
- declared tie-lines cross incompatibly;
- endpoint separation does not behave consistently toward the plait region.

After ordering, the common parameter `t` is the normalized cumulative joint
progress of the paired branch parameters. Reversing the input row order cannot
change the physical result.

## Binodal and Parametric Tie-Line Model

The binodal and tie-line family have separate experimental sources:

```text
ordered solubility points → extract and raffinate binodal branches
ordered tie-line pairs    → correspondence between those branches
```

Separate PCHIP interpolators represent the two independent components of each
binodal branch; the third component is obtained from the unity sum. Dense
validation rejects interpolated branch points outside the physical simplex.
The interpolators reproduce the ordered experimental solubility points and do
not treat tie-line endpoints as hidden extra curve points.

The tie-line family remains a parametric paired-endpoint family:

```text
E(t) ↔ R(t)
```

Each declared endpoint is located on its explicitly named binodal branch and
assigned that branch's arc-length parameter. Within the experimental interval,
PCHIP interpolates the correspondence between extract-branch and
raffinate-branch parameters. Resolved endpoints are then evaluated from the
binodal interpolators. The model never creates a second, conflicting binodal
by interpolating tie-line endpoint coordinates independently.

Outside the experimental interval, controlled extrapolation is allowed. It is
linear from the nearest physical endpoint trend rather than unconstrained
cubic extrapolation. Extrapolation stops at the first of:

- a simplex boundary;
- branch convergence at the plait point;
- a branch self-intersection;
- a configured bounded parameter extension;
- loss of finite values or monotonic progress.

Every resolved tie-line has one immutable origin:

```text
experimental | interpolated | extrapolated
```

The origin is visible in the procedure and PDF. Extrapolated results also
produce a user-facing warning.

### Plait point

When supplied, the plait point closes both branches directly. When absent, the
domain estimates a common physical limit where the extract-raffinate endpoint
difference tends to zero under constrained continuation. The estimate must be
inside the simplex and satisfy a centralized branch-distance tolerance.

If estimation is not reliable, operations that remain strictly within the
experimental interval may continue. Any operation requiring the unavailable
plait continuation fails with a specific controlled error.

### Finding an equilibrium line through a point

For a requested ternary point `Q`, the equilibrium service finds roots of the
two-dimensional collinearity residual between `Q`, `E(t)`, and `R(t)`. It
scans the applicable parameter domain, brackets roots, refines them with the
project's SciPy numerical conventions, deduplicates close roots, and validates
the original geometric residual.

Two explicit query modes exist:

- `segment`: `Q` must lie between `E(t)` and `R(t)` and is used for physical
  phase splitting;
- `infinite_line`: `Q` may lie on the extension and is used for constructions
  such as `Emax`.

No method reads coordinates from the rendered chart.

## Shared Geometry

The domain exposes pure, reusable operations for:

- ternary-to-Cartesian and Cartesian-to-ternary conversion;
- point and segment validation;
- line-line intersection;
- line-binodal intersection;
- branch sampling and intersection classification;
- collinearity, containment, and residual calculation;
- lever-rule fractions.

All intersections are calculated numerically in the domain and translated to
chart coordinates only for presentation.

## Single-Stage Extraction

The visible single-stage mode accepts:

- feed flow `F [kg/h]` and ternary feed composition;
- solvent flow `S [kg/h]` and configurable ternary solvent composition.

The mixing point is:

```text
M = (F x_F + S x_S) / (F + S)
```

`M` must lie in the modeled two-phase region. The shared equilibrium service
finds the physical tie-line segment through `M` and returns its endpoints
`E` and `R`. The lever rule provides phase flows:

```text
F + S = E + R
(F + S) x_M = E x_E + R x_R
```

The result stores `F`, `S`, `M`, `E`, `R`, both phase flows, the tie-line
origin, global residual, and three component residuals. Negative flows,
ambiguous tie-lines, an out-of-region mixing point, or failed balances produce
specific errors rather than partial valid output.

## Hunter-Nash Inputs

The countercurrent mode accepts:

- feed flow `F [kg/h]` and ternary feed composition;
- configurable ternary solvent composition;
- target solute percentage in final raffinate `R_N`;
- operating-solvent mode: `Múltiplo de Smin` or `Valor S`;
- factor `S/Smin` or direct solvent flow `S [kg/h]`.

The user enters only the target solute percentage for `R_N`. The solver finds
the corresponding point on the raffinate binodal branch. No solution or more
than one physically distinct solution is a controlled error.

The requested target must represent extraction progress relative to the feed
and lie on the modeled raffinate branch. It remains the design objective and
defines `Smin`. `achieved_raffinate` is exposed separately as a derived value
from `stages[-1].raffinate`; it may differ from the objective and is not
duplicated result state.

## Minimum and Operating Solvent

The minimum-solvent construction follows the academic Hunter-Nash method:

1. find all physical tie-line candidates whose infinite extension contains
   the feed point `F`;
2. retain the extract endpoint of each as an `Emax` candidate;
3. intersect the line `Emax-target_raffinate` with the feed-solvent line `F-S` to obtain a
   candidate `Mmin`;
4. apply the lever rule to obtain a positive candidate `Smin`;
5. validate the geometry, simplex, and balances independently;
6. when several physically applicable lower bounds exist, select the largest
   as the controlling minimum and retain every candidate for audit.

For multiple mode:

```text
S = factor * Smin
factor > 1
```

For direct mode:

```text
S > Smin
```

Equality is rejected because the pinch boundary does not produce a finite
number of stages. A nonpositive or nonfinite `Smin`, no physical candidate, or
an unreachable target uses a specific error message.

## Countercurrent Construction and Stage Convention

With the operating solvent held fixed, first locate the requested
`target_raffinate` and calculate `Smin` from that design objective. The
ordinary geometric staircase provides an initial integer-count estimate. The
solver then reconciles a complete cascade by shooting/fixed-point search over
candidate terminal raffinate compositions on the raffinate branch. For each
integer stage count it rebuilds the operational construction and steps exactly
that many complete stages. A candidate is self-consistent when the final
raffinate returned by that cascade matches its candidate terminal composition
within root tolerance.

The shooting search adaptively brackets/refines roots and has a global budget
of at most 64 candidate cascade evaluations. It selects the first
self-consistent integer cascade whose achieved raffinate reaches or passes
the requested target, and validates that the penultimate stage has not
already reached the objective. If no such cascade is found within the bounded
search, or the budget is exhausted, the solver returns a controlled
no-solution error. It never clamps a composition to the target and never
reports a fractional stage.

For the selected operating construction:

1. calculate the operating mixing point `M` on `F-S`;
2. intersect `M-achieved_raffinate` with the extract branch to obtain `E1`;
3. intersect the lines `S-achieved_raffinate` and `F-E1` to obtain the fixed operating point
   `P`;
4. find `R1` from the equilibrium tie-line through `E1`;
5. intersect the infinite line `R1-P` with the extract branch to obtain `E2`;
6. continue complete equilibrium and operating constructions for the fixed
   candidate count used by the shooting solve.

`R_i-P` is an infinite construction line. Accept its unique physical
intersection with the extract branch without requiring the line parameter to
be at least 1; the physical intersection may lie between `R_i` and external
`P`. Multiple materially distinct physical intersections are ambiguous and
produce a controlled error.

The stage count is an integer. `target_raffinate` is the requested design
objective and continues to define `Smin`. `achieved_raffinate` is the actual
raffinate composition from the last complete, balance-reconciled stage. The
accepted cascade reaches or passes the objective, while its penultimate
raffinate has not already reached it. No target clamping or fractional stage
is allowed.

Each immutable stage record contains:

- stage number;
- `E_i` and `R_i` compositions;
- extract and raffinate stream flows;
- equilibrium tie-line origin and interpolation parameter;
- operating line endpoints and intersections;
- equilibrium and geometric residuals;
- component-balance residuals;
- final-stage indicator.

After geometric stepping establishes all stage compositions, stream flows are
reconstructed from the complete countercurrent stage balances, using
`R_0 = F` and `E_(N+1) = S` as boundaries. All flows must be finite and
nonnegative, and every global, stage, and component balance is validated.

The solver stops with a controlled error on:

- no physical intersection;
- an ambiguous tie-line or binodal root;
- loss of progress toward the objective;
- a repeated point or detected cycle;
- a nonphysical stream flow;
- a failed material-balance residual;
- exceeding the centralized maximum-stage safeguard.

## Immutable Results

`TernaryEquilibriumSystem` stores:

- component names and A/B/C display order;
- one-to-one role map;
- normalized raw and ordered experimental solubility points;
- normalized ordered experimental tie-lines;
- plait point and its origin;
- binodal ordering, tie-line-to-binodal agreement, model audit, and warnings.

`SingleStageResult` stores all inputs, `M`, `E`, `R`, phase flows, provenance,
residuals, warnings, and chart projection inputs.

`HunterNashResult` stores all inputs, requested `target_raffinate`, audited
`Smin` candidates, controlling `Smin`, operating `S`, operational `M`, `E1`,
`P`, stage records, stage count, stream flows, residuals, warnings, and chart
projection inputs. It exposes the derived property
`achieved_raffinate = stages[-1].raffinate`; this value is not duplicated
stored state. The target remains the Smin construction endpoint. The
operational construction uses the achieved terminal raffinate. When target
and achieved compositions are exactly equal, presentation may show one
`R_N` label.

Results are immutable and reusable. UI, procedure, diagram, and PDF never
re-run a solver.

## Session State and Invalidation

State exists only while the application is open. No user data are written to
SQLite or another local store.

The module state contains:

- shared raw capture and its validated equilibrium-system snapshot;
- single-stage inputs, result, and stale flag;
- Hunter-Nash inputs, result, and stale flag;
- active mode;
- diagram visibility options;
- cached PNGs keyed by result identity and visibility configuration;
- PDF export/share state.

Editing shared data invalidates both results and all related chart caches but
does not erase capture. Editing one mode invalidates only that mode. Switching
modes preserves shared and mode-specific captures. Display-option changes
invalidate only the matching image cache.

PDF export is enabled only when the active mode has a non-stale result.

## Mobile Interface

The approved direction extends the existing `Column on paper` identity with a
ternary laboratory signature in the header. It remains a continuous mobile
workspace rather than a mandatory wizard.

```text
┌─────────────────────────────────┐
│ ←  Extracción líquido-líquido   │
│    equilibrio ternario          │
├─────────────────────────────────┤
│ Sistema ternario             ⌃  │
│ nombres + roles                 │
├─────────────────────────────────┤
│ Datos experimentales         >  │
│ curva de solubilidad            │
│ ── separador ──                 │
│ líneas de reparto + pliegue     │
├─────────────────────────────────┤
│ Una etapa | Hunter-Nash         │
├─────────────────────────────────┤
│ entradas del modo               │
│ [ Calcular modo activo ]        │
├─────────────────────────────────┤
│ Resumen | Diagrama | Tabla      │
├─────────────────────────────────┤
│ Opciones del diagrama        >  │
│ Ver procedimiento               │
│ [ Exportar PDF ]                │
└─────────────────────────────────┘
```

### Experimental tie-line cards

Each editable line is an expandable numbered card containing extract and
raffinate blocks. This replaces a six-field horizontal table and avoids mobile
horizontal scrolling while retaining table semantics.

### Solubility-point rows

The solubility editor is shown before the tie-line cards. It uses compact
numbered rows with three equal-width percentage fields. A and B are editable,
C is calculated, and the add action is labeled `Añadir punto`. The editor
maintains a minimum of three rows without horizontal scrolling.

A divider and the heading `Líneas de reparto` begin the second dataset. Its
helper copy says `Pares Extracto ↔ Refinado en equilibrio`, so a student can
identify the role of each dataset without depending on iconography or color.

### Result views

Single-stage summary emphasizes `M`, extract flow, raffinate flow, and their
compositions. Its table contains stream composition, flow, and balance audit.

Hunter-Nash summary emphasizes `Smin`, operating `S`, integer stage count,
`M`, `E1`, and `P`, and distinguishes requested target from achieved final
raffinate. Its table contains every stage record and stream flow. If target
and achieved compositions are exactly equal, they may share one `R_N` label.

### Diagram visibility

`Opciones del diagrama` groups independent switches for:

- grid, hidden by default;
- experimental points, hidden by default;
- experimental tie-lines, hidden by default;
- labels, visible by default;
- Hunter-Nash stepping, visible by default when a valid Hunter-Nash result
  exists and unavailable otherwise.

`Puntos experimentales` refers to the independent solubility-point dataset.
When `Líneas experimentales` is enabled, it shows the declared tie-line pairs
and their endpoints. The binodal curve is always visible. Changing any option
regenerates only the presentation image and cannot recalculate or modify
results.

Essential calculated points and paths for the active mode remain visible even
when experimental layers are hidden.

## Lazy Diagram Rendering and Android Performance

Calculation initially builds result and chart data only. It does not import
Matplotlib and does not render an image.

On first opening the diagram result view:

```text
valid stored result
      ↓
lazy import chart renderer
      ↓
worker thread (no SQLite access)
      ↓
Matplotlib + python-ternary PNG bytes
      ↓
cached image in Flet
```

The chart task may run in a worker because it consumes immutable in-memory
data and does not use the thread-affine SQLite connection. UI controls show a
bounded loading state and block duplicate rendering requests.

The enlarged dialog wraps the rendered image in Flet `InteractiveViewer` with:

- pinch-to-zoom;
- pan;
- a labeled reset action that recreates the initial viewer transform;
- a close action.

There are no tooltips, interactive point selection, or direct chart editing.

## Diagram Contents

The single-stage diagram can show:

- triangle and component names in original A/B/C order;
- binodal curve;
- optional experimental points and tie-lines;
- `F`, `S`, `M`, `E`, and `R`;
- the feed-solvent mixing line;
- the resolved equilibrium tie-line;
- labels when enabled.

The Hunter-Nash diagram can show:

- all common equilibrium layers;
- `F`, `S`, `M`, target and achieved raffinate points, `E1`, and `P`;
- target-based minimum-solvent construction and achieved-raffinate-based
  operating constructions;
- applicable minimum-solvent construction in the academic PDF;
- every `E_i ↔ R_i` equilibrium segment;
- every `R_i-P-E_(i+1)` operating construction;
- labels and stage numbers.

The internal conjugate-curve auxiliary parallels and intersections are not
shown in the normal mobile chart. Their numerical outcome and provenance are
auditable in the procedure.

## Procedure

The procedure is generated from stored results in Markdown and LaTeX.

Shared sections explain:

1. A/B/C component names and normalized roles;
2. mass-percentage normalization;
3. experimental solubility-point ordering and binodal construction;
4. experimental tie-line ordering and endpoint-to-binodal validation;
5. parametric tie-line model;
6. explicit or estimated plait point;
7. interpolation/extrapolation provenance and warnings.

Single-stage sections explain:

1. global mixing balance and `M`;
2. equilibrium tie-line selection;
3. lever rule;
4. extract and raffinate flows/compositions;
5. global and component residuals.

Hunter-Nash sections explain:

1. location of the requested `target_raffinate` and the distinct
   `achieved_raffinate` from the last complete stage;
2. every physical `Smin` candidate and the controlling bound;
3. operating solvent mode and value;
4. target-based `Smin` geometry and achieved-raffinate-based operational
   `M`, `E1`, and fixed operating point `P`;
5. every complete stage and tie-line provenance;
6. countercurrent stream-flow balances;
7. integer stopping convention and residuals.

## PDF Export and Native Sharing

There is no Excel export in Phase 5.

The PDF exporter receives the active valid result and always creates a
complete academic representation independent of the current visibility
switches. It includes:

- shared system, roles, and separate solubility-point and tie-line tables;
- explicit/estimated plait-point identification;
- inputs of the active mode;
- principal results and warnings;
- distinct Hunter-Nash target and achieved-raffinate values (or a single
  `R_N` when exactly equal), with objective-based Smin geometry and
  achieved-raffinate-based operational geometry;
- stream/stage tables as applicable;
- full procedure;
- a high-resolution ternary diagram with the relevant academic construction.

The PDF never combines single-stage and Hunter-Nash results automatically.
The active mode determines the document even when the other mode also has a
valid result.

Export follows the existing native flow:

```text
PDF bytes + filename
      ↓
ShareFile.from_bytes(...)
      ↓
Share.share_files(...)
      ↓
native share sheet or controlled save fallback
```

PDF rendering may generate its own canonical plot image from the stored result
but may not re-run equilibrium or either solver.

## Error Handling

Expected errors are specific and user-facing:

- invalid, incomplete, negative, or over-100 composition;
- fewer than three complete or physically covering solubility points;
- duplicate, ambiguous, or self-intersecting solubility-point order;
- duplicated/missing component role;
- fewer than three complete tie-lines;
- tie-line endpoint inconsistent with its declared binodal branch;
- inconsistent declared extract/raffinate endpoint;
- ambiguous automatic tie-line order;
- self-intersecting or nonphysical binodal data;
- unavailable or unreliable required plait point;
- interpolation/extrapolation outside the physical simplex;
- no or multiple physical tie-line solutions;
- single-stage mixing point outside the two-phase region;
- unreachable or ambiguous `R_N`;
- no physical `Smin` candidate;
- operating `S <= Smin`;
- failed intersection or material balance;
- stalled/cyclic Hunter-Nash stepping;
- shooting search with no self-consistent cascade or exhausted global
  candidate budget;
- maximum-stage safeguard;
- chart rendering failure;
- PDF generation/share failure.

Expected errors do not show tracebacks and do not enable stale exports.

## Test Strategy

### Models, validation, and geometry

- mass-percentage conversion and unity sums;
- nonnumeric, negative, and over-100 values;
- one-to-one role assignment and reversible A/B/C mapping;
- ternary/Cartesian round trips;
- line and branch intersections;
- lever-rule fractions and tolerances;
- three-point solubility minimum, duplicate points, and physical branch
  coverage;
- three-row tie-line minimum and invalid endpoint pairs.

### Equilibrium service

- arbitrary solubility-point order gives the same ordered binodal;
- ambiguous, duplicate, branching, or self-intersecting solubility-point paths
  are rejected;
- binodal PCHIP reproduces experimental solubility points;
- tie-line endpoints are validated against, but not appended to, the binodal;
- arbitrary input order gives the same ordered dataset;
- reversed order gives the same result;
- ambiguous or branching order is rejected;
- parametric correspondence reproduces experimental tie-lines within the
  centralized geometry tolerance;
- dense branch samples remain in the simplex;
- explicit plait point is retained;
- estimated plait point records its origin and residual;
- unreliable required plait continuation fails specifically;
- experimental, interpolated, and extrapolated origins;
- controlled extrapolation stops at physical boundaries;
- unique, multiple, tangential, endpoint, and absent roots;
- segment and infinite-line query semantics.

### Single-stage solver

- mixing composition and total flow;
- phase split and lever-rule flows;
- global and component balances;
- configurable non-pure solvent composition;
- point outside the two-phase region;
- ambiguous or extrapolated equilibrium line;
- academic part-2 example with `INTERPOLATED` tie-line provenance; record the
  published graphical reading/extrapolation discrepancy rather than
  requiring extrapolated provenance.

### Hunter-Nash solver

- `R_N` location by solute target;
- unreachable and multiple `R_N` intersections;
- physical and rejected `Smin` candidates;
- greatest applicable minimum controls when candidates differ;
- direct solvent below, equal to, and above `Smin`;
- multiple below, equal to, and above one;
- `M`, `E1`, and `P` geometry;
- equilibrium and operating-point stepping;
- target defines `Smin`, while the full-stage achieved raffinate is distinct
  where required;
- adaptive shooting/fixed-point reconciliation for integer counts with fixed
  `F` and operating `S`;
- first self-consistent cascade reaches/passes target and its penultimate
  stage has not already done so;
- global 64-candidate shooting budget, controlled termination, and no-solution
  behavior;
- unique physical extract-branch intersection on the infinite `R_i-P` line
  without a `parameter >= 1` restriction; distinct multiple intersections are
  rejected as ambiguous;
- no fractional stage or target clamping;
- stage-flow reconstruction and every component balance;
- extrapolated-stage provenance;
- stall, cycle, and maximum-stage errors;
- independent-binodal and tie-line-correspondence Part 3 regression preserves
  the verified result: `Smin ≈ 462.008086 kg/h`,
  `S ≈ 693.012130 kg/h`, 4 complete stages, target solute fraction `0.10`,
  and achieved raffinate solute fraction `≈ 0.083883819`;
- preserve the material's graphical readings near `Smin ≈ 233 kg/h`,
  `S ≈ 350 kg/h`, and 5 stages as an audited discrepancy, never as normative
  solver expectations.

### Presentation and performance

- separate solubility and tie-line sections remain visually identifiable on
  mobile and are separated by a labeled divider;
- three initial solubility rows, dynamic add, and minimum delete behavior;
- three initial tie-line cards, dynamic add, and minimum delete behavior;
- `on_change` updates C and inline errors safely;
- common edits stale both results without clearing capture;
- mode edits stale only their result;
- switching modes preserves both input sets;
- visual options invalidate only image cache;
- binodal is always visible;
- stepping switch requires a valid Hunter-Nash result;
- export availability follows the active mode result;
- `InteractiveViewer` dialog closes, pans/scales, and resets;
- home/application startup does not import `matplotlib`, `ternary`, or the
  Phase 5 chart renderer;
- calculation does not render a chart;
- first diagram request renders once and subsequent identical requests use
  cache;
- rendering failure restores UI state.

### PDF and integration

- only the active mode appears in the PDF;
- common data always appear, with separate solubility and tie-line tables;
- academic diagram ignores temporary visibility switches;
- stage/stream tables, provenance, warnings, and procedure are present;
- invalid or stale active mode cannot export;
- native share and save fallback use correct PDF MIME/name/bytes;
- `pyproject.toml` pins Matplotlib and contains Android extraction config;
- complete existing test suite remains green;
- web smoke test and Android-oriented lazy-import checks.

## Acceptance Criteria

Phase 5 is complete when:

1. separate solubility and tie-line experimental data can be entered safely in
   mass percentages without confusing their roles;
2. arbitrary solubility-point and tie-line row order is normalized or rejected
   as ambiguous;
3. the binodal is sourced only from the solubility points, while tie-line
   endpoints are validated against it without silent duplication;
4. both visible modes use the same validated equilibrium service;
5. single-stage results satisfy total and component balances;
6. Hunter-Nash calculates audited `Smin`, requires `S > Smin`, and stores
   every complete theoretical stage;
7. all interpolation and extrapolation provenance is retained;
8. the mobile UI preserves shared capture and invalidates results correctly;
9. the ternary diagram supports enlarge, pinch zoom, pan, and reset without
   solver recalculation;
10. Matplotlib and `python-ternary` are absent from the application startup
   import path;
11. Android packaging extracts Matplotlib explicitly;
12. PDF exports only the current valid mode with a complete academic diagram;
13. no Excel export or user-data persistence is introduced;
14. academic regressions are consistent within justified graphical-data
   tolerances;
15. the full suite, compile check, dependency lock check, and web smoke test
   pass;
16. commits remain atomic and the final worktree is clean.
