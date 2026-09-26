# Phase 4 McCabe–Thiele Design

## Objetivo

Implementar un módulo binario completo de McCabe–Thiele con paridad funcional
respecto a los módulos de equilibrio existentes. La fase incluye el solver,
selección de equilibrio ideal o no ideal, interfaz Flet, resultados auditables,
gráficas, procedimiento, PDF vectorial, Excel híbrido y el flujo nativo para
compartir archivos.

La aplicación continúa orientada a estudiantes universitarios de Ingeniería
Química Industrial, con Android como plataforma principal y web como entorno
de desarrollo y verificación.

## Alcance

La Fase 4 incluye:

1. habilitar McCabe–Thiele en el catálogo;
2. selección de equilibrio ideal o no ideal;
3. catálogos dependientes de componentes compatibles;
4. balances de materia y caracterización térmica de la alimentación;
5. flash ideal o no ideal consistente con el modelo seleccionado;
6. cálculo de `q`, q-line, pinch, `Rmin`, `Rop`, LOZE y LOZA;
7. escalonamiento de McCabe–Thiele con registros auditables;
8. resumen, tablas de equilibrio y etapas, diagramas McCabe y `T-x-y`;
9. procedimiento en Markdown y LaTeX;
10. PDF vectorial y Excel híbrido con gráficas nativas;
11. generación y uso compartido inmediato de archivos;
12. pruebas unitarias, de integración, presentación y exportación.

Quedan fuera FUG, Hunter–Nash y el módulo independiente de temperaturas de
burbuja y rocío. Sus tarjetas permanecen deshabilitadas con la etiqueta
`Próximamente`.

## Decisiones aprobadas

### Arquitectura feature-first por capas

La implementación se ubica en una feature independiente y reutiliza los
módulos ideal y no ideal mediante adaptadores finos. No se refactorizarán de
forma invasiva los solvers aprobados ni se duplicarán sus ecuaciones dentro de
McCabe–Thiele.

```text
src/destilacion_playstore/features/mccabe_thiele/
├── domain/
│   ├── models.py
│   ├── validation.py
│   ├── equilibrium.py
│   ├── feed.py
│   ├── operating_lines.py
│   └── solver.py
├── application/
│   └── calculate_mccabe_thiele.py
├── presentation/
│   ├── view.py
│   ├── state.py
│   ├── charts.py
│   ├── chart_data.py
│   ├── procedure.py
│   └── export_controller.py
└── infrastructure/
    ├── excel_exporter.py
    └── pdf_exporter.py
```

La división exacta puede ajustarse durante el plan si una responsabilidad
necesita un archivo adicional, sin modificar estas fronteras.

### Responsabilidades

- Los adaptadores de equilibrio exponen una interfaz común y delegan la
  termodinámica en los módulos ideal y no ideal existentes.
- El solver de McCabe–Thiele contiene balances, alimentación, líneas operativas
  y escalonamiento, sin importar Flet, SQLite ni exportadores.
- El caso de uso consulta los repositorios, filtra capacidades, orienta los
  componentes, selecciona el adaptador y ejecuta el solver.
- La presentación transforma un resultado ya calculado; no repite el solver.
- Los exportadores reciben el resultado, procedimiento y proyecciones
  gráficas, y devuelven bytes.
- La aplicación conserva una sola conexión SQLite de solo lectura durante su
  ciclo de vida.

## Flujo de datos

```text
entradas
   ↓
validación y propiedades SQLite
   ↓
adaptador ideal o no ideal
   ↓
curvas + temperaturas + flash
   ↓
balance + q + Rmin + Rop + LOZE + LOZA
   ↓
escalonamiento auditable
   ↓
McCabeThieleResult
   ├── UI
   ├── tablas
   ├── gráficas
   ├── procedimiento
   ├── PDF
   └── Excel
```

Cambiar entre ideal y no ideal solo sustituye el backend termodinámico. La
geometría y el algoritmo de McCabe–Thiele son comunes.

## Entradas y selección de componentes

El usuario introduce:

- modelo de equilibrio: ideal o no ideal;
- Componente 1 y Componente 2;
- presión total `P [kPa]`, inicialmente `101.325`;
- flujo de alimentación `F [kmol/h]`;
- composición `zF` y temperatura `tF [°C]`;
- composiciones `xD` y `xW`;
- reflujo directo `Rop` o múltiplo de `Rmin`.

