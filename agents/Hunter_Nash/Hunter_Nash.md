# Extracción Líquido-Líquido

Este archivo contiene el contexto, reglas de dominio y criterios de diseño
del módulo de **Extracción Líquido-Líquido** de la aplicación.

No implementar todo lo descrito en este archivo automáticamente.

Este documento debe utilizarse como contexto cuando una tarea del proyecto
esté relacionada con:

- diagramas ternarios;
- equilibrio líquido-líquido;
- curva binodal;
- líneas de reparto;
- extracción de una etapa;
- curva conjugada;
- interpolación o extrapolación de líneas de reparto;
- método de Hunter-Nash;
- extracción multietapa en contracorriente.

---

# Objetivo del módulo

El módulo debe permitir resolver y representar problemas de
extracción líquido-líquido utilizando datos de equilibrio ternario.

La aplicación está dirigida principalmente a estudiantes de
Ingeniería Química Industrial y debe funcionar adecuadamente
en dispositivos Android mediante Flet.

La interfaz debe priorizar:

- claridad;
- facilidad de uso;
- visualización limpia;
- procedimiento comprensible;
- separación entre cálculo y representación gráfica.

Evitar saturar la pantalla con construcciones gráficas auxiliares.

---

# Componentes del sistema

Trabajar con tres componentes genéricos:

- A
- B
- C

El usuario debe poder indicar sus nombres.

Ejemplos:

    A = Acetona
    B = TCE
    C = Agua

o:

    A = Cloroformo
    B = Ácido acético
    C = Agua

No hardcodear sustancias específicas dentro de la lógica matemática.

Cada composición ternaria debe cumplir:

    xA + xB + xC = 1

o, si se trabaja en porcentaje:

    %A + %B + %C = 100

Internamente es preferible normalizar las composiciones a fracción.

---

# Datos de equilibrio

El usuario proporcionará los datos experimentales necesarios
para construir el diagrama ternario.

La entrada principal será una tabla editable similar a una hoja de Excel.

Cada fila representará una línea de reparto experimental y contendrá
las composiciones de las dos fases en equilibrio.

Formato conceptual:

| # | Extracto A | Extracto B | Extracto C | Refinado A | Refinado B | Refinado C |
|---|------------|------------|------------|------------|------------|------------|
| 1 |            |            |            |            |            |            |
| 2 |            |            |            |            |            |            |
| 3 |            |            |            |            |            |            |

Cada fila define:

    Extracto_i <------> Refinado_i

y representa una línea de reparto.

La aplicación debe validar los valores antes de utilizarlos.

---

# Diagrama ternario

Utilizar `python-ternary` para la representación del diagrama ternario,
salvo que exista una razón técnica para utilizar otra solución.

`python-ternary` debe utilizarse principalmente como herramienta
de visualización.

La lógica matemática no debe depender directamente de la gráfica.

El diagrama debe poder mostrar:

- vértices A, B y C;
- nombres de los componentes;
- puntos experimentales;
- curva binodal;
- líneas de reparto;
- puntos calculados;
- construcciones correspondientes a Hunter-Nash.

---

# Curva binodal

Los extremos de las líneas de reparto proporcionados por el usuario
deben utilizarse para construir la curva binodal o curva de equilibrio.

La curva está formada por:

- rama del extracto;
- rama del refinado.

Los puntos deben ordenarse correctamente antes de conectarse.

La representación matemática de la curva debe permitir posteriormente:

- interpolaciones;
- intersecciones recta-curva;
- búsqueda de puntos de equilibrio;
- resolución del método Hunter-Nash.

No limitar la curva a una representación puramente visual.

---

# Líneas de reparto

Las líneas de reparto conectan las composiciones del extracto y refinado
que se encuentran en equilibrio.

Representar conceptualmente cada línea como:

    TieLine:
        extract
        raffinate

Las líneas experimentales pueden mostrarse en el diagrama.

Sin embargo, deben poder ocultarse mediante la interfaz para evitar
saturar la gráfica.

