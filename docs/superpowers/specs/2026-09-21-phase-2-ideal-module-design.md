# Phase 2 Ideal Module Design

## Objetivo

Implementar el primer módulo funcional de la aplicación: equilibrio ideal
binario completo. La fase comprende el solver, validaciones, catálogo inicial,
interfaz Flet, gráficas, procedimiento, exportaciones PDF y Excel y el flujo
nativo para compartir archivos.

La aplicación está dirigida a estudiantes universitarios de Ingeniería Química
Industrial y prioriza Android. La ejecución web continúa siendo el entorno de
desarrollo y verificación.

## Alcance

La Fase 2 incluye:

1. catálogo de métodos en la pantalla inicial;
2. laboratorio de equilibrio ideal binario;
3. cálculo mediante la ley de Raoult y la convención Antoine del proyecto;
4. tabla numérica reutilizable;
5. gráficas de equilibrio `x-y` y `T-x-y`;
6. procedimiento resumido en Markdown y LaTeX;
7. reporte PDF con resultados y gráficas;
8. libro Excel calculable mediante fórmulas y gráficas nativas;
9. generación del archivo y apertura inmediata del selector nativo para
   compartir;
10. pruebas unitarias, de integración, de presentación y de exportación.

Quedan fuera de esta fase los solvers no ideales, McCabe–Thiele, FUG,
Hunter–Nash y temperaturas de burbuja y rocío. Sus tarjetas se muestran
deshabilitadas con la etiqueta `Próximamente`.

## Decisiones aprobadas

### Arquitectura feature-first por capas

La implementación agrupa las piezas específicas del equilibrio ideal dentro de
una feature, sin mezclar responsabilidades entre dominio, aplicación,
presentación e infraestructura.

```text
src/
├── main.py
└── destilacion_playstore/
    ├── core/
    │   ├── exceptions.py
    │   └── theme.py
    ├── domain/
    │   ├── components/
    │   └── thermodynamics/
    │       └── antoine.py
    ├── infrastructure/
    │   └── database/
    ├── presentation/
    │   ├── app.py
    │   ├── navigation.py
    │   ├── home/
    │   └── shared/
    └── features/
        └── ideal/
            ├── domain/
            │   ├── models.py
            │   ├── validation.py
            │   └── solver.py
            ├── application/
            │   └── calculate_ideal_equilibrium.py
            ├── presentation/
            │   ├── view.py
            │   ├── charts.py
            │   ├── procedure.py
            │   └── state.py
            └── infrastructure/
                ├── excel_exporter.py
                └── pdf_exporter.py
```

La estructura exacta de archivos puede dividirse durante el plan si un módulo
necesita una responsabilidad adicional, pero no se modificarán estas fronteras.

### Responsabilidades

- `domain/thermodynamics/antoine.py` contiene funciones puras y reutilizables
  para presión de saturación y temperatura de ebullición.
- El solver ideal recibe propiedades recuperadas y devuelve un resultado
  inmutable. No consulta SQLite ni importa Flet.
- El caso de uso consulta los repositorios de Fase 1, valida compatibilidad y
  ejecuta el solver.
- El estado de presentación conserva el último resultado válido y los recursos
  de presentación derivados de él.
- Los constructores de procedimiento y gráficas transforman el resultado; no
  vuelven a ejecutar el solver.
- Los exportadores reciben datos ya calculados y devuelven bytes del archivo.
- La vista coordina controles Flet, mensajes y el servicio nativo para compartir.
- `main.py` inicializa Flet y monta la aplicación, sin lógica termodinámica.

## Modelo y flujo de cálculo

```text
selección + presión
        ↓
validación de entrada
        ↓
repositorios SQLite
        ↓
propiedades Antoine
        ↓
caso de uso
        ↓
solver puro
        ↓
IdealEquilibriumResult
   ├── resumen
   ├── tabla
   ├── gráficas
   ├── procedimiento
   └── exportadores
```

`IdealEquilibriumResult` contiene, al menos:

- los dos componentes y la presión total;
- los parámetros Antoine utilizados;
- las temperaturas de ebullición de ambos componentes;
- el intervalo de temperatura y el paso nominal de `5 °C`;
- una secuencia inmutable de puntos con temperatura, `Psat_A`, `Psat_B`,
  `x_A`, `y_A` y `alpha`;
- advertencias numéricas controladas cuando corresponda.

## Convenciones matemáticas

Se utiliza la convención aprobada:

```text
ln(Psat [kPa]) = A - B / (T [°C] + C)
```

Para cada temperatura:

```text
x_A = (P_T - Psat_B) / (Psat_A - Psat_B)
y_A = Psat_A * x_A / P_T
alpha = Psat_A / Psat_B
```

Las temperaturas de ebullición pura a la presión de operación se calculan con:

