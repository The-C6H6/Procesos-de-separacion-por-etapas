# Procesos de separación por etapas

Aplicación educativa para estudiantes de Ingeniería Química Industrial, desarrollada
en Python y Flet con Android como plataforma principal. Permite calcular equilibrios,
resolver separaciones por etapas, consultar el procedimiento y exportar resultados.
La ejecución web facilita el desarrollo y la revisión de la interfaz.

Este documento describe el código y las decisiones incorporadas a la rama
`feat/hunter-nash`, incluidos los avances de la Fase 5. Los planes históricos pueden
contener objetivos que todavía no están implementados; las limitaciones se indican
explícitamente más adelante.

## Estado del proyecto

| Módulo | Estado actual | Exportaciones |
| --- | --- | --- |
| Propiedades y termodinámica común | Repositorios SQLite de solo lectura, componentes, Antoine, propiedades e interacciones binarias | Consumidos por los módulos |
| Equilibrio ideal | Cálculo binario, tabla, diagramas x–y y T–x–y, procedimiento | PDF y Excel |
| Equilibrio no ideal | Van Laar, selección de pares compatibles, tabla, diagramas y procedimiento | PDF y Excel |
| McCabe–Thiele | Equilibrio ideal/no ideal, alimentación, Rmin, Rop, flujos internos, etapas y auditoría | PDF y Excel |
| Extracción de una etapa | Equilibrio ternario experimental, mezcla, extracto/refinado y balances | PDF |
| Hunter–Nash multietapa | Captura compartida, escalonamiento entero, reconciliación de balances y vistas académicas; selección global de Smin pendiente | PDF |
| Fenske–Underwood–Gilliland | Especificado; tarjeta todavía deshabilitada | Pendientes |
| Burbuja y rocío como módulo independiente | Tarjeta todavía deshabilitada; estos cálculos ya se utilizan dentro de otros módulos | Pendientes |

**Límite actual de Hunter–Nash:** el selector utilizado por el solver calcula
candidatos de solvente mínimo asociados a la alimentación. Existen herramientas y
pruebas para analizar pinches internos, pero aún falta integrarlas en la selección
física completa. El procedimiento y el PDF identifican el candidato de alimentación
como provisional. Pasar los balances o superar ese candidato no demuestra, por sí
solo, que se haya encontrado el mínimo físico global.

## Ejecución local

Requisitos: Python **3.13 o superior**, `uv` y el archivo de propiedades incluido en
`src/data/propiedades.db`. Ejecutar desde el directorio de la rama o worktree que se
quiera probar:

```bash
uv sync --locked --group dev
uv run flet run --web --port 8501 src/main.py
```

Abrir <http://127.0.0.1:8501>. El punto de entrada es `src/main.py`; configura Flet y
delega la navegación y construcción de vistas a la capa de presentación.

`.env.example` está vacío en el estado actual: no hay variables de entorno
documentadas como requisito para ejecutar la aplicación local. La aplicación no
necesita un servidor MCP ni un servicio remoto para realizar sus cálculos.

### Dependencias y Android

Las restricciones se mantienen en [pyproject.toml](pyproject.toml) y las versiones
resueltas en [uv.lock](uv.lock):

| Responsabilidad | Dependencia |
| --- | --- |
| UI y gráficos binarios | Flet y flet-charts, API 1.0 |
| Resolución numérica e interpolación | SciPy `1.18.0` |
| Álgebra y aislamiento polinómico donde se requiere | SymPy |
| Diagramas ternarios | Matplotlib `3.10.9` y python-ternary |
| Reportes | fpdf2 y openpyxl |
| Datos locales | sqlite3 de la biblioteca estándar |
| Pruebas | pytest |

Para Android se conserva:

```toml
[tool.flet.android]
extract_packages = ["matplotlib"]
```

Matplotlib y python-ternary se importan al solicitar un diagrama o un PDF que lo
requiera. La navegación carga la vista Hunter–Nash de forma diferida. Esto evita
cargar las bibliotecas gráficas al iniciar la pantalla principal. La configuración
de empaquetado y las pruebas de importación no sustituyen la validación de un APK
en un dispositivo Android real.

## Arquitectura y flujo de datos

El proyecto se organiza por funcionalidad, con dominio, aplicación, presentación
e infraestructura separados:

