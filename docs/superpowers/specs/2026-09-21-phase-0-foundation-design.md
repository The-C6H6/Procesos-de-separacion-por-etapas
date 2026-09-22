# Phase 0 Foundation Design

## Objetivo

Cerrar las decisiones necesarias antes de implementar código de producción para
Procesos de separación por etapas. Esta fase fija las fuentes de verdad, las
convenciones numéricas y de unidades, los casos de regresión heredados y el
contrato de desarrollo del servidor MCP SQLite.

La Fase 0 no implementa solvers, vistas Flet, repositorios de producción ni
exportadores.

## Alcance

La fase comprende:

1. consolidación de las especificaciones del repositorio;
2. revisión de los repositorios históricos FUG y burbuja/rocío;
3. resolución explícita de contradicciones documentales;
4. definición de unidades, tolerancias y reglas numéricas comunes;
5. definición de casos de regresión iniciales;
6. verificación de las herramientas del MCP `sqlite_propiedades`;
7. delimitación de los entregables de la siguiente fase.

Quedan fuera:

- cambios a `src/data/propiedades.db`;
- incorporación de dependencias;
- implementación de lógica matemática;
- diseño detallado de pantallas;
- generación de PDF o Excel;
- empaquetado Android.

## Fuentes y precedencia

Cuando dos fuentes no coincidan, se aplicará este orden:

1. instrucciones explícitas del usuario;
2. `AGENTS.md` raíz;
3. documento del módulo afectado dentro de `agents/`;
4. ecuaciones y resultados reproducibles de los repositorios históricos;
5. material académico de `agents/Hunter_Nash/references/`;
6. decisiones de implementación documentadas y cubiertas por pruebas.

Los repositorios históricos son referencias de comportamiento, no dependencias
ni fuentes de código que deban copiarse sin adaptación:

- `The-C6H6/FUG-Destilacion`;
- `The-C6H6/temperaturas-de-burbuja-y-rocio`.

## Decisiones consolidadas

### Propiedades termodinámicas

- `src/data/propiedades.db` es la única fuente de verdad de propiedades.
- No se trasladarán los diccionarios `SUSTANCIAS` de los prototipos.
- Producción abrirá SQLite mediante una URI `mode=ro`, activará
  `PRAGMA query_only = ON` y resolverá la ruta desde `__file__`.
- Una propiedad ausente produce un error controlado; nunca se inventa ni se
  sustituye silenciosamente.
- El MCP se usa para desarrollo e inspección. El programa Android no dependerá
  de MCP.

### Separación de responsabilidades

- Los solvers reciben valores y modelos de dominio, nunca controles Flet.
- Los solvers devuelven resultados numéricos estructurados.
- El procedimiento, las gráficas y las exportaciones consumen esos resultados.
- Ninguna presentación recalcula el solver.
- McCabe–Thiele consumirá una interfaz común de equilibrio ideal/no ideal.
- FUG y Hunter–Nash conservarán modelos propios; no se forzarán dentro de una
  abstracción binaria que no les corresponda.

### Repositorios históricos

- Se conservan sus ecuaciones y resultados físicamente válidos.
- No se conservan el acoplamiento UI–solver, los datos hardcodeados ni la
  construcción de resultados como cadenas.
- Los defectos evidentes del prototipo FUG no son comportamiento contractual:
  selección de claves por umbrales, índices desplazados, `D_cp` tomado del
  residuo, cálculo de un único no clave y `Rmin` devuelto solo como texto.
- Las claves ligera y pesada de FUG serán selecciones explícitas del usuario,
  conforme a `agents/FUG/FUG.md`.

### Resolución numérica

- Las ecuaciones físicas documentadas son invariantes; el algoritmo de raíz
  puede cambiar si conserva los resultados dentro de tolerancia.
- Se preferirá `scipy.optimize.brentq` cuando exista un intervalo con cambio de
  signo.
- El intervalo se limitará a la intersección de los rangos de validez de
  Antoine de los componentes participantes.
- No se usará el intervalo histórico fijo `(-270, 1000)`.
- No se atravesarán singularidades `T = -C`.
- La falta de intervalo, cambio de signo o convergencia generará errores
  diferenciados y controlados.
- No se recortarán desviaciones físicas grandes para forzar composiciones al
  intervalo `[0, 1]`.

### Exportación y gráficas

- PDF se generará con `fpdf2`; la mención a PyPDF2 en el agente no ideal queda
  sustituida por la regla raíz.
- Excel se generará con `openpyxl`.
- Las gráficas binarias usarán `flet-charts`.
- `python-ternary` queda diferido hasta la fase Hunter–Nash y requerirá
  aprobación antes de instalarse.

## Convenciones de unidades

| Magnitud | Unidad interna y de entrada predeterminada |
|---|---|
| Temperatura | °C |
| Presión absoluta | kPa |
| Fracción mol en destilación | adimensional, intervalo `[0, 1]` |
| Flujo molar en McCabe–Thiele y FUG | kmol/h |
| Capacidad calorífica molar | kJ/(kmol·K) |
| Entalpía molar | kJ/kmol |
| Masa molar | g/mol |
| Flujo másico en Hunter–Nash | kg/h |
| Composición ternaria | fracción en base declarada, normalizada a suma 1 |

