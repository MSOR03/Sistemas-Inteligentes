# Guía de estudio — ¿Qué vuelve fatal un siniestro vial en Bogotá?

**K-Means, Árbol de Decisión y Random Forest con datos 2022–2026**

Esta guía explica el proyecto de principio a fin: de dónde salen los datos, cómo se
limpiaron, cómo se aplicó cada técnica, qué dice cada tabla y figura del informe y qué
preguntas pueden hacer en la sustentación. Todas las cifras salen de `resultados/` y
coinciden con el informe (`informe/informe.tex`).

**Mapa del proyecto**

| Archivo | Qué hace |
|---|---|
| `src/01_descargar_datos.py` | Descarga las 3 tablas de la Secretaría de Movilidad (ArcGIS) → `data/` |
| `src/02_analisis.py` | Limpieza, variables, K-Means, árbol, bosque, métricas y figuras |
| `resultados/*.csv`, `metricas.json` | Todas las cifras del informe |
| `informe/informe.tex` | Informe IEEE (figuras en `informe/figuras/`) |
| `GUION_VIDEO.md`, `video/` | Guion y animaciones del video |

**Flujo completo en una línea:**
3 tablas (siniestros, vehículos, personas) → 1 fila por siniestro (59 782) → K-Means sobre
latitud/longitud da la *zona* → 45 variables → árbol y bosque predicen *fatal* →
evaluación en 2025–2026.

---

## 1. El problema

**Pregunta:** de los siniestros viales *con víctimas* en Bogotá, ¿qué distingue a los que
dejan al menos un muerto de los que solo dejan heridos? ¿Dónde y en qué condiciones pasa?

No se pregunta *dónde hay más siniestros* (eso es sobre todo dónde hay más tráfico), sino
qué hace que un siniestro **termine en muerte**. Esta medida se llama **letalidad**:

> letalidad = siniestros fatales / siniestros con víctimas

El informe responde cuatro preguntas, una por técnica más una de comparación:

| # | Pregunta | Técnica | Tipo |
|---|---|---|---|
| 1 | ¿En qué zonas es más probable que un siniestro sea fatal? | K-Means | No supervisado (agrupación) |
| 2 | ¿Qué reglas sencillas separan fatales de no fatales? | Árbol de decisión | Supervisado (clasificación) |
| 3 | ¿Qué factores pesan más y qué tan bien se anticipa? | Random Forest | Supervisado (conjunto de árboles) |
| 4 | ¿Ventajas y límites de cada una? | Comparación | — |

**Supervisado vs. no supervisado.** Un método *supervisado* aprende con ejemplos que traen
la respuesta (la etiqueta *fatal*). Uno *no supervisado* solo ve los datos de entrada y
busca estructura en ellos: K-Means nunca ve si alguien murió, solo coordenadas.

---

## 2. Los datos

### 2.1 Fuente

Base **Siniestralidad_BD** de la Secretaría Distrital de Movilidad (SDM), publicada como
servicio ArcGIS (SIMUR). Tiene tres tablas unidas por el **número de formulario** del
informe policial (`FORMULARIO`):

| Tabla | Granularidad | Filas usadas | Columnas descargadas |
|---|---|---|---|
| `ACCIDENTE` | 1 por siniestro | 59 782 | fecha, hora, día, gravedad, clase, localidad, lat/lon, vía (`MVINOMBRE`) |
| `VM_ACC_VEHICULO` | 1 por vehículo | 103 218 | `FORMULARIO`, `CLASE` (moto, bus, camión…) |
| `VM_ACC_ACTOR_VIAL` | 1 por persona | 144 518 | `FORMULARIO`, `CONDICION` (peatón, conductor…), `EDAD` |

En promedio hay **1,73 vehículos** y **2,42 personas** por siniestro.

### 2.2 Cómo se descargó (`01_descargar_datos.py`)

- El servidor entrega máximo **2 000 registros por petición**, así que se pagina
  (`resultOffset`) y se hacen peticiones en paralelo, con reintentos si falla la red.
- Siniestros: filtro `ANO_OCURRENCIA_ACC IN (2022…2026) AND GRAVEDAD IN ('CON HERIDOS','CON MUERTOS')`.
- Vehículos y personas **no tienen año**, así que se recorren completas por rangos de
  `OBJECTID` y solo se guardan las filas cuyo formulario está entre los siniestros elegidos.
- **De las personas nunca se descarga su estado (herido/muerto).** Es justo lo que se
  quiere predecir (ver *fuga de información*, §3.3).

### 2.3 Alcance: por qué 2022–2026 y por qué solo "con víctimas"

- **Periodo:** 1 de enero de 2022 al 1 de diciembre de 2026, la fecha de corte de la
  fuente al consultarla (6 de diciembre de 2026). Son los datos más recientes.
- **Solo siniestros con víctimas.** Los siniestros "solo daños" casi desaparecen del
  registro desde 2023 (≈12 500 en 2022 → ≈1 100 en 2023): cambió el procedimiento de
  reporte, no la realidad. Si se incluyeran, el modelo aprendería ese cambio
  administrativo. Los siniestros con víctimas sí se registran de forma consistente
  (≈13 000 por año en 2022–2024).
- **2026 está incompleto:** noviembre de 2026 tiene 278 siniestros frente a 919 en
  noviembre de 2025, y diciembre de 2026 solo uno. Por eso los resultados de prueba
  también se dan **solo para 2025** (§9.3).

| Año | Siniestros | Fatales | Letalidad |
|---|---|---|---|
| 2022 | 12 896 | 541 | 4,2 % |
| 2023 | 13 002 | 546 | 4,2 % |
| 2024 | 12 977 | 584 | 4,5 % |
| 2025 | 11 599 | 587 | 5,1 % |
| 2026 (parcial) | 9 308 | 575 | 6,2 % |
| **Total** | **59 782** | **2 833** | **4,7 %** |

---

## 3. Limpieza y preparación de los datos

Este es el paso que más preguntan. El objetivo es pasar de **tres tablas con
granularidades distintas** a **una sola fila por siniestro** con variables numéricas.

### 3.1 Variable objetivo

```python
acc["fatal"] = (acc["GRAVEDAD"] == "CON MUERTOS").astype(int)
```

`fatal = 1` si hubo al menos un muerto (2 833 casos, 4,7 %); `fatal = 0` si solo hubo
heridos. Es un problema **muy desbalanceado** (≈ 1 fatal por cada 20).

