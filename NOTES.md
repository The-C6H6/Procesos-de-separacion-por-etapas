# Project decisions

- The project uses `src/data/propiedades.db` as the only source of physical
  and thermodynamic properties. Production access must use SQLite read-only
  mode, `PRAGMA query_only = ON`, and a path resolved from `__file__`.
- Historical repositories are behavioral references only:
  `The-C6H6/FUG-Destilacion` and
  `The-C6H6/temperaturas-de-burbuja-y-rocio`.
- Solvers return structured numeric results and must not depend on Flet
  controls. Procedures, charts, PDF, and Excel consume existing results.
- Project Antoine convention is
  `ln(Psat [kPa]) = A - B / (T [°C] + C)`.
- PDF generation uses `fpdf2`; PyPDF2 is not the report generator.
- FUG uses explicit light-key and heavy-key selection. The historical
  threshold-based key detection is not contractual behavior.
- Root solving should prefer bracketed `scipy.optimize.brentq` inside the
  intersection of Antoine validity ranges. The physical equations and
  regression results remain invariant.
- The verified development MCP server is `sqlite_propiedades` at
  `http://127.0.0.1:8765/mcp`. It exposes read-only schema, component,
  Antoine, thermophysical, Van Laar, capability, and SELECT tools.
- Phase 0 decisions and regression anchors are documented in
  `docs/superpowers/specs/2026-09-21-phase-0-foundation-design.md`.
- Phase 1 data access exposes injected-connection repositories for components,
  Antoine, thermophysical properties, Van Laar pairs, and pair capabilities.
- Repository identifiers accept component ID, slug, Spanish name, or English
  name. Missing components and missing property sets use distinct exceptions.
- Phase 2 covers the complete ideal-equilibrium module: catalog, Flet UI,
  charts, procedure, PDF, formula-driven Excel, and native file sharing.
- Phase 2 uses a feature-first layered architecture and the approved visual
  direction "Column on paper": dark process headers over light work surfaces.
- The Phase 2 ideal-equilibrium solver intentionally uses stored Antoine
  constants beyond their recorded temperature ranges, including above 104 °C,
  when needed to preserve complete pure-component endpoints. This exception
  does not automatically apply to other calculation modules.
- Excel exports must contain cell formulas and two native smoothed scatter
  charts with markers.
- Ideal-equilibrium charts use a stable 1.45:1 aspect ratio, explicit axis
  labels, and responsive width limits. PDF charts are drawn as vectors from
  the structured result so the full domain always remains on one A4 page.
- Ideal-equilibrium users select Component 1 and Component 2. The use case
  assigns A to the lower stored normal boiling point and B to the higher one;
  equal values preserve selection order.
- The ideal feature exposes `CalculateIdealEquilibrium`, immutable result
  models, Flet-independent procedure/chart data builders, and byte exporters.
- Flet 1.0.0 uses `ShareFile.from_bytes()` with `Share.share_files()` for the
  immediate native share flow.
- The application shell owns one read-only SQLite connection for its lifetime
  and closes it from the page disconnect callback.
- Phase 3 covers complete binary nonideal equilibrium with Van Laar and full
  parity with the ideal module. Its approved design is documented in
  `docs/superpowers/specs/2026-09-23-phase-3-nonideal-module-design.md`.
- Phase 3 uses dependent component selectors derived from ready Van Laar pairs.
  The use case assigns A/B by normal boiling point and requests the interaction
  parameters in that order so the repository can orient `A12/A21` in memory.
- Nonideal interior temperatures use `brentq` inside a dynamically expanded
  numerical bracket derived from Antoine singularities and pure boiling
  temperatures. Declared Antoine validity ranges remain metadata and never
  block the calculation; a missing physical root still stops the full result.
- The Phase 3 Excel export is hybrid: `brentq` temperatures are stored numeric
  results, direct calculations remain Excel formulas, and both charts are
  native smoothed scatter charts with markers.
- Phase 3 is implemented under `features/nonideal` with pure Van Laar/domain
  calculations, an application use case, dependent Flet selectors, reusable
  chart/procedure projections, vector PDF, hybrid Excel, and native sharing.
- The nonideal catalog derives both selector lists from `list_ready_pairs()`;
  changing Component 1 clears an incompatible Component 2 and stales any
  previous result.
- A nonideal calculation returns all eleven compositions or raises a controlled
  root/convergence error. Presentation and both exporters consume that result.
