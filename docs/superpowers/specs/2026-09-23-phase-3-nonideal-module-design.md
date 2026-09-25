# Phase 3 Nonideal Module Design

## Objetivo

Implementar el módulo completo de equilibrio no ideal binario con el modelo de
Van Laar. La fase tendrá paridad funcional con el módulo ideal: selección de
componentes, cálculo, tabla, gráficas, procedimiento, reporte PDF vectorial,
libro Excel calculable y flujo nativo para compartir archivos.

La aplicación continúa dirigida principalmente a Android mediante Flet. La
ejecución web se mantiene como entorno de desarrollo y verificación.

## Alcance

La Fase 3 incluye:

1. habilitar Equilibrio no ideal en el catálogo de métodos;
2. dos selectores dependientes que solo permitan pares compatibles;
3. asignación automática de los componentes A y B por volatilidad;
4. equilibrio no ideal mediante Antoine, Van Laar y `scipy.optimize.brentq`;
5. tabla completa de resultados y validaciones físicas;
6. diagramas `x-y` y `T-x-y`;
7. procedimiento resumido con Markdown y LaTeX;
8. reporte PDF con gráficas vectoriales;
9. libro Excel híbrido con fórmulas y gráficas nativas;
10. generación y apertura inmediata del selector nativo para compartir;
11. pruebas de dominio, aplicación, datos, presentación y exportación.

Quedan fuera de esta fase McCabe–Thiele, FUG, Hunter–Nash y temperaturas de
burbuja y rocío. Sus tarjetas permanecen deshabilitadas con la etiqueta
`Próximamente`.

## Decisiones aprobadas

### Arquitectura feature-first por capas

El módulo se implementa como una feature independiente. Reutiliza los
repositorios y servicios compartidos existentes, pero no introduce cálculos no
ideales dentro del módulo ideal ni duplica su código completo.

```text
src/destilacion_playstore/
├── domain/
│   ├── components/
│   └── thermodynamics/
├── infrastructure/
│   └── database/
│       └── interaction_repository.py
├── presentation/
│   ├── home/
│   └── shared/
└── features/
    ├── ideal/
    └── nonideal/
        ├── domain/
        │   ├── models.py
        │   ├── validation.py
        │   ├── van_laar.py
        │   └── solver.py
        ├── application/
        │   └── calculate_nonideal_equilibrium.py
        ├── presentation/
        │   ├── state.py
        │   ├── chart_data.py
        │   ├── charts.py
        │   ├── procedure.py
        │   └── view.py
        └── infrastructure/
            ├── excel_exporter.py
            └── pdf_exporter.py
```

La estructura exacta puede dividirse si una responsabilidad lo requiere, sin
alterar las fronteras entre dominio, aplicación, presentación, exportación y
acceso a datos.

### Responsabilidades

- `van_laar.py` contiene funciones puras para calcular los coeficientes de
  actividad.
- El solver recibe propiedades y parámetros ya recuperados; no consulta
  SQLite, no importa Flet y no genera archivos.
- El caso de uso consulta repositorios, determina A y B, orienta el par Van
  Laar y ejecuta el solver.
- El estado de presentación conserva el último resultado válido y lo marca
  como desactualizado cuando cambia cualquier entrada.
- Las gráficas, el procedimiento y los exportadores consumen el mismo resultado
  estructurado, sin volver a ejecutar el solver.
- La vista coordina controles, validaciones visibles, navegación y el servicio
  nativo para compartir.
- Los elementos visuales compartidos solo se extraen cuando exista una
  abstracción pequeña y estable. No se modifica el diseño aprobado del módulo
  ideal para construir esta fase.

## Acceso a datos y selección de componentes

`src/data/propiedades.db` permanece como única fuente de propiedades. Se abre
en modo de solo lectura mediante la infraestructura existente y su ruta se
resuelve desde `__file__`.

`InteractionRepository` ya proporciona:

- `list_ready_pairs()`, para recuperar pares con la información requerida;
- `get_van_laar_pair()`, que orienta `A12/A21` en memoria cuando el orden
  solicitado es inverso al almacenado;
- `check_pair_capabilities()`, para validar las capacidades del par.

La aplicación derivará las opciones compatibles a partir de esos contratos o
añadirá una consulta parametrizada de solo lectura al mismo repositorio si
resulta necesaria. No duplicará pares ni parámetros en constantes de Python.

### Selectores dependientes

La pantalla presenta `Componente 1` y `Componente 2`; el usuario no selecciona
directamente A y B.

1. `Componente 1` muestra únicamente componentes que participan en al menos un
   par Van Laar listo para el cálculo.