```text
Tboil = B / (A - ln(P_T)) - C
```

El intervalo incluye ambas temperaturas de ebullición. Se recorre con un paso
nominal de `5 °C` y se añade explícitamente el extremo final cuando el paso no
coincide con él.

Solo se aceptan composiciones físicas en `[0, 1]`. Una tolerancia pequeña puede
corregir exclusivamente ruido de coma flotante; no debe ocultar desviaciones
materiales. Por instrucción explícita del usuario, este módulo utiliza las
constantes Antoine almacenadas aunque una temperatura quede fuera del intervalo
de validez registrado; no se bloquea por `t_min_c` o `t_max_c`.

Las anclas de regresión y tolerancias de la especificación de Fase 0 siguen
siendo contractuales.

## Validación y errores

Se validan explícitamente:

- componentes distintos;
- presión total positiva;
- disponibilidad de Antoine para ambos componentes;
- denominadores no degenerados;
- presiones de saturación positivas;
- composiciones y volatilidad físicamente válidas.

Los errores esperados usan excepciones específicas y la UI los traduce a
mensajes accionables sin mostrar tracebacks. Los mensajes de campo se presentan
junto a la entrada relacionada; los errores generales se muestran en un banner
del módulo.

Mientras una operación de cálculo o exportación está activa, su acción se
deshabilita para evitar ejecuciones duplicadas. Si el usuario cambia una entrada,
el resultado anterior se marca como desactualizado y sus exportaciones quedan
bloqueadas hasta recalcular.

## Interfaz y navegación

### Pantalla inicial

La aplicación abre un catálogo con todas las capacidades previstas:

- Equilibrio ideal, habilitado;
- Equilibrio no ideal, deshabilitado;
- McCabe–Thiele, deshabilitado;
- Fenske–Underwood–Gilliland, deshabilitado;
- Hunter–Nash, deshabilitado;
- Temperaturas de burbuja y rocío, deshabilitado.

Las tarjetas deshabilitadas muestran `Próximamente` y no reaccionan al toque.

### Laboratorio ideal

La pantalla utiliza la estructura aprobada `Laboratorio continuo`:

```text
┌────────────────────────────┐
│ ←  Equilibrio ideal        │
├────────────────────────────┤
│ Componente 1               │
│ [ Benceno              ▾ ] │
│ Componente 2               │
│ [ Tolueno              ▾ ] │
│ Presión total              │
│ [ 101.325 ] kPa            │
│ [ Calcular equilibrio ]    │
├────────────────────────────┤
│ Resumen | Gráficas | Tabla │
├────────────────────────────┤
│ contenido desplazable      │
├────────────────────────────┤
│ ▾ Ver procedimiento        │
│ [Exportar PDF] [Excel]     │
└────────────────────────────┘
```

El caso de uso ordena las selecciones mediante el punto normal de ebullición
almacenado: `A` es el componente de menor temperatura y `B` el de mayor. En
caso de igualdad se conserva el orden de selección.

En pantallas anchas, entradas y resultados se distribuyen en dos columnas. La
tabla admite desplazamiento horizontal. El procedimiento es retráctil y usa
`ft.Markdown` con LaTeX.

## Identidad visual

La dirección aprobada se denomina `Columna sobre papel`: conserva la atmósfera
del splash en cabeceras y utiliza superficies claras para lectura prolongada.

| Token | Color | Uso |
|---|---:|---|
| Midnight column | `#061827` | cabeceras y navegación |
| Process blue | `#087CA4` | acciones y serie líquida |
| Vapor cyan | `#20C9D2` | firma visual y serie vapor |
| Heat amber | `#F0A33A` | estados destacados |
| Lab paper | `#F7FBFC` | superficie de trabajo |
| Graphite | `#173240` | texto y ejes |

La cabecera incorpora una curva de equilibrio fina como gesto distintivo. El
efecto queda restringido a esa zona para conservar claridad en tablas,
ecuaciones y gráficas.

Se utiliza Roboto para títulos y cuerpo, con variaciones de peso y espaciado, y
la fuente monoespaciada del sistema para valores y unidades. No se descargan ni
añaden fuentes externas.

La interfaz es móvil primero, mantiene foco visible y contraste suficiente, y
limita el movimiento a transiciones útiles respetando la preferencia de
movimiento reducido.

## Gráficas Flet

La UI usa `flet-charts` y construye ambas gráficas desde
`IdealEquilibriumResult`:

1. diagrama `x_A` frente a `y_A`, con la recta `y=x`;
2. diagrama de temperatura frente a `x_A` y `y_A`.

Los ejes incluyen etiquetas y unidades. La leyenda diferencia la fase líquida
en azul y la fase vapor en rojo, conforme a las instrucciones específicas del
módulo. Los datos nunca se recuperan leyendo posiciones de la gráfica.

