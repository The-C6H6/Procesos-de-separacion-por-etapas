# Task 12 - PDF académico del modo activo

## Implementación

- Se añadió `TernaryPdfReport`, un DTO inmutable que valida que el resultado corresponda al modo indicado y proyecta de nuevo las capas académicas desde el resultado vigente. El exporter no llama solvers ni reconstruye equilibrio.
- El PDF contiene sistema y roles, tabla de líneas experimentales, origen del punto de pliegue, advertencias, entradas/resultados y procedimiento completo. Las tablas de corrientes o etapas corresponden únicamente al resultado activo.
- La proyección PDF fuerza las capas académicas aunque las opciones de pantalla estén apagadas. Hunter-Nash añade al gráfico el candidato controlador aplicable de `Smin`, usando su mezcla y extracto almacenados; no incluye candidatos rechazados.
- La construcción de `Smin` proyecta los cuatro segmentos almacenados F→Mmin, S→Mmin, Emax→Mmin y RN→Mmin con etiquetas específicas. El DTO expone el sistema compartido y una tupla inmutable de advertencias canónicas derivadas del resultado.
- Se conectó el controlador asíncrono a Flet `ShareFile.from_bytes` y `Share.share_files`, con `asyncio.to_thread`, bloqueo anti-duplicado, preservación/guardado del PDF descartado y liberación del lock en `finally`.
- El controlador conserva la pareja inicial modo/resultado a través de generación, share y guardado. Comprueba ese snapshot tras cada `await` antes de preservar o limpiar el fallback; un cambio durante share/guardado produce `ExportError` y no altera el fallback de otro resultado.
- La limpieza de fallback tras compartir con éxito ahora ocurre solo si el fallback activo pertenece al snapshot exportado. Al guardar, la limpieza exige que el snapshot siga vigente y que el fallback siga siendo el mismo objeto de bytes capturado antes del `await`.
- El PDF incluye una sección central de advertencias tomada de `report.warnings`, incluidas las advertencias canónicas sintetizadas por la proyección del gráfico, como etapas extrapoladas.
- Los imports del exporter/controlador permanecen dentro de `ApplicationShell.show_hunter_nash`; no se pasa SQLite al módulo.
- No se agregó exportación Excel ni se instalaron dependencias.

## TDD y verificaciones

- Red de corrección: las nuevas regresiones produjeron cuatro fallos esperados para los segmentos Smin, el contrato DTO y los cambios de modo durante ambas ramas de share; una prueba separada reprodujo la limpieza incorrecta del fallback durante guardado.
- Green final: `uv run pytest tests/features/hunter_nash/infrastructure/test_pdf_exporter.py tests/features/hunter_nash/presentation/test_export_controller.py tests/features/hunter_nash/presentation/test_view.py tests/presentation/test_app.py -q -p no:cacheprovider --basetemp (Join-Path $env:TEMP ('phase5-task12-fix-'+guid))` -> **34 passed**. El basetemp se ubicó bajo `%TEMP%` y tuvo nombre único.
- Ronda de corrección 2 red: tres regresiones fallaron por limpieza del fallback de otro modo, borrado de un fallback que sustituyó al original durante guardado, y omisión de una advertencia extrapolada en los bytes PDF.
- Ronda de corrección 2 green: el mismo focused -> **37 passed** con un nuevo basetemp único bajo `%TEMP%`.
- Se generaron PDFs temporales para ambos modos y se extrajo/revisó su texto desde los streams de texto PDF sin comprimir. Las pruebas verifican los encabezados, tablas, modo activo y ausencia de tablas del otro modo.
- Se generaron diagramas PNG canónicos de 1620 x 1620 px para ambas modalidades y se inspeccionaron visualmente. El diagrama de una etapa quedó legible; Hunter-Nash muestra `F`, `S`, `M`, `R_N`, `E1`, `P`, escalonamiento y construcción `Smin`.
- `pdftoppm`/`pdftotext` y paquetes Python de extracción PDF no están instalados. No se instalaron: por ello no se pudo renderizar visualmente la página PDF completa ni validar saltos/maquetación de páginas mediante Poppler. Sí se comprobaron firma PDF, texto del contenido, PNG embebible y render visual separado del gráfico.
- No se limpiaron directorios temporales anteriores ni se incluyó `tmp/` en el índice. Los nuevos artefactos de focused quedaron bajo `%TEMP%`.
- `git diff --check` se repetirá antes del commit.

## Archivos

- `src/destilacion_playstore/features/hunter_nash/infrastructure/__init__.py`
- `src/destilacion_playstore/features/hunter_nash/infrastructure/pdf_exporter.py`
- `src/destilacion_playstore/features/hunter_nash/presentation/export_controller.py`
- `src/destilacion_playstore/features/hunter_nash/presentation/view.py`
- `src/destilacion_playstore/presentation/app.py`
- `tests/features/hunter_nash/infrastructure/__init__.py`
- `tests/features/hunter_nash/infrastructure/test_pdf_exporter.py`
- `tests/features/hunter_nash/presentation/test_export_controller.py`
- `.superpowers/sdd/2026-10-01-phase-5-hunter-nash-plans/task-12-report.md`

Commit: `feat: export active liquid extraction result`.