El modo predeterminado de reflujo es `1.5 × Rmin`. Ambos modos son
excluyentes.

Los dropdowns son dependientes y se filtran dinámicamente:

- en modo ideal se muestran componentes con Antoine y propiedades
  termofísicas completas;
- en modo no ideal se muestran únicamente pares con Van Laar y propiedades
  termofísicas completas;
- cambiar el modelo o Componente 1 borra Componente 2 cuando la selección deja
  de ser compatible.

El componente A es el que tiene menor temperatura de ebullición pura a la
presión de operación. El orden visual de selección no determina A y B. Los
parámetros de Van Laar se orientan en memoria conforme a ese orden, sin
modificar SQLite.

## Interfaz común de equilibrio

McCabe–Thiele consume un contrato conceptual equivalente a:

```text
equilibrium_curve()
temperature_curve()
equilibrium_y(x)
bubble_temperature(x)
dew_temperature(y)
flash(z, T)
```

Los adaptadores reutilizan las ecuaciones, tolerancias y convenciones aprobadas
en los módulos de equilibrio. Los rangos declarados de Antoine permanecen como
metadatos y no bloquean el cálculo, de acuerdo con el comportamiento vigente de
los módulos ideal y no ideal.

## Validaciones

Antes de ejecutar se valida:

```text
F > 0
P > 0
0 <= xW < zF < xD <= 1
Componente 1 != Componente 2
```

Después de calcular `Rmin` se exige:

```text
Rop > Rmin
```

La igualdad y los límites usan las tolerancias de la especificación de Fase
0. Las desviaciones pequeñas de coma flotante pueden normalizarse; una
desviación física material genera un error controlado.

## Balance y estado térmico

El balance utiliza:

```text
D = F * (zF - xW) / (xD - xW)
W = F - D
```

Se calculan las temperaturas de burbuja y rocío de la alimentación con el
mismo modelo de equilibrio seleccionado. La alimentación se clasifica como
líquido subenfriado, líquido saturado, mezcla líquido-vapor, vapor saturado o
vapor sobrecalentado usando `TEMP_TOL_C`.

Las capacidades caloríficas y entalpías de vaporización provienen de SQLite.
Se conservan los significados de `hlf`, `Hvf` y `hf` definidos por el agente
modular. La calidad térmica se calcula mediante:

```text
q = (Hvf - hf) / (Hvf - hlf)
```

Para una alimentación bifásica, el flash ideal usa sus constantes de equilibrio
y el flash no ideal resuelve de forma acoplada fracción vaporizada,
composiciones y coeficientes de actividad Van Laar. No se usa un flash ideal en
modo no ideal.

## Líneas operativas y reflujo

La q-line se representa mediante:

```text
y = q / (q - 1) * x - zF / (q - 1)
```

Para `q ≈ 1` se trata como una línea vertical `x = zF`; no se evalúa el
denominador singular.

El pinch es la intersección física relevante entre la q-line y la curva de
equilibrio dentro del intervalo de separación. La recta que une el pinch con
`(xD, xD)` determina `Rmin`.

Para reflujo directo se usa el valor introducido. Para múltiplo se usa:

```text
Rop = k * Rmin
k > 1
```

No se continúa si `Rop <= Rmin` dentro de `REFLUX_TOL`. LOZE, la intersección
con la q-line y LOZA siguen las ecuaciones establecidas en
`agents/McCabeThiele/mccabe_thiele_v1.md`.

## Escalonamiento auditable

Cada paso horizontal invierte `equilibrium_y(x)` con `scipy.optimize.brentq`
en un intervalo físico. Cada paso vertical usa LOZE o LOZA según la posición
respecto a la intersección de alimentación.

Cada etapa se guarda como un registro inmutable con:

- número de etapa;
- sección: rectificación, transición de alimentación o agotamiento;
- punto inicial `(x_actual, y_actual)`;
- fin horizontal sobre equilibrio `(x_eq, y_actual)`;
- línea operativa usada: LOZE o LOZA;
- fin vertical `(x_eq, y_nuevo)`;
- residual `equilibrium_y(x_eq) - y_actual`;
- indicador de `feed_stage`;
- indicador de etapa final y rehervidor.