Ejemplo:

    [ ] Mostrar líneas de reparto

---

# Extracción de una etapa

Para una alimentación F y un solvente S:

    M = F + S

La composición del punto de mezcla debe obtenerse mediante balance
de materia.

Para cada componente i:

    x_i,M = (F*x_i,F + S*x_i,S) / (F + S)

El punto M debe representarse sobre el diagrama ternario.

Una línea de reparto que pase por M permite determinar las composiciones:

    E = extracto
    R = refinado

Posteriormente los flujos de ambas fases se determinan mediante
balances de materia.

Balance global:

    F + S = E + R

Balance por componente:

    (F + S)*x_i,M = E*x_i,E + R*x_i,R

La gráfica determina visualmente la posición de los estados,
pero los balances deben resolverse matemáticamente.

---

# Líneas de reparto no disponibles

En algunos problemas no existirá una línea de reparto experimental
que pase exactamente por el punto requerido.

Esto ocurre, por ejemplo, cuando se necesita una línea de reparto
que pase por:

- M;
- E1;
- E2;
- otros puntos generados durante Hunter-Nash.

En estos casos debe utilizarse la información de las líneas de reparto
existentes para obtener una nueva línea mediante interpolación o,
cuando sea necesario, extrapolación.

El material académico utiliza la construcción de una
**curva conjugada** para este propósito.

La aplicación debe reproducir numéricamente esta lógica.

---

# Curva conjugada

La curva conjugada es una herramienta auxiliar utilizada para
generar líneas de reparto adicionales a partir de las líneas
experimentales existentes.

IMPORTANTE:

La construcción gráfica completa de la curva conjugada
NO debe mostrarse por defecto en la interfaz.

No mostrar en la pantalla principal:

- todas las líneas paralelas auxiliares;
- todas las intersecciones utilizadas para construir la curva;
- todas las construcciones geométricas intermedias.

Estas operaciones deben realizarse internamente.

El usuario únicamente necesita observar el resultado:

    punto requerido
          ↓
    línea de reparto estimada
          ↓
    extracto + refinado

Esto evita saturar el diagrama ternario en una pantalla móvil.

Cuando una línea haya sido calculada mediante aproximación,
distinguir entre:

- experimental;
- interpolada;
- extrapolada.

---

# Método de Hunter-Nash

Hunter-Nash se utiliza para determinar el número de etapas de equilibrio
necesarias en una extracción líquido-líquido en contracorriente.

El método utiliza:

- balances de materia;
- datos de equilibrio;
- curva binodal;
- líneas de reparto;
- punto de mezcla M;
- punto de operación P.

El sistema general contiene:

    F
    S
    E1
    E2
    ...
    EN

y:

    R1
    R2
    ...
    RN

donde RN representa el refinado final deseado.

---

# Solvente mínimo

Cuando el problema requiera calcular el flujo mínimo de solvente,
determinar:

    Smin

utilizando la construcción correspondiente del diagrama ternario
y la regla de la palanca.

Posteriormente puede utilizarse una relación:

    S = factor * Smin

Ejemplo:

    S = 1.5 * Smin

El ejemplo académico de referencia utiliza aproximadamente:

    Smin = 233 kg/h

y:

    S ≈ 350 kg/h

para una relación de 1.5 veces el mínimo.

Estos valores son aproximados porque el procedimiento original
se obtiene gráficamente. El material reporta este procedimiento
como parte del cálculo de Hunter-Nash. 

---

# Punto de mezcla M en Hunter-Nash

Para el flujo de solvente operativo:

    M = F + S

La composición de M debe determinarse mediante balances.

Representar M en el diagrama.

---

# Obtención de E1

Unir matemáticamente:

    M ----- RN

y prolongar la recta hasta intersectar la rama del extracto
de la curva binodal.

La intersección corresponde a:

    E1

No obtener E1 leyendo manualmente coordenadas de una imagen.

---

# Punto de operación P

El punto P se determina mediante la intersección de:

    S ----- RN

y:

    F ----- E1

