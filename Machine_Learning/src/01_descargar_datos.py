"""
Descarga los datos de siniestralidad vial de Bogota (Secretaria Distrital de Movilidad).

Fuente: servicio ArcGIS publico de SIMUR, publicado en el portal de datos abiertos
https://datos.movilidadbogota.gov.co  (dataset "Siniestralidad_BD")
  - Capa 2 ACCIDENTE           -> un registro por siniestro
  - Capa 3 VM_ACC_ACTOR_VIAL   -> un registro por persona involucrada
  - Capa 5 VM_ACC_VEHICULO     -> un registro por vehiculo involucrado

Se descargan los siniestros CON VICTIMAS (heridos o muertos) de 2022-2026, los
anios mas recientes. Desde 2023 casi no se registran los choques "solo danos",
por eso el estudio se centra en los siniestros con victimas.

Uso:  python src/01_descargar_datos.py
Salida: data/siniestros.csv, data/vehiculos.csv, data/actores.csv
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time

import pandas as pd
import requests

BASE = ("https://sig.simur.gov.co/arcgis/rest/services/Accidentalidad/"
        "AccidentalidadAnalisis/FeatureServer")
DATA = Path(__file__).resolve().parent.parent / "data"
DATA.mkdir(exist_ok=True)
PAGE = 2000  # maximo de registros por peticion del servidor
ANIOS = (2022, 2023, 2024, 2025, 2026)

CAMPOS_ACC = ["FORMULARIO", "FECHA_OCURRENCIA_ACC", "HORA_OCURRENCIA_ACC",
              "ANO_OCURRENCIA_ACC", "MES_OCURRENCIA_ACC", "DIA_OCURRENCIA_ACC",
              "GRAVEDAD", "CLASE_ACC", "LOCALIDAD", "LATITUD", "LONGITUD",
              "MVINOMBRE", "DIRECCION"]


def consulta(capa, params, reintentos=5):
    url = f"{BASE}/{capa}/query"
    params = {"f": "json", "returnGeometry": "false", **params}
    for i in range(reintentos):
        try:
            r = requests.post(url, data=params, timeout=120)
            r.raise_for_status()
            d = r.json()
            if "error" in d:
                raise RuntimeError(d["error"])
            return d
        except Exception as e:  # red inestable -> reintentar
            print("  reintento", i + 1, e)
            time.sleep(3 * (i + 1))
    raise RuntimeError("Fallo la descarga")


def descargar_por_pagina(capa, where, campos):
    n = consulta(capa, {"where": where, "returnCountOnly": "true"})["count"]
    print(f"capa {capa}: {n} registros")

    def pagina(off):
        d = consulta(capa, {"where": where, "outFields": ",".join(campos),
                            "orderByFields": "OBJECTID",
                            "resultOffset": off, "resultRecordCount": PAGE})
        return [f["attributes"] for f in d["features"]]

    filas = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        for p in ex.map(pagina, range(0, n, PAGE)):
            filas.extend(p)
    return pd.DataFrame(filas)


def descargar_tabla_relacionada(capa, campos, formularios):
    """Las tablas de vehiculos y actores no tienen anio: se recorren completas por
    rangos de OBJECTID (pocas columnas) y se conservan los formularios de interes."""
    stats = consulta(capa, {"where": "1=1", "outStatistics":
                            '[{"statisticType":"max","onStatisticField":"OBJECTID",'
                            '"outStatisticFieldName":"mx"}]'})
    mx = int(list(stats["features"][0]["attributes"].values())[0])
    rangos = [(a, a + PAGE) for a in range(0, mx + 1, PAGE)]
    print(f"capa {capa}: OBJECTID max {mx} -> {len(rangos)} peticiones")

    def rango(ab):
        d = consulta(capa, {"where": f"OBJECTID >= {ab[0]} AND OBJECTID < {ab[1]}",
                            "outFields": ",".join(campos)})
        return [f["attributes"] for f in d["features"]]

    filas = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for i, p in enumerate(ex.map(rango, rangos)):
            filas.extend(x for x in p if x["FORMULARIO"] in formularios)
            if i % 250 == 0:
                print(f"  bloque {i}/{len(rangos)}  utiles={len(filas)}")
    return pd.DataFrame(filas)


def main():
    anios = ",".join(map(str, ANIOS))
    acc = descargar_por_pagina(
        2, f"ANO_OCURRENCIA_ACC IN ({anios}) AND GRAVEDAD IN ('CON HERIDOS','CON MUERTOS')",
        CAMPOS_ACC)
    acc = acc.drop_duplicates("FORMULARIO")
    acc.to_csv(DATA / "siniestros.csv", index=False)
    print("siniestros guardados:", len(acc))
    formularios = set(acc["FORMULARIO"])

    veh = descargar_tabla_relacionada(5, ["FORMULARIO", "CLASE"], formularios)
    veh.to_csv(DATA / "vehiculos.csv", index=False)
    print("vehiculos guardados:", len(veh))

    # Del actor vial solo se usa su condicion (peaton, conductor...) y su edad.
    # NO se descarga su ESTADO (herido/muerto) porque es justo lo que se predice.
    act = descargar_tabla_relacionada(3, ["FORMULARIO", "CONDICION", "EDAD"], formularios)
    act.to_csv(DATA / "actores.csv", index=False)
    print("actores guardados:", len(act))


if __name__ == "__main__":
    main()
