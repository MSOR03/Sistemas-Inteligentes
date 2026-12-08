# Guion del video (máx. 6 min, 3 integrantes)

**Indicación del profesor:** el video no debe recorrer el informe ni leer sus números. Debe mostrar
que cada integrante **entiende cómo funciona su técnica y por qué tomamos cada decisión** para
resolver el problema. Por eso, cada bloque sigue el mismo orden:

1. **Qué hace el algoritmo por dentro** (con un dibujo o un ejemplo, no con la tabla del informe).
2. **Por qué lo elegimos** para esta pregunta.
3. **Qué decisiones técnicas tomamos y por qué** (parámetros, validación, errores que evitamos).
4. **Qué aprendimos** (una o dos cifras, no más).
5. **Su límite.**

| Máximo | En la animación | Integrante | Tema |
|---|---|---|---|
| 0:00–2:00 | 0:00–1:53 | Integrante 1 | Problema, enfoque y preparación de datos → **K-Means** |
| 2:00–4:00 | 1:53–3:25 | Integrante 2 | Validación y métricas → **Árbol de decisión** |
| 4:00–5:30 | 3:25–4:25 | Integrante 3 | **Random Forest** |
| 5:30–6:00 | 4:25–4:48 | Los tres en cámara | Comparación y cierre |

**Animaciones (`video/`):** hay un video por bloque, hecho con Manim y con datos del proyecto.
Cada párrafo de narración tiene su propio momento en la animación, que dura lo mismo que
decirlo a ≈150 palabras/min. Total 4:48, lo que deja ≈1 min de margen para pausas. Para grabar:
reproducir `video/salida/video_completo.mp4` (o el bloque de cada integrante) y hablar encima.
La barra azul inferior marca el avance de los párrafos. Las animaciones no muestran
quién habla y dejan libre la **esquina inferior derecha** (≈405×236 px en 1080p, 16:9) para la
cámara de quien presenta. Si alguien habla más lento, se puede
pausar en el cambio de párrafo. Los tiempos exactos están en `video/salida/tiempos.txt`.

**Formato sugerido:** la cámara de quien habla en la esquina inferior derecha y, en pantalla, **diagramas simples
o el fragmento de código** (`src/02_analisis.py`) de la decisión que se explica. Las figuras del
informe solo como apoyo y por pocos segundos. **No leer el texto: hablar con las propias palabras.**
El texto de abajo es una guía del contenido, medida a ≈150 palabras por minuto
(`python video/tiempos.py` calcula la duración de cada bloque y párrafo).

---

## Integrante 1: problema, enfoque y K-Means

### 1a. El problema y cómo lo planteamos (0:00–0:45)
**Pantalla:** diagrama del flujo: 3 tablas → 1 fila por siniestro → K-Means → zona → clasificadores.

> "Queríamos saber qué vuelve fatal un siniestro vial con víctimas en Bogotá. Los datos de la
> Secretaría de Movilidad vienen en **tres tablas**: siniestros, vehículos y personas. Como un
> siniestro tiene varios vehículos y personas, las **agregamos** en **una fila por siniestro**,
> con indicadores como 'hay moto' o 'hay peatón': casi 60 000 filas.
>
> De las personas usamos condición y edad, pero **nunca si murieron**: eso es lo que queremos
> predecir, y usarlo sería **fuga de información**.
>
> El enfoque combina un método **no supervisado**, K-Means, que encuentra zonas, y dos
> **supervisados** que usan esa zona como una variable más."

### 1b. K-Means (0:45–2:00)
**Pantalla:** animación o dibujo de las iteraciones (puntos → centroides → reasignar), luego la
Fig. 2 (codo y silueta) unos segundos y el mapa al final.

> "K-Means solo recibe la **latitud y longitud** de cada siniestro, sin etiquetas. Elige k
> centros, asigna cada punto al centro **más cercano**, mueve cada centro al **promedio** de sus
> puntos y repite hasta que nada cambia. Así minimiza la **inercia**, la suma de distancias al
> cuadrado a cada centro. Para no quedar en un mínimo local lo corrimos **10 veces**.
>
> Decisiones: **no escalamos**, porque en Bogotá un grado de latitud y uno de longitud miden casi
> lo mismo; y lo entrenamos **solo con 2022 a 2024**. Lo difícil fue **elegir k**. La silueta,
> que compara la cercanía de un punto a su grupo frente al grupo vecino, era máxima con k = 2,
> pero eso solo parte la ciudad en norte y sur. Por eso medimos además cuánto **cambia la
> letalidad** entre zonas: con **k = 6** ese contraste salta y la silueta sigue alta.
>
> Resultado: el sur es 1,8 veces más letal que Chapinero. Límite: K-Means hace grupos
> 'redondos' en una ciudad continua; es una partición útil, no grupos naturales."

**Debe saber responder:** ¿por qué hay que fijar k antes? ¿Qué mide la silueta? ¿Por qué no
usar k = 2 si tiene la mejor silueta? ¿Por qué K-Means no usa la columna "fatal"?

---

## Integrante 2: validación, métricas y árbol de decisión

