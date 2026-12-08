# ¿Qué vuelve fatal un siniestro vial en Bogotá? (2022–2026)

Proyecto de Sistemas Inteligentes: tres técnicas de aprendizaje maquinal aplicadas a los
59 782 siniestros con víctimas registrados por la Secretaría Distrital de Movilidad entre
enero de 2022 y diciembre de 2026 (datos abiertos SIMUR). Objetivo: siniestro fatal (4,7 %) vs. solo heridos.

| Técnica | Tipo | Pregunta | Resultado (prueba 2025–2026) |
|---|---|---|---|
| K-Means (k=6) | Agrupación | ¿Dónde son más letales? | Sur (R. Uribe, Usme) 6,1 % vs. Chapinero 3,4 % |
| Árbol de decisión (prof. 6) | Clasificación | ¿Qué reglas separan los fatales? | AUC 0,775, F1 0,238 |
| Random Forest (200 árboles) | Clasificación | ¿Qué pesa más? | AUC 0,789; top 10 % concentra 36,6 % de muertes |

Factores principales: vehículo pesado (×4,2), peatón (×2,2), noche (×1,8).

## Estructura
```
src/01_descargar_datos.py   descarga siniestros, vehículos y personas (ArcGIS SDM) -> data/
src/02_analisis.py          preparación, las 3 técnicas, métricas y figuras
resultados/                 tablas CSV, métricas, reglas del árbol, salida de consola
informe/informe.tex         informe IEEE doble columna (figuras en informe/figuras/)
GUION_VIDEO.md              guion de 6 minutos repartido por integrante
video/                      animaciones Manim del video, sincronizadas con el guion
anterior_2017_2019/         primera versión (víctimas vs. solo daños, 2017–2019)
```

## Cómo reproducir
```bash
python3 -m venv .venv
.venv/bin/pip install pandas scikit-learn matplotlib requests
.venv/bin/python src/01_descargar_datos.py   # ~10 min, crea data/
.venv/bin/python src/02_analisis.py          # ~1 min
```

## Compilar el informe
Subir la carpeta `informe/` a Overleaf (compilador pdfLaTeX) o, con TeX Live instalado:
`cd informe && pdflatex informe.tex && pdflatex informe.tex`.

## Animaciones del video
```bash
.venv/bin/pip install manim                    # requiere cairo, pango y ffmpeg del sistema
.venv/bin/python video/tiempos.py              # duración de cada bloque/párrafo del guion
.venv/bin/python video/extraer_datos.py        # datos del proyecto -> video/datos_video.json
.venv/bin/python video/render.py --borrador    # 480p rápido para revisar
.venv/bin/python video/render.py               # 1080p -> video/salida/video_completo.mp4
```