### 3.2 Los cuatro pasos de preparación

**Paso 1 — Unión por formulario.** De vehículos y personas solo se conservan las filas
cuyo `FORMULARIO` está entre los 59 782 siniestros. Se verificó que:

- no hay formularios repetidos en la tabla de siniestros (`drop_duplicates` por si acaso);
- el **100 %** de los siniestros tiene al menos un vehículo y una persona.

**Paso 2 — Agregación (de muchas filas a una).** Un siniestro tiene varios vehículos y
personas, así que no se pueden pegar directamente (se duplicaría el siniestro). Cada
grupo de filas se resume en **indicadores binarios** ("¿hay al menos uno?") y en un
**conteo**:

```python
def marcar(df_rel, filtro, nombre):
    acc[nombre] = acc["FORMULARIO"].isin(set(df_rel.loc[filtro, "FORMULARIO"])).astype(int)

marcar(veh, veh.CLASE.isin(["CAMION, FURGON", "TRACTOCAMION", "VOLQUETA"]), "hay_vehiculo_pesado")
marcar(act, act.CONDICION == "PEATON", "hay_peaton")
marcar(act, act.EDAD >= 60, "hay_adulto_mayor")
acc["n_vehiculos"] = acc["FORMULARIO"].map(veh.groupby("FORMULARIO").size()).fillna(0)
```

| Variable | Se activa (=1) si al menos un… |
|---|---|
| `hay_moto` | vehículo es motocicleta, motociclo, motocarro, mototriciclo o cuatrimoto |
| `hay_bicicleta` | vehículo es bicicleta |
| `hay_transporte_publico` | vehículo es bus, buseta, microbús, bus articulado o alimentador |
| `hay_vehiculo_pesado` | vehículo es camión/furgón, tractocamión o volqueta |
| `n_vehiculos` | (conteo de vehículos del siniestro) |
| `hay_peaton` | persona es peatón |
| `hay_adulto_mayor` | persona tiene 60 años o más |
| `hay_menor` | persona tiene menos de 18 años |

Equivale a un *left join* de los resúmenes sobre la tabla de siniestros: una fila por
siniestro.

**Paso 3 — Valores faltantes. No se eliminó ningún siniestro.**

| Campo | Faltantes | Tratamiento |
|---|---|---|
| `LOCALIDAD` | 1 | categoría "SIN DATO" |
| `MVINOMBRE` (nombre de vía) | 2 679 (4,5 %) | igual que el código `SIN_NMG` → vía **no** principal |
| `CLASE` del vehículo | 189 | no activa ningún indicador |
| `EDAD` | 5 675 personas | no activa adulto mayor ni menor |
| `CONDICION` | 11 personas | no activa peatón |
| lat/lon, fecha, hora | 0 | — |

¿Por qué no borrar? Porque borrar un siniestro entero por la edad faltante de una persona
perdería información de todo lo demás, y los faltantes son pocos.

**Paso 4 — Transformación.**

- `hora`: entero de 0 a 23. `noche = 1` si la hora está entre 19 y 5.
- `dia_semana`: 0 (lunes) a 6 (domingo). `fin_de_semana = 1` si es sábado o domingo.
- `via_principal = 1` si `MVINOMBRE` trae el nombre de una vía de la malla vial.
- **One-hot** de las categóricas nominales (no tienen orden): clase de siniestro (6),
  localidad (20) y zona K-Means (6) = **32 columnas**. Por ejemplo, `clase_ATROPELLO = 1`
  y las demás `clase_* = 0`.
- Las columnas de prueba se **alinean** con las de entrenamiento
  (`reindex(columns=X_tr.columns, fill_value=0)`): una categoría que no se vio al entrenar
  queda en ceros.
- **Total: 13 numéricas/binarias + 32 one-hot = 45 variables.**
- **No se escalan:** los árboles comparan una variable con un umbral (`hora ≤ 4,5`), y
  cambiar la escala no cambia qué lado del umbral queda cada caso.

> **¿Por qué one-hot y no un número por localidad?** Si Usme = 1 y Suba = 2, el modelo
> creería que hay un orden y una distancia entre localidades que no existen.

### 3.3 Fuga de información (*data leakage*)

**Fuga** = usar al entrenar información que no estaría disponible al predecir, o que
contiene la respuesta. El modelo parece excelente pero no sirve. En el proyecto se evitó
de tres formas:

1. **Personas:** se usa su condición y edad, **nunca su estado** (herido/muerto). Si se
   usara "hay una persona muerta", se predeciría *fatal* trivialmente.
2. **K-Means:** se entrena **solo con 2022–2024** y luego se asigna la zona de los
   siniestros de 2025–2026 con `predict`. Los centros no conocen el periodo de prueba.
3. **Hiperparámetros:** la profundidad del árbol y la del bosque se eligen validando con
   **2024**, sin tocar 2025–2026.

---

## 4. Análisis exploratorio (Tabla I y Fig. 1)

### 4.1 Tabla I — Letalidad según cada factor

| Factor | % casos | Letalidad sí | Letalidad no | Razón |
|---|---|---|---|---|
| Vehículo pesado | 5,9 | 16,7 % | 4,0 % | **4,19** |
| Peatón | 23,0 | 8,2 % | 3,7 % | 2,22 |
| Noche (19–5 h) | 32,1 | 6,9 % | 3,7 % | 1,85 |
| Adulto mayor (60+) | 20,9 | 6,6 % | 4,3 % | 1,55 |
| Vía principal | 45,7 | 5,4 % | 4,1 % | 1,31 |
| Motocicleta | 64,6 | 4,9 % | 4,4 % | 1,13 |
| Bicicleta | 15,6 | 4,2 % | 4,8 % | 0,86 |
| Menor de edad | 10,1 | 2,7 % | 5,0 % | 0,54 |

**Cómo leerla.** "% casos": en qué fracción de siniestros aparece el factor.
"Letalidad sí/no": % de fatales cuando el factor está / no está. **Razón** = sí ÷ no:
cuántas veces más letal es el siniestro cuando aparece el factor (1 = no cambia nada).

**Qué dice:**

- El **vehículo pesado** es raro (5,9 %) pero, cuando aparece, la letalidad se multiplica
  por **4,2**. Masa y altura del vehículo: el impacto es mucho más grave.
