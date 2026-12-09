"""
Animaciones del video (Manim Community). Una escena por bloque del guion:

  Escena1a  Problema y enfoque           (Integrante 1)
  Escena1b  K-Means                      (Integrante 1)
  Escena2a  Validación y métricas        (Integrante 2)
  Escena2b  Árbol de decisión            (Integrante 2)
  Escena3   Random Forest                (Integrante 3)
  Escena4   Comparación y cierre         (los tres)

Sincronizacion: cada bloque se divide en "momentos", uno por parrafo de narracion de
GUION_VIDEO.md. La duracion de cada momento la calcula video/tiempos.py (palabras / 150 ppm),
asi que cada animacion dura lo mismo que el integrante tarda en decir su parrafo.
Todos los datos salen de video/datos_video.json (video/extraer_datos.py).

Render:  .venv/bin/python video/render.py      (todas las escenas + video completo)
"""
import json
import os
from pathlib import Path

import numpy as np
from manim import *

from tiempos import duraciones, grabacion

D = json.loads((Path(__file__).resolve().parent / "datos_video.json").read_text())
for _k in ("auc_val_arbol", "auc_val_rf"):          # JSON guarda las claves como texto
    D[_k] = {int(a): b for a, b in D[_k].items()}

# ------------------------------------------------------------------ estilo
FONDO = "#10131a"
TXT = "#e8e8e8"
SUAVE = "#9aa3b2"
AZUL = "#4a9eff"       # no fatal / modelos
NARANJA = "#f47230"    # fatal
VERDE = "#59c27a"
ROJO = "#e5484d"
AMARILLO = "#f2c94c"
CLUSTER = ["#4e79a7", "#f28e2b", "#59a14f", "#e15759", "#b07aa1", "#edc948"]
config.background_color = FONDO

# Espacio libre abajo a la derecha para la camara de quien presenta (16:9, ~405x236 px en 1080p).
# Ninguna animacion dibuja ahi; con VIDEO_CAMARA=1 (borradores) se dibuja su contorno.
CAM_IZQ, CAM_ARR = 4.1, -2.25          # borde izquierdo y borde superior (unidades de Manim)
CAM_ANCHO, CAM_ALTO = 7.11 - CAM_IZQ, CAM_ARR + 4.0
Text.set_default(font="Sans", color=TXT)
MarkupText.set_default(font="Sans", color=TXT)

LOC = {"Rafael Uribe Uribe, Usme": "R. Uribe Uribe, Usme", "Engativa, Fontibon": "Engativá, Fontibón",
       "Suba, Usaquen": "Suba, Usaquén", "Puente Aranda, Los Martires": "P. Aranda, Mártires",
       "Kennedy, Bosa": "Kennedy, Bosa", "Barrios Unidos, Chapinero": "B. Unidos, Chapinero"}


def num(x, dec=0):
    """Formato espanol: 59 782 ; 0,789"""
    if dec == 0:
        return f"{int(round(x)):,}".replace(",", " ")
    return f"{x:.{dec}f}".replace(".", ",")


def pct(x, dec=1):
    return num(100 * x, dec) + " %"


def T(texto, tam=28, color=TXT, **kw):
    return Text(texto, font_size=tam, color=color, **kw)


def M(markup, tam=28, color=TXT):
    return MarkupText(markup, font_size=tam, color=color)


def caja(contenido, color=SUAVE, buff=0.22, relleno=0.0):
    r = SurroundingRectangle(contenido, color=color, buff=buff, corner_radius=0.12,
                             stroke_width=2, fill_color=color, fill_opacity=relleno)
    return VGroup(r, contenido)


def letal_color(x, lo=0.03, hi=0.065):
    return interpolate_color(ManimColor("#3b5b8c"), ManimColor(NARANJA),
                             float(np.clip((x - lo) / (hi - lo), 0, 1)))


class Ejes(VGroup):
    """Ejes simples con etiquetas de texto (sin LaTeX)."""

    def __init__(self, xr, yr, ancho, alto, xt=None, yt=None, fx=str, fy=str,
                 xl="", yl="", tam=18):
        super().__init__()
        self.ax = Axes(x_range=xr, y_range=yr, x_length=ancho, y_length=alto, tips=False,
                       axis_config=dict(color=SUAVE, stroke_width=2, include_ticks=False))
        self.add(self.ax)
        for v in (xt or []):
            self.add(T(fx(v), tam, SUAVE).next_to(self.ax.c2p(v, yr[0]), DOWN, buff=0.12))
        for v in (yt or []):
            self.add(T(fy(v), tam, SUAVE).next_to(self.ax.c2p(xr[0], v), LEFT, buff=0.12))
        if xl:
            self.add(T(xl, tam, SUAVE).next_to(self.ax.x_axis, DOWN, buff=0.45))
        if yl:
            self.add(T(yl, tam, SUAVE).rotate(PI / 2).next_to(self.ax.y_axis, LEFT, buff=0.95))

    def p(self, x, y):
        return self.ax.c2p(x, y)


class Mapa:
    """Proyeccion lat/lon -> pantalla (escala igual en ambos ejes, area urbana de Bogota)."""
    LAT, LON = (4.45, 4.83), (-74.23, -74.00)

    def __init__(self, centro=LEFT * 3.7 + DOWN * 0.35, alto=6.2):
        self.s = alto / (self.LAT[1] - self.LAT[0])
        self.c = np.array(centro, dtype=float)
        self.lat0, self.lon0 = np.mean(self.LAT), np.mean(self.LON)

    def p(self, lat, lon):
        return self.c + np.array([(lon - self.lon0) * self.s, (lat - self.lat0) * self.s, 0])


def cercano(pts, cent):
    return ((pts[:, None, :] - np.asarray(cent)[None]) ** 2).sum(-1).argmin(1)