- Nonideal T-x-y charts sort independent plotting copies: liquid points by
  `x_A` and vapor points by `y_A`. Flet and PDF sort in memory; Excel uses
  hidden, formula-based helper ranges. The structured result and visible table
  order remain unchanged.
- Nonideal 1-propanol--water and 2-propanol--water use 101 compositions from
  `x_A=0.00` through `1.00`. Their Flet charts disable curved lines; Flet and
  PDF tables show only tenths, while PDF charts and Excel retain all 101
  points. Excel's T-x-y chart includes hidden helper ranges by setting
  `visible_cells_only` to false.
- Phase 4 covers a complete McCabe--Thiele module with selectable ideal or
  nonideal equilibrium, a shared geometric solver, auditable stage records,
  mobile UI, vector PDF, hybrid native Excel, and native sharing. Its approved
  design is documented in
  `docs/superpowers/specs/2026-09-26-phase-4-mccabe-thiele-design.md`.
- McCabe--Thiele uses thin adapters over the existing equilibrium modules. The
  selected backend must remain consistent for equilibrium curves, bubble/dew
  temperatures, feed flash, minimum reflux, and stage stepping.
- The approved McCabe mobile layout uses three input-only expansion sections,
  one global calculation button, tabs `Resumen | McCabe | T-x-y | Tabla`, and
  an enlarged McCabe chart. The Table tab contains both equilibrium data and
  a complete auditable record for every stage.
- Phase 4 Excel follows the Phase 3 hybrid rule: root, flash, and stage outputs
  are numeric; direct algebra uses formulas; McCabe and T-x-y are native
  scatter charts. PDF renders both charts as vectors.
- McCabe calculation feedback uses a Flet 1.0 synchronous generator event
  handler: its first `yield` flushes the loading state before the existing
  solver runs. Do not move the injected use case through `asyncio.to_thread()`;
  its read-only SQLite connection is thread-affine. The handler locks inputs
  and duplicate execution, then restores all UI state in `finally`.
- McCabe feed results retain an immutable thermodynamic audit with the weighted
  heat capacities, latent heat, and two-phase enthalpy intermediates used by
  the solver. The procedure builder formats this stored audit and the existing
  reflux, operating-flow, line, and stage results without recalculating them.
- McCabe--Thiele stores minimum reflux, operating reflux, and operating
  internal flows as separate immutable results. Presentation and exporters
  consume the stored effective values and never select `Rmin` independently.
- Minimum-reflux discovery audits feed pinches and tangencies over the full
  composition domain. Candidates progress explicitly from discovered to
  applicable or rejected and retain rejection reasons for numerical audit.
- Effective McCabe `Rmin` is the greatest physically applicable geometric,
  internal-flow, or global operating-geometry boundary. Global feasibility is
  searched in bounded `u = R / (R + 1)` space, with total reflux represented
  by `u = 1`; no arbitrary maximum reflux is used.
- The solver calculates feed quality once and passes `q` explicitly into the
  minimum-reflux calculation. It validates azeotropic barriers before `Rmin`,
  including nontrivial roots at product compositions while ignoring only the
  trivial pure-component equalities at global zero and one.
- Operating flows `L`, `V`, `L_bar`, and `V_bar` are stored in the McCabe
  result and the Summary tab displays those operating-reflux values in four
  cards between the D/W cards and the operating-line equations.
- McCabe feed-line presentation is labeled `LA` and is drawn only between the
  feed point on the diagonal `(zF, zF)` and the common LA--LOZE--LOZA
  intersection. The summary renders LOZE, LOZA, and LA equations in Markdown;
  stage-section labels are translated only for user-facing UI/PDF/Excel data.
- Phase 4 supports direct reflux and multiples of `Rmin`. Its shared
  equilibrium-adapter boundary keeps the selected ideal/nonideal model
  consistent through feed condition, minimum reflux, plots, and stepping.
- Every McCabe stage stores its horizontal/vertical construction inputs,
  operating section, residual, feed-stage marker, final-stage marker, and
  reboiler convention so UI, tables, PDF, and Excel remain auditable.
- McCabe results remain below the three collapsible input sections in tabs
  `Resumen | McCabe | T-x-y | Tabla`; the McCabe plot has a larger dialog that
  reuses current chart data without recalculation.
- Phase 4 regression verification uses `uv run pytest -q`, Python compileall,
  `uv lock --check`, and a web smoke run on the Flet development entry point.