- **Peatón** (×2,2) y **noche** (×1,8) le siguen.
- **Hallazgo contraintuitivo:** la **moto** está en el 65 % de los siniestros con víctimas
  pero casi no cambia la letalidad (×1,1). Las motos explican **muchos heridos**, no una
  mayor *proporción* de muertos.
- **Menor de edad** (×0,54): los siniestros con menores son menos letales en proporción.
- Por clase (`letalidad_por_clase.csv`): volcamiento 10,9 %, atropello 8,4 %, choque
  3,7 %, caída de ocupante 0,75 %.

> Ojo: la razón es una **asociación**, no un efecto causal. Por ejemplo, la noche puede
> ser más letal por la velocidad o el alcohol, que no están en los datos.

### 4.2 Fig. 1 — Letalidad por hora

![Fig. 1 — Letalidad por hora](../informe/figuras/fig1_letalidad_hora.png)

**Cómo leerla.** Cada barra es el % de siniestros de esa hora que fueron fatales. La
línea punteada es el promedio (4,7 %).

**Qué dice.** La madrugada es mucho más letal: a las **2 a. m. llega a 13,4 %**, cuatro
veces la de las **7 a. m. (3,1 %)**. Entre las 0 y las 5 h ocurre solo el **11,4 %** de
los siniestros, pero el **22,3 %** de los fatales. Durante el día la letalidad es baja y
estable (3–4 %) y sube desde las 21 h. Por eso el bosque usa mucho la variable `hora`.

---

## 5. Diseño experimental: cómo evaluar sin engañarse

### 5.1 Validación temporal

```
2022 ─ 2023 │ 2024      │ 2025 ─ 2026
 entrenar    │ validar   │  PROBAR (nunca se toca al elegir parámetros)
└──── entrenamiento final ┘
```

| Conjunto | Años | Siniestros | Fatales | Uso |
|---|---|---|---|---|
| Entrenamiento | 2022–2024 | 38 875 | 1 671 (4,3 %) | entrenar K-Means y los modelos finales |
| Validación | 2024 (dentro del entrenamiento) | 12 977 | 584 | elegir profundidades (se entrena con 2022–2023) |
| Prueba | 2025–2026 | 20 907 | 1 162 (5,6 %) | medir el desempeño final |

**¿Por qué no partir al azar?** Porque el uso real es predecir **el futuro con el pasado**.
Una partición aleatoria mezcla meses: el modelo vería siniestros de 2026 al entrenar y
sería optimista. La partición temporal además detecta si los patrones cambian con el
tiempo.

### 5.2 El desbalance y por qué la exactitud engaña

En prueba solo el **5,6 %** es fatal. Un modelo que siempre responde "solo heridos":

- acierta el **94,4 %** (exactitud alta),
- pero detecta **0** muertes (inútil).

Por eso se usan otras métricas y **pesos de clase**.

**`class_weight="balanced"`** da a cada clase un peso inversamente proporcional a su
frecuencia: `peso_c = n / (2 · n_c)`.

- fatal: 38 875 / (2 · 1 671) ≈ **11,6**
- no fatal: 38 875 / (2 · 37 204) ≈ **0,52**
- un fatal **pesa ≈ 22 veces** más que un no fatal (11,6 / 0,52).

Así ambas clases suman lo mismo (≈ 19 437 cada una) y el modelo no puede ignorar los
fatales. Efecto secundario: las probabilidades que da el modelo quedan "infladas" (un
caso con probabilidad 0,6 no tiene 60 % real de morir); sirven para **ordenar** el riesgo.

### 5.3 Matriz de confusión y métricas

Con umbral 0,5 (probabilidad ≥ 0,5 → se predice *fatal*):

|  | Predice fatal | Predice no fatal |
|---|---|---|
| **Es fatal** | VP (verdadero positivo) | FN (muerte no detectada) |
| **No es fatal** | FP (falsa alarma) | VN |

| Métrica | Fórmula | Qué responde |
|---|---|---|
| Exactitud | (VP+VN) / total | ¿Cuántos aciertos en total? (engaña con desbalance) |
| **Sensibilidad** (recall) | VP / (VP+FN) | De las muertes, ¿cuántas detecté? |
| **Precisión** | VP / (VP+FP) | De lo que marqué como fatal, ¿cuánto lo era? |
| F1 | 2·P·S / (P+S) | Balance entre precisión y sensibilidad |
| Exactitud balanceada | (sensibilidad + especificidad) / 2 | Exactitud con clases igual de importantes (azar = 0,5) |
| **AUC-ROC** | área bajo la curva ROC | Probabilidad de que un fatal reciba más riesgo que un no fatal (azar = 0,5) |
| AUC-PR | área bajo precisión–sensibilidad | Igual, pero sensible a la clase rara (azar = % de fatales = 0,056) |
| **Captura top 10 %** | fatales en el 10 % más riesgoso / total fatales | ¿Cuántas muertes concentra la lista de prioridad? (azar = 10 %) |

**Matrices de confusión reales en prueba (2025–2026):**

| Modelo | VP | FN | FP | VN |
|---|---|---|---|---|
| Árbol prof. 3 | 924 | 238 | 7 823 | 11 922 |
| Árbol prof. 6 | 768 | 394 | 4 513 | 15 232 |
| Random Forest | 795 | 367 | 5 151 | 14 594 |

Ejemplo (Random Forest): sensibilidad = 795 / 1 162 = **0,684**; precisión =
795 / (795 + 5 151) = **0,134**.

**AUC explicado sin fórmulas.** Toma al azar un siniestro fatal y uno no fatal. AUC es la
probabilidad de que el modelo le dé más riesgo al fatal. AUC = 0,5: el modelo no ordena
mejor que una moneda. AUC = 1: siempre ordena bien. **AUC = 0,79: acierta el orden en
79 de cada 100 parejas.** No depende del umbral ni de la proporción de fatales.

**Captura top 10 %, con números.** En prueba hay 20 907 siniestros; el 10 % más riesgoso
según el bosque son 2 090. Ahí caen ≈ 425 de las 1 162 muertes (**36,6 %**). Al azar
caerían 10 %. Es decir, revisar esa lista es **3,6 veces** más eficiente que al azar.

---

## 6. Técnica 1: K-Means (agrupación)

### 6.1 Cómo funciona por dentro

Entrada: **solo la latitud y la longitud** de cada siniestro de entrenamiento. Sin
etiquetas.