2. `Componente 2` inicia vacío y deshabilitado.
3. Al elegir el primer componente, el segundo selector se habilita y muestra
   solo sus pares compatibles.
4. Si cambia el primer componente y la selección actual del segundo deja de ser
   compatible, se borra el segundo valor.
5. Si se limpia el primer componente, se limpia y deshabilita el segundo.
6. Los cambios invalidan el resultado anterior y bloquean las exportaciones
   hasta volver a calcular.

### Asignación de A y B

El caso de uso compara las temperaturas normales de ebullición almacenadas:

- A es el componente más volátil, con menor temperatura normal de ebullición;
- B es el componente menos volátil, con mayor temperatura normal de ebullición;
- si ambas temperaturas son iguales, se conserva el orden de selección.

Después de asignar A y B se solicita el par Van Laar en ese mismo orden. El
repositorio intercambia `A12/A21` en memoria cuando la fila de SQLite tiene el
orden opuesto. La fila original nunca se modifica.

## Modelo y flujo de cálculo

```text
Componente 1
      ↓
pares Van Laar compatibles
      ↓
Componente 2 + presión
      ↓
validación y propiedades SQLite
      ↓
orden automático A/B y parámetros orientados
      ↓
solver puro Antoine + Van Laar + brentq
      ↓
NonidealEquilibriumResult
   ├── resumen y tabla
   ├── gráficas
   ├── procedimiento
   ├── PDF vectorial
   └── Excel híbrido
```

`NonidealEquilibriumResult` es inmutable y contiene, al menos:

- componentes seleccionados y orden termodinámico A/B;
- presión total;
- constantes Antoine y sus intervalos de validez;
- parámetros Van Laar orientados `A12/A21`;
- intervalo común de temperatura;
- once puntos para `x_A = 0.0, 0.1, ..., 1.0` en general;
- 101 puntos para `x_A = 0.00, 0.01, ..., 1.00` exclusivamente en el par
  1-propanol--agua;
- advertencias numéricas controladas, cuando correspondan.

Cada punto contiene:

```text
x_A, x_B, gamma_A, gamma_B, T,
Psat_A, Psat_B, y_A, y_B, residual
```

## Convenciones matemáticas

### Antoine

Se mantiene la convención del proyecto:

```text
ln(Psat [kPa]) = A - B / (T [°C] + C)
```

Los intervalos declarados de Antoine se conservan como metadatos y no limitan
el cálculo. El intervalo numérico de búsqueda se construye de forma dinámica.

### Van Laar

Para `x_B = 1 - x_A`:

```text
ln(gamma_A) = A12 [A21 x_B / (A12 x_A + A21 x_B)]²
ln(gamma_B) = A21 [A12 x_A / (A12 x_A + A21 x_B)]²
```

El denominador debe ser finito y no degenerado. Los coeficientes de actividad
resultantes deben ser positivos y finitos.

### Temperatura de saturación

Para cada composición interior se resuelve con `scipy.optimize.brentq`:

```text
f(T) = gamma_A x_A Psat_A(T)
     + gamma_B x_B Psat_B(T)
     - P_total
```

La raíz se acota mediante un intervalo numérico construido a partir de las
singularidades de Antoine y las temperaturas de ebullición puras. El límite
superior se amplía hasta encontrar un cambio de signo. Los intervalos de
validez declarados en SQLite se conservan como metadatos, pero no limitan ni
rechazan el cálculo. Si no existe cambio de signo, la raíz no converge o el
resultado no es físico, se detiene el cálculo completo y se muestra un error
controlado. No se omite la composición fallida ni se devuelve una curva parcial.

Después de obtener la temperatura:

```text
y_A = gamma_A x_A Psat_A / P_total
y_B = gamma_B x_B Psat_B / P_total
```

Se valida, con tolerancias numéricas explícitas, que las fracciones estén en
`[0, 1]`, que `y_A + y_B = 1` y que el residual sea cercano a cero.

### Extremos

Los extremos forman parte completa de la tabla y no requieren `brentq`:

```text
x_A = 0:
  x_B = 1, y_A = 0, y_B = 1
  T = Tboil_B, gamma_A = exp(A12), gamma_B = 1

x_A = 1:
  x_B = 0, y_A = 1, y_B = 0
  T = Tboil_A, gamma_A = 1, gamma_B = exp(A21)
```

Las temperaturas puras se calculan con las constantes Antoine sin validar sus
intervalos declarados.

## Validación y errores

Se validan explícitamente:

