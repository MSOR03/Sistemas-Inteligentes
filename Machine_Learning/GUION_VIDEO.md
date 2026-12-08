# Guion del video (máx. 6 min, 3 integrantes)

**Indicación del profesor:** el video no debe recorrer el informe ni leer sus números. Debe mostrar
que cada integrante **entiende cómo funciona su técnica y por qué tomamos cada decisión** para
resolver el problema. Por eso, cada bloque sigue el mismo orden:

1. **Qué hace el algoritmo por dentro** (con un dibujo o un ejemplo, no con la tabla del informe).
2. **Por qué lo elegimos** para esta pregunta.
3. **Qué decisiones técnicas tomamos y por qué** (parámetros, validación, errores que evitamos).
4. **Qué aprendimos** (una o dos cifras, no más).
5. **Su límite.**

| Tiempo | Integrante | Tema |
|---|---|---|
| 0:00–2:00 | Integrante 1 | Problema, enfoque y preparación de datos → **K-Means** |
| 2:00–4:00 | Integrante 2 | Validación y métricas → **Árbol de decisión** |
| 4:00–5:30 | Integrante 3 | **Random Forest** |
| 5:30–6:00 | Los tres en cámara | Comparación y cierre |

**Formato sugerido:** la cámara de quien habla en una esquina y, en pantalla, **diagramas simples
o el fragmento de código** (`src/02_analisis.py`) de la decisión que se explica. Las figuras del
informe solo como apoyo y por pocos segundos. **No leer el texto: hablar con las propias palabras.**
El texto de abajo es una guía del contenido (≈150 palabras por minuto).

---

## Integrante 1: problema, enfoque y K-Means (0:00–2:00)

### 1a. El problema y cómo lo planteamos (0:00–0:45)
**Pantalla:** diagrama del flujo: 3 tablas → 1 fila por siniestro → K-Means → zona → clasificadores.

> "Queríamos saber qué hace que un siniestro vial con víctimas en Bogotá termine en muerte. Los
> datos de la Secretaría de Movilidad vienen en **tres tablas**: el siniestro, los vehículos y las
> personas. Un siniestro puede tener varios vehículos y varias personas, así que primero
> **agregamos** esas tablas para tener **una fila por siniestro**, con indicadores como 'hay
> moto' o 'hay peatón'. Así quedan casi 60 000 siniestros.
>
> Un cuidado importante: de las personas usamos su condición y su edad, pero **nunca si murieron**,
> porque eso es justo lo que queremos predecir; usarlo sería hacer trampa, lo que se llama
> **fuga de información**.
>
> El enfoque combina dos tipos de aprendizaje: primero uno **no supervisado**, K-Means, para
> encontrar zonas, y después dos **supervisados** que usan esas zonas como una variable más."

### 1b. K-Means (0:45–2:00)
**Pantalla:** animación o dibujo de las iteraciones (puntos → centroides → reasignar), luego la
Fig. 2 (codo y silueta) unos segundos y el mapa al final.

> "K-Means no tiene etiquetas: solo recibe la **latitud y longitud** de cada siniestro. Funciona
> así: elige k centros, asigna cada punto al centro **más cercano**, mueve cada centro al
> **promedio** de sus puntos y repite hasta que nada cambia. Con eso minimiza la **inercia**, la
> suma de las distancias al cuadrado de cada punto a su centro. Como puede quedar en un mínimo
> local, lo corrimos **10 veces** con inicios distintos y nos quedamos con el mejor.
>
> Tres decisiones. Una: **no escalamos** las coordenadas, porque en Bogotá un grado de latitud y
> uno de longitud miden casi lo mismo. Dos: lo entrenamos **solo con 2022 a 2024**, para que los
> datos de prueba no influyan. Tres, la más importante: **elegir k**. La silueta, que compara qué
> tan cerca está un punto de su grupo frente al grupo vecino, era máxima con k igual a 2, pero eso
> solo parte la ciudad en norte y sur y no sirve para nada. Por eso agregamos un segundo criterio:
> cuánto **cambia la letalidad** entre zonas. Con **k = 6** ese contraste salta y la silueta
> sigue siendo buena.
>
> Resultado: el sur tiene 1,8 veces más letalidad que Chapinero. Su límite: K-Means hace grupos
> 'redondos' y la ciudad es continua, así que son una partición útil, no grupos naturales."

**Debe saber responder:** ¿por qué hay que fijar k antes? ¿Qué mide la silueta? ¿Por qué no
usar k = 2 si tiene la mejor silueta? ¿Por qué K-Means no usa la columna "fatal"?

---

## Integrante 2: validación, métricas y árbol de decisión (2:00–4:00)

### 2a. Cómo evaluamos sin engañarnos (2:00–2:50)
**Pantalla:** línea de tiempo 2022–2023 | 2024 | 2025–2026 (entrenar | validar | probar) y una
matriz de confusión.