1. Se fija **k** (número de grupos) y se eligen k centros iniciales (k-means++).
2. **Asignar:** cada punto va al centro más cercano (distancia euclidiana).
3. **Actualizar:** cada centro se mueve al **promedio** de sus puntos.
4. Repetir 2 y 3 hasta que las asignaciones no cambien.

Esto minimiza la **inercia** (ecuación 1 del informe):

> J = Σⱼ Σ_{xᵢ ∈ Cⱼ} ‖xᵢ − μⱼ‖²

es decir, la suma de las distancias al cuadrado de cada punto a su centro μⱼ. Cada paso
baja (o deja igual) J, por eso converge; pero puede quedar en un **mínimo local** según
los centros iniciales. Por eso se corrió **10 veces** (`n_init=10`) y se queda la de menor
inercia. Semilla fija 42 para que sea reproducible.

**Decisiones técnicas:**

- **No se escaló:** en Bogotá (≈ 4,6° N) un grado de latitud y uno de longitud miden casi
  lo mismo (≈ 111 km), así que la distancia en grados es proporcional a la distancia real.
- **Solo datos 2022–2024** (evita fuga; §3.3).
- Después, cada siniestro (también los de prueba) recibe su zona con `predict`, y la zona
  entra como variable one-hot a los clasificadores.
- Las zonas se **renumeran de 1 (más letal) a 6 (menos letal)**. Solo cambia el nombre:
  no afecta a los modelos.

### 6.2 Elegir k: inercia, silueta y razón de letalidad

**Inercia (codo).** Siempre baja al aumentar k (más centros → puntos más cerca). Se busca
el "codo": donde dejar de agregar grupos deja de ayudar mucho.

**Coeficiente de silueta.** Para cada punto:

> s = (b − a) / max(a, b)

- a = distancia media a los puntos de **su** grupo (cohesión),
- b = distancia media a los puntos del **grupo vecino** más cercano (separación).

s ≈ 1: bien agrupado; s ≈ 0: en la frontera; s < 0: probablemente en el grupo
equivocado. La silueta del modelo es el promedio. (Se calculó sobre una muestra de 15 000
puntos porque cuesta O(n²).)

**Razón de letalidad** = letalidad de la zona más letal ÷ la menos letal (solo con datos
de entrenamiento). Mide si la partición **sirve para la pregunta**.

![Fig. 2 — Codo y silueta](../informe/figuras/fig2_codo_silueta.png)

**Fig. 2.** Izquierda: la inercia baja con k; el codo está hacia k = 5–6. Derecha: la
silueta es máxima en k = 2 y baja; entre k ≥ 4 el máximo es k = 6. La línea punteada
marca k = 6.

**Tabla II — Criterios para elegir k (entrenamiento):**

| k | Silueta | Letalidad mín.–máx. | Razón | Zona menor |
|---|---|---|---|---|
| 2 | **0,460** | 3,8–4,6 % | 1,19 | 14 542 |
| 3 | 0,411 | 3,8–4,7 % | 1,25 | 12 064 |
| 4 | 0,397 | 3,8–5,1 % | 1,32 | 8 363 |
| 5 | 0,400 | 3,9–5,1 % | 1,31 | 5 887 |
| **6** | **0,401** | 3,1–5,5 % | **1,77** | 4 385 |
| 7 | 0,385 | 3,1–5,5 % | 1,78 | 2 825 |
| 8 | 0,385 | 3,3–5,6 % | 1,72 | 2 767 |

**El razonamiento (muy preguntado):**

1. k = 2 tiene la mejor silueta, pero solo parte la ciudad en **norte y sur** porque
   Bogotá es alargada. Las dos mitades tienen letalidad casi igual (razón 1,19): no
   sirven para focalizar. La silueta mide separación **geométrica**, no utilidad.
2. Con k = 4 y 5 la razón apenas llega a 1,32.
3. Con **k = 6** la razón **salta a 1,77**: aparece el **sur** (Rafael Uribe Uribe, Usme)
   como zona propia. Y su silueta (0,401) es la **más alta entre k ≥ 4** y coincide con el
   codo.
4. Con k ≥ 7 la silueta baja y la razón casi no mejora; solo crece con zonas muy pequeñas
   (< 1 800 siniestros desde k = 10), cuyas tasas son inestables.
5. Seis zonas de ≈ 3 localidades son una escala manejable para decidir intervenciones.

(En el código, k se elige como la mejor silueta entre k = 4 y 15; la tabla de razón de
letalidad confirma la elección.)

### 6.3 Resultados (Tabla III y Fig. 3)

**Tabla III — Perfil de las zonas (k = 6, datos 2022–2026):**

| Zona | Localidades principales | Siniestros | Letalidad | % peatón | % pesado |
|---|---|---|---|---|---|
| 1 | R. Uribe Uribe, Usme (sur) | 9 153 | **6,1 %** | **31,0** | 5,5 |
| 2 | Engativá, Fontibón (occidente) | 9 447 | 5,0 % | 18,6 | **9,2** |
| 3 | Suba, Usaquén (norte) | 7 251 | 4,8 % | 22,2 | 4,6 |
| 4 | Puente Aranda, Mártires (centro) | 13 260 | 4,6 % | 22,1 | 5,0 |
| 5 | Kennedy, Bosa (suroccidente) | 13 893 | 4,5 % | 24,2 | 6,3 |
| 6 | Barrios Unidos, Chapinero | 6 778 | **3,4 %** | 18,6 | 3,8 |

![Fig. 3 — Mapa de zonas](../informe/figuras/fig3_mapa_zonas.png)

**Fig. 3.** Cada punto es un siniestro (muestra de 30 000), coloreado por la letalidad de
su zona (más oscuro = más letal). La etiqueta está en el centroide.

**Qué dice:**

- El **sur (Zona 1)** es la más letal (6,1 %) y la de más peatones (31 %).
- El **occidente (Zona 2)** es la segunda y la de más vehículos pesados (9,2 %): los
  corredores de carga.
- **Chapinero (Zona 6)** es la menos letal: un siniestro en el sur tiene **1,8 veces**
  (6,05 / 3,42) más probabilidad de ser fatal que uno en Chapinero.
- La zona sola casi no ayuda al bosque (importancia total de las 6 zonas: **2,7 %**). Esto
  sugiere que el sur es más letal sobre todo por **quiénes** están involucrados (más
  peatones), no por el lugar en sí.

**Límite.** K-Means hace grupos "redondos" (convexos, de tamaño parecido) y obliga a
fijar k. Los siniestros cubren la ciudad de forma continua (silueta moderada, 0,40): las
zonas son una **partición útil**, no grupos naturales.