No se mezclarán bases molares y másicas dentro de un balance. Hunter–Nash debe
declarar la base de composición del conjunto experimental y mantenerla en todo
el problema.

La ecuación de Antoine del proyecto es:

```text
ln(Psat [kPa]) = A - B / (T [°C] + C)
```

Por tanto, no se aplicarán conversiones implícitas a mmHg, bar, kelvin ni
logaritmo decimal.

## Tolerancias iniciales

Estas tolerancias son parte del contrato inicial y pueden endurecerse mediante
una decisión documentada y pruebas, pero no modificarse de forma aislada dentro
de un módulo.

| Nombre conceptual | Valor | Uso |
|---|---:|---|
| `GENERAL_TOL` | `1e-6` | igualdad aproximada y denominadores |
| `COMPOSITION_TOL` | `1e-8` | límites y suma de composiciones |
| `TEMP_TOL_C` | `1e-4` | clasificación térmica y regresiones |
| `PRESSURE_RESIDUAL_TOL_KPA` | `1e-7` | residual de ecuaciones de equilibrio |
| `REFLUX_TOL` | `1e-6` | comparación `Rop`–`Rmin` |
| `GEOMETRY_TOL` | `1e-8` | intersecciones ternarias |

Un valor situado fuera de un intervalo físico por menos de la tolerancia puede
normalizarse al extremo. Una desviación mayor debe producir error.

## Anclas de regresión

Los valores se calcularon con las constantes actuales de
`src/data/propiedades.db`. Las comparaciones usarán tolerancia sobre los valores
no redondeados; la UI podrá redondear solo para presentación.

### Equilibrio ideal benceno–tolueno

Entradas:

```text
P = 101.325 kPa
x_benceno = 0.5
y_benceno = 0.5
```

Resultados de referencia:

```text
T_burbuja = 92.0329807189 °C
T_rocio   = 98.7201750083 °C
```

Extremos puros:

```text
benceno: T = 79.9988096351 °C
tolueno: T = 110.5980357413 °C
```

### Equilibrio no ideal etanol–agua

Entradas y parámetros orientados:

```text
P = 101.325 kPa
x_etanol = 0.5
x_agua = 0.5
A12 = 1.6798
A21 = 0.9227
```

Resultados de referencia:

```text
gamma_etanol = 1.2351012424
gamma_agua   = 1.4687468823
T_burbuja    = 79.8257021016 °C
y_etanol     = 0.6585522760
y_agua       = 0.3414477240
```

La consulta inversa agua–etanol debe entregar `A12 = 0.9227` y
`A21 = 1.6798` sin modificar SQLite.

### FUG binario benceno–tolueno

Caso mínimo para conservar Fenske y Underwood antes de extender a Gilliland y
Kirkbride:

```text
P = 101.325 kPa
CL = benceno
CP = tolueno
F = [50, 50] kmol/h
D = [45, 5] kmol/h
W = [5, 45] kmol/h
q = 1
```

Resultados de referencia:

```text
T_burbuja,D = 82.0681222911 °C
T_burbuja,W = 106.0955227177 °C
alpha_CL/CP = 2.4822110226
N_min       = 4.8335814593
theta       = 1.4256522689
R_min       = 0.8794684263
```

## MCP SQLite

La configuración de proyecto es válida para un servidor Streamable HTTP:

```toml
[mcp_servers.sqlite_propiedades]
url = "http://127.0.0.1:8765/mcp"
enabled = true
startup_timeout_sec = 30
tool_timeout_sec = 60
```

La documentación oficial de Codex confirma que los servidores HTTP usan
`url`, y que `enabled`, `startup_timeout_sec` y `tool_timeout_sec` son opciones
admitidas. Un `GET` HTTP ordinario no es una prueba suficiente del protocolo;
la aceptación se basa en inicialización MCP y llamadas reales a herramientas.

Se verificaron estas herramientas de lectura:

- `list_schema`;
- `list_components`;
- `get_component`;
- `get_antoine`;
- `get_thermophysical`;
- `get_van_laar_pair`;
- `list_nonideal_pairs`;
- `check_pair_capabilities`;
- `execute_select`.

También se verificó la orientación etanol–agua en ambos sentidos y la consulta
de capacidades del par benceno–tolueno. El servidor no expone recursos ni
plantillas MCP; su interfaz pública son las herramientas.

`codex mcp list` no mostró la configuración local durante esta sesión, aunque
la sesión activa sí inicializó y ejecutó el servidor. Esta diferencia se trata
como una particularidad del cliente/host hasta reproducirla en una sesión
nueva; no bloquea el uso comprobado de las herramientas.

## Criterios de aceptación de la Fase 0

La fase queda cerrada cuando:

1. esta especificación no contiene decisiones matemáticas ambiguas;
2. las fuentes de verdad y su precedencia están fijadas;
3. las contradicciones conocidas están resueltas;
4. existen anclas numéricas para ideal, no ideal y FUG;
5. la configuración y herramientas de lectura MCP están verificadas;
6. no se añadió ninguna dependencia ni código de producción;
7. el usuario revisó y aprobó esta especificación.

## Siguiente fase propuesta

Después de la aprobación se redactará el plan de implementación para la Fase 1:
conexión SQLite de producción en modo de solo lectura, modelos de propiedades y
repositorios consultables independientemente de Flet.