```text
src/
├── main.py
├── data/propiedades.db
└── destilacion_playstore/
    ├── core/                      # Theme and controlled exceptions
    ├── domain/                    # Shared components and thermodynamics
    ├── infrastructure/database/   # Read-only connection and repositories
    ├── presentation/              # Application shell and home
    └── features/
        ├── ideal/
        ├── nonideal/
        ├── mccabe_thiele/
        └── hunter_nash/
            ├── domain/
            ├── application/
            ├── presentation/
            └── infrastructure/
tests/
agents/                            # Module-specific conventions
docs/superpowers/                  # Designs and implementation plans
```

```text
Captura → validación → caso de uso → solver → resultado estructurado
                                               ├── resumen y tablas
                                               ├── procedimiento
                                               ├── datos de gráfica
                                               └── exportadores
```

Decisiones comunes:

- Los solvers realizan operaciones numéricas síncronas y no dependen de Flet.
- Los resultados conservan entradas, valores calculados, residuos y procedencia
  cuando corresponde. Presentación y exportadores reutilizan esos resultados.
- Las coordenadas se calculan en el dominio; nunca se obtienen leyendo píxeles.
- Las ecuaciones del procedimiento se generan fuera del solver y se presentan
  con `ft.Markdown` y LaTeX.
- Una edición invalida los resultados dependientes y evita exportar datos obsoletos.
- Los errores esperados se convierten en mensajes controlados: datos inválidos,
  propiedades faltantes, geometría ambigua, falta de convergencia o exportación.
- McCabe–Thiele usa un manejador generador para mostrar el estado de carga antes
  del cálculo. La conexión SQLite es afín a su hilo; no se envía a un worker.
- El renderizado ternario puede ejecutarse en un worker porque consume datos
  inmutables en memoria y no utiliza SQLite.

## Propiedades físicas y convenciones de unidades

`src/data/propiedades.db` es la fuente de verdad para las propiedades almacenadas:
componentes, Antoine, temperaturas normales de ebullición, propiedades
termofísicas y parámetros binarios de Van Laar.

La [conexión centralizada](src/destilacion_playstore/infrastructure/database/connection.py)
resuelve la ruta desde `__file__`, comprueba que el archivo exista y abre SQLite
con `mode=ro` y `PRAGMA query_only = ON`. Una base ausente produce un error;
no se crea automáticamente otra vacía. Las consultas están parametrizadas.

La base no almacena captura del usuario, historial ni preferencias. Los datos
ternarios se introducen en la app y permanecen en memoria durante la sesión.
El MCP `sqlite_propiedades` es una herramienta de desarrollo y no forma parte
del funcionamiento de la aplicación Android.

| Magnitud | Convención |
| --- | --- |
| Presión en equilibrio vapor–líquido | kPa |
| Temperatura | °C |
| Composición binaria x/y/z | Fracción molar |
| Flujos de McCabe–Thiele | kmol/h |
| Captura ternaria | Porcentaje másico, % m/m |
| Composición ternaria interna | Fracción másica en orden A/B/C |
| Flujos de extracción | kg/h |

En equilibrio binario, A se asigna al componente con menor temperatura normal
de ebullición almacenada; ante igualdad se conserva el orden de selección.
En extracción ternaria, A/B/C son identidades de captura: el usuario asigna
soluto, solvente de extracción y portador mediante una correspondencia uno a uno.
El dominio utiliza esa asignación y conserva A/B/C para mostrar los resultados.

## Equilibrio ideal y no ideal

La convención de Antoine del proyecto es logaritmo natural:

$$
\ln(P_i^{sat}\,[\mathrm{kPa}])=A_i-\frac{B_i}{T\,[{}^\circ\mathrm{C}]+C_i}.
$$

Para el modelo ideal se aplica Raoult:

$$
P=x_A P_A^{sat}+(1-x_A)P_B^{sat},\qquad
y_A=\frac{x_A P_A^{sat}}{P}.
$$

El perfil ideal recorre temperaturas entre los extremos puros, con paso nominal
de 5 °C y ambos extremos incluidos. El adaptador usado por McCabe–Thiele también
resuelve puntos a composición líquida fijada.

Para el modelo no ideal:

$$
P=x_A\gamma_A P_A^{sat}+x_B\gamma_B P_B^{sat},\qquad
y_i=\frac{x_i\gamma_i P_i^{sat}}{P}.
$$

Los coeficientes de actividad se calculan con Van Laar. El orden de parámetros
es significativo: al invertir el par de componentes, se intercambian `A12` y
`A21` en memoria. No se duplican ni se modifican registros de SQLite.