- dos componentes seleccionados y distintos;
- compatibilidad del par y disponibilidad de Van Laar;
- temperaturas normales de ebullición disponibles para ordenar A/B;
- constantes Antoine y parámetros Van Laar completos y finitos;
- presión total positiva y finita;
- intervalo numérico de búsqueda finito y sin singularidades de Antoine;
- denominadores Van Laar no degenerados;
- presiones, coeficientes, composiciones y temperaturas físicas;
- raíz acotada y convergencia para cada punto interior;
- cierre de la fase vapor y residual dentro de tolerancia.

Los errores esperados usan excepciones específicas. La UI distingue al menos:
entrada inválida, par incompatible, propiedad faltante, raíz
no acotada, falta de convergencia, resultado matemáticamente inválido y error
de exportación. Nunca se muestra un traceback al usuario final.

Mientras un cálculo o una exportación está activo, la acción correspondiente
se deshabilita para evitar ejecuciones duplicadas.

## Interfaz y navegación

La tarjeta `Equilibrio no ideal` pasa a estar habilitada en la pantalla inicial.
Las tarjetas de fases posteriores continúan deshabilitadas.

El laboratorio no ideal conserva el patrón visual móvil primero aprobado en la
Fase 2:

```text
┌────────────────────────────┐
│ ←  Equilibrio no ideal     │
├────────────────────────────┤
│ Componente 1               │
│ [ selección            ▾ ] │
│ Componente 2               │
│ [ compatibles          ▾ ] │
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

El resumen hace visible qué selección fue asignada a A y B. En pantallas
anchas, entradas y resultados se distribuyen en columnas; en móvil conservan
una sola columna. La tabla admite desplazamiento horizontal.

La identidad visual mantiene `Columna sobre papel` y respeta las correcciones
visuales actuales del módulo ideal: cuadrícula legible, tooltips, leyendas y
espaciado suficiente. La implementación no revierte ni altera esos cambios.

## Gráficas Flet

Las gráficas se construyen exclusivamente desde el resultado:

1. diagrama `x_A` frente a `y_A`, con la recta `y=x`;
2. diagrama `T` frente a `x_A` y `y_A`.

Ambas muestran el dominio completo, cuadrícula, marcadores, tooltips, leyenda y
etiquetas legibles. El eje vertical de `T-x-y` muestra valores de temperatura
con unidad `°C`; su eje horizontal se etiqueta `x_A, y_A [-]`. La fase líquida
se representa en azul/cian y la fase vapor en rojo, siguiendo el lenguaje
visual existente.

La gráfica nunca se usa como fuente de datos y no ejecuta cálculos
termodinámicos.

## Procedimiento

El procedimiento se genera como Markdown con LaTeX y muestra:

1. selección original y asignación automática de A/B;
2. presión total;
3. constantes Antoine e intervalo común;
4. parámetros Van Laar ya orientados;
5. ecuaciones de Antoine y Van Laar;
6. ecuación residual resuelta mediante `brentq`;
7. una composición interior representativa con sus resultados;
8. tratamiento analítico de los extremos;
9. verificaciones de cierre y residual.

No se imprimen todas las iteraciones internas de `brentq`. El constructor del
procedimiento recibe el resultado existente y no vuelve a resolver raíces.

## Exportación PDF

El PDF se genera con `fpdf2` e incluye:

- entradas y asignación A/B;
- constantes Antoine y parámetros Van Laar;
- intervalo válido y resultados principales;
- tabla con encabezados y unidades; para el par de muestreo denso muestra
  `x_A = 0.0, 0.1, ..., 1.0`, mientras las gráficas conservan los 101 puntos;
- ambas gráficas dibujadas como vectores desde el resultado estructurado;
- procedimiento resumido y legible.

Las gráficas PDF no son capturas de Flet. Sus márgenes y transformaciones deben
conservar el dominio completo, ejes, marcas, temperaturas y leyendas dentro de
la página. La paginación evita cortar tablas, gráficas o bloques de texto.

## Exportación Excel híbrida

El libro se genera con `openpyxl`. No ejecuta Excel Solver y no intenta
reimplementar `brentq` mediante fórmulas.

Los valores cuya obtención requiere `brentq` se escriben como valores numéricos
calculados por la aplicación:

- temperaturas de saturación de las composiciones interiores.

Los valores derivados mediante operaciones matemáticas directas se escriben
como fórmulas de Excel, incluyendo cuando corresponda:

- `x_B`;
- `gamma_A` y `gamma_B`;
- `Psat_A` y `Psat_B`;
- `y_A` y `y_B`;
- residual y comprobaciones;
- filas de los extremos, salvo entradas almacenadas que sean necesarias.

El libro contiene:

- hoja de entradas, constantes e intervalos;
- tabla con encabezados y unidades;
- los 101 puntos completos para el par de muestreo denso;
- referencias absolutas a celdas de entrada;
- solicitud de recálculo automático al abrir;
- nota visible indicando que un cambio de presión o constantes exige regenerar
  el archivo para recalcular las raíces `brentq`;
- dos `ScatterChart` nativos con líneas suavizadas, marcadores, leyendas y
  títulos de ejes.
- el gráfico T-x-y incluye sus rangos auxiliares ocultos mediante
  `visible_cells_only=False`.

Los gráficos usan las celdas de la tabla; no contienen imágenes PNG. Las
pruebas inspeccionan fórmulas, valores de raíces y estructura del libro, sin
depender de que `openpyxl` evalúe fórmulas.

## Generación y uso compartido

PDF y Excel siguen el mismo flujo:

```text
Exportar
   ↓
