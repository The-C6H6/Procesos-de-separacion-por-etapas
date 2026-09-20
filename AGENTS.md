# Procesos de separación por etapas

Aplicación para Universitarios estudiantes de Ingeniería Quimica Industrial.
Es una app para telefonos Android.
Dicha app esta diseñada para desarrollar gráficas de equilibrio tanto ideales como no ideales, método de McCabe Thiele, Metodo Fenkse Underwood Guilland, método Hunter-Nash, calculos de puntos de Burbuja y Rocío.  
Junto al precimiento seguido, cálculos y generación de archivos en PDF o EXCEL con capacidad de compartir los valores como app nativa de Flet.
Este archivo funciona como punto de entrada para las instrucciones modulares del proyecto.

## Instrucciones

-   @agents/IDEAL/equilibrio_ideal.md : cálculo de equilibrio ideal, tablas, gráficas y exportaciones.
-   @agents/NO_IDEAL/equilibrio_no_ideal.md : cálculo de equilibrio no ideal con coeficientes de actividad.
-   @agents/McCabeThiele/mccabe_thiele_v1.md : solver de McCabe--Thiele.
-   @agents/FUG/FUG.md : solver de Fenkse Underwood Guilland.
-   @agents/Punto_de_burbuja_Rocio/temperaturas_burbuja_rocio.md : Solver Temperaturas de burbuja y rocío.
-   @agents/Hunter_Nash/Hunter_Nash.md : solver de Hunter_Nash

## Stack

- **Interfáz gráfica**: Flet.
- **estión de dependencias y entorno virtual** : uv.
- **Generación de PDFs**: PyPDF2.
- **Generación de Excel**: openpyxl
- **Solución de ecuaciónes complejas**: scipy.optimize.brentq
- **Manejo de Rutas del sistema**: os.
- **Gráficas**: flet-charts

## Setup

### Pruebas de visualización con servidor MCP

```bash
uv run flet run --web --port 8501                              #Uso real en producción
```

## Estilo

Utilizar async/await únicamente cuando exista una operación que realmente se beneficie de asincronía.

No convertir funciones matemáticas puras en funciones asíncronas innecesariamente.

Los cálculos locales de:

Antoine;
Fenske;
Underwood;
Gilliland;
Kirkbride;
McCabe-Thiele;
Hunter-Nash;

deben permanecer síncronos salvo que exista una razón técnica concreta para cambiarlo.

## Tests

- pytest.
- Puedes usar los datos disponibles dentro de la base de datos de SQlite sin embargo esta prohibida cualquier acción de modificación o eliminación de datos.

## Límites

- SELECT permitido
- INSERT / UPDATE / DELETE / DROP / ALTER / REPLACE prohibidos