## Procedimiento

El procedimiento muestra:

1. presión total;
2. componentes y constantes Antoine;
3. cálculo de ambas temperaturas de ebullición;
4. intervalo y paso de temperatura;
5. ecuación Antoine;
6. ecuaciones de `x_A`, `y_A` y `alpha`;
7. una iteración completa representativa.

No se imprimen todas las iteraciones. El constructor recibe el resultado y
produce Markdown con LaTeX sin ejecutar cálculos termodinámicos nuevos.

## Exportación PDF

El PDF se genera con `fpdf2` e incluye:

- entradas y componentes;
- constantes utilizadas;
- temperaturas de ebullición;
- tabla de resultados con unidades;
- ambas gráficas vectoriales construidas desde el resultado estructurado;
- procedimiento resumido.

La paginación evita cortes ilegibles. El exportador recibe el resultado y el
procedimiento, dibuja el dominio completo sin capturas Flet y no ejecuta el
solver.

## Exportación Excel

El libro Excel es un modelo calculable, no una copia estática de la tabla Flet.
Se genera con `openpyxl` y contiene:

- hoja de entradas y constantes;
- tabla con encabezados y unidades;
- fórmulas de Excel para temperatura, `Psat_A`, `Psat_B`, `x_A`, `y_A` y
  `alpha`;
- referencias absolutas a las celdas de entradas y constantes cuando
  corresponda;
- solicitud de recálculo automático al abrir el libro;
- dos gráficos de dispersión nativos.

Un ejemplo de fórmula generada es:

```text
=EXP($B$5-$B$6/(A12+$B$7))
```

Los gráficos son `ScatterChart`:

1. `x_A` frente a `y_A`, junto con la recta de 45 grados;
2. temperatura frente a `x_A` y `y_A`.

Todas las series usan líneas suavizadas, marcadores, leyendas y títulos de ejes.
Excel no recibe capturas PNG de las gráficas. El exportador puede usar la
estructura del resultado para determinar las filas necesarias, pero las celdas
calculadas deben contener fórmulas, no valores copiados desde Flet.

## Generación y uso compartido

Cada acción sigue este flujo:

```text
Exportar PDF o Excel
        ↓
generar bytes y nombre del archivo
        ↓
crear ShareFile.from_bytes(...)
        ↓
Share.share_files(...)
        ↓
selector nativo de la plataforma
```

La versión instalada de Flet `1.0.0` expone `Share.share_files()` y
`ShareFile.from_bytes()`. Si compartir no está disponible, la UI conserva el
archivo generado y ofrece la alternativa de descarga admitida por la
plataforma.

## Estrategia de pruebas

### Dominio

- `Psat(T)` y temperatura de ebullición;
- presión atmosférica y una presión distinta;
- ancla benceno–tolueno de Fase 0;
- extremos `(0,0)` y `(1,1)`;
- paso nominal con extremo final explícito;
- composiciones, volatilidad y tolerancias;
- presión inválida, componentes repetidos y casos degenerados.

### Aplicación y datos

- integración con repositorios de Fase 1;
- Antoine ausente o incompleto;
- SQLite permanece en modo de solo lectura.

### Presentación

- el procedimiento contiene entradas, ecuaciones y una iteración;
- las series de las gráficas proceden del resultado;
- cambiar entradas invalida el estado;
- únicamente Equilibrio ideal está habilitado en el catálogo;
- navegación inicio, módulo ideal e inicio.

### Excel

- fórmulas y referencias;
- encabezados y unidades;
- configuración de recálculo;
- dos gráficos `ScatterChart`;
- series suavizadas, marcadores, leyendas y títulos.

Las pruebas inspeccionan la estructura del libro. No dependen de que
`openpyxl` evalúe fórmulas.

### PDF y compartir

- firma y estructura básica del PDF;
- contenido requerido y paginación;
- ambas gráficas incluidas;
- nombre, MIME y bytes entregados al servicio nativo;
- cancelación e indisponibilidad controladas.

### UI

- construcción de controles sin errores;
- smoke test web;
- revisión visual en tamaño móvil y ancho.

## Criterios de aceptación

La Fase 2 queda cerrada cuando:

1. la suite completa está verde;
2. se conserva el ancla numérica de Fase 0;
3. ningún cálculo termodinámico reside en callbacks Flet;
4. procedimiento, gráficas y PDF reutilizan el resultado actual;
5. Excel usa fórmulas y dos gráficos nativos, no imágenes;
6. cada exportación abre inmediatamente el selector nativo para compartir;
7. la interfaz funciona en web de desarrollo y está diseñada para Android;
8. SQLite se mantiene en modo de solo lectura;
9. no se introducen dependencias nuevas;
10. los cambios quedan en commits atómicos y el árbol final está limpio.
