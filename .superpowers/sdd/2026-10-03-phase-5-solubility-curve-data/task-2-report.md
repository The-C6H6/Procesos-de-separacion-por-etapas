# Task 2 Report — Solubility-point ordering

## Estado

Completada. Implementado el ordenamiento geométrico de puntos, orientación por roles y auditoría del split de ramas.

## Evidencia TDD

- RED: al ejecutar inicialmente `uv run pytest tests/features/hunter_nash/domain/test_binodal_ordering.py -q -p no:cacheprovider --basetemp=.tmp/pytest-phase5-task2`, pytest no pudo recolectar el módulo porque `domain.binodal_ordering` aún no existía (`ModuleNotFoundError`).
- GREEN: después de implementar la función, la prueba enfocada terminó con 16 aprobadas.
- La suite completa de dominio Hunter–Nash terminó con 201 aprobadas.
- Round 1, RED de orientación: `test_orientation_rejects_combined_score_when_solvent_endpoint_is_wrong` falló con `DID NOT RAISE` al usar el puntaje combinado previo.
- Round 1, RED del detector de alternativas: el test inicialmente aceptaba `single path` y fallaba indicando que el error recibido era de MST ramificado. Se cambió a tres vértices equidistantes, cuyo MST es un camino, y se exige exactamente `materially equal alternative paths`.
- Round 1, GREEN: las pruebas enfocadas terminaron con 17 aprobadas y la suite de dominio con 202 aprobadas.

## Decisiones del algoritmo

- Las composiciones se convierten con `ternary_to_cartesian`; las aristas del grafo completo se ordenan por distancia y rango de vértice canónico derivado de las composiciones. No se utiliza la posición de fila para desempatar.
- Kruskal construye un árbol de expansión mínimo. Se rechazan puntos repetidos, grados mayores que dos, grafos que no forman un único camino y aristas no seleccionadas cuyo coste es igual dentro de `ORDERING_AMBIGUITY_TOL` al máximo coste de la ruta alternativa.
- Se comprueban cruces entre segmentos no adyacentes de la ruta.
- La orientación solvente-extracto → portador-rafinado comprueba por separado que el inicio supere al final en fracción de solvente y que el final supere al inicio en fracción de portador, ambas diferencias sobre `ORDERING_AMBIGUITY_TOL`. La orientación inversa se evalúa con las mismas dos condiciones. Si ninguna o ambas resultan válidas, se eleva error controlado. La lógica no depende de que los roles correspondan a A, B o C concretos.
- Un plait point explícito selecciona el punto de muestra más cercano y rechaza empates. Sin plait explícito, se minimiza la suma de distancias de los puntos de cada lado a su familia respectiva de extremos experimentales; los mínimos empatados se rechazan.
- El punto de frontera se incluye en ambas ramas. El split debe dejar al menos un intervalo en cada rama; de lo contrario se eleva `TernaryEquilibriumError`.

## Archivos

- `src/destilacion_playstore/features/hunter_nash/domain/binodal_ordering.py`: algoritmo y construcción de `BinodalOrderingAudit`.
- `tests/features/hunter_nash/domain/test_binodal_ordering.py`: invariancia frente a permutaciones, repetidos, orientación en las seis asignaciones de roles, plait explícito y estimado, casos mínimos, branching, autointersección y órdenes empatados.
- Este reporte: evidencia, decisiones y revisión de la tarea.

## Comandos y resultados

- `uv run pytest tests/features/hunter_nash/domain/test_binodal_ordering.py -q -p no:cacheprovider --basetemp=.tmp/pytest-phase5-task2` — 16 passed.
- `uv run pytest tests/features/hunter_nash/domain -q -p no:cacheprovider --basetemp=.tmp/pytest-phase5-task2-domain` — 201 passed.
- `uv run pytest tests/features/hunter_nash/domain/test_binodal_ordering.py -q -p no:cacheprovider --basetemp=.tmp/pytest-phase5-review-focused` — 17 passed.
- `uv run pytest tests/features/hunter_nash/domain -q -p no:cacheprovider --basetemp=.tmp/pytest-phase5-task2-review-domain` — 202 passed.
- `git diff --check` — sin errores.

## Autorrevisión

- No se modificaron solver, interpolación de equilibrio, UI, exportadores, dependencias, planes ni `NOTES.md`.
- El audit conserva tanto el camino completo como índices que permiten recuperar el orden desde las filas originales; las ramas comparten la composición frontera.
- La prueba de autointersección ejercita directamente el validador geométrico. Una intersección propia es inusual en un MST euclídeo, pero la salvaguarda requerida queda activa para cualquier candidato generado.
- El criterio de split estimado interpreta cada lado como ajustado a su nube de extremos correspondiente y falla controladamente si los datos no identifican un mínimo único.

## Preocupaciones

No se encontraron fallos en las pruebas requeridas. El ordenamiento solo puede inferir un split cuando los extremos experimentales identifican una separación única; cuando la distancia queda empatada dentro de la tolerancia, informa ambigüedad en lugar de usar orden de fila.

## Commit

`feat: order ternary solubility points`

Corrección round 1: `fix: validate solubility path orientation`
