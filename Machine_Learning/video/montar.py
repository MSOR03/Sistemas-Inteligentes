"""
Monta el video final: animacion + camara y voz de cada integrante en la esquina inferior derecha.

Para cada bloque con grabacion en video/face_voice/ (ver face_voice/cortes.json):
  1. re-renderiza la animacion con la duracion real de cada parrafo hablado
     (VIDEO_GRABACION=1), asi cada momento visual coincide con lo que se dice;
  2. pone la grabacion en el espacio libre de la camara (con su audio).
Los bloques sin grabacion entran con la animacion de video/salida/ y audio en silencio.

Uso:  .venv/bin/python video/montar.py            # todos los bloques
      .venv/bin/python video/montar.py --sin-render  # reutiliza las animaciones ya renderizadas

Salida: video/salida/final/<Escena>.mp4 y video/salida/video_final.mp4
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from tiempos import grabacion  # noqa: E402

ESCENAS = {"Escena1a": "1a", "Escena1b": "1b", "Escena2a": "2a", "Escena2b": "2b",
           "Escena3": "3", "Escena4": "4"}
FINAL = AQUI / "salida" / "final"
FINAL.mkdir(parents=True, exist_ok=True)

# Espacio de la camara en 1080p (CAM_IZQ=4.1, CAM_ARR=-2.25 en escenas.py; 135 px por unidad)
X, Y, ANCHO, ALTO, BORDE = 1514, 844, 406, 236, 2
COLOR_BORDE = "0x4a9eff"
CODIFICAR = ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
             "-r", "30", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


def animacion_sincronizada(escena):
    """Renderiza la escena con los tiempos de la grabacion."""
    media = AQUI / "media" / f"{escena}_grabacion"
    if "--sin-render" not in sys.argv or not any(media.rglob(f"{escena}.mp4")):
        cmd = [sys.executable, "-m", "manim", "render", "-r", "1920,1080", "--fps", "30",
               "--disable_caching", "--media_dir", str(media), "-o", escena,
               str(AQUI / "escenas.py"), escena]
        r = subprocess.run(cmd, cwd=AQUI, capture_output=True, text=True,
                           env=dict(os.environ, VIDEO_GRABACION="1"))
        if r.returncode != 0:
            raise RuntimeError(f"{escena}:\n{(r.stderr or r.stdout)[-3000:]}")
        for l in (r.stdout + r.stderr).splitlines():
            if "AVISO" in l:
                print(" ", l)
    return next(media.rglob(f"{escena}.mp4"))


def montar(escena):
    ident, destino = ESCENAS[escena], FINAL / f"{escena}.mp4"
    grab = grabacion(ident)
    if grab is None:
        ffmpeg("-i", str(AQUI / "salida" / f"{escena}.mp4"),
               "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
               "-map", "0:v", "-map", "1:a", "-shortest", *CODIFICAR, str(destino))
        return escena, destino, "sin grabación (audio en silencio)"
    archivo, durs = grab
    anim = animacion_sincronizada(escena)
    total = sum(durs)
    # recorta la camara al formato del espacio libre, la escala y le pone un borde fino
    filtro = (f"[1:v]crop=ih*{ANCHO}/{ALTO}:ih,scale={ANCHO - 2 * BORDE}:{ALTO - 2 * BORDE},"
              f"pad={ANCHO}:{ALTO}:{BORDE}:{BORDE}:color={COLOR_BORDE}[cam];"
              f"[0:v]tpad=stop_mode=clone:stop_duration=1[anim];"
              f"[anim][cam]overlay={X}:{Y}:shortest=0[v]")
    ffmpeg("-i", str(anim), "-i", str(archivo), "-filter_complex", filtro,
           "-map", "[v]", "-map", "1:a", "-t", f"{total:.3f}", *CODIFICAR, str(destino))
    return escena, destino, f"con {archivo.name}, párrafos de " + \
        ", ".join(f"{d:.1f}s" for d in durs)


with ThreadPoolExecutor(3) as ex:
    resultados = list(ex.map(montar, ESCENAS))
for escena, _, msg in resultados:
    print(f"{escena}: {msg}")

lista = FINAL / "lista.txt"
lista.write_text("".join(f"file '{FINAL / (e + '.mp4')}'\n" for e in ESCENAS))
final = AQUI / "salida" / "video_final.mp4"
ffmpeg("-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy", str(final))
lista.unlink()
print("->", final)