# ------------------------------------------------------------------ base
class Bloque(Scene):
    """Escena dividida en momentos; cada momento dura lo que su parrafo de narracion."""
    ID, TEMA = "", ""

    def construct(self):
        grab = grabacion(self.ID) if os.environ.get("VIDEO_GRABACION") else None
        self.dur = grab[1] if grab else duraciones(self.ID)
        momentos = self.momentos()
        assert len(momentos) == len(self.dur), (self.ID, len(momentos), len(self.dur))
        self.encabezado()
        for i, (m, dur) in enumerate(zip(momentos, self.dur)):
            self.T, t0 = dur, self.renderer.time
            m()
            usado = self.renderer.time - t0
            if usado > dur + 0.05:
                print(f"AVISO {self.ID} momento {i + 1}: {usado:.1f}s > {dur:.1f}s")
            elif dur - usado > 1 / config.frame_rate:
                self.wait(dur - usado)
            self.barra.set_value(i + 1)

    def encabezado(self):
        cab = T(self.TEMA, 20, AZUL).to_corner(UL, buff=0.3)
        self.barra = ValueTracker(0)
        n = len(self.dur)
        largo = CAM_IZQ - 0.15 + 7.11          # la barra termina antes del espacio de la camara
        y = -4.0 + 0.03
        fondo = Line([-7.11, y, 0], [-7.11 + largo, y, 0], color="#262b36", stroke_width=6)
        prog = always_redraw(lambda: Line([-7.11, y, 0], [-7.11 + largo * max(self.barra.get_value(), 0.001) / n,
                                                         y, 0], color=AZUL, stroke_width=6))
        self.add(cab, fondo, prog)
        self.cam = Rectangle(width=CAM_ANCHO, height=CAM_ALTO, color=ROJO, stroke_width=2) \
            .move_to([CAM_IZQ + CAM_ANCHO / 2, CAM_ARR - CAM_ALTO / 2, 0])
        if os.environ.get("VIDEO_CAMARA"):
            self.add(self.cam)
        self.invasiones = set()

    def revisar_camara(self):
        """Avisa si algo visible entra en el espacio de la camara."""
        for m in self.mobjects[3:]:
            if m is self.cam:
                continue
            for h in m.get_family():
                if not isinstance(h, VMobject) or not h.has_points() or (h.get_fill_opacity() < 0.05 and h.get_stroke_opacity() < 0.05):
                    continue
                if (h.get_right()[0] > CAM_IZQ + 0.02 and h.get_bottom()[1] < CAM_ARR - 0.02
                        and h.get_left()[0] < 7.11 and h.get_top()[1] > -4.0):
                    nombre = getattr(m, "text", None) or type(m).__name__
                    clave = f"{nombre[:40]}"
                    if clave not in self.invasiones:
                        self.invasiones.add(clave)
                        print(f"AVISO {self.ID} cámara: {clave} en x={h.get_right()[0]:.2f}, "
                              f"y={h.get_bottom()[1]:.2f}")
                    break

    def j(self, *anims, f=0.1, **kw):
        """play con duracion = fraccion f del momento actual."""
        self.play(*anims, run_time=max(f * self.T, 1 / config.frame_rate), **kw)
        self.revisar_camara()

    def limpiar(self, f=0.04, *conservar):
        fuera = [m for m in self.mobjects if m not in conservar and m not in self.fijos()]
        if fuera:
            self.j(*[FadeOut(m) for m in fuera], f=f)

    def fijos(self):
        return [m for m in self.mobjects[:3]] + [self.cam]   # titulo, barra de avance, camara

    def momentos(self):
        return []


# ================================================================== 1a
class Escena1a(Bloque):
    ID, TEMA = "1a", "Problema y enfoque"

    def momentos(self):
        return [self.m_tablas, self.m_fuga, self.m_enfoque]

    def m_tablas(self):
        titulo = T("¿Qué vuelve fatal un siniestro vial en Bogotá?", 40)
        sub = T("Siniestros con víctimas · 2022–2026 · Secretaría Distrital de Movilidad", 22, SUAVE)
        g = VGroup(titulo, sub).arrange(DOWN, buff=0.3)
        self.j(Write(titulo), FadeIn(sub, shift=UP * 0.2), f=0.12)
        self.wait(0.08 * self.T)
        self.j(g.animate.scale(0.7).to_edge(UP, buff=0.75), f=0.05)

        f = D["filas"]
        tablas = VGroup(*[caja(VGroup(T(n, 24), T(num(v) + " filas", 20, SUAVE)).arrange(DOWN, buff=0.12),
                               color=c) for n, v, c in
                          [("Siniestros", f["siniestros"], AZUL), ("Vehículos", f["vehiculos"], VERDE),
                           ("Personas", f["personas"], AMARILLO)]]).arrange(DOWN, buff=0.35)
        tablas.to_edge(LEFT, buff=0.7).shift(DOWN * 0.4)
        self.j(LaggedStart(*[FadeIn(t, shift=RIGHT * 0.3) for t in tablas], lag_ratio=0.3), f=0.1)

        ej = D["ejemplo"]
        vs = VGroup(*[T(v, 18, VERDE) for v in ej["vehiculos"]]).arrange(DOWN, buff=0.08, aligned_edge=LEFT)
        ps = VGroup(*[T(p.replace("Peaton", "Peatón"), 18, AMARILLO) for p in ej["personas"]]) \
            .arrange(DOWN, buff=0.08, aligned_edge=LEFT)
        cab = T(f"Formulario {ej['formulario']} · {ej['clase']} · {ej['hora']} · "
                f"{ej['localidad'].replace('Martires', 'Mártires')}", 18, AZUL)
        detalle = VGroup(cab, T(f"{len(ej['vehiculos'])} vehículos:", 18, SUAVE), vs,
                         T(f"{len(ej['personas'])} personas:", 18, SUAVE), ps) \
            .arrange(DOWN, buff=0.1, aligned_edge=LEFT).next_to(tablas, RIGHT, buff=0.7)
        flechas = VGroup(*[Arrow(t.get_right(), detalle.get_left(), buff=0.1, color=SUAVE,
                                 stroke_width=2, max_tip_length_to_length_ratio=0.08) for t in tablas])
        self.j(FadeIn(detalle), GrowArrow(flechas[0]), GrowArrow(flechas[1]), GrowArrow(flechas[2]),
               f=0.1)

        cols = ["hay_moto", "hay_bicicleta", "hay_peatón", "n_vehículos", "hora", "fatal"]
        hay = lambda lista, palabra: str(int(any(palabra in x for x in lista)))
        vals = [hay(ej["vehiculos"], "Moto"), hay(ej["vehiculos"], "Bicicleta"), hay(ej["personas"], "Peaton"),
                str(len(ej["vehiculos"])), str(int(ej["hora"][:2])), "?"]
        fila = VGroup(*[VGroup(T(c, 16, SUAVE), T(v, 22, NARANJA if c == "fatal" else TXT))
                        .arrange(DOWN, buff=0.12) for c, v in zip(cols, vals)]).arrange(RIGHT, buff=0.3)
        fila_c = caja(fila, AZUL).move_to([3.3, -1.6, 0])
        fl = Arrow(detalle.get_right() + DOWN * 0.3, fila_c.get_top() + LEFT * 1.8, buff=0.1, color=AZUL)
        lbl = T("agregar → 1 fila por siniestro", 22, AZUL).next_to(fila_c, UP, buff=0.2) \
            .align_to(fila_c, RIGHT)
        self.j(GrowArrow(fl), FadeIn(fila_c), Write(lbl), f=0.12)
        total = T(f"{num(f['siniestros'])} filas · {D['split']['n_variables']} variables",
                  26).next_to(fila_c, DOWN, buff=0.4).align_to(fila_c, LEFT)
        self.j(FadeIn(total, shift=UP * 0.2), f=0.06)

    def m_fuga(self):
        self.limpiar(0.06)
        cab = T("Tabla de personas: ¿qué columnas puede usar el modelo?", 26).to_edge(UP, buff=0.9)
        filas = [("Condición (peatón, ciclista…)", True), ("Edad", True),
                 ("Estado final (herido / muerto)", False)]
        items = VGroup()
        for txt, ok in filas:
            marca = T("✓" if ok else "✗", 34, VERDE if ok else ROJO)
            items.add(VGroup(marca, T(txt, 28, TXT if ok else ROJO)).arrange(RIGHT, buff=0.35))
        items.arrange(DOWN, buff=0.45, aligned_edge=LEFT).shift(UP * 0.3 + LEFT * 1.5)
        self.j(FadeIn(cab), f=0.06)
        self.j(LaggedStart(*[FadeIn(i, shift=RIGHT * 0.3) for i in items[:2]], lag_ratio=0.4), f=0.15)
        self.j(FadeIn(items[2], shift=RIGHT * 0.3), f=0.1)
        tachado = Line(items[2][1].get_left(), items[2][1].get_right(), color=ROJO, stroke_width=4)
        self.j(Create(tachado), f=0.08)
        nota = caja(VGroup(T("Es justo lo que queremos predecir:", 24),
                           M(f'<b>fatal</b> = 1 si hubo al menos un muerto  '
                             f'({num(D["fatales_total"])} casos, '
                             f'{pct(D["fatales_total"] / D["filas"]["siniestros"])})', 24, NARANJA),
                           T("Usarlo sería fuga de información.", 24, ROJO))
                    .arrange(DOWN, buff=0.18), ROJO).next_to(items, DOWN, buff=0.6).set_x(-0.8)
        self.j(FadeIn(nota, shift=UP * 0.2), f=0.12)

    def m_enfoque(self):
        self.limpiar(0.05)
        coord = caja(T("Latitud,\nlongitud", 22), SUAVE)
        km = caja(VGroup(T("K-Means", 26, AZUL), T("no supervisado", 18, SUAVE)).arrange(DOWN, buff=0.1), AZUL)
        zona = caja(T("zona\n(1–6)", 22), AZUL)
        var = caja(T(f"+ {D['split']['n_variables'] - 6} variables\ndel siniestro", 20), SUAVE)
        arb = caja(VGroup(T("Árbol de decisión", 24, VERDE), T("supervisado", 18, SUAVE)).arrange(DOWN, buff=0.1), VERDE)
        rf = caja(VGroup(T("Random Forest", 24, VERDE), T("supervisado", 18, SUAVE)).arrange(DOWN, buff=0.1), VERDE)
        sal = caja(T("¿fatal?\nsí / no", 22, NARANJA), NARANJA)
        coord.move_to(LEFT * 5.6 + UP * 1.2)
        km.move_to(LEFT * 3.1 + UP * 1.2)
        zona.move_to(LEFT * 0.8 + UP * 1.2)
        var.move_to(LEFT * 0.8 + DOWN * 1.4)
        VGroup(arb, rf).arrange(DOWN, buff=0.5).move_to(RIGHT * 2.4 + DOWN * 0.1)
        sal.move_to(RIGHT * 5.4 + DOWN * 0.1)
        a = lambda x, y: Arrow(x.get_right(), y.get_left(), buff=0.12, color=SUAVE, stroke_width=3)
        self.j(FadeIn(coord), FadeIn(km), GrowArrow(a(coord, km)), f=0.15)
        self.j(FadeIn(zona), GrowArrow(a(km, zona)), f=0.1)
        self.j(FadeIn(var), FadeIn(arb), FadeIn(rf), *[GrowArrow(a(x, y)) for x in (zona, var) for y in (arb, rf)],
               f=0.2)
        self.j(FadeIn(sal), GrowArrow(a(arb, sal)), GrowArrow(a(rf, sal)), f=0.1)


