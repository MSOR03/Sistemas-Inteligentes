"""
Extrae del proyecto todos los datos que usan las animaciones -> video/datos_video.json

Fuentes: data/*.csv (los mismos datos del analisis) y resultados/*.csv|json (salidas de
src/02_analisis.py). La preparacion de variables repite la de src/02_analisis.py y al final
se comprueba que los AUC coincidan con los del informe.

Uso:  .venv/bin/python video/extraer_datos.py   (~1 min)
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans, kmeans_plusplus
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score, roc_curve
from sklearn.tree import DecisionTreeClassifier

RAIZ = Path(__file__).resolve().parent.parent
DATA, RES = RAIZ / "data", RAIZ / "resultados"
SALIDA = Path(__file__).resolve().parent / "datos_video.json"
SEMILLA = 42
d = {}

# ------------------------------------------------------------------ datos base
acc = pd.read_csv(DATA / "siniestros.csv")
veh = pd.read_csv(DATA / "vehiculos.csv")
act = pd.read_csv(DATA / "actores.csv")
met = json.loads((RES / "metricas.json").read_text())

d["filas"] = dict(siniestros=len(acc), vehiculos=len(veh), personas=len(act))
d["fatales_total"] = met["fatales_total"]
d["por_anio"] = {a: dict(n=met["por_anio"]["size"][a], fatales=met["por_anio"]["sum"][a])
                 for a in met["por_anio"]["size"]}
d["split"] = dict(entreno=met["entreno"], prueba=met["prueba"],
                  fatales_entreno=met["fatales_entreno"], fatales_prueba=met["fatales_prueba"],
                  n_variables=met["n_variables"])

# Ejemplo real de agregacion: un siniestro con varios vehiculos y personas
acc["fatal"] = (acc["GRAVEDAD"] == "CON MUERTOS").astype(int)
nv, npers = veh.groupby("FORMULARIO").size(), act.groupby("FORMULARIO").size()
cand = acc[(acc.FORMULARIO.map(nv) == 2) & (acc.FORMULARIO.map(npers) == 3)]
con_edad = act.groupby("FORMULARIO").EDAD.apply(lambda e: e.notna().all())
ej = cand[cand.FORMULARIO.isin(act.loc[act.CONDICION == "PEATON", "FORMULARIO"])
          & cand.FORMULARIO.map(con_edad).fillna(False).astype(bool)].iloc[0]
d["ejemplo"] = dict(
    formulario=str(ej.FORMULARIO), clase=ej.CLASE_ACC.title(),
    hora=str(ej.HORA_OCURRENCIA_ACC)[:5], localidad=str(ej.LOCALIDAD).title(),
    vehiculos=veh.loc[veh.FORMULARIO == ej.FORMULARIO, "CLASE"].str.title().tolist(),
    personas=[f"{c.title()}, {int(e) if e == e else '?'} años" for c, e in
              act.loc[act.FORMULARIO == ej.FORMULARIO, ["CONDICION", "EDAD"]].to_numpy()])

# ------------------------------------------------------------------ preparacion (= 02_analisis)
acc["anio"] = acc["ANO_OCURRENCIA_ACC"].astype(int)
acc["LOCALIDAD"] = acc["LOCALIDAD"].fillna("SIN DATO")
acc["hora"] = pd.to_datetime(acc["HORA_OCURRENCIA_ACC"], format="%H:%M:%S").dt.hour
DIAS = ["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES", "SABADO", "DOMINGO"]
acc["dia_semana"] = acc["DIA_OCURRENCIA_ACC"].map({x: i for i, x in enumerate(DIAS)})
acc["fin_de_semana"] = (acc["dia_semana"] >= 5).astype(int)
acc["noche"] = ((acc["hora"] >= 19) | (acc["hora"] <= 5)).astype(int)
acc["via_principal"] = (acc["MVINOMBRE"].fillna("SIN_NMG") != "SIN_NMG").astype(int)


def marcar(df_rel, filtro, nombre):
    acc[nombre] = acc["FORMULARIO"].isin(set(df_rel.loc[filtro, "FORMULARIO"])).astype(int)


marcar(veh, veh.CLASE.isin(["MOTOCICLETA", "MOTOCICLO", "MOTOCARRO", "MOTOTRICICLO",
                            "CUATRIMOTO"]), "hay_moto")
marcar(veh, veh.CLASE == "BICICLETA", "hay_bicicleta")
marcar(veh, veh.CLASE.isin(["BUS", "BUSETA", "MICROBUS", "BUS ARTICULADO",
                            "BUS ALIMENTADOR"]), "hay_transporte_publico")
marcar(veh, veh.CLASE.isin(["CAMION, FURGON", "TRACTOCAMION", "VOLQUETA"]),
       "hay_vehiculo_pesado")
acc["n_vehiculos"] = acc["FORMULARIO"].map(nv).fillna(0)
marcar(act, act.CONDICION == "PEATON", "hay_peaton")
marcar(act, act.EDAD >= 60, "hay_adulto_mayor")
marcar(act, act.EDAD < 18, "hay_menor")
entreno, prueba = acc[acc.anio <= 2024].copy(), acc[acc.anio >= 2025].copy()

# ------------------------------------------------------------------ K-Means
coords = entreno[["LATITUD", "LONGITUD"]].to_numpy()
km = KMeans(n_clusters=6, n_init=10, random_state=SEMILLA).fit(coords)

# Iteraciones de Lloyd (para animarlas): 10 inicios k-means++, se anima el de menor inercia
corridas = []
for s in range(10):
    c, _ = kmeans_plusplus(coords, 6, random_state=s)
    hist = [c.copy()]
    for _ in range(100):
        lab = ((coords[:, None, :] - c[None]) ** 2).sum(-1).argmin(1)
        nuevo = np.array([coords[lab == j].mean(0) for j in range(6)])
        hist.append(nuevo)
        if np.allclose(nuevo, c):
            break
        c = nuevo
    inercia = ((coords - c[lab]) ** 2).sum()
    corridas.append(dict(hist=hist, inercia=inercia))
inercia_iter = lambda c: float(((coords[:, None, :] - c[None]) ** 2).sum(-1).min(1).sum())
mejor = min(corridas, key=lambda r: r["inercia"])
dist = np.abs(np.sort(mejor["hist"][-1], 0) - np.sort(km.cluster_centers_, 0)).max()
assert dist < 1e-3, f"la corrida animada no coincide con el modelo ({dist})"

# Zonas numeradas como en el informe (1 = mas letal), por centroide mas cercano
perfil = pd.read_csv(RES / "kmeans_perfil_zonas.csv")
cent_inf = perfil[["lat", "lon"]].to_numpy()
acc["zona_km"] = km.predict(acc[["LATITUD", "LONGITUD"]].to_numpy())
orden = acc.groupby("zona_km").fatal.mean().rank(ascending=False, method="first").astype(int)

rng = np.random.default_rng(SEMILLA)
urb = entreno[(entreno.LONGITUD.between(-74.23, -74.00)) & (entreno.LATITUD.between(4.45, 4.83))]
idx = rng.choice(len(urb), 2200, replace=False)
muestra = urb[["LATITUD", "LONGITUD"]].to_numpy()[idx]
d["kmeans"] = dict(
    puntos=muestra.round(5).tolist(),
    iteraciones=[h.round(5).tolist() for h in mejor["hist"]],
    inercia_por_iteracion=[inercia_iter(h) for h in mejor["hist"]],
    centroides_k2=KMeans(n_clusters=2, n_init=10, random_state=SEMILLA).fit(coords)
    .cluster_centers_.round(5).tolist(),
    inercias_10_inicios=[float(r["inercia"]) for r in corridas],
    centroides_final=km.cluster_centers_.round(5).tolist(),
    zona_de_centroide=[int(orden[j]) for j in range(6)],
    zonas=[dict(zona=int(r.zona), localidad=r.localidad, letalidad=r.fatales / r.siniestros,
                siniestros=int(r.siniestros), lat=float(r.lat), lon=float(r.lon))
           for r in perfil.itertuples()])
sel = pd.read_csv(RES / "kmeans_seleccion_k.csv")
inercia_k = {k: float(KMeans(n_clusters=k, n_init=10, random_state=SEMILLA).fit(coords).inertia_)
             for k in sel.k}
d["seleccion_k"] = [dict(k=int(r.k), silueta=float(r.silueta), razon=float(r.razon_max_min),
                         inercia=inercia_k[r.k]) for r in sel.itertuples()]

# ------------------------------------------------------------------ clasificadores
NUM = ["hora", "dia_semana", "fin_de_semana", "noche", "via_principal", "n_vehiculos",
       "hay_moto", "hay_bicicleta", "hay_transporte_publico", "hay_vehiculo_pesado",
       "hay_peaton", "hay_adulto_mayor", "hay_menor"]
CAT = ["CLASE_ACC", "LOCALIDAD", "zona"]
acc["zona"] = acc["zona_km"].map(orden)
entreno["zona"], prueba["zona"] = acc.loc[entreno.index, "zona"], acc.loc[prueba.index, "zona"]


def matriz(df):
    return pd.get_dummies(df[NUM + CAT].astype({"zona": str}), columns=CAT,
                          prefix={"CLASE_ACC": "clase", "LOCALIDAD": "loc", "zona": "zona"},
                          dtype=int)


X_tr, X_te = matriz(entreno), matriz(prueba)
X_te = X_te.reindex(columns=X_tr.columns, fill_value=0)
y_tr, y_te = entreno["fatal"].to_numpy(), prueba["fatal"].to_numpy()

# Pesos de clase "balanced": n / (2 * n_c)
w1, w0 = len(y_tr) / (2 * y_tr.sum()), len(y_tr) / (2 * (len(y_tr) - y_tr.sum()))
d["pesos"] = dict(fatal=w1, no_fatal=w0, razon=w1 / w0)


# Gini ponderado: raiz y reduccion por candidato (lo que el arbol compara en la raiz)
def gini(y, w):
    p1 = (w * y).sum() / w.sum()
    return 1 - p1 ** 2 - (1 - p1) ** 2


wv = np.where(y_tr == 1, w1, w0)
g_raiz = gini(y_tr, wv)
candidatos = {"hay_vehiculo_pesado": "¿Vehículo pesado?", "clase_ATROPELLO": "¿Atropello?",
              "hay_peaton": "¿Peatón?", "noche": "¿Noche?", "n_vehiculos": "¿Un solo vehículo?",
              "hay_moto": "¿Motocicleta?"}
reduc = []
for col, etq in candidatos.items():
    m = (X_tr[col].to_numpy() <= (1.5 if col == "n_vehiculos" else 0.5))
    g = (wv[m].sum() * gini(y_tr[m], wv[m]) + wv[~m].sum() * gini(y_tr[~m], wv[~m])) / wv.sum()
    reduc.append(dict(variable=col, etiqueta=etq, reduccion=g_raiz - g))
d["gini"] = dict(raiz=g_raiz, raiz_sin_pesos=gini(y_tr, np.ones(len(y_tr))),
                 candidatos=sorted(reduc, key=lambda r: -r["reduccion"]))
mejor_raiz = DecisionTreeClassifier(max_depth=1, class_weight="balanced",
                                    min_samples_leaf=100).fit(X_tr, y_tr)
assert X_tr.columns[mejor_raiz.tree_.feature[0]] == d["gini"]["candidatos"][0]["variable"]

hojas = pd.read_csv(RES / "arbol_prof3_hojas_prueba.csv").set_index("hoja")


def junta(ids):
    h = hojas.loc[ids]
    return dict(letalidad=float(h.fatales.sum() / h.n.sum()), pct=float(h.n.sum() / hojas.n.sum()))


d["arbol3"] = dict(pesado_no_choque=junta([10, 11]), pesado_choque=junta([13, 14]),
                   uno_no_caida=junta([3]), uno_caida=junta([4]),
                   varios_sin_tp=junta([6]), varios_con_tp=junta([7]),
                   promedio=float(hojas.fatales.sum() / hojas.n.sum()))
d["auc_val_arbol"] = {int(k): v for k, v in met["auc_val_arbol"].items()}
d["auc_val_rf"] = {int(k): v for k, v in met["auc_val_rf"].items()}

arbol = DecisionTreeClassifier(max_depth=6, class_weight="balanced", min_samples_leaf=100,
                               random_state=SEMILLA).fit(X_tr, y_tr)
rf = RandomForestClassifier(n_estimators=200, max_depth=10, min_samples_leaf=20,
                            class_weight="balanced", n_jobs=-1,
                            random_state=SEMILLA).fit(X_tr, y_tr)
comp = pd.read_csv(RES / "comparacion_modelos.csv").set_index("modelo")
roc = {}
for nombre, mod, fila in [("arbol", arbol, "Arbol de decision (prof. 6)"),
                          ("rf", rf, "Random Forest (200 arb.)")]:
    p = mod.predict_proba(X_te)[:, 1]
    auc = roc_auc_score(y_te, p)
    assert abs(auc - comp.loc[fila, "auc_roc"]) < 1e-6, (nombre, auc)
    fpr, tpr, _ = roc_curve(y_te, p)
    sel_i = np.unique(np.linspace(0, len(fpr) - 1, 120).astype(int))
    roc[nombre] = dict(fpr=fpr[sel_i].round(4).tolist(), tpr=tpr[sel_i].round(4).tolist(),
                       auc=auc)
d["roc"] = roc
d["metricas"] = {k: dict(comp.loc[k]) for k in comp.index}

# Bootstrap: fraccion real de filas distintas en una muestra con reemplazo
boot = rng.integers(0, len(y_tr), len(y_tr))
d["bootstrap_unicos"] = float(len(np.unique(boot)) / len(y_tr))
d["max_features"] = int(np.sqrt(X_tr.shape[1]))
imp = pd.read_csv(RES / "rf_importancias.csv", index_col=0).iloc[:, 0]
d["importancias"] = [dict(variable=k, valor=float(v)) for k, v in imp.head(8).items()]

SALIDA.write_text(json.dumps(d, ensure_ascii=False, indent=1, default=float))
print("OK ->", SALIDA)
print("pesos", d["pesos"], "\ngini", d["gini"], "\narbol3", d["arbol3"])
print("ejemplo", d["ejemplo"], "\nbootstrap", d["bootstrap_unicos"],
      "max_features", d["max_features"])
print("iteraciones kmeans:", len(mejor["hist"]), "inercias:", [round(r["inercia"], 3) for r in corridas])