La gráfica, la tabla, el procedimiento, el PDF y Excel consumen estos mismos
registros.

El condensador total no cuenta como etapa de equilibrio ni plato. Cada paso
horizontal cuenta como etapa teórica. El rehervidor cuenta como etapa teórica,
pero no como plato físico:

```text
NPT = NET - 1
```

`feed_stage` es la primera etapa que utiliza la línea de agotamiento después
de cruzar la intersección de alimentación.

El algoritmo se detiene al alcanzar `xW`, al detectar falta de avance o al
llegar a `MAX_STAGES = 500`. También se detiene con un error específico cuando
no existe raíz física, el objetivo cruza una barrera azeotrópica o aparece un
valor no finito. No se presentan resultados parciales como válidos.

## Modelo de resultado

`McCabeThieleResult` contiene, al menos:

- entradas, modelo y componentes orientados;
- propiedades termofísicas utilizadas;
- `D`, `W`, temperaturas, estado térmico, entalpías y `q`;
- pinch, `Rmin`, `Rop`, q-line, LOZE y LOZA;
- curvas de equilibrio y `T-x-y`;
- registros auditables de las etapas;
- `NET`, `NPT` y plato de alimentación;
- advertencias numéricas controladas.

El resultado es inmutable y reutilizable. Ninguna salida vuelve a ejecutar el
solver.

## Interfaz móvil

La pantalla utiliza un laboratorio continuo, no un asistente por pasos:

```text
┌─────────────────────────────┐
│ ←  McCabe–Thiele           │
├─────────────────────────────┤
│ 1. Sistema y equilibrio  ⌃ │
│ 2. Alimentación          ⌃ │
│ 3. Productos y reflujo   ⌃ │
│                               │
│ [ Calcular McCabe–Thiele ]   │
├─────────────────────────────┤
│ Resumen | McCabe | T-x-y |   │
│ Tabla                         │
│                               │
│ contenido de resultados      │
├─────────────────────────────┤
│ ▾ Ver procedimiento         │
│ [Exportar PDF] [Excel]        │
└─────────────────────────────┘
```

Las secciones plegables solo organizan entradas; no tienen botones de cálculo
propios. Existe una sola acción después de completar las entradas. Al cambiar
una entrada, el resultado se marca como desactualizado y las exportaciones se
bloquean hasta recalcular.

### Resumen

El resumen presenta:

```text
Rmin       Rop          q
NET        NPT          Plato de alimentación
D          W
```

También muestra modelo, componentes orientados, presión, temperaturas y estado
térmico sin saturar las tarjetas principales.

### Pestaña McCabe

Un solo diagrama contiene:

- curva de equilibrio;
- diagonal `y = x`;
- q-line;
- recta de `Rmin`;
- LOZE;
- LOZA;
- pinch e intersección de alimentación;
- escalones.

El escalonamiento no se separa en otra pestaña. Los puntos muestran
coordenadas y, cuando corresponde, número y sección de etapa.

Un botón `⛶` abre el mismo diagrama en un diálogo ampliado para inspección en
pantallas pequeñas. Esta vista consume los mismos datos y no recalcula.

### Pestañas T-x-y y Tabla

`T-x-y` conserva las convenciones gráficas aprobadas para el modelo de
equilibrio seleccionado.

`Tabla` contiene dos secciones en la misma vista:

1. equilibrio: `x_A`, `y_A` y `T`;
2. etapas: todos los campos del registro auditable de escalonamiento.

La tabla admite desplazamiento horizontal.

## Procedimiento

El procedimiento plegable muestra:

1. orientación de componentes y modelo de equilibrio;
2. balance de materia;
3. temperaturas de burbuja y rocío;
4. estado térmico, entalpías y `q`;
5. q-line y pinch;
6. `Rmin` y `Rop`;
7. LOZE, intersección de alimentación y LOZA;
8. escalonamiento;
9. convención `NET`, `NPT = NET - 1` y plato de alimentación.

El constructor produce Markdown y LaTeX a partir del resultado. No imprime
todas las iteraciones cuando una tabla resumida sea más legible, pero conserva
la trazabilidad mediante los registros de etapas.