### 2a. Cómo evaluamos sin engañarnos (2:00–2:50)
**Pantalla:** línea de tiempo 2022–2023 | 2024 | 2025–2026 (entrenar | validar | probar) y una
matriz de confusión.

> "Primero, la **validación temporal**: entrenamos con el pasado, **2022 a 2024**, y probamos
> con el futuro, **2025 y 2026**. Los parámetros se ajustaron validando con 2024, sin tocar la
> prueba.
>
> Segundo, el **desbalance**: solo el 5 % es fatal, y decir siempre 'no hay muertos' acierta el
> 94 % sin servir. Por eso medimos **sensibilidad**, **AUC**, la probabilidad de que un fatal
> reciba más riesgo que un no fatal, y cuántas muertes caen en el **10 % más riesgoso**. Y cada
> fatal **pesa 22 veces** más al entrenar."

### 2b. Árbol de decisión (2:50–4:00)
**Pantalla:** el diagrama del árbol de profundidad 3 (Fig. 4) y el cálculo de Gini en un nodo.

> "El árbol hace **preguntas de sí o no**. En cada nodo prueba todas las variables y cortes, y
> elige el que deja los grupos más puros según la **impureza de Gini**: uno menos la suma de las
> proporciones al cuadrado; vale cero si el grupo es de una sola clase. Es **voraz**: no vuelve
> atrás.
>
> Su primera pregunta fue '¿hay vehículo pesado?', el corte que más reduce la impureza. La
> probabilidad es la proporción de fatales en la hoja.
>
> La decisión clave es la **profundidad**: más niveles aprenden más, pero **sobreajustan**. En
> 2024 el AUC subió hasta **6 niveles** y se estancó. Además pedimos **100 siniestros por
> hoja**.
>
> Ventaja: se lee como reglas, 'camión y no es choque: 38 % de letalidad'. Límite: es
> **inestable** y, si es profundo, ilegible."

**Debe saber responder:** ¿por qué no partir los datos al azar? ¿Por qué la exactitud engaña aquí?
¿Qué significa un AUC de 0,5 y uno de 0,79? ¿Cómo se calcula Gini? ¿Qué es el sobreajuste y cómo
lo controlamos? ¿Qué hace `class_weight="balanced"`?

---

## Integrante 3: Random Forest

### 3. Random Forest (4:00–5:30)
**Pantalla:** dibujo de varios árboles distintos votando; luego Fig. 5 (importancias) y Fig. 6
(ROC) unos segundos.

> "Esa inestabilidad es **varianza**. Random Forest entrena **muchos árboles distintos** y
> promedia sus respuestas. Cada árbol ve una **muestra con reemplazo**, el *bootstrap*, y en cada
> nodo elige entre **6 de las 45 variables** al azar. Así se equivocan en cosas distintas y, al
> promediar, los errores se compensan.
>
> Usamos **200 árboles**, que no sobreajustan, solo estabilizan el promedio; **profundidad
> 10**, elegida en validación; y 20 casos por hoja. Mismos pesos y misma validación que el árbol,
> para comparar en igualdad.
>
> Fue el que mejor **ordenó el riesgo**: AUC de 0,79. No predice una muerte con certeza, falta
> velocidad o casco, pero **prioriza**: el 10 % más riesgoso concentra el 36 % de las muertes.
>
> Su **importancia** de variables, la reducción de impureza total, destaca vehículo pesado,
> número de vehículos y hora, aunque favorece variables con muchos valores. Límite: es una **caja
> negra**."

**Debe saber responder:** ¿qué es bagging o bootstrap? ¿Por qué elegir variables al azar en cada
nodo? ¿Por qué el bosque reduce la varianza y no el sesgo? ¿Cómo se calcula la importancia y qué
sesgo tiene? ¿Por qué el bosque mejora poco frente a un árbol de profundidad 6?

---

## Los tres

### 4. Comparación y cierre (5:30–6:00)
**Pantalla:** los tres en cámara (o en mosaico) con la Tabla VI de fondo.

> **I1:** "K-Means responde **dónde**, sin etiquetas, pero hay que elegir k."
>
> **I2:** "El árbol explica **por qué**, con reglas legibles, pero es inestable."
>
> **I3:** "Y el bosque **prioriza** mejor, a cambio de ser caja negra. Juntas indican: control a
> la carga pesada, proteger al peatón en el sur y control en la madrugada. Gracias."

---

## Preguntas generales que los tres deben poder responder
- ¿Por qué un problema no supervisado y dos supervisados? ¿Cuál es la diferencia?
- ¿Qué es la fuga de información y cómo la evitamos (personas, K-Means, validación)?
- ¿Por qué validación temporal y no aleatoria? ¿Por qué 2026 se reporta aparte (está incompleto)?
- ¿Por qué el árbol y el bosque no necesitan escalar las variables? ¿Qué es *one-hot*?
- ¿Qué limita a los modelos? (No hay velocidad, clima, casco ni alcohol; asociación ≠ causalidad.)

## Revisión antes de grabar
- [ ] Duración total ≤ 6:00 (cronometrar un ensayo).
- [ ] Aparecen los tres integrantes en cámara.
- [ ] Cada uno explica **cómo funciona** su técnica, no solo los resultados.
- [ ] Máximo una o dos cifras por bloque; nadie lee el informe.