- Phase 5 ternary component roles are configurable and map the user's chosen
  solute, extraction solvent, and carrier consistently; compositions are
  normalized internally to fractions.
- Single-stage extraction and countercurrent Hunter-Nash consume the same
  paired experimental equilibrium model. PCHIP is used within measured data;
  controlled endpoint continuation retains interpolation/extrapolation
  provenance for calculated tie-lines.
- Hunter-Nash reports the requested raffinate as the design objective and the
  last complete integer stage as the achieved raffinate. Reconstructed phase
  flows reconcile each stage and the overall column balances.
- Changes to shared ternary inputs invalidate results from both modes. Plotting
  dependencies load on demand for Android, and PDF export contains only the
  currently active valid mode. Phase 5 does not include Excel export.
- Phase 5 binodal branches are built only from the explicit solubility-point
  dataset. Tie-lines independently define extract/raffinate correspondence;
  each declared endpoint is validated and projected against its named branch.
  Both datasets are independently editable and required for a calculation.
- An unreliable estimated plait blocks a plait bridge, not continuation of
  paired correspondence while both mapped endpoints remain on measured binodal
  branches. This bounded continuation retains extrapolated provenance; geometry
  budget exhaustion is a convergence error, not proof of physical infeasibility.
- Hunter-Nash progress compares successive equilibrium raffinates starting at
  R1-to-R2. The feed is not an equilibrium raffinate: R1 may contain more solute
  than the feed because the first stage also receives countercurrent extract.
  Positive phase flows and stage/column component balances remain mandatory.
- The Part 3 reference distinguishes twelve solubility points from three measured
  solute tie pairs (E/R: .56/.44, .40/.29, .18/.12). Missing companion coordinates
  are inferred, not measured. The academic-correction plan tracks migration of
  the legacy fixture and internal-pinch Smin integration; neither is complete yet.
- The ternary equilibrium model exposes local Cartesian polynomial spans of
  the existing PCHIP compositions, split at correspondence and binodal knots.
  Plait bridges and partial closures preserve the authoritative query path.
  This is infrastructure for pinch analysis, not a completed minimum-solvent
  selector or a certificate of global feasibility. Cubic knot-preimage searches
  retain an explicit finite-precision policy for repeated roots.
- Paired polynomial envelope algebra stores N, D and N'D-ND' over the common
  extract/raffinate domain without dividing at poles. Its academic diagnostic
  reconstructs the internal candidate near 234.27493 kg/h with positive pinch
  flows; production candidate discovery and physical Smin selection are still
  pending and must not be inferred from this diagnostic alone.
- Higher-degree pinch polynomials use on-demand SymPy rational root isolation
  of represented float coefficients, with bracketed Brent refinement and
  controlled numerical errors. This does not certify the intended unrounded
  physical curve. Fixed-pinch exit audits enumerate branch intersections and
  keep overall and pinch balances separate; positive balances remain
  unclassified until reachability and complete minimum selection are checked.
- Fixed-ray pinch audits bound complete supported branch sides with rational
  Bernstein polynomials and bounded subdivision. Candidate uncertainty stays
  inside its supplied root enclosure; overlapping design boundaries and
  exhausted sign checks remain unresolved. This sufficient geometric barrier
  assessment is separate from flow validation and is not yet wired into Smin
  selection. It is evidence about represented polynomials, not a certificate
  for unrounded experimental data.
- Exit-chord event records preserve each extract polynomial span and isolate
  stationary solvent requirements, mixture-intersection poles, zero-solvent
  and infinite-solvent boundaries separately. Common roots and identically
  zero polynomials remain explicit evidence; they are not cancelled or treated
  as physical candidates. Mapping these exit events to paired-family branches
  and completing minimum-solvent classification remain pending.
- Hunter-Nash graphical projections consume stored full native binodal branch
  samples and retained feed-candidate tie lines. They distinguish equilibrium,
  provisional feed-candidate, target design construction, and balanced integer
  cascade views; target E1/P/RN must not be mixed with balanced stage flows.
- External operation point P is a Cartesian difference point, not a physical
  composition. Plot bounds include it and auxiliary rays without clamping to
  the ternary triangle. Changing the view only regenerates presentation and
  coalesces changes while an earlier render is running.
- The academic Hunter-Nash PDF uses canonical stored projections independently
  of screen visibility switches, separate solubility/tie tables, and scientific
  balance residuals with shared tolerances. Until physical selector integration,
  the feed-only solvent value is explicitly provisional, not certified Smin.