---

## 7. Técnica 2: Árbol de decisión (CART)

### 7.1 Cómo funciona por dentro

El árbol hace **preguntas de sí o no** del tipo "¿variable ≤ umbral?".

1. En cada nodo prueba **todas las variables y todos los cortes posibles**.
2. Elige el corte que deja los dos grupos hijos **más puros** (más homogéneos en su clase).
3. Repite en cada hijo hasta llegar a la profundidad máxima o a hojas de tamaño mínimo.
4. La **predicción** en una hoja es la proporción (ponderada) de fatales en esa hoja.

Es **voraz** (*greedy*): elige el mejor corte en cada paso y nunca vuelve atrás, así que
no garantiza el mejor árbol global.

**Impureza de Gini:**

> G = 1 − Σ_c p_c²

donde p_c es la proporción de la clase c en el nodo. G = 0 si el nodo es de una sola clase;
con dos clases, el máximo es 0,5 (mitad y mitad).

### 7.2 Ejemplo con el primer corte real

Con `class_weight="balanced"`, la raíz pesa lo mismo en cada clase → p = 0,5 / 0,5 →
**G = 1 − 0,5² − 0,5² = 0,50**.

Primera pregunta elegida: **¿hay vehículo pesado?** (pesos de entrenamiento, de
`arbol_reglas_prof3.txt`):

| Nodo | Peso no fatal | Peso fatal | p(fatal) ponderado | Gini |
|---|---|---|---|---|
| No hay pesado | 18 462 | 15 483 | 0,456 | 1 − 0,544² − 0,456² = **0,496** |
| Sí hay pesado | 975 | 3 955 | 0,802 | 1 − 0,198² − 0,802² = **0,317** |

Gini ponderado de los hijos = (33 945 · 0,496 + 4 930 · 0,317) / 38 875 ≈ **0,474**.
Reducción = 0,500 − 0,474 = **0,026**, la mayor de todas las variables posibles. En
conteos reales (sin pesos): sin pesado ≈ 3,6 % fatales; con pesado ≈ 15,4 %.

### 7.3 Decisiones técnicas

- **Profundidad máxima = 6**, elegida en validación (entrenar 2022–2023, validar 2024):

| Profundidad | 2 | 3 | 4 | 5 | **6** | 8 | 10 | 12 |
|---|---|---|---|---|---|---|---|---|
| AUC validación | 0,686 | 0,728 | 0,754 | 0,765 | **0,772** | 0,766 | 0,767 | 0,770 |

  Más niveles aprenden más, pero a partir de 6 el AUC se estanca y el árbol empieza a
  **sobreajustar** (memorizar ruido del entrenamiento).
- **Al menos 100 siniestros por hoja** (`min_samples_leaf=100`): evita hojas con 3 casos
  y tasas que son puro ruido. Es otra forma de controlar el sobreajuste.
- `class_weight="balanced"` (§5.2).
- También se entrena un **árbol de profundidad 3**: menos preciso pero legible (Fig. 4).

### 7.4 Fig. 4 — Las reglas del árbol de profundidad 3

Letalidad **real** en 2025–2026 de cada hoja y % de casos que cae en ella (promedio 5,6 %):

```
¿Hay vehículo pesado?
├── Sí → ¿Es choque?
│        ├── No  (atropello, volcamiento… con camión) → 37,6 %  (0,8 % de casos)
│        └── Sí                                      → 16,2 %  (5,4 %)
└── No → ¿Un solo vehículo?
         ├── Sí → ¿Caída de ocupante?
         │        ├── No (atropello, volcamiento)    →  9,9 %  (26,8 %)
         │        └── Sí                             →  0,7 %  (5,8 %)
         └── No → ¿Hay transporte público?
                  ├── No                              →  2,1 %  (52,4 %)
                  └── Sí                              →  6,6 %  (8,8 %)
```

(En la rama del vehículo pesado, el árbol real hace una tercera pregunta —vía principal o
bicicleta— cuyas hojas tienen la misma predicción; en la figura se muestran juntas.)

**Qué dice:**

- **Camión y no es choque** (típicamente atropello por camión): **37,6 %**, casi 7 veces
  el promedio.
- **Un solo vehículo**, sin camión, que no es caída de ocupante: 9,9 %. Un solo vehículo
  suele significar atropello o volcamiento.
- El grupo más grande (**52 %** de los casos: varios vehículos, sin camión ni bus) es el
  menos riesgoso (2,1 %): el choque típico entre carros y motos.

**Ventaja:** se lee como reglas que cualquier funcionario puede aplicar.
**Límite:** es **inestable** (cambiar un poco los datos puede cambiar la primera pregunta
y todo el árbol) y, si es profundo (hasta 64 hojas con profundidad 6), deja de ser legible.

---

## 8. Técnica 3: Random Forest

### 8.1 Cómo funciona por dentro

La inestabilidad del árbol es **varianza**: el árbol depende demasiado de la muestra
exacta. El bosque la reduce promediando muchos árboles **distintos**:

1. **Bootstrap (bagging):** cada árbol se entrena con una muestra **con reemplazo** del
   mismo tamaño que los datos (algunos casos se repiten, ≈ 37 % no aparecen).
2. **Variables al azar:** en cada nodo, el árbol solo puede elegir entre **6 de las 45
   variables** (√45 ≈ 6,7 → 6, valor por defecto `max_features="sqrt"`). Así no todos los
   árboles empiezan con "¿hay pesado?" y quedan menos correlacionados.
3. **Votación:** la probabilidad final es el **promedio** de las probabilidades de los
   árboles.

Como los árboles se equivocan en cosas distintas, al promediar los errores se compensan.
El bosque **reduce la varianza, no el sesgo**: si a todos los árboles les falta la misma
información (velocidad, casco), el promedio también la ignora.

### 8.2 Decisiones técnicas

- **200 árboles.** Más árboles **no sobreajustan**; solo estabilizan el promedio (y
  cuestan más tiempo).
- **Profundidad máxima = 10**, elegida en validación:

| Profundidad | 6 | **10** | 14 | 20 |
|---|---|---|---|---|
| AUC validación | 0,775 | **0,790** | 0,789 | 0,788 |

  Los árboles del bosque pueden ser más profundos que el árbol solo, porque el promedio
  corrige su varianza.
- **20 casos por hoja** como mínimo.
- **Mismos pesos de clase y misma validación** que el árbol, para compararlos en igualdad.