generar bytes y nombre
   ↓
ShareFile.from_bytes(...)
   ↓
Share.share_files(...)
   ↓
selector nativo
```

Si la plataforma no admite compartir, se conserva el archivo generado y se
ofrece la alternativa de descarga disponible. Cancelar el selector no se trata
como error de cálculo.

## Estrategia de pruebas

### Dominio

- límites e interiores de Van Laar;
- orientación y significado de `A12/A21`;
- once composiciones generales y 101 composiciones para el par denso,
  incluidos extremos completos;
- raíz de cada punto interior, residual y cierre vapor;
- presión distinta de la atmosférica;
- denominadores degenerados y valores no finitos;
- intervalo común vacío, raíz sin acotar y falta de convergencia;
- ausencia de curvas parciales cuando falla un punto.

### Aplicación y datos

- componente 1 limitado a pares listos;
- filtrado dinámico de componente 2;
- limpieza de una selección incompatible al cambiar componente 1;
- asignación A/B por temperatura normal de ebullición;
- empate que conserva orden de selección;
- parámetros orientados para un par almacenado en orden directo e inverso;
- propiedades ausentes y SQLite de solo lectura.

### Presentación

- tarjeta no ideal habilitada y navegación correcta;
- invalidación del resultado al cambiar entradas;
- tabla y series construidas desde el resultado;
- dominio completo, cuadrícula, tooltips, leyendas y temperaturas visibles;
- líneas Flet no suavizadas y tabla decimada solo para el par denso;
- procedimiento con ecuaciones, intervalo, una raíz representativa y extremos;
- construcción de controles y smoke test web.

### PDF

- firma y contenido básico;
- tabla, unidades y procedimiento;
- dos gráficas vectoriales con dominio completo y sin cortes;
- 101 puntos en las gráficas y once filas en la tabla para el par denso;
- paginación legible.

### Excel

- temperaturas interiores de `brentq` como valores numéricos;
- cálculos directos como fórmulas con referencias correctas;
- nota de regeneración y recálculo automático;
- dos gráficas nativas de dispersión, suavizadas y con marcadores;
- encabezados, unidades, leyendas y títulos.
- los 101 puntos completos en tabla y gráficas para el par denso.

### Compartir

- nombre, MIME y bytes correctos para PDF y Excel;
- apertura inmediata del selector;
- cancelación e indisponibilidad controladas.

## Criterios de aceptación

La Fase 3 queda cerrada cuando:

1. la suite completa, incluidos los 81 tests existentes, está verde;
2. la UI solo permite seleccionar pares Van Laar compatibles;
3. A y B se asignan automáticamente por temperatura normal de ebullición;
4. se generan once puntos en general y 101 para 1-propanol--agua, o se detiene
   todo el cálculo con un error controlado;
5. las raíces interiores usan `brentq` dentro de un intervalo numérico dinámico
   y los rangos declarados de Antoine no bloquean el cálculo;
6. ningún cálculo termodinámico reside en callbacks Flet;
7. tabla, procedimiento, gráficas y exportaciones reutilizan el mismo resultado;
8. el PDF contiene dos gráficas vectoriales completas y legibles;
9. Excel conserva raíces numéricas de `brentq`, usa fórmulas para cálculos
   directos y contiene dos gráficas nativas;
10. PDF y Excel abren el selector nativo para compartir;
11. SQLite permanece en modo de solo lectura y no se duplican propiedades;
12. no se introducen dependencias nuevas;
13. la interfaz funciona en web de desarrollo y está diseñada para Android;
14. los cambios se organizan en commits atómicos y el árbol final queda limpio.