# ================================================================== 1b
class Escena1b(Bloque):
    ID, TEMA = "1b", "Técnica 1: K-Means (agrupación)"

    def momentos(self):
        return [self.m_lloyd, self.m_decisiones, self.m_resultado]

    def setup(self):
        k = D["kmeans"]
        self.mapa = Mapa()
        self.pts = np.array(k["puntos"])
        self.dots = VGroup(*[Dot(self.mapa.p(a, b), radius=0.022, color=SUAVE, fill_opacity=0.8)
                             for a, b in self.pts])
        self.marco = Rectangle(width=(Mapa.LON[1] - Mapa.LON[0]) * self.mapa.s,
                               height=(Mapa.LAT[1] - Mapa.LAT[0]) * self.mapa.s,
                               color="#262b36", stroke_width=1).move_to(self.mapa.c)

    def colorear(self, cent):
        lab = cercano(self.pts, cent)
        for d, l in zip(self.dots, lab):
            d.set_color(CLUSTER[l])

    def m_lloyd(self):
        k = D["kmeans"]
        ent = T("Entrada: latitud y longitud\n(sin la etiqueta «fatal»)", 22, SUAVE)
        ent.move_to([-1.0, 2.6, 0], aligned_edge=LEFT)
        self.j(FadeIn(self.marco), LaggedStart(*[FadeIn(d) for d in self.dots], lag_ratio=0.0005),
               FadeIn(ent), f=0.08)

        pasos = VGroup(*[T(s, 22) for s in ["1. Elegir k = 6 centros",
                                             "2. Asignar cada punto al centro más cercano",
                                             "3. Mover cada centro al promedio de sus puntos",
                                             "4. Repetir hasta que nada cambie"]])
        pasos.arrange(DOWN, buff=0.22, aligned_edge=LEFT).next_to(ent, DOWN, buff=0.45).align_to(ent, LEFT)
        it = k["iteraciones"]
        cent = VGroup(*[Star(5, outer_radius=0.15, color=WHITE, fill_opacity=1, stroke_color=BLACK,
                             stroke_width=1.5).move_to(self.mapa.p(*c)) for c in it[0]])
        self.j(FadeIn(pasos[0]), FadeIn(cent, scale=2), f=0.06)

        self.iter_v = ValueTracker(0)
        contador = always_redraw(lambda: VGroup(
            T(f"iteración {int(self.iter_v.get_value())}", 22, AZUL),
            T(f"inercia = {num(k['inercia_por_iteracion'][int(self.iter_v.get_value())], 2)}", 22, AZUL)
        ).arrange(DOWN, buff=0.1, aligned_edge=LEFT).next_to(pasos, DOWN, buff=0.45).align_to(pasos, LEFT))
        self.add(contador)

        self.colorear(it[0])
        self.j(FadeIn(pasos[1]), f=0.06)
        self.j(FadeIn(pasos[2]), f=0.04)
        n = len(it) - 1
        lentas = 5
        for i in range(1, n + 1):
            frac = 0.045 if i <= lentas else 0.22 / (n - lentas)
            self.j(*[c.animate.move_to(self.mapa.p(*p)) for c, p in zip(cent, it[i])],
                   self.iter_v.animate.set_value(i), f=frac)
            self.colorear(it[i])
            if i == lentas:
                self.j(FadeIn(pasos[3]), f=0.03)
        self.cent = cent

        ins = k["inercias_10_inicios"]
        lbl = T("10 inicios distintos → se queda el de menor inercia", 20, SUAVE)
        barras = VGroup(*[Rectangle(width=0.32, height=(v - 30) * 0.35, fill_opacity=1,
                                    fill_color=VERDE if abs(v - min(ins)) < 1e-6 else SUAVE,
                                    stroke_width=0) for v in ins]).arrange(RIGHT, buff=0.08, aligned_edge=DOWN)
        grupo = VGroup(lbl, barras).arrange(DOWN, buff=0.15, aligned_edge=LEFT).move_to([-1.0, -1.4, 0], aligned_edge=UL)
        self.j(FadeIn(grupo), f=0.06)
        self.inicios = grupo
        self.pasos = VGroup(ent, pasos, contador)

    def m_decisiones(self):
        self.j(FadeOut(self.pasos), FadeOut(self.inicios), f=0.03)
        d1 = M("<b>Sin escalar</b>: en Bogotá 1° de latitud ≈ 1° de longitud ≈ 111 km", 20)
        d2 = M("<b>Solo entrenamiento</b> (2022–2024)", 20)
        dec = VGroup(d1, d2).arrange(DOWN, buff=0.15, aligned_edge=LEFT).to_edge(RIGHT, buff=0.4).shift(UP * 2.55)
        self.j(FadeIn(d1, shift=LEFT * 0.2), f=0.06)
        self.j(FadeIn(d2, shift=LEFT * 0.2), f=0.04)

        sel = D["seleccion_k"]
        ks = [r["k"] for r in sel]
        sil = Ejes([1.5, 15.5, 1], [0.36, 0.47, 0.02], 4.4, 1.8, xt=[2, 4, 6, 8, 10, 12, 14],
                   yt=[0.38, 0.42, 0.46], fy=lambda v: num(v, 2), tam=16)
        sil_t = T("Silueta (más alto = grupos más separados)", 18, SUAVE)
        sil_g = VGroup(sil_t, sil).arrange(DOWN, buff=0.1).next_to(dec, DOWN, buff=0.3)
        sil_g.shift(RIGHT * (-1.3 - sil_g.get_left()[0]))
        curva = VMobject(color=AZUL, stroke_width=3).set_points_as_corners(
            [sil.p(r["k"], r["silueta"]) for r in sel])
        pts = VGroup(*[Dot(sil.p(r["k"], r["silueta"]), radius=0.045, color=AZUL) for r in sel])
        self.j(FadeIn(sil_g), Create(curva), FadeIn(pts), f=0.1)
        k2 = pts[0].copy().set_color(AMARILLO).scale(1.8)
        k2l = T("máximo: k = 2", 18, AMARILLO).next_to(k2, RIGHT, buff=0.15)
        self.j(FadeIn(k2), FadeIn(k2l), f=0.04)

        # mapa con k = 2: solo norte / sur
        c2 = D["kmeans"]["centroides_k2"]
        lab2 = cercano(self.pts, c2)
        self.j(*[d.animate.set_color([AZUL, AMARILLO][l]) for d, l in zip(self.dots, lab2)],
               FadeOut(self.cent), f=0.06)
        ns = T("k = 2: solo norte / sur", 22, AMARILLO).next_to(self.marco, UP, buff=0.1)
        self.j(FadeIn(ns), f=0.03)
        self.wait(0.12 * self.T)

        raz = Ejes([1.5, 15.5, 1], [1.0, 2.3, 0.5], 4.4, 1.6, xt=[2, 4, 6, 8, 10, 12, 14], yt=[1.0, 1.5, 2.0],
                   fy=lambda v: num(v, 1) + "×", xl="k", tam=16)
        raz_t = T("Letalidad zona más letal ÷ menos letal", 18, SUAVE)
        raz_g = VGroup(raz_t, raz).arrange(DOWN, buff=0.1).next_to(sil_g, DOWN, buff=0.2).align_to(sil_g, LEFT)
        barras = VGroup(*[Rectangle(width=0.18, height=max(raz.p(0, r["razon"])[1] - raz.p(0, 1.0)[1], 0.01),
                                    fill_color=AZUL if r["k"] != 6 else NARANJA, fill_opacity=1,
                                    stroke_width=0).move_to(raz.p(r["k"], 1.0), aligned_edge=DOWN)
                          for r in sel])
        self.j(FadeIn(raz_g), LaggedStart(*[GrowFromEdge(b, DOWN) for b in barras], lag_ratio=0.05), f=0.12)
        r6 = next(r for r in sel if r["k"] == 6)
        r5 = next(r for r in sel if r["k"] == 5)
        salto = T(f"con k = 6 salta\nde {num(r5['razon'], 2)}× a {num(r6['razon'], 2)}×", 18, NARANJA) \
            .next_to(raz_g, RIGHT, buff=0.25).align_to(raz_g, UP).shift(DOWN * 0.3)
        k6 = pts[4].copy().set_color(NARANJA).scale(1.8)
        k6l = T(f"k = 6: silueta {num(r6['silueta'], 2)}", 18, NARANJA).next_to(k6, UP, buff=0.15).shift(RIGHT * 0.6)
        self.j(FadeIn(salto), FadeIn(k6), FadeIn(k6l), f=0.08)
        self.j(FadeOut(ns), *[d.animate.set_color(CLUSTER[l]) for d, l in
                              zip(self.dots, cercano(self.pts, D["kmeans"]["centroides_final"]))], f=0.06)
        self.derecha = VGroup(dec, sil_g, curva, pts, k2, k2l, raz_g, barras, salto, k6, k6l)

    def m_resultado(self):
        k = D["kmeans"]
        self.j(FadeOut(self.derecha), f=0.05)
        lab = cercano(self.pts, k["centroides_final"])
        zona_de = k["zona_de_centroide"]
        letal = {z["zona"]: z["letalidad"] for z in k["zonas"]}
        self.j(*[d.animate.set_color(letal_color(letal[zona_de[l]])) for d, l in zip(self.dots, lab)], f=0.12)
        etiquetas = VGroup()
        for z in k["zonas"]:
            e = VGroup(T(f"Z{z['zona']}", 16), T(pct(z["letalidad"]), 16)).arrange(DOWN, buff=0.03)
            etiquetas.add(caja(e, WHITE, buff=0.06, relleno=0).set_z_index(5)
                          .move_to(self.mapa.p(z["lat"], z["lon"])))
            etiquetas[-1][0].set_fill(FONDO, 0.85)
        self.j(LaggedStart(*[FadeIn(e, scale=0.8) for e in etiquetas], lag_ratio=0.15), f=0.15)

        tabla = VGroup(*[VGroup(T(f"Z{z['zona']}", 20, letal_color(z["letalidad"])),
                                T(LOC.get(z["localidad"], z["localidad"]), 20),
                                T(pct(z["letalidad"]), 20, letal_color(z["letalidad"])))
                         for z in k["zonas"]])
        for f in tabla:
            f[1].next_to(f[0], RIGHT, buff=0.3)
            f[2].next_to(f[0], RIGHT, buff=3.6)
        tabla.arrange(DOWN, buff=0.16, aligned_edge=LEFT).move_to([-0.6, 1.4, 0], aligned_edge=LEFT)
        self.j(FadeIn(tabla), f=0.1)
        z1, z6 = k["zonas"][0], k["zonas"][-1]
        res = M(f"Sur <b>{num(z1['letalidad'] / z6['letalidad'], 1)}×</b> más letal que Chapinero",
                26, NARANJA).next_to(tabla, DOWN, buff=0.4).align_to(tabla, LEFT)
        self.j(Write(res), f=0.12)
        lim = T("Límite: grupos «redondos» en una ciudad\ncontinua → partición útil, no grupos naturales",
                20, SUAVE).next_to(res, DOWN, buff=0.35).align_to(tabla, LEFT)
        self.j(FadeIn(lim), f=0.1)