Se validan presión positiva, valores finitos, componentes diferentes, propiedades
disponibles, fracciones físicas y denominadores no degenerados. Las raíces
acotadas se refinan con `scipy.optimize.brentq`; un resultado no físico produce
un error controlado.

Decisiones específicas de estos módulos:

- Los intervalos declarados de Antoine se conservan como metadatos. Los módulos
  ideal y no ideal permiten evaluar fuera de ellos para completar los extremos
  y encontrar las raíces requeridas; esto no convierte la extrapolación en una
  validación experimental ni es una regla automática para otros métodos.
- El perfil no ideal usa normalmente once composiciones. Para 1-propanol–agua y
  2-propanol–agua utiliza 101 puntos, desde 0 hasta 1 con incremento de 0.01.
- Las tablas de pantalla/PDF de esos perfiles densos muestran décimas; la gráfica
  y Excel conservan todos los puntos.
- Los diagramas T–x–y ordenan copias de los datos por composición líquida o vapor,
  sin cambiar el orden del resultado numérico original.

## McCabe–Thiele

El módulo consume adaptadores del equilibrio ideal o no ideal común. Ese mismo
modelo se utiliza en perfil, burbuja/rocío, alimentación, reflujo y escalonamiento.

### Balance, alimentación y líneas operativas

Para las especificaciones de alimentación y productos:

$$
D=F\frac{z_F-x_W}{x_D-x_W},\qquad W=F-D.
$$

El estado térmico se clasifica mediante temperaturas de burbuja y rocío. El
cálculo de `q` utiliza las entalpías de referencia del proyecto:

$$
q=\frac{h_{VF}-h_F}{h_{VF}-h_{LF}}.
$$

Para alimentación bifásica se resuelve el flash y se verifican composiciones,
fracción de vapor y cierre. El resultado conserva la auditoría de capacidades
caloríficas, calor latente y entalpías utilizados. `q` se calcula una vez y se
entrega explícitamente al cálculo de reflujo mínimo.

La línea de alimentación es vertical cuando `q ≈ 1`; en otro caso:

$$
y=\frac{q}{q-1}x-\frac{z_F}{q-1}.
$$

Para condensador total, los flujos internos operativos son:

$$
L=R_{op}D,\quad V=(R_{op}+1)D,\quad
\bar L=L+qF,\quad \bar V=V-(1-q)F.
$$

Se almacenan en `internal_flows_at_operating_reflux`. Las tarjetas del resumen
consumen esos valores a `Rop`, con sus unidades. LOZE, LOZA y LA se muestran en
bloques separados. La LA dibujada conecta el punto de alimentación sobre la
diagonal con la intersección común de las líneas operativas.

### Reflujo mínimo y factibilidad

El dominio mantiene resultados distintos para mínimo efectivo, reflujo operativo
y flujos internos. La selección de `Rmin` considera:

1. Intersecciones alimentación–equilibrio en el dominio físico completo `[0,1]`.
2. Candidatos de tangencia en las secciones aplicables.
3. Límites algebraicos de los cuatro flujos internos.
4. Factibilidad geométrica de las líneas operativas sobre las secciones activas.

Los candidatos conservan estado y motivo de rechazo. Una raíz física en
coordenadas puede rechazarse si implica flujos negativos o una sección incorrecta.
La búsqueda geométrica utiliza `u = R/(R+1)`, con `u → 1` como límite de reflujo
total y tolerancias de terminación, en lugar de fijar un `R_MAX` arbitrario.

Antes de construir etapas se comprueban barreras azeotrópicas, `Rop > Rmin`,
flujos operativos positivos y geometría factible. Un azeótropo no trivial en el
intervalo de productos, incluso coincidente con `xW` o `xD`, bloquea la separación;
las igualdades triviales de componentes puros en 0 y 1 se distinguen de esa barrera.

Si el mínimo es cero dentro de tolerancia, el modo múltiplo muestra una indicación
específica para seleccionar reflujo directo e introducir `Rop > 0`.

### Etapas y auditoría

Cada registro conserva inicio, punto de equilibrio, punto sobre la línea
operativa, sección, residuo y marcas de alimentación y rehervidor. La tabla
visible muestra `Etapa | x equilibrio | y equilibrio`; `y operación` no se
presenta como composición de equilibrio.

El último escalón puede alcanzar o cruzar `xW`. El rehervidor cuenta como etapa
de equilibrio y no como plato físico: `NPT = NET − 1`. Se detecta falta de avance
y existe un límite de 500 etapas.