### 8.3 Fig. 5 — Importancia de variables

![Fig. 5 — Importancia en el bosque](../informe/figuras/fig5_importancia_rf.png)

**Cómo se calcula.** Cada vez que una variable se usa para cortar un nodo, se suma la
reducción de Gini que logra (ponderada por los casos del nodo). Se promedia en los 200
árboles y se normaliza para que todo sume 100 %.

**Qué dice:** vehículo pesado (**19,9 %**), número de vehículos (12,8 %), **hora**
(9,5 %), atropello (7,4 %), noche (6,3 %), peatón (5,9 %). Coincide con la Tabla I y con
el árbol, y añade la **hora**, que el árbol pequeño no alcanzaba a usar.

**Sesgo de esta medida:** favorece variables con **muchos valores posibles** (como `hora`,
con 24, frente a una binaria), porque ofrecen más cortes para elegir. Por eso la hora puede
estar algo sobrestimada. La alternativa sin ese sesgo es la importancia por permutación
(no se usó).

**Límite:** es una **caja negra**: no se puede leer como reglas; solo se ve qué pesa más,
no en qué dirección ni cómo se combinan las variables.

---

## 9. Resultados y comparación de los clasificadores

### 9.1 Tabla V — Desempeño en prueba (2025–2026; 20 907 siniestros, 1 162 fatales)

| Modelo | Exac. | Ex. bal. | Sens. | Prec. | F1 | AUC-ROC | AUC-PR | Top 10 % |
|---|---|---|---|---|---|---|---|---|
| Línea base ("siempre heridos") | 0,944 | 0,500 | 0,000 | — | — | 0,500 | 0,056 | 10,0 % |
| Árbol (prof. 3) | 0,614 | 0,699 | **0,795** | 0,106 | 0,186 | 0,733 | 0,132 | 28,7 % |
| Árbol (prof. 6) | 0,765 | **0,716** | 0,661 | **0,145** | **0,238** | 0,775 | 0,186 | 36,4 % |
| Random Forest | 0,736 | 0,712 | 0,684 | 0,134 | 0,224 | **0,789** | **0,193** | **36,6 %** |

**Cómo interpretarla:**

- La **línea base** tiene la mayor exactitud (94,4 %) y es inútil: prueba de que la
  exactitud engaña.
- El **bosque ordena mejor el riesgo** (mayor AUC-ROC y AUC-PR) y detecta más muertes que
  el árbol de profundidad 6.
- El **árbol de profundidad 6** tiene mejor F1 y precisión porque da menos falsas alarmas
  (4 513 vs. 5 151).
- El **árbol de profundidad 3** detecta más muertes (79,5 %) pero con muchísimas falsas
  alarmas (7 823): marca como riesgo casi el 42 % de los casos.
- Árbol 6 y bosque quedan **muy cerca**: ambos concentran ≈ **36 %** de las muertes en el
  10 % más riesgoso.
- **Precisión baja (10–15 %)**: de cada ≈ 7 casos marcados como riesgo, ≈ 1 es fatal. Aun
  así es ≈ 2,4–2,6 veces la tasa base (5,6 %). Con lo que trae el reporte policial no se
  puede predecir *la* muerte con certeza, pero sí **priorizar**.

### 9.2 Fig. 6 — Curvas ROC

![Fig. 6 — Curvas ROC](../informe/figuras/fig6_roc.png)

**Cómo leerla.** Cada punto de la curva es un umbral distinto. Eje x: tasa de falsos
positivos (FP / no fatales). Eje y: sensibilidad. Bajar el umbral detecta más muertes
(sube) pero da más falsas alarmas (va a la derecha). La diagonal es el azar (AUC 0,5);
cuanto más arriba a la izquierda, mejor. El área bajo cada curva es el AUC.

**Qué dice.** Las dos curvas están casi encima una de otra, con el bosque ligeramente por
encima (0,789 vs. 0,775). Ejemplo de lectura: con el umbral 0,5 el bosque tiene 26 % de falsos positivos
(5 151 / 19 745) y detecta el 68 % de las muertes.

### 9.3 Tabla VI — Robustez: 2025 (completo) vs. 2026 (parcial)

| Modelo | AUC-ROC 2025 | 2026 | AUC-PR 2025 | 2026 | Top 10 % 2025 | 2026 |
|---|---|---|---|---|---|---|
| Línea base | 0,500 | 0,500 | 0,051 | 0,062 | 10,0 % | 10,0 % |
| Árbol (prof. 3) | 0,731 | 0,735 | 0,115 | 0,154 | 25,2 % | 28,7 % |
| Árbol (prof. 6) | 0,773 | 0,777 | 0,166 | 0,208 | 34,1 % | 37,7 % |
| Random Forest | **0,792** | **0,786** | **0,180** | **0,209** | **36,6 %** | 37,0 % |

**Por qué existe esta tabla.** 2026 está incompleto y su letalidad es más alta (6,2 % vs.
4,2–5,1 %), posiblemente porque los reportes de heridos recientes aún se están cargando.
¿Contamina eso el resultado?

- El **AUC-ROC** no depende de la proporción de fatales: es casi igual en ambos años y el
  orden de los modelos se mantiene. → La conclusión **no depende** de 2026.
- El **AUC-PR** y la captura **sí** dependen de la proporción base, por eso suben en 2026.
- Las cifras de **2025** son la referencia más conservadora (AUC 0,792 y 0,773).

### 9.4 Tabla VII — Comparación cualitativa

| | K-Means | Árbol de decisión | Random Forest |
|---|---|---|---|
| Tipo | No supervisado | Supervisado | Supervisado (conjunto) |
| Pregunta | ¿Dónde son más letales? | ¿Qué reglas separan los fatales? | ¿Qué pesa más? ¿Qué tan bien se anticipa? |
| Resultado | 6 zonas; silueta 0,40; letalidad 3,4–6,1 % | AUC 0,775; F1 0,238 | AUC 0,789; F1 0,224 |
| Interpretación | Alta (mapa) | Muy alta (reglas) | Media (importancias) |
| Entrenamiento | 1,1 s | 0,06 s | 0,7 s |
| Limitación | Exige fijar k; grupos "redondos" | Inestable; profundo = ilegible | Caja negra; más costoso |

Las técnicas **no compiten, se complementan**: K-Means dice **dónde**, el árbol **por qué**
(reglas) y el bosque **prioriza** mejor. La zona K-Means entra como variable a los
clasificadores.

