"""
Renderiza las escenas en paralelo, comprueba su duracion contra la narracion y las une.

Uso:  .venv/bin/python video/render.py            # 1080p, 30 fps (final)
      .venv/bin/python video/render.py --borrador # 480p, 15 fps, con el contorno de la camara
      .venv/bin/python video/render.py Escena1b   # solo algunas escenas

Salida: video/salida/<Escena>.mp4, video/salida/video_completo.mp4 y
        video/salida/tiempos.txt (inicio de cada bloque en el video completo).
"""
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from tiempos import bloques  # noqa: E402

ESCENAS = {"Escena1a": "1a", "Escena1b": "1b", "Escena2a": "2a", "Escena2b": "2b",
           "Escena3": "3", "Escena4": "4"}
BORRADOR = "--borrador" in sys.argv
elegidas = [a for a in sys.argv[1:] if a in ESCENAS] or list(ESCENAS)
SALIDA = AQUI / "salida" / ("borrador" if BORRADOR else "")
SALIDA.mkdir(parents=True, exist_ok=True)
calidad = ["-ql", "--fps", "15"] if BORRADOR else ["-r", "1920,1080", "--fps", "30"]


def render(escena):
    cmd = [sys.executable, "-m", "manim", "render", *calidad, "--disable_caching",
           "--media_dir", str(AQUI / "media" / escena), "-o", escena, str(AQUI / "escenas.py"), escena]
    env = dict(os.environ, **({"VIDEO_CAMARA": "1"} if BORRADOR else {}))
    r = subprocess.run(cmd, cwd=AQUI, capture_output=True, text=True, env=env)
    avisos = [l for l in (r.stdout + r.stderr).splitlines() if "AVISO" in l]
    if r.returncode != 0:
        return escena, None, (r.stderr or r.stdout)[-3000:]
    mp4 = next((AQUI / "media" / escena / "videos" / "escenas").rglob(f"{escena}.mp4"))
    destino = SALIDA / f"{escena}.mp4"
    destino.write_bytes(mp4.read_bytes())
    return escena, destino, "\n".join(avisos)


def duracion(mp4):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "json", str(mp4)], capture_output=True, text=True).stdout
    return float(json.loads(out)["format"]["duration"])


with ThreadPoolExecutor(len(elegidas)) as ex:
    resultados = list(ex.map(render, elegidas))

esperado = {b["id"]: b["segundos"] for b in bloques()}
ok = True
for escena, mp4, msg in resultados:
    if mp4 is None:
        ok = False
        print(f"ERROR {escena}:\n{msg}")
        continue
    d, e = duracion(mp4), esperado[ESCENAS[escena]]
    print(f"{escena}: {d:6.1f}s  (narración {e:6.1f}s)  {'OK' if abs(d - e) < 1.0 else 'REVISAR'}")
    if msg:
        print("  " + msg.replace("\n", "\n  "))

if ok and len(elegidas) == len(ESCENAS):
    lista = SALIDA / "lista.txt"
    lista.write_text("".join(f"file '{SALIDA / (e + '.mp4')}'\n" for e in ESCENAS))
    final = SALIDA / "video_completo.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", str(lista), "-c", "copy", str(final)], check=True)
    lista.unlink()
    t, filas = 0.0, []
    for e, ident in ESCENAS.items():
        d = duracion(SALIDA / f"{e}.mp4")
        b = next(x for x in bloques() if x["id"] == ident)
        filas.append(f"{int(t // 60)}:{t % 60:04.1f} – {int((t + d) // 60)}:{(t + d) % 60:04.1f}  "
                     f"{e:9s} {b['titulo']}")
        t += d
    filas.append(f"Total: {int(t // 60)}:{t % 60:04.1f}")
    (SALIDA / "tiempos.txt").write_text("\n".join(filas) + "\n")
    print("\n".join(filas))
    print("->", final)
