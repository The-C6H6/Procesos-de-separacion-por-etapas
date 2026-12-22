# Hunter–Nash Academic Correction Implementation Plan

> **For agentic workers:** Use superpowers:subagent-driven-development. One writer per worktree; independent read-only review after each numerical block.

**Goal:** Correct the academic data, physical limits and explanatory construction without regressing Single Stage.
**Architecture:** Shared measured equilibrium remains authoritative. Discover and audit feed and internal pinch constraints before resolving operating solvent. Preserve the target-based construction separately from the balanced integer-stage cascade. Consumers render stored results only.
**Tech Stack:** Existing Python, SciPy, Flet, Matplotlib/python-ternary and fpdf2; no new dependencies.
**Spec:** User's comprehensive correction request (`49ac8ca2-8be4-406e-a643-3d348d4d0c27/Texto pegado.txt`), `agents/Hunter_Nash/Hunter_Nash.md`, and the existing Phase 5 design. This is a continuation, not a restart of Phase 5.

## Global Constraints

- Preserve existing uncommitted work; no final commit or publication before review.
- No changes to unrelated modules, SQLite, or dependencies.
- Write the reproducing test before each production correction.
- Do not encode academic outputs in production or disable numerical checks to pass tests.
- Keep common equilibrium, configurable roles, lazy plotting imports and Android compatibility.
- Distinguish measured data, inferred missing coordinates and extrapolated correspondence.
- A finite scan is not a proof of exhaustive root discovery; unresolved geometry must remain explicit.

## Evidence already established

The Part 3 PDF page 2 contains twelve solubility points and a separate table
of three equilibrium pairs: extract solute fractions `(0.56, 0.40, 0.18)`
paired with raffinate fractions `(0.44, 0.29, 0.12)`. The historical fixture
incorrectly paired the six binodal rows and added a fictitious measured
plait point. The missing B/C coordinates of the three pairs must be clearly
identified as inferred from the measured curve, not published measurements.

For the corrected measured curve and paired correspondence, independent
diagnostics found a feed-pinch candidate `216.98288377299 kg/h` and a larger
internal candidate `234.27492678670 kg/h` at family parameter
`0.87733555471`. These are test diagnostics, not production constants.
The internal construction has positive exit flows `(682.33246696,
551.94245983)` and pinch flows `(606.32281352, 923.99034656)` kg/h; independent
component residuals are below `3e-13 kg/h`.

Direct solvent `350 kg/h` gives five stages in the corrected model. Using
`1.5` times only the feed-pinch candidate instead produces a different
operating problem; do not force its count to match the slides.

## Review Focus

- Measured correspondence extension with unreliable plait: physical maps,
  monotonicity, finite bounds, provenance and unchanged explicit-plait route.
- Internal pinch larger than feed pinch; multiple stationary candidates,
  poles, branch changes and physically rejected candidates.
- First raffinate may have a larger solute fraction than a feed that is not
  on the raffinate branch; enforce balances, not an unsupported first-step rule.
- Target construction and balanced complete-stage construction must not be
  mixed in one diagram or reported as identical.
- External operating points, actual interpolated binodal, readable diagrams
  and PDF artifacts built from real solver results.

## Task 1: Close measured-correspondence continuation

Files: `domain/equilibrium.py`, `tests/.../domain/test_measured_branch_continuation.py`,
two affected expectations in `test_equilibrium.py` (all under Hunter–Nash).

- [x] Reproduce absence of a feed-pinch candidate using twelve nodes, three actual pairs and no explicit plait.
- [x] Permit bounded monotonic correspondence while both mapped coordinates stay inside measured branches; cache validation.
- [x] Run new tests, existing Single Stage tests and affected equilibrium tests.
- [x] Complete independent review; preserve the explicit/reliable-plait route.

Reviewed on 2026-10-18 after two fix rounds. Fourteen focused tests pass;
bounding-box pruning reduces measured first-boundary cost without changing
its value. Adaptive polygon checks remain numerical evidence, not a continuous
certificate; exhausted validation budgets raise `ConvergenceError`.

## Task 2: Discover internal minimum-solvent constraints

Files: new `domain/pinch_envelope.py`, `domain/minimum_solvent.py`,
`domain/models.py`, narrowly scoped equilibrium query helpers if needed,
`tests/.../domain/test_pinch_envelope.py` and common test fixtures.

Interfaces: retain `calculate_minimum_solvent(model, inputs, target_raffinate)`;
produce audited candidates with kind, pinch pair and operating point in
addition to existing limiting exit-extract, mixture and flow fields.

Implement this block in two reviewed substeps. Task 2a exposes local polynomial
spans of the existing PCHIP compositions through the equilibrium model, using
new `domain/polynomial_geometry.py` and `test_polynomial_geometry.py`. It must
not change the interpolants or solver outputs. Split at correspondence knots,
all binodal-knot preimages and continuation joins; retain both measured and
explicit-plait routes. Task 2b consumes those spans for candidate isolation and
physical classification. This avoids treating a finite sample scan as proof
that all internal stationary constraints were discovered.

Task 2a is reviewed and verified: 36 polynomial, measured-continuation and
Single Stage tests pass. Cubic knot preimages use monotonic intervals and
brentq, with an explicit roundoff policy for multiple roots. This does not
claim isolation of the higher-degree envelope events or completion of Smin.
Implement Task 2b first as paired polynomial/envelope algebra, then event
isolation and physical selection; review the algebra before wiring the selector.