---

## 10. Limitaciones y conclusiones

**Limitaciones:**

1. **2026 incompleto** (resuelto reportando 2025 aparte).
2. **Faltan variables clave:** velocidad, clima, uso de casco, alcohol, tipo de impacto.
   Por eso el AUC se queda en ≈ 0,79.
3. **Asociación ≠ causalidad:** "hay camión" se asocia a más muertes, pero el modelo no
   prueba que quitar el camión evitaría la muerte.
4. K-Means: zonas impuestas sobre una ciudad continua.
5. La importancia por impureza favorece variables con muchos valores.

**Conclusiones (memorizar):**

- Lo que más vuelve fatal un siniestro con víctimas: **vehículo pesado** (×4,2),
  **madrugada** (13,4 % a las 2 a. m.) y **peatones** (×2,2). La moto genera muchos heridos
  pero casi no sube la proporción de muertes.
- **Sur** (R. Uribe Uribe, Usme) 6,1 % vs. **Chapinero** 3,4 % → 1,8 veces.
- Predecir la muerte es difícil (AUC ≈ 0,78–0,79), pero se puede **priorizar**: el 10 %
  más riesgoso concentra el **36 %** de las muertes.
- Recomendación: **control de carga pesada** (occidente), **protección del peatón** (sur) y
  **control nocturno**.

---

## 11. Cifras clave (hoja de repaso)

| Qué | Cifra |
|---|---|
| Siniestros con víctimas 2022–2026 | 59 782 (2 833 fatales, 4,7 %) |
| Vehículos / personas asociadas | 103 218 / 144 518 |
| Entrenamiento / prueba | 38 875 (2022–24) / 20 907 (2025–26) |
| Fatales en prueba | 5,6 % → exactitud de "siempre heridos" = 94,4 % |
| Variables | 45 (13 numéricas + 32 one-hot) |
| Peso de un fatal | ≈ 22 veces un no fatal |
| K-Means | k = 6, silueta 0,40, 10 inicializaciones |
| Sur vs. Chapinero | 6,1 % vs. 3,4 % (×1,8) |
| Árbol | profundidad 6, ≥ 100 por hoja, AUC 0,775 |
| Regla más fuerte | pesado y no choque: 37,6 % |
| Bosque | 200 árboles, prof. 10, ≥ 20 por hoja, 6 de 45 variables por nodo, AUC 0,789 |
| Top 10 % | concentra 36,6 % de las muertes (3,6× el azar) |
| Variable más importante | vehículo pesado (19,9 %) |
| 2025 solo | AUC bosque 0,792, árbol 0,773 |

---

## 12. Banco de preguntas con respuesta

### Datos y preparación
**¿Por qué se agregan vehículos y personas en indicadores?**
Porque el modelo necesita una fila por siniestro. Un siniestro tiene varios vehículos y
personas; pegarlos directamente duplicaría el siniestro y lo contaría varias veces.

**¿Qué es la fuga de información y cómo la evitaron?**
Usar información que contiene la respuesta o que no existiría al predecir. Se evitó: (1) no
usando el estado herido/muerto de las personas; (2) entrenando K-Means solo con
2022–2024; (3) eligiendo hiperparámetros con 2024, sin mirar la prueba.

**¿Por qué solo siniestros con víctimas?**
Porque los "solo daños" casi dejaron de registrarse desde 2023 (cambio de procedimiento);
incluirlos haría que el modelo aprendiera ese cambio administrativo.

**¿Qué es one-hot y por qué se usó?**
Convertir una categoría en varias columnas 0/1, una por valor. Evita inventar un orden
entre localidades o clases de siniestro.

**¿Por qué no se escalaron las variables?**
Los árboles cortan por umbrales en una variable a la vez; la escala no cambia el orden de
los valores. En K-Means, lat y lon ya están en la misma escala física en Bogotá.

**¿Por qué no se borraron los faltantes?**
Son pocos y están en tablas secundarias; borrar el siniestro perdería el resto de su
información. Un faltante simplemente no activa el indicador.

### Validación y métricas
**¿Por qué validación temporal y no aleatoria?**
Porque el uso real es predecir el futuro con el pasado; la aleatoria mezcla años y da
resultados optimistas.

**¿Por qué 2026 se reporta aparte?**
Está incompleto (carga de reportes en curso) y su letalidad es atípica. 2025 completo
confirma las mismas conclusiones.

**¿Por qué la exactitud engaña aquí?**
Con 5,6 % de fatales, "siempre heridos" acierta 94,4 % sin detectar ninguna muerte.

**¿Qué significa AUC 0,5 y AUC 0,79?**
0,5: ordena como el azar. 0,79: si tomo un fatal y un no fatal al azar, el modelo le da
más riesgo al fatal el 79 % de las veces.

**¿Qué hace `class_weight="balanced"`?**
Pesa cada clase inversamente a su frecuencia; aquí un fatal pesa ≈ 22 veces un no fatal.
Sin esto, el modelo aprendería a decir siempre "heridos".

**¿Diferencia entre sensibilidad y precisión?**
Sensibilidad: de las muertes reales, cuántas detecto. Precisión: de las que marco, cuántas
son muertes reales. Suben y bajan en sentido contrario al mover el umbral.

**¿Por qué la precisión es tan baja (13–15 %)?**
Los fatales son pocos y faltan variables decisivas (velocidad, casco). Muchos siniestros
"parecen" de riesgo y no terminan en muerte. Aun así es ≈ 2,5 veces la tasa base.

### K-Means
**¿Por qué hay que fijar k antes?**
El algoritmo necesita k centros para empezar; no descubre el número de grupos. Por eso se
probaron k = 2 a 15 con varios criterios.

**¿Qué mide la silueta?**
Qué tan cerca está cada punto de su grupo (a) frente al grupo vecino (b):
s = (b − a) / max(a, b), de −1 a 1.

**¿Por qué no k = 2 si tiene la mejor silueta?**
Solo divide norte/sur, con letalidad casi igual (razón 1,19): no sirve para focalizar. La
silueta mide geometría, no utilidad. k = 6 tiene la mejor silueta entre k ≥ 4 y la razón
de letalidad salta a 1,77.

**¿Por qué K-Means no usa la columna fatal?**
Es no supervisado: busca grupos solo por ubicación. La letalidad se calcula **después**
para describir cada zona.

