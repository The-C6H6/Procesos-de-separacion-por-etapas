# Task 4 report — mobile solubility-point editor

## Red evidence

The required initial command stopped during test collection because `SolubilityPointEditor` did not yet exist in `composition_controls.py`; the import error confirmed the new behavior was absent.

## UI and capture

Added a separate editor with three initial numbered rows, compact equal-width A/B/C percentage fields, a read-only live C complement, inline validation, duplicate detection, add/delete controls, renumbering, and a three-row delete guard. Valid captured values are normalized to ternary fractions. Duplicate rows within `COORDINATE_TOL` are both reported and excluded.

The experimental-data section now separates “Curva de Solubilidad” and “Líneas de reparto” with headings, helper copy, spacing, and a labeled divider. The curve heading uses the existing cyan accent; tie-line cards retain their existing styling and behavior.

`_common_inputs()` now supplies `solubility_points` independently from tie-line capture and reports insufficient valid points through the existing controlled error path. Both editors, component names, role selections, and plait-point values enter the shared signature. Solubility edits/adds/deletes call shared invalidation, staling both mode results and diagram/PDF caches while preserving editor contents. Diagram-only options remain outside the signature.

## Files

- `composition_controls.py`: shared percentage-complement parsing and new solubility editor.
- `view.py`: editor composition, independent common capture, validation, and shared signature.
- `test_composition_controls.py`: editor structure, validation, duplicate handling, mutations, and tie-line regressions.
- `test_view.py`: independent capture, minimum valid points, mode preservation, invalidation, and layout.
- `test_chart_data.py` and `test_procedure.py`: role-preserving fixture relabeling for non-default component roles.

## Verification

- Required red command: failed at collection with the expected missing `SolubilityPointEditor` import.
- Required final targeted command: **65 passed**.
- All Hunter–Nash presentation tests: **99 passed**. The chart-data and procedure fixture helpers explicitly permute component identities from `(A_old, B_old, C_old)` to `(C_old, A_old, B_old)` when selecting roles `(solute=B, solvent=C, carrier=A)`. This preserves role-associated values in solubility points, both tie-line endpoints, and optional plait points; no production domain or result expectations changed.
- `git diff --check`: passed.

## Self-review and concerns

Reviewed both invalidation paths (editing and row addition/deletion), minimum-row protection, normalized independent datasets, duplicate exclusion, and mobile row structure; no horizontal table or scroll was introduced. The regression test verifies role-preserving permutation and successful model construction. No domain, solver, chart, procedure, PDF, or dependency files were changed.