# ================================================================== 2a
class Escena2a(Bloque):
    ID, TEMA = "2a", "Validación y métricas"

    def momentos(self):
        return [self.m_tiempo, self.m_desbalance]

    def m_tiempo(self):
        anios = D["por_anio"]
        bloques = VGroup()
        for a in ["2022", "2023", "2024", "2025", "2026"]:
            r = Rectangle(width=2.05, height=0.9, stroke_width=0, fill_color="#262b36", fill_opacity=1)
            t = VGroup(T(a + (" *" if a == "2026" else ""), 24),
                       T(num(anios[a]["n"]) + " siniestros", 16, SUAVE)).arrange(DOWN, buff=0.06).move_to(r)
            bloques.add(VGroup(r, t))
        bloques.arrange(RIGHT, buff=0.12).move_to([1.3, 1.6, 0])
        self.j(LaggedStart(*[FadeIn(b, shift=UP * 0.2) for b in bloques], lag_ratio=0.15), f=0.15)

        def franja(ini, fin, texto, color, y):
            izq, der = bloques[ini].get_left()[0], bloques[fin].get_right()[0]
            r = Rectangle(width=der - izq, height=0.5, fill_color=color, fill_opacity=0.85, stroke_width=0)
            r.move_to([(izq + der) / 2, y, 0])
            return VGroup(r, T(texto, 18, FONDO).move_to(r))

        e1 = franja(0, 1, "entrenar", AZUL, 0.3)
        v1 = franja(2, 2, "validar", AMARILLO, 0.3)
        l1 = T("Elegir parámetros", 20, SUAVE).next_to(e1, LEFT, buff=0.2)
        self.j(FadeIn(e1), FadeIn(v1), FadeIn(l1), f=0.15)
        e2 = franja(0, 2, f"entrenar · {num(D['split']['entreno'])}", AZUL, -0.5)
        p2 = franja(3, 4, f"probar · {num(D['split']['prueba'])}", NARANJA, -0.5)
        l2 = T("Modelo final", 20, SUAVE).next_to(e2, LEFT, buff=0.2)
        self.j(FadeIn(e2), FadeIn(p2), FadeIn(l2), f=0.15)
        flecha = Arrow(bloques[0].get_bottom() + DOWN * 2.4, bloques[4].get_bottom() + DOWN * 2.4,
                       color=SUAVE, buff=0)
        tl = T("pasado → futuro (como en la vida real); la prueba nunca se usa para ajustar", 20, SUAVE) \
            .next_to(flecha, DOWN, buff=0.15)
        nota = T("* 2026 parcial: los reportes recientes aún se cargan", 16, SUAVE).next_to(tl, DOWN, buff=0.3)
        self.j(GrowArrow(flecha), FadeIn(tl), FadeIn(nota), f=0.12)

    def m_desbalance(self):
        self.limpiar(0.03)
        m = D["metricas"]
        base = m["Linea base (siempre 'heridos')"]
        tasa = 1 - base["exactitud"]
        n_f = int(round(tasa * 100))
        cuadros = VGroup(*[Square(0.27, stroke_width=0, fill_opacity=1,
                                  fill_color=NARANJA if i >= 100 - n_f else "#3b5b8c") for i in range(100)])
        cuadros.arrange_in_grid(10, 10, buff=0.05).to_edge(LEFT, buff=0.8).shift(UP * 0.6)
        ley = VGroup(T(f"■ fatal {pct(tasa)}", 18, NARANJA), T("■ solo heridos", 18, "#6f8fc0")) \
            .arrange(RIGHT, buff=0.4).next_to(cuadros, DOWN, buff=0.2)
        self.j(LaggedStart(*[FadeIn(c) for c in cuadros], lag_ratio=0.01), FadeIn(ley), f=0.08)

        mod = caja(VGroup(T("Modelo «siempre: no hay muertos»", 22),
                          M(f"exactitud <b>{pct(base['exactitud'])}</b>", 24, VERDE),
                          M(f"sensibilidad <b>{pct(0, 0)}</b> → no detecta ninguna muerte", 22, ROJO))
                   .arrange(DOWN, buff=0.12, aligned_edge=LEFT), SUAVE)
        mod.to_edge(RIGHT, buff=0.5).to_edge(UP, buff=0.9)
        self.j(FadeIn(mod, shift=LEFT * 0.2), f=0.1)
        self.wait(0.06 * self.T)

        rf = m["Random Forest (200 arb.)"]
        met = VGroup(
            M("<b>Sensibilidad</b>: fracción de muertes detectadas", 20),
            M("<b>AUC</b>: P(un fatal recibe más riesgo que un no fatal)", 20),
            M(f"   azar = 0,5   ·   Random Forest = {num(rf['auc_roc'], 3)}", 20, AZUL),
            M("<b>Top 10 %</b>: muertes que caen en el 10 % más riesgoso", 20),
        ).arrange(DOWN, buff=0.16, aligned_edge=LEFT).next_to(mod, DOWN, buff=0.4).align_to(mod, LEFT)
        self.j(LaggedStart(*[FadeIn(x, shift=LEFT * 0.2) for x in met], lag_ratio=0.5), f=0.24)

        p = D["pesos"]
        izq = VGroup(*[Dot(radius=0.09, color="#6f8fc0") for _ in range(22)]).arrange_in_grid(2, 11, buff=0.06)
        der = Dot(radius=0.2, color=NARANJA)
        viga = Line(LEFT * 1.6, RIGHT * 1.6, color=SUAVE, stroke_width=4)
        apoyo = Triangle(color=SUAVE, fill_opacity=1).scale(0.15).next_to(viga, DOWN, buff=0)
        izq.next_to(viga.get_left(), UP, buff=0.05).shift(RIGHT * 0.65)
        der.next_to(viga.get_right(), UP, buff=0.05).shift(LEFT * 0.3)
        bal = VGroup(viga, apoyo, izq, der)
        bal_t = M(f"peso de clase: 1 fatal = <b>{num(p['razon'], 0)}</b> no fatales", 20, NARANJA)
        bal_g = VGroup(bal, bal_t).arrange(DOWN, buff=0.2).next_to(met, DOWN, buff=0.45).align_to(met, LEFT)
        self.j(FadeIn(bal_g), f=0.12)


