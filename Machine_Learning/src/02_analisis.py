"""
Siniestros viales con victimas en Bogota 2022-2026: ¿que los vuelve FATALES?

Tres tecnicas de aprendizaje maquinal:
  1. K-Means (agrupacion)        -> zonas de la ciudad y su letalidad
  2. Arbol de decision (clasif.) -> reglas legibles de riesgo de muerte
  3. Random Forest (clasif.)     -> modelo mas preciso + importancia de variables

Objetivo: fatal = 1 si el siniestro dejo al menos un muerto (vs. solo heridos).
Validacion temporal: entrenar con 2022-2024, evaluar con 2025-2026.

Uso:  python src/02_analisis.py
Salida: resultados/*.csv, resultados/metricas.json, informe/figuras/*.pdf|png
"""
import json
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (average_precision_score, balanced_accuracy_score,
                             confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score, roc_curve,
                             silhouette_score)
from sklearn.tree import DecisionTreeClassifier, export_text

RAIZ = Path(__file__).resolve().parent.parent
DATA, RES, FIG = RAIZ / "data", RAIZ / "resultados", RAIZ / "informe" / "figuras"
RES.mkdir(exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)
SEMILLA = 42

# ---- estilo de graficas (marcas delgadas, ejes discretos, colores fijos) ----
AZUL, NARANJA, GRIS, TEXTO = "#257de0", "#f47230", "#9c9c9c", "#191919"
plt.rcParams.update({
    "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": "#bbbbbb", "axes.labelcolor": TEXTO, "text.color": TEXTO,
    "xtick.color": "#666666", "ytick.color": "#666666",
    "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.5,
    "axes.axisbelow": True, "savefig.bbox": "tight", "font.family": "serif",
})
ANCHO = 3.45  # ancho de una columna IEEE en pulgadas


def guardar(fig, nombre):
    fig.savefig(FIG / f"{nombre}.pdf")
    fig.savefig(FIG / f"{nombre}.png", dpi=200)
    plt.close(fig)


# =========================================================================
# 1. Carga y preparacion
# =========================================================================
acc = pd.read_csv(DATA / "siniestros.csv")
veh = pd.read_csv(DATA / "vehiculos.csv")
act = pd.read_csv(DATA / "actores.csv")

acc["fatal"] = (acc["GRAVEDAD"] == "CON MUERTOS").astype(int)  # variable objetivo
acc["anio"] = acc["ANO_OCURRENCIA_ACC"].astype(int)
acc["LOCALIDAD"] = acc["LOCALIDAD"].fillna("SIN DATO")
acc["hora"] = pd.to_datetime(acc["HORA_OCURRENCIA_ACC"], format="%H:%M:%S").dt.hour
DIAS = ["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES", "SABADO", "DOMINGO"]
acc["dia_semana"] = acc["DIA_OCURRENCIA_ACC"].map({d: i for i, d in enumerate(DIAS)})
acc["fin_de_semana"] = (acc["dia_semana"] >= 5).astype(int)
acc["noche"] = ((acc["hora"] >= 19) | (acc["hora"] <= 5)).astype(int)
acc["via_principal"] = (acc["MVINOMBRE"].fillna("SIN_NMG") != "SIN_NMG").astype(int)


def marcar(df_rel, filtro, nombre):
    acc[nombre] = acc["FORMULARIO"].isin(set(df_rel.loc[filtro, "FORMULARIO"])).astype(int)


# Vehiculos involucrados (tabla relacionada por FORMULARIO)
marcar(veh, veh.CLASE.isin(["MOTOCICLETA", "MOTOCICLO", "MOTOCARRO", "MOTOTRICICLO",
                            "CUATRIMOTO"]), "hay_moto")
marcar(veh, veh.CLASE == "BICICLETA", "hay_bicicleta")
marcar(veh, veh.CLASE.isin(["BUS", "BUSETA", "MICROBUS", "BUS ARTICULADO",
                            "BUS ALIMENTADOR"]), "hay_transporte_publico")