Una regresión SQLite reproduce 2-propanol–agua no ideal a 101.325 kPa, con
`F=100 kmol/h`, `zF=0.4`, `tF=90 °C`, `xD=0.6`, `xW=0.1` y factor 1.5:

| Resultado de la regresión | Valor aproximado |
| --- | ---: |
| q | −0.0043457066 |
| Candidato de alimentación rechazado por vapor de agotamiento negativo | 0.5662409030 |
| Cota de flujo | 0.6739095111 |
| Rmin efectivo, controlado por tangencia de rectificación | 5.1220557325 |
| Rop | 7.6830835987 |
| NET / NPT / plato de alimentación | 3 / 2 / 2 |

Estos valores son referencias de prueba del modelo y de la base utilizada,
no constantes incorporadas al solver.

## Extracción líquido–líquido y Hunter–Nash

### Captura experimental compartida

Los modos **Una etapa** y **Hunter–Nash** comparten nombres, roles, puntos de
solubilidad, líneas de reparto y punto de pliegue opcional.

- **Curva de Solubilidad:** editor de puntos A/B/C, mínimo de tres registros,
  con adición y eliminación dinámica. Sus puntos son la fuente de la binodal.
- **Líneas de reparto:** editor separado, mínimo de tres pares completos. El
  usuario declara qué extremo es Extracto y cuál Refinado. Sus extremos se
  validan contra las ramas; no se añaden silenciosamente a la curva.
- **Composiciones:** A y B son editables y C se completa mediante `100 − A − B`.
  Se rechazan letras, valores no finitos, negativos y sumas imposibles.
- **Punto de pliegue:** dato opcional. Si ambos campos editables están vacíos,
  se limpia el error y se interpreta como no disponible; una captura parcial
  se señala como incompleta. Una estimación conserva su origen y confiabilidad.

Los mínimos de filas no garantizan que haya cobertura geométrica suficiente.
El dominio ordena los puntos y los pares, conserva las filas de origen y rechaza
duplicados, ambigüedades, cruces o cobertura insuficiente.

La binodal usa PCHIP parametrizado por longitud de arco cartesiana. La familia
de reparto interpola la correspondencia entre parámetros de ambas ramas. La
proyección de cada extremo conserva el dato original y su residuo para auditoría.

La extrapolación está acotada y distingue procedencia `experimental`,
`interpolated` o `extrapolated`. Un pliegue estimado no confiable bloquea el cierre
hacia él; no impide por sí mismo continuar la correspondencia mientras ambos
extremos permanezcan sobre ramas medidas y se cumplan los controles geométricos.
Agotar un presupuesto numérico produce un error de convergencia, no una prueba
de imposibilidad física.

### Extracción de una etapa

La alimentación y el solvente admiten composiciones ternarias configurables.
Con `M` como composición de mezcla y `F+S` como flujo total:

$$
\boldsymbol{x}_M=
\frac{F\boldsymbol{x}_F+S\boldsymbol{x}_S}{F+S}.
$$

Se encuentra una línea de reparto cuyo segmento contenga `M`. La regla de la
palanca determina los flujos de ambas fases, verificando:

$$
F+S=E+R,\qquad
F\boldsymbol{x}_F+S\boldsymbol{x}_S=
E\boldsymbol{x}_E+R\boldsymbol{x}_R.
$$

Se rechazan mezclas fuera de la región soportada, soluciones ambiguas, flujos
no físicos y residuos superiores a las tolerancias.

### Hunter–Nash multietapa

El usuario introduce el porcentaje objetivo de soluto en el refinado final.
El dominio localiza `R_N` sobre la rama de refinado y distingue la construcción
basada en ese objetivo del resultado de una cascada de etapas enteras.

La construcción emplea:

```text
F + S → M
recta M–RN ∩ rama de extracto → E1
recta S–RN ∩ recta F–E1 → P
E1 ↔ R1 → recta R1–P ∩ rama de extracto → E2 ↔ R2 → ...
```

`P` es un punto de diferencia cartesiano y puede quedar fuera del triángulo;
no es una composición física que deba recortarse al dominio ternario.

El solver busca una cascada consistente con un número entero de etapas y
reconstruye los flujos verificando balances de cada etapa y de toda la columna:

$$
R_{i-1}+E_{i+1}=R_i+E_i,
$$

