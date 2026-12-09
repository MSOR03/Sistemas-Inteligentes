"""
Tiempos de narracion a partir de GUION_VIDEO.md.

Cada bloque con rango de tiempo en el titulo, p. ej. "### 1b. K-Means (0:45–2:00)",
tiene parrafos de narracion (lineas que empiezan con "> "). Se cuentan las palabras de
cada parrafo y se convierten a segundos con una velocidad de habla (palabras/minuto).
Cada animacion usa esos segundos para que cada "momento" visual dure lo mismo que el
parrafo que lo acompana.

Uso:  python video/tiempos.py            -> tabla de tiempos por bloque y parrafo
      python video/tiempos.py --ppm 140  -> con otra velocidad de habla
"""
import re
import sys
from pathlib import Path

GUION = Path(__file__).resolve().parent.parent / "GUION_VIDEO.md"
PPM = 150          # palabras por minuto (ritmo normal de una exposicion en espanol)
PAUSA_PARRAFO = 0.8  # segundos de respiro entre parrafos

_RANGO = re.compile(r"^#{2,3}\s+(.*?)\((\d+):(\d{2})[–-](\d+):(\d{2})\)\s*$")


def _limpiar(texto):
    texto = re.sub(r"\*\*I\d:\*\*", "", texto)      # rotulo del hablante en el cierre
    texto = re.sub(r"[*_`\"“”]", "", texto)
    return texto.strip()


def _palabras(texto):
    return len(re.findall(r"[\wáéíóúñü%]+(?:[.,]\d+)?", texto, flags=re.I))


def bloques(ppm=PPM):
    """Lista de bloques: {id, titulo, inicio, fin, parrafos:[{texto, palabras, segundos}]}"""
    salida, actual, parrafo = [], None, []

    def cerrar_parrafo():
        if actual is not None and parrafo:
            texto = _limpiar(" ".join(parrafo))
            if texto:
                n = _palabras(texto)
                actual["parrafos"].append(dict(texto=texto, palabras=n,
                                               segundos=n * 60 / ppm + PAUSA_PARRAFO))
        parrafo.clear()

    for linea in GUION.read_text(encoding="utf-8").splitlines():
        m = _RANGO.match(linea)
        if m:
            cerrar_parrafo()
            titulo = m.group(1).strip()
            ident = titulo.split(".")[0].split(":")[0].strip()
            actual = dict(id=ident, titulo=titulo,
                          inicio=int(m.group(2)) * 60 + int(m.group(3)),
                          fin=int(m.group(4)) * 60 + int(m.group(5)), parrafos=[])
            salida.append(actual)
        elif linea.startswith("#"):
            cerrar_parrafo()
            actual = None
        elif linea.startswith(">"):
            contenido = linea[1:].strip()
            if contenido:
                if contenido.startswith("**I") and parrafo:  # cada hablante del cierre
                    cerrar_parrafo()
                parrafo.append(contenido)
            else:
                cerrar_parrafo()
        else:
            cerrar_parrafo()
    cerrar_parrafo()
    salida = [b for b in salida if b["parrafos"]]
    for b in salida:
        b["segundos"] = sum(p["segundos"] for p in b["parrafos"])
        b["asignado"] = b["fin"] - b["inicio"]
    return salida


def bloque(ident, ppm=PPM):
    for b in bloques(ppm):
        if b["id"] == ident:
            return b
    raise KeyError(ident)


def duraciones(ident, ppm=PPM):
    """Segundos de cada parrafo del bloque (lo que usan las escenas de Manim)."""
    return [p["segundos"] for p in bloque(ident, ppm)["parrafos"]]


CORTES = Path(__file__).resolve().parent / "face_voice" / "cortes.json"


def grabacion(ident):
    """Grabacion de camara+voz del bloque y duracion de cada parrafo en ella, o None.

    face_voice/cortes.json dice en que segundo de la grabacion empieza cada parrafo;
    el ultimo parrafo dura hasta el final del archivo."""
    import json
    import subprocess
    if not CORTES.exists():
        return None
    info = json.loads(CORTES.read_text(encoding="utf-8")).get(ident)
    if not info or not (CORTES.parent / info["archivo"]).exists():
        return None
    archivo = CORTES.parent / info["archivo"]
    total = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                  "-of", "csv=p=0", str(archivo)],
                                 capture_output=True, text=True, check=True).stdout)
    marcas = [0.0, *info["cortes"], total]
    assert len(marcas) - 1 == len(bloque(ident)["parrafos"]), ident
    return archivo, [b - a for a, b in zip(marcas, marcas[1:])]


if __name__ == "__main__":
    ppm = int(sys.argv[sys.argv.index("--ppm") + 1]) if "--ppm" in sys.argv else PPM
    total = 0
    print(f"Velocidad: {ppm} palabras/min, pausa entre parrafos {PAUSA_PARRAFO}s\n")
    for b in bloques(ppm):
        total += b["segundos"]
        marca = "OK" if b["segundos"] <= b["asignado"] else "EXCEDE"
        print(f"[{b['id']}] {b['titulo']}: {b['segundos']:.1f}s "
              f"(asignado {b['asignado']}s) {marca}")
        for i, p in enumerate(b["parrafos"], 1):
            print(f"    parrafo {i}: {p['palabras']:3d} palabras -> {p['segundos']:.1f}s  "
                  f"| {p['texto'][:60]}...")
    print(f"\nTotal narracion: {total:.1f}s = {int(total // 60)}:{total % 60:04.1f}")