# ================================================================== 2b
def nodo(texto, color=SUAVE, tam=18):
    return caja(T(texto, tam), color, buff=0.12, relleno=0.12)


def hoja(letal, frac, tam=17):
    c = letal_color(letal, 0.0, 0.2)
    return caja(VGroup(T(pct(letal), tam + 2, c), T(f"{pct(frac)} casos", tam - 3, SUAVE))
                .arrange(DOWN, buff=0.04), c, buff=0.1, relleno=0.1)


class Escena2b(Bloque):
    ID, TEMA = "2b", "Técnica 2: Árbol de decisión"

    def momentos(self):
        return [self.m_gini, self.m_raiz, self.m_profundidad, self.m_reglas]

    def m_gini(self):
        f = M("Gini = 1 − Σ p<sub>c</sub>²", 40).to_edge(UP, buff=0.9).to_edge(LEFT, buff=0.8)
        self.j(Write(f), f=0.08)
        ej = VGroup()
        for n_f, texto in [(0, "todo de una clase → 0"), (5, "mitad y mitad → 0,5")]:
            pts = VGroup(*[Dot(radius=0.09, color=NARANJA if i < n_f else "#6f8fc0") for i in range(10)]) \
                .arrange_in_grid(2, 5, buff=0.08)
            ej.add(VGroup(pts, T(texto, 20)).arrange(RIGHT, buff=0.3))
        ej.arrange(DOWN, buff=0.35, aligned_edge=LEFT).next_to(f, DOWN, buff=0.5).align_to(f, LEFT)
        self.j(FadeIn(ej[0]), f=0.08)
        self.j(FadeIn(ej[1]), f=0.08)
        g = D["gini"]
        raiz = M(f"Raíz (con pesos de clase): Gini = {num(g['raiz'], 2)}", 20, SUAVE) \
            .next_to(ej, DOWN, buff=0.45).align_to(f, LEFT)
        self.j(FadeIn(raiz), f=0.06)

        cand = g["candidatos"]
        mx = cand[0]["reduccion"]
        tit = T("El árbol prueba cada corte y mide cuánto baja Gini", 20).move_to([3.4, 2.4, 0])
        filas = VGroup()
        x0 = 2.0
        for i, c in enumerate(cand):
            b = Rectangle(width=3.2 * c["reduccion"] / mx, height=0.32, stroke_width=0, fill_opacity=1,
                          fill_color=SUAVE)
            fi = VGroup(T(c["etiqueta"], 18), b, T(num(c["reduccion"], 4), 16, SUAVE))
            y = 1.7 - i * 0.5
            fi[0].move_to([x0 - 0.2, y, 0], aligned_edge=RIGHT)
            fi[1].move_to([x0, y, 0], aligned_edge=LEFT)
            fi[2].next_to(fi[1], RIGHT, buff=0.12)
            filas.add(fi)
        self.j(FadeIn(tit), LaggedStart(*[FadeIn(fi, shift=RIGHT * 0.2) for fi in filas], lag_ratio=0.15),
               f=0.25)
        self.j(filas[0][1].animate.set_fill(VERDE), filas[0][0].animate.set_color(VERDE), f=0.06)
        voraz = T("Voraz: elige el mejor corte ahora y no vuelve atrás", 20, AMARILLO) \
            .next_to(filas, DOWN, buff=0.4)
        self.j(FadeIn(voraz), f=0.08)

    def m_raiz(self):
        self.limpiar(0.04)
        a = D["arbol3"]
        r = nodo("¿Hay vehículo pesado?", VERDE, 24).move_to(UP * 1.9)
        si = nodo("Sí", SUAVE, 22).move_to(RIGHT * 3 + UP * 0.2)
        no = nodo("No", SUAVE, 22).move_to(LEFT * 3 + UP * 0.2)
        self.j(FadeIn(r, scale=1.1), f=0.15)
        self.j(GrowArrow(Arrow(r.get_bottom(), si.get_top(), color=SUAVE)), FadeIn(si),
               GrowArrow(Arrow(r.get_bottom(), no.get_top(), color=SUAVE)), FadeIn(no), f=0.15)
        ps = a["pesado_no_choque"], a["pesado_choque"]
        let_si = (ps[0]["letalidad"] * ps[0]["pct"] + ps[1]["letalidad"] * ps[1]["pct"]) / (ps[0]["pct"] + ps[1]["pct"])
        resto = [a[k] for k in ["uno_no_caida", "uno_caida", "varios_sin_tp", "varios_con_tp"]]
        let_no = sum(h["letalidad"] * h["pct"] for h in resto) / sum(h["pct"] for h in resto)
        hs = hoja(let_si, ps[0]["pct"] + ps[1]["pct"], 22).next_to(si, DOWN, buff=0.4)
        hn = hoja(let_no, sum(h["pct"] for h in resto), 22).next_to(no, DOWN, buff=0.4)
        self.j(FadeIn(hs), FadeIn(hn), f=0.15)
        prob = T("Probabilidad = proporción de fatales en la hoja (datos de prueba 2025–2026)", 20, SUAVE) \
            .move_to([0, -1.9, 0])
        self.j(FadeIn(prob), f=0.1)

    def m_profundidad(self):
        self.limpiar(0.03)
        auc = D["auc_val_arbol"]
        ks = sorted(auc)
        ej = Ejes([1, 13, 1], [0.66, 0.79, 0.02], 7.0, 4.0, xt=ks, yt=[0.68, 0.72, 0.76],
                  fy=lambda v: num(v, 2), xl="profundidad máxima", yl="AUC en validación (2024)")
        ej.shift(LEFT * 2 + DOWN * 0.3)
        self.j(FadeIn(ej), f=0.06)
        curva = VMobject(color=VERDE, stroke_width=4).set_points_as_corners([ej.p(k, auc[k]) for k in ks])
        pts = VGroup(*[Dot(ej.p(k, auc[k]), radius=0.06, color=VERDE) for k in ks])
        self.j(Create(curva), LaggedStart(*[FadeIn(p) for p in pts], lag_ratio=0.2), f=0.25)
        mejor = max(auc, key=auc.get)
        marca = Circle(radius=0.18, color=NARANJA, stroke_width=4).move_to(ej.p(mejor, auc[mejor]))
        ml = T(f"profundidad {mejor}: AUC {num(auc[mejor], 3)}", 20, NARANJA).next_to(marca, UP, buff=0.15)
        self.j(Create(marca), FadeIn(ml), f=0.08)
        txt = VGroup(T("Poca profundidad → no aprende", 20, SUAVE),
                     T("Mucha profundidad → memoriza el ruido\n(sobreajuste): el AUC ya no sube", 20, SUAVE),
                     M("Además: <b>mínimo 100 siniestros por hoja</b>", 20, AMARILLO)) \
            .arrange(DOWN, buff=0.35, aligned_edge=LEFT).to_edge(RIGHT, buff=0.4)
        self.j(LaggedStart(*[FadeIn(t, shift=LEFT * 0.2) for t in txt], lag_ratio=0.6), f=0.3)

    def m_reglas(self):
        self.limpiar(0.03)
        a = D["arbol3"]
        r = nodo("¿Vehículo pesado?", VERDE, 20).move_to(UP * 2.6)
        c = nodo("¿Es choque?", SUAVE).move_to(RIGHT * 3.6 + UP * 1.3)
        n = nodo("¿Un solo vehículo?", SUAVE).move_to(LEFT * 3.0 + UP * 1.3)
        n1 = nodo("¿Caída de ocupante?", SUAVE).move_to(LEFT * 5.0 + DOWN * 0.2)
        n2 = nodo("¿Transporte público?", SUAVE).move_to(LEFT * 1.0 + DOWN * 0.2)
        c1 = hoja(a["pesado_no_choque"]["letalidad"], a["pesado_no_choque"]["pct"]).move_to(RIGHT * 2.6 + DOWN * 0.2)
        c2 = hoja(a["pesado_choque"]["letalidad"], a["pesado_choque"]["pct"]).move_to(RIGHT * 4.6 + DOWN * 0.2)
        a1 = hoja(a["uno_no_caida"]["letalidad"], a["uno_no_caida"]["pct"]).move_to(LEFT * 5.9 + DOWN * 1.8)
        a2 = hoja(a["uno_caida"]["letalidad"], a["uno_caida"]["pct"]).move_to(LEFT * 4.1 + DOWN * 1.8)
        b1 = hoja(a["varios_sin_tp"]["letalidad"], a["varios_sin_tp"]["pct"]).move_to(LEFT * 1.9 + DOWN * 1.8)
        b2 = hoja(a["varios_con_tp"]["letalidad"], a["varios_con_tp"]["pct"]).move_to(LEFT * 0.1 + DOWN * 1.8)

        def ar(x, y, s):
            f = Arrow(x.get_bottom(), y.get_top(), buff=0.05, color=SUAVE, stroke_width=2,
                      max_tip_length_to_length_ratio=0.12)
            return VGroup(f, T(s, 14, SUAVE).move_to(f.get_center()).shift(RIGHT * 0.2))

        flechas = [ar(r, c, "sí"), ar(r, n, "no"), ar(c, c1, "no"), ar(c, c2, "sí"), ar(n, n1, "sí"),
                   ar(n, n2, "no"), ar(n1, a1, "no"), ar(n1, a2, "sí"), ar(n2, b1, "no"), ar(n2, b2, "sí")]
        todo = VGroup(r, c, n, n1, n2, c1, c2, a1, a2, b1, b2, *flechas)
        self.j(FadeIn(todo), f=0.18)
        camino = VGroup(r, flechas[0], c, flechas[2], c1)
        self.j(*[m.animate.set_stroke(NARANJA, width=4) for m in (r[0], c[0], c1[0])],
               Indicate(c1, color=NARANJA, scale_factor=1.15), f=0.15)
        regla = M(f"Regla: <b>vehículo pesado y no es choque → {pct(a['pesado_no_choque']['letalidad'])}</b> "
                  f"de letalidad (promedio {pct(a['promedio'])})", 20, NARANJA).to_corner(DL, buff=0.5).shift(UP * 0.45)
        self.j(FadeIn(regla), f=0.12)
        lim = T("Límite: inestable (pequeños cambios en los datos cambian el árbol); profundo = ilegible",
                18, SUAVE).next_to(regla, DOWN, buff=0.15).align_to(regla, LEFT)
        self.j(FadeIn(lim), f=0.1)


