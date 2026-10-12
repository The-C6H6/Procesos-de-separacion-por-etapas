# Task 5 — Presentación de datasets ternarios independientes

## Estado

Implementado en el worktree `phase5`, partiendo de `89e9fcb`.

## TDD

El comando rojo del brief falló primero con 4 fallos esperados: la binodal dependía de endpoints de tie-lines, los puntos experimentales no eran la curva de solubilidad y faltaban las secciones y tabla independientes.

## Mapeo de datos almacenados

- Gráfica: ramas desde `binodal_ordering_audit`; `experimental_points` conserva `inputs.solubility_points` una vez y en orden de captura; `experimental_tie_lines` conserva los pares originales. Las opciones siguen controlando las capas de forma independiente.
- Procedimiento: secciones separadas para solubilidad y tie-lines, con orden, división de ramas, origen/residuo del pliegue, continuidad almacenada, orden de pares y parámetros/residuos de proyección registrados.
- PDF: dos tablas con títulos propios; porcentajes A/B/C para cada punto crudo y Extracto/Refinado A/B/C para cada par original. El modo activo y el resto de resultados se conservan.
- Un espía de dependencias comprueba que chart/procedure/reporte no instancian el modelo ni llaman solvers.

## Verificación

- Rojo: comando focalizado del brief — `4 failed, 29 passed` (los fallos esperados).
- Focalizada final: comando del brief — `34 passed`.
- Suite de presentation e infrastructure — `110 passed`.
- Prueba de artefactos PDF de ambos modos — `1 passed`.
- `git diff --check` — limpio.

## Artefactos y revisión visual

Se generaron `.tmp/pdfs/single_stage.pdf`, `.tmp/pdfs/hunter_nash.pdf` y sus PNG de diagrama. Revisé ambos PNG: triángulo, ramas y líneas se distinguen sin recortes visibles ni problemas de glifos; Hunter–Nash conserva una mayor densidad de etiquetas. Los PDF se generaron y su texto extraíble pasó las pruebas. No fue posible rasterizar sus páginas: Poppler (`pdftoppm`/`pdftocairo`) y renderizadores PDF Python disponibles no están instalados en este entorno. Los cuatro artefactos permanecen bajo `.tmp/pdfs/`, ignorado por Git.

## Archivos

- `src/destilacion_playstore/features/hunter_nash/presentation/chart_data.py`
- `src/destilacion_playstore/features/hunter_nash/presentation/procedure.py`
- `src/destilacion_playstore/features/hunter_nash/infrastructure/pdf_exporter.py`
- `tests/features/hunter_nash/presentation/test_chart_data.py`
- `tests/features/hunter_nash/presentation/test_procedure.py`
- `tests/features/hunter_nash/infrastructure/test_pdf_exporter.py`
- `.superpowers/sdd/2026-10-03-phase-5-solubility-curve-data/task-5-report.md`

## Auto-revisión y preocupaciones

No se reconstruye equilibrio ni se recalculan proyecciones. El sistema de dominio expone proyecciones/residuos y continuidad, pero no una marca de aceptación o rechazo por fila; el procedimiento solo reporta lo que está almacenado y no inventa esa clasificación. Riesgo visual pendiente: no hubo renderer de páginas PDF para inspeccionar distribución, saltos o solapamientos dentro de las páginas.

## Commit

`refactor: present independent ternary datasets`

## Seguimiento de revisión

- Las proyecciones se etiquetan con los índices originales de `ordering_audit.source_row_indices`, alineados al orden del audit; si faltan, se resuelve la fila a partir del par original almacenado.
- Se añadieron pruebas con tie-lines invertidas: atribución de residuos a la fila fuente y aparición exacta una vez por tie-line original en la tabla PDF.
- Rojo: la nueva prueba de procedimiento falló con la etiqueta geométrica incorrecta; la prueba PDF del orden invertido pasó al verificar filas originales exactamente una vez.
- Verde focalizado: `36 passed`; presentación e infraestructura: `112 passed`.
- `git diff --check`: limpio. El renderer PDF sigue ausente, según la limitación visual previamente documentada.