Por tanto:

    P = intersection(S-RN, F-E1)

El punto P permanece fijo durante el procedimiento de Hunter-Nash.

Debe mostrarse claramente en la gráfica final.

---

# Escalonamiento Hunter-Nash

A partir de E1:

    E1 --equilibrio--> R1

Después utilizar el punto de operación:

    R1 ----- P

La prolongación de esta recta hasta la rama del extracto permite obtener:

    E2

Después:

    E2 --equilibrio--> R2

y nuevamente:

    R2 ----- P ----- E3

Continuar:

    E1 -> R1
    R1 -> P -> E2

    E2 -> R2
    R2 -> P -> E3

    E3 -> R3
    R3 -> P -> E4

    ...

hasta alcanzar la composición especificada para:

    RN

El número de pares de equilibrio requeridos determina
el número de etapas teóricas.

El ejemplo académico proporcionado obtiene aproximadamente
5 etapas. 

---

# Representación gráfica de Hunter-Nash

En esta parte sí deben mostrarse los elementos importantes
del procedimiento.

Mostrar:

- curva binodal;
- F;
- S;
- M;
- RN;
- E1;
- P;
- R1;
- E2;
- R2;
- E3;
- R3;
- etc.;
- líneas correspondientes al escalonamiento.

Estas líneas son importantes porque permiten al estudiante
comprender visualmente cómo se obtiene el número de etapas.

---

# Elementos que NO deben mostrarse

No incluir simultáneamente todas las construcciones utilizadas
para generar la curva conjugada.

Evitar:

- líneas auxiliares innecesarias;
- paralelas utilizadas únicamente para cálculos internos;
- intersecciones auxiliares;
- elementos gráficos que no intervengan directamente
  en la interpretación del resultado final.

La prioridad es mantener el diagrama legible en una pantalla móvil.

---

# Controles de visualización

Cuando sea posible proporcionar opciones como:

    [x] Curva binodal
    [ ] Puntos experimentales
    [ ] Líneas de reparto
    [x] Hunter-Nash
    [x] Etiquetas
    [ ] Cuadrícula

El usuario debe decidir cuánta información visualizar.

---

# Flujo de interfaz recomendado

La funcionalidad debe dividirse conceptualmente en etapas.

## 1. Datos de equilibrio

El usuario introduce la tabla.

        ↓

## 2. Diagrama ternario

Se generan:

- puntos;
- curva binodal.

        ↓

## 3. Problema

El usuario introduce:

- F;
- composición de F;
- S o relación S/Smin;
- composición de S;
- composición objetivo RN.

        ↓

## 4. Cálculo

La aplicación obtiene internamente:

- M;
- Smin cuando aplique;
- E1;
- P;
- E_i;
- R_i;
- número de etapas.

        ↓

## 5. Resultado

Mostrar principalmente:

- diagrama ternario;
- número de etapas;
- Smin;
- solvente operativo;
- resultados principales.

---

# Interfaz móvil

La aplicación se ejecutará principalmente en Android.

No colocar:

- gráfica;
- tabla extensa;
- procedimiento completo;
- balances;
- controles;

todos simultáneamente en la misma pantalla.

La vista principal debe mantener el diagrama limpio.

Los resultados detallados deben abrirse mediante acciones como:

    Ver resultados

    Ver procedimiento

    Exportar PDF

    Exportar Excel

---

# Tabla de resultados

Cuando el usuario solicite ver los resultados detallados,
mostrar una tabla similar a:

| Etapa | R_A | R_B | R_C | E_A | E_B | E_C | R | E |
|------:|----:|----:|----:|----:|----:|----:|---:|---:|
| 1     |     |     |     |     |     |     |   |   |
| 2     |     |     |     |     |     |     |   |   |
| 3     |     |     |     |     |     |     |   |   |

No es necesario mantener esta tabla visible debajo del
diagrama de forma permanente.

---

# Exportación

El módulo debe ser compatible con la arquitectura general
de exportación de la aplicación.

Debe ser posible generar posteriormente:

- Excel;
- PDF.

Los archivos deben poder contener:

- datos del sistema;
- datos experimentales;
- composiciones;
- resultados;
- balances;
- etapas;
- gráfica ternaria.

El PDF puede incluir un procedimiento más detallado que
el mostrado en la interfaz móvil.

---

# Separación cálculo / gráfica

Regla fundamental del módulo:

> El cálculo genera la gráfica.
> La gráfica no debe generar el cálculo.

Las posiciones de:

- M;
- E;
- R;
- E1;
- R1;
- E2;
- R2;
- P;

deben obtenerse mediante operaciones numéricas y geométricas.

Después se representan utilizando `python-ternary`.

Evitar depender de píxeles, coordenadas visuales o lectura
manual del gráfico.

---

# Geometría

La implementación debería poder soportar operaciones como:

    ternary_to_cartesian()

    cartesian_to_ternary()

    line_intersection()

    line_curve_intersection()

    interpolate_binodal()

    interpolate_tie_line()

Estas funciones pertenecen a la lógica matemática y no
a la capa de interfaz.

---

# Validaciones

Validar como mínimo:

- composición ternaria válida;
- valores negativos;
- valores mayores a la unidad;
- datos de equilibrio insuficientes;
- líneas de reparto incompletas;
- flujos negativos;
- intersecciones inexistentes;
- imposibilidad de alcanzar RN;
- errores de convergencia.

Utilizar tolerancias para operaciones con números flotantes.

---

# Precisión de los datos académicos

Los ejercicios del material de referencia utilizan resultados
obtenidos gráficamente.

Por esta razón:

- algunas coordenadas son aproximadas;
- puede existir redondeo;
- no exigir coincidencia numérica exacta con las diapositivas.

Utilizar estos ejercicios como referencias y casos de prueba,
no como valores exactos universales.

---

# Regla de implementación

Este archivo proporciona contexto del dominio.

Cuando una tarea invoque este módulo:

1. identificar qué parte concreta se solicita;
2. modificar únicamente los componentes necesarios;
3. reutilizar la arquitectura existente;
4. mantener separada la lógica matemática de Flet;
5. no implementar funcionalidades adicionales no solicitadas;
6. conservar compatibilidad con Android;
7. agregar pruebas para la funcionalidad modificada.

No implementar automáticamente todo Hunter-Nash o todo el módulo
de extracción líquido-líquido únicamente porque este archivo haya
sido referenciado.

# Material de referencia académico

Los archivos ubicados en:

`./references/*`

contienen el material académico original utilizado como referencia para este módulo.

Incluyen ejemplos, diagramas ternarios, líneas de reparto, construcción de curva conjugada, balances de materia y desarrollo del método de Hunter-Nash.

## Uso de estos archivos

Estos documentos deben considerarse como:

- material de consulta;
- referencia académica;
- fuente de ejemplos;
- base para validar procedimientos;
- fuente de casos de prueba aproximados.

No deben interpretarse automáticamente como instrucciones de implementación.

El archivo Markdown actual contiene las reglas principales del módulo y tiene prioridad como especificación de desarrollo.

Consultar los archivos de referencia únicamente cuando sea necesario:

- validar un procedimiento;
- revisar un ejemplo;
- comprobar una ecuación;
- verificar el orden de los pasos;
- reproducir un caso académico;
- entender una construcción gráfica;
- comparar resultados.

## Importante

Los resultados contenidos en los documentos pueden provenir de lecturas gráficas y, por lo tanto, pueden ser aproximados.

No asumir que todas las coordenadas o resultados numéricos son exactos.

Cuando exista diferencia entre:

1. una operación matemática calculada numéricamente;
2. una lectura aproximada obtenida del material gráfico;

priorizar el cálculo numérico correcto, pero conservar el material académico como referencia para verificar que el resultado sea razonablemente consistente.

No cargar ni analizar todos los documentos de referencia en cada tarea si no son necesarios.

Consultar únicamente los archivos relevantes para la funcionalidad que se esté desarrollando.
