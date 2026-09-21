# Procesos de separación por etapas

Aplicación educativa para estudiantes universitarios de Ingeniería Química Industrial.

La aplicación está diseñada principalmente para teléfonos Android utilizando Flet.

El sistema permite desarrollar y resolver:

- Gráficas de equilibrio ideal.
- Gráficas de equilibrio no ideal.
- Método de McCabe–Thiele.
- Método de Fenske–Underwood–Gilliland (FUG).
- Método de Hunter–Nash.
- Cálculos de temperaturas de burbuja y rocío.
- Visualización del procedimiento seguido.
- Visualización de cálculos intermedios.
- Generación de archivos PDF.
- Generación de archivos Excel.
- Compartir archivos y resultados utilizando las capacidades nativas disponibles en Flet.

Este archivo funciona como punto de entrada para las instrucciones generales y modulares del proyecto.


## Instrucciones

Los procedimientos específicos de cada módulo se encuentran en:

- `@agents/IDEAL/equilibrio_ideal.md`
  - Cálculo de equilibrio ideal, tablas, gráficas y exportaciones.

- `@agents/NO_IDEAL/equilibrio_no_ideal.md`
  - Cálculo de equilibrio no ideal utilizando coeficientes de actividad.

- `@agents/McCabeThiele/mccabe_thiele_v1.md`
  - Solver del método de McCabe–Thiele.

- `@agents/FUG/FUG.md`
  - Solver del método de Fenske–Underwood–Gilliland.

- `@agents/Punto_de_burbuja_Rocio/temperaturas_burbuja_rocio.md`
  - Solver para temperaturas de burbuja y rocío.

- `@agents/Hunter_Nash/Hunter_Nash.md`
  - Solver del método de Hunter–Nash.


## Jerarquía de instrucciones

Este `AGENTS.md` define las reglas generales del proyecto.

Para implementar, modificar, probar o revisar un método específico, consultar y seguir el archivo correspondiente dentro de `agents/`.

Las instrucciones específicas de cada módulo complementan las reglas generales establecidas en este archivo.

No aplicar ecuaciones, convenciones, aproximaciones o procedimientos de un módulo a otro salvo que esté indicado explícitamente.

No modificar una convención matemática definida en el agente específico de un método sin una instrucción explícita.

Cuando exista alguna duda sobre la implementación de un método, revisar primero su archivo correspondiente antes de asumir el comportamiento esperado.


## Stack

- **Interfaz gráfica:** Flet.
- **Gestión de dependencias y entorno virtual:** uv.
- **Base de datos local:** SQLite mediante `sqlite3` de la biblioteca estándar de Python.
- **Resolución numérica:** SciPy.
- **Resolución simbólica cuando el módulo existente lo requiera:** SymPy.
- **Generación de Excel:** openpyxl.
- **Generación de PDF:** fpdf2.
- **Gráficas:** flet-charts.
- **Representación de fórmulas y procedimiento:** `ft.Markdown` de Flet con LaTeX.
- **Manejo de rutas:** `pathlib`.

No añadir nuevas dependencias sin una necesidad técnica concreta.

No sustituir una dependencia o método numérico definido por un agente específico sin una instrucción explícita.


## Setup

### Ejecución web para desarrollo y pruebas

```bash
uv run flet run --web --port 8501
```

La aplicación final está destinada principalmente a Android.

La ejecución web se utiliza para facilitar el desarrollo, las pruebas y la visualización durante la implementación.


## Entry point

Utilizar:

```text
src/main.py
```

como punto de entrada principal de la aplicación Flet.

La lógica de negocio no debe implementarse directamente dentro de `main.py`.

`main.py` debe encargarse principalmente de:

- inicializar Flet;
- configurar la aplicación;
- cargar la navegación;
- montar la vista inicial;
- conectar los módulos de UI.

La lógica matemática, acceso a datos y exportaciones deben permanecer en módulos separados.


## Estilo

Utilizar `async/await` únicamente cuando exista una operación que realmente se beneficie de asincronía.

No convertir funciones matemáticas puras en funciones asíncronas innecesariamente.

Los cálculos locales de:

- Antoine.
- Fenske.
- Underwood.
- Gilliland.
- Kirkbride.
- McCabe–Thiele.
- Hunter–Nash.
- Equilibrio ideal.
- Equilibrio no ideal.
- Temperaturas de burbuja y rocío.

deben permanecer síncronos salvo que exista una razón técnica concreta para cambiarlo.

Mantener separadas, siempre que sea posible:

1. Interfaz de usuario.
2. Validaciones.
3. Lógica matemática.
4. Acceso a datos.
5. Generación de gráficas.
6. Construcción del procedimiento.
7. Exportación de archivos.