**¿Por qué 10 inicializaciones?**
K-Means puede quedar en un mínimo local según los centros iniciales; se queda la corrida
con menor inercia.

**¿Qué limita a K-Means aquí?**
Supone grupos redondos y de tamaño similar; los siniestros son continuos en la ciudad
(silueta moderada 0,40): son particiones útiles, no grupos naturales.

### Árbol de decisión
**¿Cómo se calcula Gini?** G = 1 − Σ p_c². En la raíz balanceada: 1 − 0,5² − 0,5² = 0,5.
Se elige el corte que más reduce el Gini ponderado de los hijos.

**¿Qué es el sobreajuste y cómo lo controlaron?**
Aprender el ruido del entrenamiento y fallar en datos nuevos. Se controló con profundidad
máxima (elegida en validación: 6), mínimo 100 casos por hoja y validación temporal.

**¿Por qué el árbol es inestable?**
Es voraz: si cambian un poco los datos puede cambiar el primer corte, y con él todo lo de
abajo.

**¿Cómo predice una probabilidad?**
Es la proporción (ponderada) de fatales en la hoja a la que llega el caso.

### Random Forest
**¿Qué es bagging o bootstrap?**
Entrenar cada árbol con una muestra con reemplazo de los datos, del mismo tamaño.

**¿Por qué elegir variables al azar en cada nodo?**
Para que los árboles sean distintos (menos correlacionados). Si todos empezaran con "¿hay
pesado?", se equivocarían igual y promediar no ayudaría.

**¿Por qué el bosque reduce la varianza y no el sesgo?**
Promediar modelos con errores independientes cancela su variabilidad, pero si a todos les
falta la misma información (velocidad, casco), el promedio comete el mismo error
sistemático.

**¿Más árboles sobreajustan?**
No: el promedio converge; más árboles solo lo estabilizan. Lo que sobreajusta es la
profundidad.

**¿Cómo se calcula la importancia y qué sesgo tiene?**
Reducción total de Gini que logra cada variable, promediada en los árboles. Favorece
variables con muchos valores posibles (p. ej., hora).

**¿Por qué el bosque mejora poco frente a un árbol de profundidad 6?**
Porque el límite está en los **datos** (faltan variables decisivas), no en el modelo. Los
dos extraen casi la misma señal; el bosque solo la ordena un poco mejor (AUC 0,789 vs.
0,775).

### Generales
**¿Por qué un no supervisado y dos supervisados?**
Responden preguntas distintas: dónde (sin etiquetas) y qué factores (con etiquetas). Se
combinan: la zona K-Means es una variable de los clasificadores.

**¿Por qué la zona casi no pesa en el bosque (2,7 %)?**
Porque lo que explica la letalidad del sur ya está en otras variables (más peatones). El
lugar en sí aporta poco una vez se conoce quiénes están involucrados.

**¿Qué recomendaría con estos resultados?**
Control de carga pesada (occidente), protección de peatones (sur) y control en la
madrugada. Usar el bosque o el árbol para priorizar casos de riesgo.

---

## 13. Glosario rápido

- **Letalidad:** % de siniestros con víctimas que dejan al menos un muerto.
- **Centroide:** promedio de los puntos de un grupo de K-Means.
- **Inercia:** suma de distancias al cuadrado de cada punto a su centroide.
- **Silueta:** cohesión vs. separación de cada punto (−1 a 1).
- **Gini:** impureza de un nodo, 1 − Σ p_c².
- **Hiperparámetro:** valor que se fija antes de entrenar (k, profundidad, n.º de árboles).
- **Sobreajuste:** el modelo memoriza el entrenamiento y generaliza mal.
- **Varianza / sesgo:** sensibilidad a la muestra / error sistemático del modelo.
- **Bootstrap:** muestreo con reemplazo.
- **Umbral:** probabilidad a partir de la cual se predice "fatal" (0,5).
- **ROC:** curva sensibilidad vs. tasa de falsos positivos al variar el umbral.
- **One-hot:** una columna 0/1 por cada valor de una categoría.
- **Fuga de información:** usar al entrenar información que contiene la respuesta.

---

## Anexo — Revisión del informe

Se comprobó **cada cifra** del informe (`informe/informe.tex`) contra `resultados/` y los
datos de `data/`: conteos, faltantes, letalidades, tablas II–VI, importancias, hojas del
árbol y la cifra de la madrugada (11,4 % de siniestros y 22,3 % de fatales entre 0 y 5 h).
**No hay cifras incorrectas.** Se hicieron seis aclaraciones para que el texto diga
exactamente lo que hace el código:

| Dónde | Cambio | Por qué |
|---|---|---|
| Métricas (§III-A) | Se indica que sensibilidad, precisión, F1 y exactitud usan **umbral 0,5** y que cada fatal **pesa ≈ 22 veces** | El umbral no estaba dicho y el peso solo aparecía en el guion del video |
| K-Means (§III-B) | **10 inicializaciones** por k; silueta sobre una **muestra de 15 000** puntos | Así está en el código; el jurado puede preguntarlo |
| Random Forest (§III-D) | **√45 ≈ 6 variables candidatas** por nodo | Es el núcleo del método y el video lo menciona |
| Tabla III | Se aclara que el perfil es de **2022–2026** | La Tabla II es solo de entrenamiento; sin la aclaración parecía el mismo periodo |
| Comparación (§IV-D) | "2,6 veces la tasa base" → **"2,4–2,6 veces"** | 2,6 es solo del árbol de prof. 6; el bosque tiene 0,134 / 0,056 = 2,4 |
| Fig. 4 | Se aclara que en la rama del vehículo pesado el **tercer nivel se muestra agrupado** | La figura dice "profundidad 3" pero esa rama solo muestra 2 niveles; sus hojas tienen la misma predicción |

**Cosas que conviene saber aunque no son errores:**

- El código elige k como la mejor silueta entre k = 4 y 15; la razón de letalidad
  (Tabla II) **confirma** la elección, no la decide.
- La Tabla I y la Fig. 1 usan todos los años (2022–2026). Son descriptivas: no
  intervienen en el entrenamiento, así que no hay fuga.
- La renumeración de zonas por letalidad usa todos los años, pero solo cambia los nombres
  de las columnas one-hot; los modelos son idénticos con cualquier numeración.
- En la Tabla V la negrita de exactitud marca el mejor **modelo**: la línea base tiene más
  exactitud (0,944) y por eso justamente no se usa la exactitud.