marcar(veh, veh.CLASE.isin(["CAMION, FURGON", "TRACTOCAMION", "VOLQUETA"]),
       "hay_vehiculo_pesado")
acc["n_vehiculos"] = acc["FORMULARIO"].map(veh.groupby("FORMULARIO").size()).fillna(0)
# Personas involucradas (condicion y edad; NO su estado herido/muerto)
marcar(act, act.CONDICION == "PEATON", "hay_peaton")
marcar(act, act.EDAD >= 60, "hay_adulto_mayor")
marcar(act, act.EDAD < 18, "hay_menor")

print("Registros:", len(acc), "| fatales: %d (%.2f%%)" % (acc.fatal.sum(), 100 * acc.fatal.mean()))
print(acc.groupby("anio").fatal.agg(["size", "sum", "mean"]))

entreno = acc[acc.anio <= 2024].copy()
prueba = acc[acc.anio >= 2025].copy()

# ---- figura exploratoria: letalidad por hora ----
tasa_hora = acc.groupby("hora")["fatal"].mean() * 100
fig, ax = plt.subplots(figsize=(ANCHO, 1.7))
ax.bar(tasa_hora.index, tasa_hora.values, color=AZUL, width=0.8)
ax.axhline(acc.fatal.mean() * 100, color=GRIS, lw=1, ls="--")
ax.text(14, acc.fatal.mean() * 100 + 0.3, "promedio", ha="center", fontsize=6.5,
        color="#666666")
ax.set_xlabel("Hora del día")
ax.set_ylabel("% fatales")
ax.set_xticks(range(0, 24, 3))
ax.grid(axis="x", visible=False)
guardar(fig, "fig1_letalidad_hora")

# ---- tasas descriptivas por factor (para el texto) ----
FACTORES = ["noche", "fin_de_semana", "via_principal", "hay_moto", "hay_bicicleta",
            "hay_transporte_publico", "hay_vehiculo_pesado", "hay_peaton",
            "hay_adulto_mayor", "hay_menor"]
factores = pd.DataFrame({f: {"pct_casos": acc[f].mean(),
                             "letalidad_si": acc.loc[acc[f] == 1, "fatal"].mean(),
                             "letalidad_no": acc.loc[acc[f] == 0, "fatal"].mean()}
                         for f in FACTORES}).T
factores["razon"] = factores.letalidad_si / factores.letalidad_no
factores.round(4).to_csv(RES / "letalidad_por_factor.csv")
print("\nLetalidad por factor:\n", factores.round(3).to_string())
por_clase = acc.groupby("CLASE_ACC").fatal.agg(["size", "mean"])
por_clase.round(4).to_csv(RES / "letalidad_por_clase.csv")
print(por_clase.round(3))

# =========================================================================
# 2. TECNICA 1: K-Means sobre coordenadas -> zonas
# =========================================================================
coords_tr = entreno[["LATITUD", "LONGITUD"]].to_numpy()
rng = np.random.default_rng(SEMILLA)
muestra = coords_tr[rng.choice(len(coords_tr), 15000, replace=False)]
ks, inercias, siluetas, sel_k = range(2, 16), [], [], []
for k in ks:
    km = KMeans(n_clusters=k, n_init=10, random_state=SEMILLA).fit(coords_tr)
    inercias.append(km.inertia_)
    siluetas.append(silhouette_score(muestra, km.predict(muestra)))
    # ¿Que tanto distingue cada particion la letalidad entre zonas? (solo entrenamiento)
    let = entreno.groupby(km.labels_)["fatal"].agg(["mean", "size"])
    sel_k.append(dict(k=k, silueta=siluetas[-1], letal_min=let["mean"].min(),
                      letal_max=let["mean"].max(),
                      razon_max_min=let["mean"].max() / let["mean"].min(),
                      zona_mas_pequena=int(let["size"].min())))