## Exportación PDF

El PDF utiliza `fpdf2` e incluye:

- entradas, modelo y componentes;
- propiedades y resultados principales;
- resumen térmico y de diseño;
- tablas de equilibrio y etapas;
- diagramas McCabe y `T-x-y` dibujados como vectores;
- procedimiento paginado.

Las gráficas se construyen desde el resultado estructurado y mantienen sus
dominios completos en la página.

## Exportación Excel

El libro sigue el enfoque híbrido aprobado en la Fase 3:

- los resultados obtenidos mediante raíces, flash y escalonamiento se guardan
  como valores numéricos;
- balances, entalpías algebraicas, `q`, `Rop`, LOZE y LOZA se expresan mediante
  fórmulas de Excel;
- incluye tablas completas de equilibrio y etapas;
- solicita recálculo automático al abrir;
- contiene gráficos de dispersión nativos para McCabe y `T-x-y`.

El gráfico McCabe usa series independientes para equilibrio, diagonal, q-line,
`Rmin`, LOZE, LOZA y escalones. Excel no recibe capturas PNG.

## Generación y uso compartido

Cada exportación sigue:

```text
generar bytes y nombre
        ↓
ShareFile.from_bytes(...)
        ↓
Share.share_files(...)
        ↓
selector nativo
```

Si compartir no está disponible, se conserva la alternativa de descarga
admitida por la plataforma.

## Manejo de errores

La UI distingue:

- entrada inválida;
- propiedad termofísica faltante;
- par incompatible;
- ausencia de raíz física;
- separación limitada por azeótropo;
- flash no convergente;
- reflujo insuficiente;
- estancamiento o límite de etapas;
- error de exportación.

Los errores esperados no muestran tracebacks al usuario ni conservan
exportaciones habilitadas para un resultado inválido.

## Estrategia de pruebas

### Dominio y aplicación

- balances y validaciones físicas;
- orientación de componentes a la presión operativa;
- adaptadores ideal y no ideal;
- temperaturas de burbuja y rocío;
- cinco estados térmicos y sus valores de `q`;
- flash ideal y no ideal;
- q-line vertical para `q ≈ 1`;
- pinch, `Rmin`, reflujo directo y múltiplo;
- LOZE, LOZA e intersecciones;
- escalonamiento, transición de alimentación, `NET`, `NPT` y rehervidor;
- estancamiento, barrera azeotrópica y `MAX_STAGES`;
- propiedades ausentes y pares incompatibles.

### Presentación

- dropdowns dependientes por modelo;
- invalidación del resultado al cambiar entradas;
- resumen con `Rmin`, `Rop`, `q`, `NET`, `NPT`, plato, `D` y `W`;
- pestaña de tabla con equilibrio y etapas;
- coordenadas y metadatos de las series;
- vista ampliada sin recálculo;
- procedimiento con ecuaciones y convenciones;
- navegación desde el catálogo.

### Exportación

- PDF vectorial, paginación y contenido obligatorio;
- valores numéricos y fórmulas correctas en Excel;
- tablas completas y dos gráficos de dispersión nativos;
- series independientes del diagrama McCabe;
- nombre, MIME y bytes enviados al servicio nativo;
- cancelación e indisponibilidad controladas.

### Regresión y UI

- suite completa de equilibrio ideal y no ideal;
- SQLite permanece en modo de solo lectura;
- construcción de controles sin errores;
- smoke test web;
- revisión visual móvil y ancha.

## Criterios de aceptación

La Fase 4 queda cerrada cuando:

1. la suite completa está verde;
2. los módulos ideal y no ideal no sufren regresiones;
3. el backend seleccionado se usa de forma consistente en curvas,
   temperaturas, flash, `Rmin` y escalonamiento;
4. cada etapa es auditable desde el resultado estructurado;
5. la UI aplica la distribución móvil aprobada y ofrece el diagrama ampliado;
6. el PDF contiene diagramas vectoriales completos;
7. Excel utiliza el enfoque híbrido y gráficos nativos;
8. ambas exportaciones abren el selector nativo para compartir;
9. SQLite permanece en modo de solo lectura;
10. no se introducen dependencias nuevas;
11. los cambios quedan en commits atómicos y el árbol final queda limpio.