$$
R_{i-1}\boldsymbol{x}_{R_{i-1}}+
E_{i+1}\boldsymbol{x}_{E_{i+1}}=
R_i\boldsymbol{x}_{R_i}+E_i\boldsymbol{x}_{E_i}.
$$

Las fronteras del balance son `R0 = F` y `E(N+1) = S`. Para comprobar progreso
geométrico se comparan refinados de equilibrio sucesivos desde R1 a R2: la
alimentación no es un refinado en equilibrio y R1 puede tener más soluto que F.

El resultado distingue `target_raffinate` de `achieved_raffinate`, derivado de
la última etapa. Debe alcanzar o sobrepasar el objetivo sin que la penúltima ya
lo cumpla. Hay controles de ciclos, falta de avance, máximo de 100 etapas y
presupuesto de reconciliación. No se fuerza igualdad con el objetivo ni se
reportan etapas fraccionarias.

### Alcance actual del análisis de Smin

La ruta operativa existente descubre líneas de reparto cuya prolongación pasa
por F, construye mezclas candidatas y obtiene flujos mediante balances. Conserva
candidatos rechazados y elige entre los aplicables de esa familia. El modo directo
exige superar el valor seleccionado y el modo múltiplo exige factor mayor que uno;
esas condiciones todavía utilizan un mínimo **provisional de alimentación**.

También están incorporadas herramientas de análisis para:

- exponer tramos polinómicos de la geometría PCHIP y sus uniones;
- aislar raíces, multiplicidades, polos y eventos estacionarios;
- reconstruir candidatos de pinch y validar balances de salida y de pinch;
- evaluar barreras geométricas suficientes mediante polinomios de Bernstein;
- conservar eventos no resueltos y fronteras de requerimiento de solvente.

Estas herramientas aún no completan la selección global dentro de
`calculate_minimum_solvent()`. El aislamiento racional se refiere a los
coeficientes representados, no certifica una curva experimental sin redondeo.

En el caso académico Part 3 se distinguen doce puntos de solubilidad de tres
pares de fracciones de soluto Extracto/Refinado: `0.56/0.44`, `0.40/0.29` y
`0.18/0.12`. Las coordenadas complementarias faltantes son inferidas, no medidas.
Las pruebas diagnósticas obtienen un candidato de alimentación cercano a
`216.98288 kg/h` y un candidato interno cercano a `234.27493 kg/h`. Ninguno se
presenta aquí como selección global concluida. La migración de todas las
regresiones históricas a los datos corregidos continúa pendiente.

### Interfaz, estado y diagramas

Los editores de solubilidad y reparto tienen títulos y separador propios.
Cambiar datos compartidos invalida resultados y cachés de ambos modos sin borrar
la captura. Cambiar entradas de un modo invalida su resultado. La información
permanece únicamente durante la sesión.

El diagrama ternario permite ampliar, pan, pinch-to-zoom y restablecer la vista.
Las opciones visuales muestran u ocultan cuadrícula, puntos, líneas, etiquetas y
etapas sin recalcular. La binodal permanece visible. Hunter–Nash distingue vistas
del candidato de alimentación, la construcción objetivo y la cascada balanceada.
No se implementan tooltips ni edición directa sobre la gráfica en esta fase.

## Validaciones matemáticas y pruebas

Las tolerancias son políticas numéricas centralizadas; no representan la
incertidumbre experimental ni justifican cambiar datos para obtener una respuesta.

| Comprobación | Política del código |
| --- | --- |
| Composición ternaria | Componentes físicos y suma unitaria; `COMPOSITION_TOL = 1e-9` |
| Residuos geométricos y de raíz ternarios | `1e-9` en las verificaciones correspondientes |
| Ambigüedad de ordenamiento ternario | `ORDERING_AMBIGUITY_TOL = 1e-8` |
| Distancia de extremo experimental a la binodal | `BINODAL_ENDPOINT_DISTANCE_TOL = 5e-3`, en coordenadas del diagrama normalizado |
| Balances de extracción | Tolerancia absoluta `1e-7 kg/h` y relativa `1e-8`, según la escala del balance |
| Flujos internos operativos de McCabe | Mayores que `1e-8 kmol/h` |
| Comparación de reflujo de McCabe | `REFLUX_TOL = 1e-6` |
| Búsqueda geométrica de McCabe | `GEOMETRY_U_TOL = 1e-9`, `GEOMETRY_MARGIN_TOL = 1e-8` |