sel_k = pd.DataFrame(sel_k)
sel_k.round(4).to_csv(RES / "kmeans_seleccion_k.csv", index=False)
print("\nSeleccion de k:\n", sel_k.round(3).to_string(index=False))
# k con mejor silueta entre 4 y 15 (k=2-3 solo parte la ciudad en norte/sur)
K = max(range(4, 16), key=lambda k: siluetas[k - 2])
fig, axs = plt.subplots(1, 2, figsize=(ANCHO, 1.5))
axs[0].plot(list(ks), inercias, color=AZUL, lw=1.5, marker="o", ms=3)
axs[0].set_title("Inercia (codo)")
axs[1].plot(list(ks), siluetas, color=AZUL, lw=1.5, marker="o", ms=3)
axs[1].set_title("Coef. de silueta")
for a in axs:
    a.axvline(K, color=NARANJA, lw=1, ls="--")
    a.set_xlabel("k")
    a.set_xticks([2, 4, 6, 8, 10, 12, 14])
axs[0].set_yticks([])
guardar(fig, "fig2_codo_silueta")

t0 = time.time()
kmeans = KMeans(n_clusters=K, n_init=10, random_state=SEMILLA).fit(coords_tr)
t_kmeans = time.time() - t0
acc["zona"] = kmeans.predict(acc[["LATITUD", "LONGITUD"]].to_numpy())

# Renumerar zonas 1..K segun letalidad (1 = la mas letal)
perfil = acc.groupby("zona").agg(
    siniestros=("fatal", "size"), fatales=("fatal", "sum"), letalidad=("fatal", "mean"),
    pct_peaton=("hay_peaton", "mean"), pct_pesado=("hay_vehiculo_pesado", "mean"),
    pct_moto=("hay_moto", "mean"), pct_noche=("noche", "mean"),
    localidad=("LOCALIDAD", lambda s: ", ".join(s.value_counts().index[:2].str.title())),
    lat=("LATITUD", "mean"), lon=("LONGITUD", "mean"))
orden = perfil["letalidad"].rank(ascending=False, method="first").astype(int)
acc["zona"] = acc["zona"].map(orden)
perfil.index = perfil.index.map(orden)
perfil = perfil.sort_index()
entreno["zona"] = acc.loc[entreno.index, "zona"]
prueba["zona"] = acc.loc[prueba.index, "zona"]
sil_final = siluetas[K - 2]
perfil.round(4).to_csv(RES / "kmeans_perfil_zonas.csv")
print(f"\nK-Means k={K} silueta={sil_final:.3f}\n", perfil.round(3).to_string())

# ---- mapa: puntos coloreados por la letalidad de su zona ----
m = acc.sample(min(30000, len(acc)), random_state=SEMILLA)
tasa = m["zona"].map(perfil["letalidad"]) * 100
fig, ax = plt.subplots(figsize=(ANCHO, 3.6))
vmin, vmax = np.floor(perfil.letalidad.min() * 100) - 1, np.ceil(perfil.letalidad.max() * 100)
sc = ax.scatter(m.LONGITUD, m.LATITUD, c=tasa, cmap="Blues", vmin=vmin, vmax=vmax,
                s=0.8, alpha=0.7, linewidths=0, rasterized=True)