- [ ] Add a real corrected-data regression which rejects selecting the smaller feed-only candidate, and run it red.
- [ ] For a paired family `E(t),R(t)`, construct `P(t)=(E-R) intersect (S-RN)`, find physical `E1=(F-P) intersect extract`, and `M=(E1-RN) intersect (F-S)`.
- [ ] Discover all relevant extrema and interval boundaries within supported equilibrium data. Split at interpolation knots, poles, tangencies and changes of physical branch; do not optimize one interval under an assumed unimodality.
- [ ] Validate positive overall and pinch flows by component balances, physical compositions, relevant section and unique branch selection. Keep rejection metadata.
- [ ] Select the greatest applicable constraint; do not treat a missing feed root as proof that no other candidate exists.
- [ ] Test internal/feed control, multiple extrema, nonphysical/pole candidates, role permutations, and no supported solution. Run focused domain tests and review.

Numerical guidance: `v=RN-S`, `w=R-E`, `N=cross(E-S,w)`,
`D=cross(v,w)`, `P=S+(N/D)v`. The residual `N'D-ND'` detects stationary
operating points without nested exit-branch solves. It is not by itself
an exhaustive test for extrema of required solvent: also check the full
flow derivative and geometric events. Validate the original residual and
positive flows after root refinement. No arbitrary solvent maximum.

## Task 3: Validate the first stage and reconcile the integer cascade

Files: `domain/hunter_nash.py`, `tests/.../domain/test_hunter_nash.py`,
`tests/.../domain/test_design_construction.py`.

- [x] Reproduce a physically balanced near-minimum case whose first raffinate solute fraction exceeds the feed fraction.
- [x] Separate the feed-to-first-equilibrium transition from progression between equilibrium stages; retain cycles, convergence limits and all flow checks.
- [x] Preserve immutable target-based `HunterNashDesignConstruction` and balanced operating results with explicit provenance/warnings.
- [x] Replace the test which disables balance tolerances with an actual exact-target/direct-solvent case.
- [ ] Test insufficient solvent below the controlling pinch, a valid above-minimum cascade, target crossing, and unchanged integer count conventions.

## Task 4: Correct academic fixtures and pin independently checked results

Files: `tests/features/hunter_nash/conftest.py`, application academic
regressions and only affected domain fixtures; persistent numeric report.

- [ ] Separate twelve measured solubility points from three measured solute pairings; remove unsupported measured plait from the academic fixture.
- [ ] Document how missing coordinates are inferred; do not use solver outputs to manufacture independent reference data.
- [ ] Independently verify M, target E1/P collinearity, conjugate pairs, every stage balance, positive flows and target crossing.
- [ ] Pin the validated operating case and document differences from graphical readings; preserve Part 2 Single Stage anchors.

## Task 5: Stored curve and explanatory diagram layers

### Reprioritized visual delivery (user request 2026-10-25)

Proceed with Tasks 5-6 before pending physical-selector integration. Preserve
all approved numerical changes. Current feed-only minimum is an academic
candidate, never a certified physical controlling minimum in figures/reports.
Use direct solvent 350 kg/h with the corrected Part 3 input fixture for the
artifact regression, not 1.5 times an invented minimum.

- [ ] V1: store immutable actual branch samples and feed-pinch tie provenance;
  metadata only in models/equilibrium/minimum_solvent, with red-green tests.
- [ ] V2: project separate equilibrium, feed-candidate, target-construction and
  balanced-final layers; adapt chart bounds for external P, styles, legends,
  arrow sequence and collision-aware labels. Add a view choice without solving.
- [ ] V3: PDF consumes those snapshots and stored real balances in pedagogical
  order, with distinct figures and tabular stage/column audits. Preserve Single
  Stage and show pending Smin status explicitly in procedure and PDF.
- [ ] V4: generate real corrected Part 3 PDF, render all pages with available
  Windows.Data.Pdf, inspect images, independent review, focused/full regressions.

Visual direction retains existing teal extract / amber raffinate branch colors,
purple equilibrium pairs, muted dashed auxiliary extensions and dark operating
lines. White report pages and existing Helvetica type keep numerical tables
readable. Each figure has one explanatory purpose; target E1/P are never
combined with balanced-final stage records. No new font/library dependency.

Review cases: unreliable plait omitted; missing legacy snapshots explicitly
handled; exterior P included without distorting equilateral geometry; labels
at coincident RN/final stage consolidated; large stage tables paginate without
losing units/headings. Rendering must be visually inspected, not only parsed.

Files: relevant Hunter–Nash model/preparation result, `presentation/chart_data.py`,
`chart_renderer.py`, `state.py`, `view.py`, `procedure.py`, and their tests.

- [ ] Store sampling of the actual equilibrium curve during preparation rather than reconstructing a curve from plotted straight chords.
- [ ] Add independently controlled minimum-solvent, target construction, operating-point, progressive-stage and final-result layers, preserving existing data/tie/grid controls.
- [ ] Never mix target-based P with the balanced cascade. Label which construction is displayed.
- [ ] Show external P, equilateral proportions, stage order/arrows and non-overlapping labels; inspect rendered images at mobile size.
- [ ] Verify visual options do not execute the solver and Single Stage behavior is unchanged.

## Task 6: PDF and final regression

Files: `infrastructure/pdf_exporter.py`, its tests, procedure tests and `NOTES.md`.

- [ ] Replace inconsistent artifact-generating synthetic results with a genuine solver result.
- [ ] Export only the active valid mode, with separate readable academic constructions and consistent balanced tables.
- [ ] Inspect rendered PDF pages, not only file signatures or extracted text.
- [ ] Run focused consumers, then the full suite once, compileall, lock and whitespace checks.
- [ ] Record verified numbers, source provenance, limitations and remaining work in NOTES/report; present review before any final commit.