Consultar los detalles en las tolerancias de
[Hunter–Nash](src/destilacion_playstore/features/hunter_nash/domain/tolerances.py)
y [McCabe–Thiele](src/destilacion_playstore/features/mccabe_thiele/domain/tolerances.py).

La batería incluye comprobaciones de:

- consultas SQLite de solo lectura, orientación de parámetros y propiedades faltantes;
- equilibrio físico, extremos puros y errores de raíces o denominadores;
- límites de reflujo, azeótropos, flujos y residuos de cada escalón McCabe;
- invariancia ante permutaciones de roles y orden experimental, cuando el caso lo exige;
- intersecciones múltiples, tangencias, raíces cercanas, polos y geometrías ambiguas;
- balances globales y por componente recalculados desde las corrientes de prueba;
- independencia entre cálculo y presentación, invalidación y exportación del modo activo;
- contenido PDF, tablas, disposición de texto/figuras y carga diferida de gráficos.

Comandos de verificación desde la raíz del worktree:

```bash
uv run pytest -q -p no:cacheprovider
uv run pytest tests/features/hunter_nash -q -p no:cacheprovider
uv run python -m compileall -q src/main.py src/destilacion_playstore tests
uv lock --check
git diff --check
```

La suite completa incluye cálculos y renderizado costosos; su duración depende
del equipo. Una prueba numérica aprobada no reemplaza la revisión visual del
diagrama/PDF ni la ejecución en Android. Las lecturas gráficas de los apuntes se
usan como referencias aproximadas; discrepancias y supuestos deben documentarse,
sin forzar resultados ni relajar balances para reproducir una figura.

## Exportación y decisiones de presentación

Los PDF usan fpdf2. Los módulos binarios dibujan sus gráficas como vectores;
Hunter–Nash genera imágenes ternarias a partir del resultado almacenado y muestra
construcciones académicas separadas, datos experimentales y auditoría de balances.
El PDF de extracción corresponde exclusivamente al modo activo con resultado
vigente, aunque el otro modo tenga un cálculo previo.

Excel utiliza openpyxl con gráficos nativos. El equilibrio ideal incluye fórmulas;
no ideal y McCabe utilizan un esquema híbrido: resultados de raíces, flash o etapas
guardados como números y álgebra directa como fórmulas. Los rangos auxiliares
ocultos de las curvas T–x–y se incluyen explícitamente al dibujar el gráfico.
La Fase 5 no exporta Excel.

La acción de compartir usa las capacidades nativas de Flet
(`ShareFile.from_bytes()` y `Share.share_files()`), con el flujo de guardado
alternativo disponible. Generar un reporte no ejecuta otra vez el solver.

## Pendientes y documentación de referencia

Los siguientes puntos permanecen abiertos:

1. Integrar y revisar la selección física completa de Smin, incluidos pinches
   internos, cambios de rama, eventos de salida y factibilidad global.
2. Terminar la migración de las regresiones Part 3 y conservar explícitamente la
   diferencia entre datos medidos, inferidos y fixtures históricos.
3. Cerrar la verificación visual final de los reportes académicos y validar
   rendimiento, empaquetado y comportamiento en dispositivos Android.
4. Implementar FUG y el módulo independiente de burbuja/rocío en sus fases respectivas.

Referencias del repositorio:

- [AGENTS.md](AGENTS.md): reglas generales y acceso a instrucciones por módulo.
- [NOTES.md](NOTES.md): decisiones persistentes y matices del estado actual.
- [Diseño de equilibrio ideal](docs/superpowers/specs/2026-09-21-phase-2-ideal-module-design.md).
- [Diseño de equilibrio no ideal](docs/superpowers/specs/2026-09-23-phase-3-nonideal-module-design.md).
- [Diseño de McCabe–Thiele](docs/superpowers/specs/2026-09-26-phase-4-mccabe-thiele-design.md).
- [Límites físicos de Rmin](docs/superpowers/specs/2026-09-27-mccabe-rmin-physical-limits-design.md).
- [Diseño de extracción y Hunter–Nash](docs/superpowers/specs/2026-09-30-phase-5-hunter-nash-design.md).
- [Plan de curva de solubilidad independiente](docs/superpowers/plans/2026-10-03-phase-5-solubility-curve-data.md).
- [Plan de corrección académica en curso](docs/superpowers/plans/2026-10-17-hunter-nash-academic-correction.md).

Los avances de esta rama requieren revisión e integración en `main`. Los commits
locales no implican publicación en Play Store ni certificación de todos los casos
físicos posibles.