for z, r in perfil.iterrows():
    ax.text(r.lon, r.lat, f"Z{z}\n{100*r.letalidad:.1f}%", ha="center",
            va="center", fontsize=6.5, weight="bold",
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#888888", lw=0.5))
cb = fig.colorbar(sc, ax=ax, fraction=0.04, pad=0.02)
cb.set_label("% de siniestros fatales en la zona")
cb.solids.set_alpha(1)
ax.set_xlabel("Longitud")
ax.set_ylabel("Latitud")
ax.set_aspect("equal")
ax.set_xticks([-74.20, -74.10, -74.00])
ax.set_xlim(-74.23, -74.00)  # area urbana (se omiten pocos puntos rurales)
ax.set_ylim(4.45, 4.83)
ax.grid(False)
guardar(fig, "fig3_mapa_zonas")

# =========================================================================
# 3. Variables para los clasificadores
# =========================================================================
NUM = ["hora", "dia_semana", "fin_de_semana", "noche", "via_principal", "n_vehiculos",
       "hay_moto", "hay_bicicleta", "hay_transporte_publico", "hay_vehiculo_pesado",
       "hay_peaton", "hay_adulto_mayor", "hay_menor"]
CAT = ["CLASE_ACC", "LOCALIDAD", "zona"]


def matriz(df):
    return pd.get_dummies(df[NUM + CAT].astype({"zona": str}), columns=CAT,
                          prefix={"CLASE_ACC": "clase", "LOCALIDAD": "loc", "zona": "zona"},
                          dtype=int)


X_tr, X_te = matriz(entreno), matriz(prueba)
X_te = X_te.reindex(columns=X_tr.columns, fill_value=0)
y_tr, y_te = entreno["fatal"].to_numpy(), prueba["fatal"].to_numpy()
print(f"\nEntrenamiento: {len(X_tr)} ({y_tr.sum()} fatales)  "
      f"Prueba: {len(X_te)} ({y_te.sum()} fatales)  Variables: {X_tr.shape[1]}")
print("Columnas por grupo:", {g: int(X_tr.columns.str.startswith(g).sum())
                              for g in ["clase_", "loc_", "zona_"]}, "numericas:", len(NUM))


def captura_top(y, p, frac=0.10):
    """% de los siniestros fatales que quedan en el 10% de casos con mayor riesgo."""
    n = int(len(p) * frac)
    idx = np.argsort(-p)[:n]
    return y[idx].sum() / y.sum()


def evaluar(nombre, modelo, t_entreno):
    p = modelo.predict_proba(X_te)[:, 1]
    yhat = (p >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_te, yhat).ravel()
    r = dict(modelo=nombre, exactitud=(tp + tn) / len(y_te),
             exactitud_balanceada=balanced_accuracy_score(y_te, yhat),
             precision=precision_score(y_te, yhat, zero_division=0),
             sensibilidad=recall_score(y_te, yhat), f1=f1_score(y_te, yhat),
             auc_roc=roc_auc_score(y_te, p), auc_pr=average_precision_score(y_te, p),
             captura_top10=captura_top(y_te, p), tiempo_s=t_entreno,
             vp=int(tp), fp=int(fp), fn=int(fn), vn=int(tn))
    print(f"{nombre:26s} " + "  ".join(f"{k}={v:.3f}" for k, v in r.items()
                                       if isinstance(v, float)))
    return r, p


base = dict(modelo="Linea base (siempre 'heridos')", exactitud=1 - y_te.mean(),
            exactitud_balanceada=0.5, precision=0.0, sensibilidad=0.0, f1=0.0,
            auc_roc=0.5, auc_pr=y_te.mean(), captura_top10=0.10, tiempo_s=0.0,
            vp=0, fp=0, fn=int(y_te.sum()), vn=int(len(y_te) - y_te.sum()))

# Seleccion de hiperparametros: entrenar 2022-2023, validar 2024 (AUC-ROC)
val_tr = (entreno.anio <= 2023).to_numpy()
val_te = (entreno.anio == 2024).to_numpy()


def auc_val(modelo):
    modelo.fit(X_tr[val_tr], y_tr[val_tr])
    return roc_auc_score(y_tr[val_te], modelo.predict_proba(X_tr[val_te])[:, 1])


# =========================================================================
# 4. TECNICA 2: Arbol de decision
# =========================================================================
prof = {d: auc_val(DecisionTreeClassifier(max_depth=d, class_weight="balanced",
                                          min_samples_leaf=100, random_state=SEMILLA))
        for d in [2, 3, 4, 5, 6, 8, 10, 12]}
print("\nAUC validacion arbol por profundidad:", {k: round(v, 3) for k, v in prof.items()})
D = max(prof, key=prof.get)

t0 = time.time()
arbol = DecisionTreeClassifier(max_depth=D, class_weight="balanced", min_samples_leaf=100,
                               random_state=SEMILLA).fit(X_tr, y_tr)
r_arbol, p_arbol = evaluar(f"Arbol de decision (prof. {D})", arbol, time.time() - t0)

arbol3 = DecisionTreeClassifier(max_depth=3, class_weight="balanced", min_samples_leaf=100,
                                random_state=SEMILLA).fit(X_tr, y_tr)
r_arbol3, p_arbol3 = evaluar("Arbol de decision (prof. 3)", arbol3, 0)
(RES / "arbol_reglas_prof3.txt").write_text(export_text(arbol3, feature_names=list(X_tr.columns),
                                                        show_weights=True))
(RES / f"arbol_reglas_prof{D}.txt").write_text(export_text(arbol, feature_names=list(X_tr.columns)))

# Letalidad real (sin ponderar) de cada hoja del arbol de profundidad 3, en prueba
hojas = pd.DataFrame({"hoja": arbol3.apply(X_te), "fatal": y_te})
hojas = hojas.groupby("hoja").fatal.agg(n="size", fatales="sum", letalidad="mean")
hojas["pct_casos"] = hojas.n / len(y_te)
hojas.round(4).to_csv(RES / "arbol_prof3_hojas_prueba.csv")
print("\nHojas arbol prof. 3 (prueba):\n", hojas.round(3).to_string())

# =========================================================================
# 5. TECNICA 3: Random Forest
# =========================================================================
rf_val = {d: auc_val(RandomForestClassifier(n_estimators=200, max_depth=d,
                                            min_samples_leaf=20, class_weight="balanced",
                                            n_jobs=-1, random_state=SEMILLA))
          for d in [6, 10, 14, 20]}
print("\nAUC validacion RF por profundidad:", {k: round(v, 3) for k, v in rf_val.items()})
DRF = max(rf_val, key=rf_val.get)
t0 = time.time()
rf = RandomForestClassifier(n_estimators=200, max_depth=DRF, min_samples_leaf=20,
                            class_weight="balanced", n_jobs=-1,
                            random_state=SEMILLA).fit(X_tr, y_tr)
r_rf, p_rf = evaluar("Random Forest (200 arb.)", rf, time.time() - t0)

imp = pd.Series(rf.feature_importances_, index=X_tr.columns).sort_values(ascending=False)
imp.to_csv(RES / "rf_importancias.csv")
top = imp.head(10)[::-1]
NOMBRES = {"clase_ATROPELLO": "Clase: atropello", "hay_moto": "Hay motocicleta",
           "clase_CHOQUE": "Clase: choque", "n_vehiculos": "N.º de vehículos",
           "hora": "Hora", "hay_bicicleta": "Hay bicicleta",
           "clase_CAIDA DE OCUPANTE": "Clase: caída de ocupante",
           "dia_semana": "Día de la semana", "noche": "Noche (19-5 h)",
           "via_principal": "Vía principal", "fin_de_semana": "Fin de semana",
           "hay_transporte_publico": "Hay transporte público",
           "hay_vehiculo_pesado": "Hay vehículo pesado", "hay_peaton": "Hay peatón",
           "hay_adulto_mayor": "Hay adulto mayor (60+)", "hay_menor": "Hay menor de edad",
           "clase_VOLCAMIENTO": "Clase: volcamiento", "clase_OTRO": "Clase: otro"}
etq = [NOMBRES.get(c, c.replace("loc_", "Loc.: ").replace("zona_", "Zona K-Means ")
                   .title()) for c in top.index]
fig, ax = plt.subplots(figsize=(ANCHO, 2.2))
ax.barh(etq, top.values * 100, color=AZUL, height=0.7)
for y, v in enumerate(top.values * 100):
    ax.text(v + 0.3, y, f"{v:.1f}", va="center", fontsize=6.5, color="#444444")
ax.set_xlabel("Importancia (%)")
ax.grid(axis="y", visible=False)
guardar(fig, "fig5_importancia_rf")

# ---- curvas ROC ----
fig, ax = plt.subplots(figsize=(ANCHO, 2.4))
for nombre, p, col in [(f"Árbol de decisión prof. {D}", p_arbol, NARANJA),
                       ("Random Forest", p_rf, AZUL)]:
    fpr, tpr, _ = roc_curve(y_te, p)
    ax.plot(fpr, tpr, color=col, lw=1.8, label=f"{nombre} (AUC={roc_auc_score(y_te, p):.3f})")
ax.plot([0, 1], [0, 1], color=GRIS, lw=1, ls="--", label="Azar (AUC=0,5)")
ax.set_xlabel("Tasa de falsos positivos")
ax.set_ylabel("Sensibilidad")
ax.legend(loc="lower right", frameon=False)
guardar(fig, "fig6_roc")

# =========================================================================
# 5b. Evaluacion separada por anio de prueba: 2025 (anio completo) y 2026
#     (parcial: los ultimos meses aun se estan cargando en la fuente)
# =========================================================================
anio_te = prueba["anio"].to_numpy()
por_anio = []
for nombre, p in [("Arbol de decision (prof. 3)", p_arbol3),
                  (f"Arbol de decision (prof. {D})", p_arbol),
                  ("Random Forest (200 arb.)", p_rf)]:
    for a in (2025, 2026):
        msk = anio_te == a
        yt, pt = y_te[msk], p[msk]
        yh = (pt >= 0.5).astype(int)
        por_anio.append(dict(modelo=nombre, anio=a, n=int(msk.sum()), fatales=int(yt.sum()),
                             letalidad=yt.mean(), sensibilidad=recall_score(yt, yh),
                             precision=precision_score(yt, yh), f1=f1_score(yt, yh),
                             auc_roc=roc_auc_score(yt, pt), auc_pr=average_precision_score(yt, pt),
                             captura_top10=captura_top(yt, pt)))
por_anio = pd.DataFrame(por_anio)
por_anio.to_csv(RES / "comparacion_por_anio_prueba.csv", index=False)
print("\nPrueba por anio:\n", por_anio.round(3).to_string(index=False))

# Registros por mes (para documentar el corte y la carga incompleta de 2026)
fecha = pd.to_datetime(acc["FECHA_OCURRENCIA_ACC"], unit="ms")
mensual = acc.groupby([fecha.dt.year.rename("anio"), fecha.dt.month.rename("mes")]).fatal.agg(
    siniestros="size", fatales="sum").reset_index()
mensual.to_csv(RES / "registros_por_mes.csv", index=False)
print("\nFecha min/max:", fecha.min().date(), fecha.max().date())
print(mensual[mensual.anio >= 2025].pivot(index="mes", columns="anio", values="siniestros"))

# =========================================================================
# 6. Resumen
# =========================================================================
tabla = pd.DataFrame([base, r_arbol3, r_arbol, r_rf])
tabla.to_csv(RES / "comparacion_modelos.csv", index=False)
resumen = {
    "registros_total": int(len(acc)), "fatales_total": int(acc.fatal.sum()),
    "entreno": int(len(X_tr)), "prueba": int(len(X_te)),
    "fatales_entreno": int(y_tr.sum()), "fatales_prueba": int(y_te.sum()),
    "n_variables": int(X_tr.shape[1]), "pct_fatal": float(acc.fatal.mean()),
    "por_anio": acc.groupby("anio").fatal.agg(["size", "sum", "mean"]).round(4).to_dict(),
    "kmeans": {"k": K, "silueta": float(sil_final), "tiempo_s": t_kmeans,
               "silueta_por_k": dict(zip(ks, map(float, siluetas)))},
    "arbol_profundidad": int(D), "auc_val_arbol": prof,
    "rf_profundidad": int(DRF), "auc_val_rf": rf_val,
    "letalidad_por_hora": tasa_hora.round(2).to_dict(),
    "letalidad_noche": acc.groupby("noche").fatal.mean().round(4).to_dict(),
}
(RES / "metricas.json").write_text(json.dumps(resumen, indent=2, default=str, ensure_ascii=False))
print("\n", tabla.round(3).to_string())