# ================================================================== 3
def arbolito(color=VERDE, escala=1.0):
    pts = [UP * 0.5, LEFT * 0.45 + DOWN * 0.05, RIGHT * 0.45 + DOWN * 0.05,
           LEFT * 0.7 + DOWN * 0.55, LEFT * 0.2 + DOWN * 0.55, RIGHT * 0.2 + DOWN * 0.55, RIGHT * 0.7 + DOWN * 0.55]
    g = VGroup(*[Line(pts[a], pts[b], color=SUAVE, stroke_width=2) for a, b in
                 [(0, 1), (0, 2), (1, 3), (1, 4), (2, 5), (2, 6)]])
    g.add(*[Dot(p, radius=0.07, color=color) for p in pts])
    return g.scale(escala)


class Escena3(Bloque):
    ID, TEMA = "3", "Técnica 3: Random Forest"

    def momentos(self):
        return [self.m_bosque, self.m_parametros, self.m_roc, self.m_importancia]

    def m_bosque(self):
        rng = np.random.default_rng(7)
        n, xs = 12, [-5.0, -2.4, 0.2]
        cols = [interpolate_color(ManimColor(AZUL), ManimColor(AMARILLO), i / (n - 1)) for i in range(n)]
        datos = VGroup(*[Square(0.3, stroke_width=0, fill_color=cols[i], fill_opacity=1) for i in range(n)]) \
            .arrange(RIGHT, buff=0.05).move_to([-2.4, 2.55, 0])
        dl = T("datos de entrenamiento", 18, SUAVE).next_to(datos, UP, buff=0.12)
        self.j(FadeIn(datos), FadeIn(dl), f=0.06)

        muestras, arboles, vars_g = VGroup(), VGroup(), VGroup()
        for x in xs:
            idx = rng.integers(0, n, n)
            muestras.add(VGroup(*[Square(0.16, stroke_width=0, fill_color=cols[i], fill_opacity=1)
                                  for i in sorted(idx)]).arrange(RIGHT, buff=0.025).move_to([x, 1.5, 0]))
        bl = M(f"<b>bootstrap</b>: muestra con reemplazo (filas repetidas; "
               f"~{pct(D['bootstrap_unicos'], 0)} distintas)", 18).move_to([-2.4, 1.05, 0])
        self.j(*[FadeIn(m, shift=DOWN * 0.3) for m in muestras], FadeIn(bl), f=0.12)

        nv = D["split"]["n_variables"]
        for x in xs:
            on = set(rng.choice(nv, D["max_features"], replace=False))
            vars_g.add(VGroup(*[Square(0.1, stroke_width=0, fill_opacity=1,
                                       fill_color=NARANJA if i in on else "#2c3340") for i in range(nv)])
                       .arrange_in_grid(5, 9, buff=0.025).move_to([x, -0.2, 0]))
            arboles.add(arbolito(VERDE, 0.85).move_to([x, -1.45, 0]))
        vl = M(f"en cada nodo: <b>{D['max_features']} de {nv}</b> variables al azar", 18, NARANJA) \
            .move_to([-2.4, 0.5, 0])
        self.j(FadeIn(vars_g), FadeIn(vl), f=0.1)
        self.j(*[FadeIn(a, shift=DOWN * 0.2) for a in arboles], f=0.1)

        ps = [0.12, 0.31, 0.20]
        votos = VGroup(*[T(num(p, 2), 22, AMARILLO).next_to(a, DOWN, buff=0.2) for p, a in zip(ps, arboles)])
        self.j(FadeIn(votos), f=0.08)
        prom = caja(M(f"promedio = <b>{num(np.mean(ps), 2)}</b>\n→ riesgo del siniestro", 22, AMARILLO),
                    AMARILLO).move_to([4.6, -0.7, 0])
        nota = T("(valores ilustrativos)", 14, SUAVE).next_to(prom, DOWN, buff=0.1)
        self.j(*[Indicate(v, color=AMARILLO) for v in votos], FadeIn(prom, shift=RIGHT * 0.3),
               FadeIn(nota), f=0.1)
        idea = T("Árboles distintos se equivocan\nen cosas distintas: al promediar,\nlos errores se compensan",
                 20, SUAVE).move_to([4.6, 1.0, 0])
        self.j(FadeIn(idea), f=0.1)

    def m_parametros(self):
        self.limpiar(0.03)
        auc = D["auc_val_rf"]
        ks = sorted(auc)
        ej = Ejes([0, 5, 1], [0.76, 0.795, 0.01], 5.5, 3.6, yt=[0.77, 0.78, 0.79], fy=lambda v: num(v, 2),
                  xl="profundidad máxima", yl="AUC en validación (2024)")
        ej.shift(LEFT * 2.8 + DOWN * 0.2)
        barras = VGroup()
        for i, k in enumerate(ks, 1):
            h = ej.p(0, auc[k])[1] - ej.p(0, 0.76)[1]
            b = Rectangle(width=0.8, height=h, stroke_width=0, fill_opacity=1,
                          fill_color=NARANJA if k == max(auc, key=auc.get) else AZUL)
            b.move_to(ej.p(i, 0.76), aligned_edge=DOWN)
            barras.add(VGroup(b, T(str(k), 20, SUAVE).next_to(b, DOWN, buff=0.12),
                              T(num(auc[k], 3), 16).next_to(b, UP, buff=0.08)))
        self.j(FadeIn(ej), LaggedStart(*[GrowFromEdge(b, DOWN) for b in barras], lag_ratio=0.2), f=0.25)
        lst = VGroup(M("<b>200 árboles</b>: más árboles no sobreajustan,\nsolo estabilizan el promedio", 22),
                     M(f"<b>profundidad {max(auc, key=auc.get)}</b>: la mejor en validación", 22, NARANJA),
                     M("<b>20 casos por hoja</b> como mínimo", 22),
                     M("Mismos pesos de clase y misma validación\nque el árbol → comparación justa", 22, SUAVE)) \
            .arrange(DOWN, buff=0.35, aligned_edge=LEFT).to_edge(RIGHT, buff=0.5)
        self.j(LaggedStart(*[FadeIn(x, shift=LEFT * 0.2) for x in lst], lag_ratio=0.5), f=0.4)

    def m_roc(self):
        self.limpiar(0.03)
        roc = D["roc"]
        ej = Ejes([0, 1, 0.25], [0, 1, 0.25], 4.6, 4.6, xt=[0, 0.5, 1], yt=[0, 0.5, 1],
                  fx=lambda v: num(v, 1), fy=lambda v: num(v, 1), xl="tasa de falsos positivos",
                  yl="sensibilidad", tam=16)
        ej.to_edge(LEFT, buff=1.0).shift(DOWN * 0.2)
        azar = DashedLine(ej.p(0, 0), ej.p(1, 1), color=SUAVE)
        self.j(FadeIn(ej), Create(azar), f=0.06)
        curvas = VGroup()
        for k, col in [("arbol", VERDE), ("rf", AZUL)]:
            curvas.add(VMobject(color=col, stroke_width=4).set_points_as_corners(
                [ej.p(x, y) for x, y in zip(roc[k]["fpr"], roc[k]["tpr"])]))
        ley = VGroup(T(f"Random Forest  AUC {num(roc['rf']['auc'], 3)}", 18, AZUL),
                     T(f"Árbol (prof. 6)  AUC {num(roc['arbol']['auc'], 3)}", 18, VERDE),
                     T("azar  AUC 0,5", 18, SUAVE)).arrange(DOWN, buff=0.1, aligned_edge=LEFT) \
            .next_to(ej.p(1, 0), UL, buff=0.2).shift(UP * 0.2)
        self.j(Create(curvas[1]), Create(curvas[0]), FadeIn(ley), f=0.25)

        top = D["metricas"]["Random Forest (200 arb.)"]["captura_top10"]
        e2 = Ejes([0, 3, 1], [0, 0.45, 0.1], 3.6, 3.4, yt=[0, 0.2, 0.4], fy=lambda v: pct(v, 0), tam=16)
        e2.move_to([4.4, 0.1, 0])
        b_az = Rectangle(width=0.8, height=e2.p(0, 0.1)[1] - e2.p(0, 0)[1], fill_color=SUAVE, fill_opacity=1,
                         stroke_width=0).move_to(e2.p(0.8, 0), aligned_edge=DOWN)
        b_rf = Rectangle(width=0.8, height=e2.p(0, top)[1] - e2.p(0, 0)[1], fill_color=AZUL, fill_opacity=1,
                         stroke_width=0).move_to(e2.p(2.2, 0), aligned_edge=DOWN)
        lbls = VGroup(T("al azar", 16, SUAVE).next_to(b_az, DOWN, buff=0.12),
                      T("Random Forest", 16, AZUL).next_to(b_rf, DOWN, buff=0.12),
                      T(pct(0.1, 0), 18).next_to(b_az, UP, buff=0.08),
                      T(pct(top), 18, AZUL).next_to(b_rf, UP, buff=0.08))
        tit = T("Muertes en el 10 % de casos\nmás riesgosos", 20).next_to(e2, UP, buff=0.3)
        self.j(FadeIn(e2), FadeIn(tit), GrowFromEdge(b_az, DOWN), GrowFromEdge(b_rf, DOWN), FadeIn(lbls), f=0.2)
        nota = M(f"No predice con certeza (faltan velocidad, casco…), pero <b>prioriza</b>: "
                 f"{num(top / 0.1, 1)}× más que al azar", 18, AMARILLO).to_corner(DL, buff=0.45)
        self.j(FadeIn(nota), f=0.12)

    def m_importancia(self):
        self.limpiar(0.03)
        nombres = {"hay_vehiculo_pesado": "Vehículo pesado", "n_vehiculos": "N.º de vehículos",
                   "hora": "Hora", "clase_ATROPELLO": "Clase: atropello", "noche": "Noche (19–5 h)",
                   "hay_peaton": "Peatón", "clase_CHOQUE": "Clase: choque", "dia_semana": "Día de la semana",
                   "hay_moto": "Motocicleta", "hay_adulto_mayor": "Adulto mayor",
                   "clase_CAIDA DE OCUPANTE": "Clase: caída de ocupante"}
        imp = D["importancias"]
        mx = imp[0]["valor"]
        filas = VGroup()
        for r in imp:
            sesgo = r["variable"] in ("hora", "n_vehiculos", "dia_semana")
            b = Rectangle(width=5.0 * r["valor"] / mx, height=0.38, stroke_width=0, fill_opacity=1,
                          fill_color=AMARILLO if sesgo else AZUL)
            filas.add(VGroup(T(nombres.get(r["variable"], r["variable"]), 20), b,
                             T(pct(r["valor"]), 18, SUAVE)))
        x0 = -3.0
        for i, f in enumerate(filas):
            y = 2.3 - i * 0.55
            f[0].move_to([x0 - 0.2, y, 0], aligned_edge=RIGHT)
            f[1].move_to([x0, y, 0], aligned_edge=LEFT)
            f[2].next_to(f[1], RIGHT, buff=0.12)
        tit = T("Importancia = reducción total de impureza en los 200 árboles", 22).to_edge(UP, buff=0.75)
        self.j(FadeIn(tit), LaggedStart(*[GrowFromEdge(f[1], LEFT) for f in filas], lag_ratio=0.1),
               *[FadeIn(f[0]) for f in filas], *[FadeIn(f[2]) for f in filas], f=0.3)
        ses = M("<span foreground='#f2c94c'>■</span> Cuidado: esta medida favorece variables\ncon muchos "
                "valores posibles (hora, n.º de vehículos)", 20).to_edge(DOWN, buff=1.4).shift(LEFT * 1.5)
        self.j(FadeIn(ses), f=0.15)
        caja_n = caja(T("Límite: caja negra\n(no se lee como reglas)", 22, ROJO), ROJO).to_edge(RIGHT, buff=0.5) \
            .shift(DOWN * 0.3)
        self.j(FadeIn(caja_n, shift=LEFT * 0.2), f=0.12)