Evitar colocar cálculos termodinámicos directamente dentro de controles o callbacks de la interfaz Flet cuando puedan implementarse como funciones independientes y reutilizables.


## Procedimientos y ecuaciones

Las ecuaciones y procedimientos mostrados al usuario deben representarse preferentemente mediante:

```python
ft.Markdown
```

Utilizar LaTeX cuando corresponda para representar fórmulas matemáticas.

Separar:

```text
solver
   ↓
resultados numéricos
   ↓
formatter / procedure builder
   ↓
Markdown + LaTeX
   ↓
ft.Markdown
```

No mezclar la generación del texto del procedimiento con la lógica matemática cuando pueda evitarse.

El solver debe devolver datos numéricos estructurados.

La capa de presentación debe transformar esos resultados en Markdown.


## Tests

Utilizar:

```text
pytest
```

Probar de manera independiente, cuando corresponda:

- funciones matemáticas;
- validaciones;
- consultas a SQLite;
- selección de componentes;
- propiedades recuperadas desde la base;
- cálculos termodinámicos;
- casos límite;
- errores esperados;
- comportamiento con datos faltantes;
- conversiones para presentación;
- generación de resultados reutilizables.

Los tests pueden utilizar los datos disponibles dentro de la base SQLite.

La base debe tratarse como una fuente de datos de solo lectura durante las pruebas.


# Base de datos SQLite

El proyecto utiliza una base de datos SQLite local con las propiedades necesarias para los cálculos de separación por etapas.

La base de datos se encuentra en:

```text
src/data/propiedades.db
```

Esta base constituye la fuente principal de propiedades físicas y termodinámicas disponibles para la aplicación.


## Datos disponibles

La base contiene, entre otros datos:

- Catálogo de componentes.
- Fórmulas químicas.
- Constantes de Antoine.
- Intervalos de validez de Antoine.
- Temperaturas normales de ebullición cuando estén disponibles.
- Propiedades termofísicas.
- Capacidades caloríficas disponibles.
- Entalpías de vaporización disponibles.
- Masas molares o pesos moleculares.
- Parámetros de interacción binaria de Van Laar.
- Views auxiliares para consultar capacidades y disponibilidad de datos.

No asumir que todos los componentes tienen disponibles todas las propiedades.

Antes de utilizar una propiedad, comprobar su disponibilidad cuando sea necesario.


## Fuente de verdad

La base de datos debe considerarse una fuente de datos de **solo lectura** durante la ejecución normal de la aplicación.

No duplicar innecesariamente sus datos en:

- diccionarios de Python;
- archivos JSON;
- constantes hardcodeadas;
- listas paralelas;
- otras fuentes de datos.

Cuando un cálculo necesite una propiedad disponible en SQLite, utilizar:

```text
src/data/propiedades.db
```

como fuente de verdad.

No hardcodear propiedades termodinámicas que ya existan en la base de datos.


## Arquitectura de acceso a datos

Mantener las consultas SQLite separadas de la interfaz Flet.

No ejecutar SQL directamente desde controles de UI.

Centralizar el acceso a SQLite en una capa de datos o repositorio correspondiente.

Arquitectura conceptual:

```text
Flet UI
   ↓
validación
   ↓
lógica del módulo
   ↓
capa de acceso a datos
   ↓
SQLite
   ↓
src/data/propiedades.db
```

Una estructura válida puede ser:

```text
src/
├── data/
│   └── propiedades.db
│
└── destilacion_playstore/
    ├── database/
    │   ├── __init__.py
    │   ├── connection.py
    │   └── repositories.py
    │
    └── ...
```

Esta estructura puede adaptarse si la arquitectura final requiere otra organización.

La regla obligatoria es mantener el acceso a datos separado de la UI.


## Resolución segura de la ruta de SQLite

No construir la ruta de SQLite utilizando el directorio de trabajo actual.

Evitar:

```python
sqlite3.connect("src/data/propiedades.db")
```

No depender de:

```python
os.getcwd()
Path.cwd()
```

ni del directorio desde el cual se ejecutó:

```bash
uv run ...
```

La ruta debe resolverse a partir de la ubicación real del código mediante:

```python
__file__
```

Si el módulo de conexión se encuentra, por ejemplo, en:

```text
src/destilacion_playstore/database/connection.py
```

puede resolverse:

```python
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[2]
DB_PATH = SRC_DIR / "data" / "propiedades.db"
```

Antes de abrir SQLite, comprobar que el archivo exista:

```python
if not DB_PATH.is_file():
    raise FileNotFoundError(
        f"No se encontró la base de datos SQLite en: {DB_PATH}"
    )
```

