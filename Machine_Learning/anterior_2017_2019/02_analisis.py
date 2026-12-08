"""
Analisis de siniestros viales de Bogota 2017-2019 con tres tecnicas de aprendizaje:

  1. K-Means (agrupacion)        -> zonas criticas de la ciudad a partir de lat/lon
  2. Arbol de decision (clasif.) -> reglas legibles para predecir si hay victimas
  3. Random Forest (clasif.)     -> modelo mas preciso + importancia de variables

Pregunta: un siniestro, ¿deja victimas (heridos o muertos) o solo danos materiales?
Validacion temporal: se entrena con 2017-2018 y se evalua con 2019.

Uso:  python src/02_analisis.py
Salida: resultados/*.csv, resultados/metricas.json, informe/figuras/*.pdf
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
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score,
                             roc_curve, silhouette_score)
from sklearn.tree import DecisionTreeClassifier, export_text, plot_tree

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
acc = pd.read_csv(DATA / "siniestros_2017_2019.csv")
veh = pd.read_csv(DATA / "vehiculos_2017_2019.csv")

acc["victimas"] = (acc["GRAVEDAD"] != "SOLO DANOS").astype(int)  # variable objetivo
acc["anio"] = acc["ANO_OCURRENCIA_ACC"].astype(int)
acc["hora"] = pd.to_datetime(acc["HORA_OCURRENCIA_ACC"], format="%H:%M:%S").dt.hour
DIAS = ["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES", "SABADO", "DOMINGO"]
acc["dia_semana"] = acc["DIA_OCURRENCIA_ACC"].map({d: i for i, d in enumerate(DIAS)})
acc["fin_de_semana"] = (acc["dia_semana"] >= 5).astype(int)
acc["noche"] = ((acc["hora"] >= 19) | (acc["hora"] <= 5)).astype(int)
acc["via_principal"] = (acc["MVINOMBRE"].fillna("SIN_NMG") != "SIN_NMG").astype(int)

# Vehiculos involucrados por siniestro (tabla relacionada por FORMULARIO)
grupos = {
    "moto": ["MOTOCICLETA", "MOTOCICLO", "MOTOCARRO", "MOTOTRICICLO", "CUATRIMOTO"],
    "bicicleta": ["BICICLETA"],
    "transporte_publico": ["BUS", "BUSETA", "MICROBUS"],
    "vehiculo_pesado": ["CAMION, FURGON", "TRACTOCAMION", "VOLQUETA"],
}
for g, clases in grupos.items():
    forms = set(veh.loc[veh["CLASE"].isin(clases), "FORMULARIO"])
    acc[f"hay_{g}"] = acc["FORMULARIO"].isin(forms).astype(int)
acc["n_vehiculos"] = acc["FORMULARIO"].map(veh.groupby("FORMULARIO").size()).fillna(0)

print("Registros:", len(acc), "| con victimas: %.1f%%" % (100 * acc.victimas.mean()))

entreno = acc[acc.anio <= 2018].copy()
prueba = acc[acc.anio == 2019].copy()

# ---- figura exploratoria: tasa de victimas por hora ----
tasa_hora = acc.groupby("hora")["victimas"].mean() * 100
fig, ax = plt.subplots(figsize=(ANCHO, 1.7))
ax.bar(tasa_hora.index, tasa_hora.values, color=AZUL, width=0.8)
ax.axhline(acc.victimas.mean() * 100, color=GRIS, lw=1, ls="--")
ax.text(11, acc.victimas.mean() * 100 + 1.2, "promedio", ha="center", fontsize=6.5,
        color="#666666")
ax.set_xlabel("Hora del día")
ax.set_ylabel("% con víctimas")
ax.set_xticks(range(0, 24, 3))
ax.grid(axis="x", visible=False)
guardar(fig, "fig1_tasa_hora")

# =========================================================================
# 2. TECNICA 1: K-Means sobre coordenadas -> zonas
# =========================================================================
coords_tr = entreno[["LATITUD", "LONGITUD"]].to_numpy()
muestra = coords_tr[np.random.default_rng(SEMILLA).choice(len(coords_tr), 20000,
                                                           replace=False)]
ks, inercias, siluetas = range(2, 16), [], []
for k in ks:
    km = KMeans(n_clusters=k, n_init=10, random_state=SEMILLA).fit(coords_tr)
    inercias.append(km.inertia_)
    siluetas.append(silhouette_score(muestra, km.predict(muestra)))
# k con mejor silueta entre 4 y 15 (k=2-3 solo parte la ciudad en norte/sur)
K = max(range(4, 16), key=lambda k: siluetas[k - 2])
fig, axs = plt.subplots(1, 2, figsize=(ANCHO, 1.5))
axs[0].plot(list(ks), np.array(inercias), color=AZUL, lw=2, marker="o", ms=3)
axs[0].set_title("Inercia (codo)")
axs[1].plot(list(ks), siluetas, color=AZUL, lw=2, marker="o", ms=3)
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
for df in (entreno, prueba):
    df["zona"] = kmeans.predict(df[["LATITUD", "LONGITUD"]].to_numpy())
acc["zona"] = kmeans.predict(acc[["LATITUD", "LONGITUD"]].to_numpy())

# Renumerar zonas de 1..K segun tasa de victimas (1 = la mas grave)
perfil = acc.groupby("zona").agg(
    siniestros=("victimas", "size"), pct_victimas=("victimas", "mean"),
    pct_muertos=("GRAVEDAD", lambda s: (s == "CON MUERTOS").mean()),
    pct_moto=("hay_moto", "mean"), pct_atropello=("CLASE_ACC", lambda s: (s == "ATROPELLO").mean()),
    pct_noche=("noche", "mean"),
    localidad=("LOCALIDAD", lambda s: ", ".join(s.value_counts().index[:2].str.title())),
    lat=("LATITUD", "mean"), lon=("LONGITUD", "mean"))
orden = perfil["pct_victimas"].rank(ascending=False, method="first").astype(int)
for df in (acc, entreno, prueba):
    df["zona"] = df["zona"].map(orden)
perfil.index = perfil.index.map(orden)
perfil = perfil.sort_index()
sil_final = silhouette_score(muestra, orden.loc[kmeans.predict(muestra)].to_numpy())
perfil.round(4).to_csv(RES / "kmeans_perfil_zonas.csv")
print("\nPerfil de zonas K-Means:\n", perfil.round(3).to_string())

# ---- mapa: puntos coloreados por la tasa de victimas de su zona ----
m = acc.sample(40000, random_state=SEMILLA)
tasa = m["zona"].map(perfil["pct_victimas"]) * 100
fig, ax = plt.subplots(figsize=(ANCHO, 3.6))
sc = ax.scatter(m.LONGITUD, m.LATITUD, c=tasa, cmap="Blues", vmin=15, vmax=60,
                s=0.6, alpha=0.6, linewidths=0, rasterized=True)
for z, r in perfil.iterrows():
    ax.text(r.lon, r.lat, f"Z{z}\n{100*r.pct_victimas:.0f}%", ha="center",
            va="center", fontsize=6.5, weight="bold",
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#888888", lw=0.5))
cb = fig.colorbar(sc, ax=ax, fraction=0.04, pad=0.02)
cb.set_label("% de siniestros con víctimas en la zona")
cb.solids.set_alpha(1)
ax.set_xlabel("Longitud")
ax.set_ylabel("Latitud")
ax.set_aspect("equal")
ax.set_xticks([-74.20, -74.10, -74.00])
ax.grid(False)
guardar(fig, "fig3_mapa_zonas")

# =========================================================================
# 3. Variables para los clasificadores
# =========================================================================
NUM = ["hora", "dia_semana", "fin_de_semana", "noche", "via_principal",
       "n_vehiculos", "hay_moto", "hay_bicicleta", "hay_transporte_publico",
       "hay_vehiculo_pesado"]
CAT = ["CLASE_ACC", "LOCALIDAD", "zona"]


def matriz(df):
    X = pd.get_dummies(df[NUM + CAT].astype({"zona": str}), columns=CAT,
                       prefix={"CLASE_ACC": "clase", "LOCALIDAD": "loc", "zona": "zona"},
                       dtype=int)
    return X


X_tr, X_te = matriz(entreno), matriz(prueba)
X_te = X_te.reindex(columns=X_tr.columns, fill_value=0)
y_tr, y_te = entreno["victimas"].to_numpy(), prueba["victimas"].to_numpy()
print(f"\nEntrenamiento: {len(X_tr)}  Prueba: {len(X_te)}  Variables: {X_tr.shape[1]}")


def evaluar(nombre, modelo, t_entreno):
    p = modelo.predict_proba(X_te)[:, 1]
    yhat = (p >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_te, yhat).ravel()
    r = dict(modelo=nombre, exactitud=accuracy_score(y_te, yhat),
             precision=precision_score(y_te, yhat), sensibilidad=recall_score(y_te, yhat),
             f1=f1_score(y_te, yhat), auc=roc_auc_score(y_te, p),
             tiempo_s=t_entreno, vp=int(tp), fp=int(fp), fn=int(fn), vn=int(tn))
    print(f"{nombre:22s} " + "  ".join(f"{k}={v:.3f}" for k, v in r.items()
                                       if isinstance(v, float)))
    return r, p


# Linea base: siempre predecir la clase mayoritaria ("solo danos")
base = dict(modelo="Linea base (mayoritaria)", exactitud=1 - y_te.mean(),
            precision=0.0, sensibilidad=0.0, f1=0.0, auc=0.5, tiempo_s=0.0)

# =========================================================================
# 4. TECNICA 2: Arbol de decision
# =========================================================================
# Profundidad elegida con validacion (entrenar 2017, validar 2018)
val_tr, val_te = entreno.anio == 2017, entreno.anio == 2018
prof = {}
for d in [2, 3, 4, 5, 6, 8, 10, 12, 15]:
    t = DecisionTreeClassifier(max_depth=d, class_weight="balanced", min_samples_leaf=50,
                               random_state=SEMILLA).fit(X_tr[val_tr], y_tr[val_tr])
    prof[d] = f1_score(y_tr[val_te], t.predict(X_tr[val_te]))
print("\nF1 validacion por profundidad:", {k: round(v, 3) for k, v in prof.items()})
D = max(prof, key=prof.get)

t0 = time.time()
arbol = DecisionTreeClassifier(max_depth=D, class_weight="balanced", min_samples_leaf=50,
                               random_state=SEMILLA).fit(X_tr, y_tr)
r_arbol, p_arbol = evaluar(f"Arbol de decision (prof. {D})", arbol, time.time() - t0)

# Arbol pequeno (profundidad 3) solo para explicar las reglas
arbol3 = DecisionTreeClassifier(max_depth=3, class_weight="balanced", min_samples_leaf=50,
                                random_state=SEMILLA).fit(X_tr, y_tr)
r_arbol3, _ = evaluar("Arbol de decision (prof. 3)", arbol3, 0)
(RES / "arbol_reglas_prof3.txt").write_text(export_text(arbol3, feature_names=list(X_tr.columns)))
fig, ax = plt.subplots(figsize=(7.16, 2.9))
plot_tree(arbol3, feature_names=list(X_tr.columns), class_names=["Solo daños", "Víctimas"],
          filled=False, impurity=False, proportion=True, rounded=True, fontsize=6,
          precision=2, ax=ax)
guardar(fig, "anexo_arbol_sklearn")

# Tasas reales (sin ponderar) de las 4 reglas principales del arbol, en 2019
es_choque = prueba.CLASE_ACC == "CHOQUE"
reglas = {
    "no_choque": prueba[~es_choque],
    "choque_moto": prueba[es_choque & (prueba.hay_moto == 1)],
    "choque_bici_sin_moto": prueba[es_choque & (prueba.hay_moto == 0) & (prueba.hay_bicicleta == 1)],
    "choque_solo_autos": prueba[es_choque & (prueba.hay_moto == 0) & (prueba.hay_bicicleta == 0)],
}
reglas = pd.DataFrame({k: dict(n=len(v), pct_del_total=len(v) / len(prueba),
                               pct_victimas=v.victimas.mean()) for k, v in reglas.items()}).T
reglas.round(4).to_csv(RES / "arbol_reglas_tasas_2019.csv")
print("\nReglas del arbol (2019):\n", reglas.round(3).to_string())

# =========================================================================
# 5. TECNICA 3: Random Forest
# =========================================================================
t0 = time.time()
rf = RandomForestClassifier(n_estimators=200, max_depth=15, min_samples_leaf=20,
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
           "hay_vehiculo_pesado": "Hay vehículo pesado",
           "clase_VOLCAMIENTO": "Clase: volcamiento"}
etq = [NOMBRES.get(c, c.replace("loc_", "Loc.: ").replace("zona_", "Zona K-Means ")
                   .title()) for c in top.index]
fig, ax = plt.subplots(figsize=(ANCHO, 2.2))
ax.barh(etq, top.values * 100, color=AZUL, height=0.7)
for y, v in enumerate(top.values * 100):
    ax.text(v + 0.4, y, f"{v:.1f}", va="center", fontsize=6.5, color="#444444")
ax.set_xlabel("Importancia (%)")
ax.grid(axis="y", visible=False)
guardar(fig, "fig5_importancia_rf")

# ---- curvas ROC ----
fig, ax = plt.subplots(figsize=(ANCHO, 2.4))
for nombre, p, col in [("Árbol de decisión", p_arbol, NARANJA),
                       ("Random Forest", p_rf, AZUL)]:
    fpr, tpr, _ = roc_curve(y_te, p)
    ax.plot(fpr, tpr, color=col, lw=2, label=f"{nombre} (AUC={roc_auc_score(y_te, p):.3f})")
ax.plot([0, 1], [0, 1], color=GRIS, lw=1, ls="--", label="Azar (AUC=0.5)")
ax.set_xlabel("Tasa de falsos positivos")
ax.set_ylabel("Sensibilidad")
ax.legend(loc="lower right", frameon=False)
guardar(fig, "fig6_roc")

# =========================================================================
# 5b. Escenario dificil: solo siniestros clase CHOQUE (89% de los datos).
#     Aqui la clase del siniestro ya no "delata" la gravedad.
# =========================================================================
ch_tr = (entreno.CLASE_ACC == "CHOQUE").to_numpy()
ch_te = (prueba.CLASE_ACC == "CHOQUE").to_numpy()
choques = []
for nombre, mod in [("Arbol de decision (prof. 3)", DecisionTreeClassifier(
                        max_depth=3, class_weight="balanced", min_samples_leaf=50,
                        random_state=SEMILLA)),
                    (f"Arbol de decision (prof. {D})", DecisionTreeClassifier(
                        max_depth=D, class_weight="balanced", min_samples_leaf=50,
                        random_state=SEMILLA)),
                    ("Random Forest (200 arb.)", RandomForestClassifier(
                        n_estimators=200, max_depth=15, min_samples_leaf=20,
                        class_weight="balanced", n_jobs=-1, random_state=SEMILLA))]:
    mod.fit(X_tr[ch_tr], y_tr[ch_tr])
    p = mod.predict_proba(X_te[ch_te])[:, 1]
    yhat = (p >= 0.5).astype(int)
    yt = y_te[ch_te]
    choques.append(dict(modelo=nombre, exactitud=accuracy_score(yt, yhat),
                        precision=precision_score(yt, yhat), sensibilidad=recall_score(yt, yhat),
                        f1=f1_score(yt, yhat), auc=roc_auc_score(yt, p)))
choques = pd.DataFrame(choques)
choques.to_csv(RES / "comparacion_solo_choques.csv", index=False)
print("\nEscenario solo choques (base mayoritaria = %.3f):" % (1 - y_te[ch_te].mean()))
print(choques.round(3).to_string())

# =========================================================================
# 6. Resumen
# =========================================================================
tabla = pd.DataFrame([base, r_arbol3, r_arbol, r_rf])
tabla.to_csv(RES / "comparacion_modelos.csv", index=False)
resumen = {
    "registros_total": int(len(acc)), "entreno": int(len(X_tr)), "prueba": int(len(X_te)),
    "n_variables": int(X_tr.shape[1]), "pct_victimas": float(acc.victimas.mean()),
    "gravedad": acc.GRAVEDAD.value_counts().to_dict(),
    "kmeans": {"k": K, "silueta": float(sil_final), "tiempo_s": t_kmeans,
               "silueta_por_k": dict(zip(ks, map(float, siluetas)))},
    "arbol_profundidad": int(D), "f1_val_por_prof": prof,
    "tasa_victimas_por_hora": tasa_hora.round(2).to_dict(),
    "tasa_por_clase": acc.groupby("CLASE_ACC").victimas.agg(["mean", "size"]).round(3).to_dict(),
    "tasa_moto": acc.groupby("hay_moto").victimas.mean().round(3).to_dict(),
    "tasa_bici": acc.groupby("hay_bicicleta").victimas.mean().round(3).to_dict(),
    "tasa_noche": acc.groupby("noche").victimas.mean().round(3).to_dict(),
    "tasa_finde": acc.groupby("fin_de_semana").victimas.mean().round(3).to_dict(),
    "tasa_via_principal": acc.groupby("via_principal").victimas.mean().round(3).to_dict(),
    "tasa_moto_choque": acc[acc.CLASE_ACC == "CHOQUE"].groupby("hay_moto").victimas.mean().round(3).to_dict(),
}
(RES / "metricas.json").write_text(json.dumps(resumen, indent=2, default=str, ensure_ascii=False))
print("\n", tabla.round(3).to_string())