# ================================================================== 4
class Escena4(Bloque):
    ID, TEMA = "4", "Comparación y cierre"

    def momentos(self):
        return [self.m_km, self.m_arbol, self.m_rf]

    def columna(self, titulo, pregunta, mas, menos, color, x):
        g = VGroup(T(titulo, 30, color), T(pregunta, 34), T("+ " + mas, 20, VERDE), T("− " + menos, 20, ROJO)) \
            .arrange(DOWN, buff=0.35)
        g.add_to_back(Rectangle(width=3.6, height=0.01, stroke_width=0, fill_opacity=0))
        g.arrange(DOWN, buff=0.35)
        c = caja(g, color, buff=0.3).move_to([x, 0.8, 0])
        return c

    def m_km(self):
        k = D["kmeans"]["zonas"]
        c = self.columna("K-Means", "¿Dónde?", "no necesita etiquetas", "hay que elegir k", AZUL, -4.4)
        self.j(FadeIn(c, shift=UP * 0.3), f=0.3)
        self.j(FadeIn(T(f"sur {pct(k[0]['letalidad'])} vs. Chapinero {pct(k[-1]['letalidad'])}", 18, SUAVE)
                      .next_to(c, DOWN, buff=0.25)), f=0.2)

    def m_arbol(self):
        c = self.columna("Árbol de decisión", "¿Por qué?", "reglas legibles", "inestable", VERDE, 0)
        self.j(FadeIn(c, shift=UP * 0.3), f=0.3)
        a = D["arbol3"]["pesado_no_choque"]["letalidad"]
        self.j(FadeIn(T(f"pesado y no choque → {pct(a)}", 18, SUAVE).next_to(c, DOWN, buff=0.25)), f=0.2)

    def m_rf(self):
        m = D["metricas"]["Random Forest (200 arb.)"]
        c = self.columna("Random Forest", "¿Cuánto riesgo?", "mejor ordena el riesgo", "caja negra", NARANJA, 4.4)
        self.j(FadeIn(c, shift=UP * 0.3), f=0.12)
        self.j(FadeIn(T(f"AUC {num(m['auc_roc'], 3)} · top 10 % = {pct(m['captura_top10'])}", 18, SUAVE)
                      .next_to(c, DOWN, buff=0.25)), f=0.1)
        acc = VGroup(T("Control a la carga pesada", 24), T("Proteger al peatón en el sur", 24),
                     T("Control en la madrugada", 24)).arrange(RIGHT, buff=0.7).move_to([0, -1.9, 0])
        self.j(LaggedStart(*[FadeIn(x, shift=UP * 0.2) for x in acc], lag_ratio=0.4), f=0.35)