> "Antes de los clasificadores hay dos problemas técnicos. El primero: **validación temporal**.
> No mezclamos los años al azar: entrenamos con el pasado, **2022 a 2024**, y probamos con el
> futuro, **2025 y 2026**, como pasaría en la vida real. Los parámetros los ajustamos entrenando
> con 2022–2023 y validando con 2024, sin tocar nunca la prueba.
>
> El segundo: el **desbalance**. Solo el 5 % de los siniestros es fatal. Un modelo que siempre
> diga 'no hay muertos' acierta el 94 % y no sirve. Por eso no usamos exactitud, sino la
> **sensibilidad**, el **AUC**, que es la probabilidad de que el modelo le dé más riesgo a un
> caso fatal que a uno que no lo es, y cuántas muertes quedan en el **10 % de casos más
> riesgosos**. Además usamos **pesos de clase**: cada fatal pesa unas 22 veces más que un no
> fatal, para que el modelo no lo ignore."

### 2b. Árbol de decisión (2:50–4:00)
**Pantalla:** el diagrama del árbol de profundidad 3 (Fig. 4) y el cálculo de Gini en un nodo.

> "El árbol de decisión hace **preguntas de sí o no** sobre una variable. En cada nodo prueba
> todas las variables y todos los cortes posibles, y elige el que deja los grupos más 'puros',
> medido con la **impureza de Gini**: uno menos la suma de las proporciones al cuadrado. Si un
> grupo es todo de una clase, Gini vale cero. Es un algoritmo **voraz**: elige el mejor corte en
> cada paso y no vuelve atrás.
>
> Su primera pregunta fue '¿hay un vehículo pesado?', porque es el corte que más reduce la
> impureza. La probabilidad que da el árbol es simplemente la proporción de fatales en la hoja.
>
> La decisión clave es **qué tan profundo** dejarlo crecer: más profundo aprende más, pero
> empieza a memorizar el ruido, es decir, **sobreajusta**. Probamos de 2 a 12 niveles: el AUC en
> 2024 subió hasta **6 niveles** y luego se estancó. También exigimos **100 siniestros por
> hoja** para que cada regla tenga respaldo.
>
> Ventaja: se lee como reglas: 'camión y no es choque, 38 % de letalidad'. Límite: es
> **inestable**, pequeños cambios en los datos cambian el árbol, y si es profundo ya no se lee."

**Debe saber responder:** ¿por qué no partir los datos al azar? ¿Por qué la exactitud engaña aquí?
¿Qué significa un AUC de 0,5 y uno de 0,79? ¿Cómo se calcula Gini? ¿Qué es el sobreajuste y cómo
lo controlamos? ¿Qué hace `class_weight="balanced"`?

---

## Integrante 3: Random Forest (4:00–5:30)
**Pantalla:** dibujo de varios árboles distintos votando; luego Fig. 5 (importancias) y Fig. 6
(ROC) unos segundos.

> "El árbol solo tiene un problema: **varianza**, es inestable. Random Forest lo ataca
> entrenando **muchos árboles distintos** y promediando su respuesta. Los hace distintos con dos
> fuentes de azar: cada árbol ve una **muestra con reemplazo** de los datos, lo que se llama
> *bootstrap*, y en cada nodo solo puede elegir entre un **subconjunto aleatorio de variables**,
> unas 6 de las 45. Así los árboles se equivocan en cosas distintas y, al promediar, los errores
> se cancelan.
>
> Decisiones: **200 árboles**: agregar árboles no causa sobreajuste, solo hace el promedio más estable y el
> entrenamiento más lento; **profundidad 10**,
> elegida en validación entre 6, 10, 14 y 20; y al menos 20 casos por hoja. Los mismos pesos de
> clase y la misma validación temporal que el árbol, para que la comparación sea justa.
>
> Fue el que mejor **ordenó el riesgo**: AUC de 0,79. Eso no alcanza para predecir una muerte
> con certeza, porque al reporte le faltan la velocidad o el casco, pero sí para **priorizar**:
> el 10 % de casos con más riesgo concentra el 36 % de las muertes.
>
> También da la **importancia de cada variable**, que es cuánto reduce la impureza en todos los
> árboles: vehículo pesado, número de vehículos y hora. Hay que leerla con cuidado: esta medida
> favorece a las variables con muchos valores posibles, como la hora. Y el límite principal: es
> una **caja negra**, no se puede leer como un conjunto de reglas."

**Debe saber responder:** ¿qué es bagging o bootstrap? ¿Por qué elegir variables al azar en cada
nodo? ¿Por qué el bosque reduce la varianza y no el sesgo? ¿Cómo se calcula la importancia y qué
sesgo tiene? ¿Por qué el bosque mejora poco frente a un árbol de profundidad 6?

---

## Los tres: comparación y cierre (5:30–6:00)
**Pantalla:** los tres en cámara (o en mosaico) con la Tabla VI de fondo.

> **I1:** "K-Means responde **dónde**: no necesita etiquetas, pero hay que elegir k."
>
> **I2:** "El árbol responde **por qué**, con reglas que cualquiera entiende, pero es inestable."
>
> **I3:** "Y el Random Forest **prioriza** mejor el riesgo, a cambio de ser una caja negra. Las
> tres se complementan: control a la carga pesada, protección del peatón en el sur y control en la
> madrugada. Gracias."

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
