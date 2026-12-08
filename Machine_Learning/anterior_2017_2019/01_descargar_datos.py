"""
Descarga los datos de siniestralidad vial de Bogota (Secretaria Distrital de Movilidad).

Fuente: servicio ArcGIS publico de SIMUR, publicado en el portal de datos abiertos
https://datos.movilidadbogota.gov.co  (dataset "Siniestralidad_BD")
  - Capa 2 ACCIDENTE           -> un registro por siniestro
  - Capa 5 VM_ACC_VEHICULO     -> un registro por vehiculo involucrado

Se descargan solo los siniestros de 2017-2019 (reporte consistente, antes de la
pandemia y antes de que dejaran de registrarse los choques "solo danos").

Uso:  python src/01_descargar_datos.py
Salida: data/siniestros_2017_2019.csv, data/vehiculos_2017_2019.csv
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
ANIOS = (2017, 2018, 2019)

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


def descargar(capa, where, campos):
    n = consulta(capa, {"where": where, "returnCountOnly": "true"})["count"]
    print(f"capa {capa}: {n} registros")
    offsets = range(0, n, PAGE)

    def pagina(off):
        d = consulta(capa, {"where": where, "outFields": ",".join(campos),
                            "orderByFields": "OBJECTID",
                            "resultOffset": off, "resultRecordCount": PAGE})
        return [f["attributes"] for f in d["features"]]

    filas = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        for i, p in enumerate(ex.map(pagina, offsets)):
            filas.extend(p)
            if i % 20 == 0:
                print(f"  {len(filas)}/{n}")
    return pd.DataFrame(filas)


def main():
    anios = ",".join(map(str, ANIOS))
    acc = descargar(2, f"ANO_OCURRENCIA_ACC IN ({anios})", CAMPOS_ACC)
    acc = acc.drop_duplicates("FORMULARIO")
    acc.to_csv(DATA / "siniestros_2017_2019.csv", index=False)
    print("siniestros guardados:", len(acc))

    # La tabla de vehiculos no tiene anio: se descarga completa por rangos de
    # OBJECTID (solo 2 columnas) y se filtra por los formularios de 2017-2019.
    stats = consulta(5, {"where": "1=1", "outStatistics":
                         '[{"statisticType":"max","onStatisticField":"OBJECTID",'
                         '"outStatisticFieldName":"mx"}]'})
    mx = int(list(stats["features"][0]["attributes"].values())[0])
    rangos = [(a, a + PAGE) for a in range(0, mx + 1, PAGE)]
    print("vehiculos: OBJECTID max", mx, "->", len(rangos), "peticiones")

    def rango(ab):
        a, b = ab
        d = consulta(5, {"where": f"OBJECTID >= {a} AND OBJECTID < {b}",
                         "outFields": "FORMULARIO,CLASE"})
        return [f["attributes"] for f in d["features"]]

    formularios = set(acc["FORMULARIO"])
    filas = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for i, p in enumerate(ex.map(rango, rangos)):
            filas.extend(x for x in p if x["FORMULARIO"] in formularios)
            if i % 100 == 0:
                print(f"  bloque {i}/{len(rangos)}  vehiculos utiles={len(filas)}")
    veh = pd.DataFrame(filas)
    veh.to_csv(DATA / "vehiculos_2017_2019.csv", index=False)
    print("vehiculos guardados:", len(veh))


if __name__ == "__main__":
    main()