La cantidad exacta de niveles utilizada con `parents[...]` puede adaptarse si cambia la ubicación del módulo.

La regla obligatoria es:

```text
resolver propiedades.db desde __file__
```

y nunca depender del directorio de trabajo actual.


## Apertura SQLite en modo solo lectura

La base debe abrirse explícitamente en modo de solo lectura.

Utilizar una URI SQLite con:

```text
mode=ro
```

Ejemplo:

```python
import sqlite3
from pathlib import Path


SRC_DIR = Path(__file__).resolve().parents[2]
DB_PATH = SRC_DIR / "data" / "propiedades.db"


def get_connection() -> sqlite3.Connection:
    if not DB_PATH.is_file():
        raise FileNotFoundError(
            f"No se encontró la base de datos SQLite en: {DB_PATH}"
        )

    uri = f"{DB_PATH.as_uri()}?mode=ro"

    connection = sqlite3.connect(
        uri,
        uri=True,
    )

    connection.execute("PRAGMA query_only = ON")

    return connection
```

Toda consulta de producción debe utilizar esta conexión o una función centralizada equivalente.

No abrir la base con una conexión de escritura si no existe una necesidad explícita autorizada.

No crear automáticamente una base vacía cuando `propiedades.db` no exista.

Si el archivo no se encuentra:

```text
detener la operación
↓
mostrar o registrar un error controlado
↓
no crear una nueva base
```


## Consultas permitidas

Operaciones permitidas:

```sql
SELECT
```

También pueden utilizarse consultas `WITH` cuando sean exclusivamente de lectura.

Las consultas deben utilizar parámetros.

Ejemplo:

```python
cursor.execute(
    """
    SELECT *
    FROM components
    WHERE id = ?
    """,
    (component_id,),
)
```

No construir SQL concatenando directamente entradas del usuario.


## Operaciones prohibidas

No ejecutar:

```sql
INSERT
UPDATE
DELETE
DROP
ALTER
REPLACE
CREATE
```

No modificar:

- valores;
- componentes;
- propiedades;
- tablas;
- views;
- relaciones;
- índices;
- estructura de la base de datos.

No modificar:

```text
src/data/propiedades.db
```

sin una instrucción explícita.


# Servidor MCP SQLite

Durante el desarrollo está disponible el servidor MCP:

```text
sqlite_propiedades
```

Este servidor permite a Codex inspeccionar y consultar la base de datos durante el desarrollo.

El MCP es una **herramienta de desarrollo**.

No forma parte de la arquitectura de producción de la aplicación Android.


## Uso del MCP

Codex puede utilizar `sqlite_propiedades` cuando sea necesario para:

- consultar las tablas disponibles;
- consultar las views disponibles;
- revisar la estructura de la base de datos;
- buscar componentes;
- consultar constantes de Antoine;
- consultar propiedades termofísicas;
- consultar masas molares;
- consultar parámetros de Van Laar;
- comprobar disponibilidad de propiedades;
- comprobar capacidades de un componente;
- comprobar capacidades de un par de componentes;
- verificar consultas SQL antes de implementarlas;
- entender relaciones entre tablas antes de escribir código.

Cuando la estructura o contenido de SQLite pueda comprobarse mediante `sqlite_propiedades`, consultar el MCP en lugar de asumir:

- nombres de tablas;
- nombres de columnas;
- relaciones;
- unidades;
- disponibilidad de propiedades.


## Restricciones del MCP

El MCP `sqlite_propiedades` es exclusivamente de solo lectura.

No utilizarlo para realizar:

```sql
INSERT
UPDATE
DELETE
DROP
ALTER
REPLACE
CREATE
```

No utilizar el MCP para modificar la base de datos.

El MCP tampoco debe convertirse en una dependencia del código de producción.


# Van Laar

Los parámetros de Van Laar almacenados en SQLite tienen un orden definido para:

```text
component_1
component_2
A12
A21
```

El orden de los componentes es significativo.

Si la aplicación solicita el mismo par en el orden almacenado:

```text
component_1 → component_2
```

utilizar:

```text
A12 → A12
A21 → A21
```

Si la aplicación solicita el mismo par en orden inverso:

```text
component_2 → component_1
```

orientar los parámetros en memoria:

```text
A12 solicitado = A21 almacenado
A21 solicitado = A12 almacenado
```

No modificar la fila original de SQLite para realizar esta operación.

El servidor MCP `sqlite_propiedades` ya implementa esta orientación al consultar pares de Van Laar.

La aplicación debe implementar la misma regla dentro de su propia capa de lógica o acceso a datos.

No almacenar un segundo registro duplicado únicamente para representar el orden inverso.


# Android y producción

La aplicación final está destinada principalmente a Android.

El servidor MCP:

```text
sqlite_propiedades
```

solo existe para ayudar durante el desarrollo.

La aplicación Android no debe requerir:

- Codex;
- MCP;
- FastMCP;
- un servidor HTTP local;
- conexión a un servidor MCP.

En producción, el flujo debe ser local:

```text
Aplicación Flet
      ↓
lógica Python
      ↓
capa de datos
      ↓
sqlite3
      ↓
propiedades.db
```

Los cálculos termodinámicos deben poder ejecutarse independientemente de la disponibilidad del servidor MCP.

La base `propiedades.db` es una base de propiedades de solo lectura.

No utilizarla para guardar:

- historial del usuario;
- configuraciones del usuario;
- cálculos recientes;
- archivos exportados;
- preferencias;
- estado mutable de la aplicación.

Si posteriormente se requiere persistencia de datos del usuario, utilizar un almacenamiento separado.


# Gestión de resultados

Los cálculos deben devolver resultados estructurados y reutilizables.

No recalcular únicamente para:

- dibujar una gráfica;
- mostrar el procedimiento;
- exportar PDF;
- exportar Excel;
- compartir resultados.

Flujo esperado:

```text
entradas
   ↓
validación
   ↓
solver
   ↓
resultado estructurado
   ├── UI
   ├── procedimiento
   ├── gráfica
   ├── PDF
   └── Excel
```

Las exportaciones deben reutilizar los resultados ya calculados.


# Gráficas

Utilizar `flet-charts` para las gráficas definidas en los módulos compatibles con esta biblioteca.

La lógica matemática no debe depender de la gráfica.

La regla general es:

```text
el cálculo genera la gráfica
la gráfica no genera el cálculo
```

No obtener valores numéricos leyendo posiciones visuales de una gráfica.

Para Hunter–Nash seguir las instrucciones específicas de:

```text
@agents/Hunter_Nash/Hunter_Nash.md
```

No añadir `python-ternary` u otras dependencias específicas de Hunter–Nash hasta que sean necesarias para implementar ese módulo.


# PDF y Excel

Para Excel utilizar:

```text
openpyxl
```

Para generación de PDF utilizar:

```text
fpdf2
```

No utilizar PyPDF2 como herramienta principal para crear desde cero los reportes de la aplicación.

PyPDF2 puede utilizarse únicamente si posteriormente existe una necesidad real de manipular PDFs ya existentes.

Las exportaciones deben:

- utilizar resultados ya calculados;
- evitar recalcular el solver;
- incluir unidades;
- incluir datos de entrada relevantes;
- incluir resultados principales;
- incluir procedimiento cuando corresponda;
- incluir gráficas cuando el módulo lo requiera;
- ser compatibles con el flujo de compartir archivos en Android.


# Manejo de errores

Los errores esperados deben manejarse de forma controlada.

No mostrar traceback técnico al usuario final.

Distinguir entre:

- error de validación;
- propiedad faltante;
- componente no compatible;
- error de convergencia;
- archivo SQLite no encontrado;
- resultado matemáticamente inválido;
- error de exportación.

Las funciones matemáticas pueden lanzar excepciones específicas o devolver resultados estructurados según convenga a la arquitectura.

La UI debe transformar esos errores en mensajes comprensibles.


# Reglas generales de implementación

- No modificar `src/data/propiedades.db` sin instrucción explícita.
- Abrir `propiedades.db` en modo de solo lectura.
- Resolver la ruta de la base mediante `__file__`.
- No depender del directorio de trabajo actual.
- No crear automáticamente una base SQLite vacía si el archivo no existe.
- No duplicar propiedades existentes en SQLite.
- No hardcodear datos disponibles en SQLite.
- Mantener separada la lógica matemática de la interfaz.
- Mantener separado el acceso a datos de la interfaz.
- Mantener separada la generación del procedimiento del solver cuando sea posible.
- Utilizar consultas SQL parametrizadas.
- Validar las entradas antes de ejecutar cálculos.
- Manejar explícitamente datos faltantes.
- No asumir que todos los componentes son compatibles con todos los métodos.
- No asumir que disponer de Antoine implica disponer de Van Laar.
- No asumir que disponer de Van Laar implica disponer de todas las propiedades termofísicas.
- Consultar el agente específico antes de implementar un método.
- Mantener las funciones matemáticas puras y reutilizables cuando sea posible.
- No introducir nuevas dependencias sin una necesidad técnica concreta.
- No modificar convenciones matemáticas establecidas en los agentes específicos sin instrucción explícita.
- No recalcular resultados únicamente para presentación o exportación.
- Mantener compatibilidad con Android como prioridad.
- Utilizar Markdown de Flet para ecuaciones y procedimiento cuando corresponda.
