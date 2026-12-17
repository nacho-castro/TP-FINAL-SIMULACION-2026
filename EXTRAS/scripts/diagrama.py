"""
Diagrama de flujo de la simulación (Evento a Evento) y de sus subrutinas, dibujados con matplotlib.

Refleja la lógica de codigo.py (función simular) y la clasificación de variables corregida
(docs/decisiones.md, D1 a D14):
    estado: GL(m), NQ; atributos del trabajo: K, TE, RI, NF, ET; del intento j: ASIG(j,m) y el trabajo
    que ejecuta (sus atributos viajan con j);
    TEF: TPLL, TPS(j), TPW.

Genera:
- Diagrama/diagrama_flujo.jpg  (Ilustración 5)
- Diagrama/subrutinas.jpg      (Ilustración 6)

Uso:  python EXTRAS/scripts/diagrama.py
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon

DIR = Path(__file__).resolve().parents[2] / "ENTREGA" / "Diagrama"
TEXTO = "#191919"
BORDE = "#0e3d7e"
RELLENO_P = "#eaf3fd"     # proceso
RELLENO_D = "#fff4ec"     # decisión
RELLENO_T = "#e6e6e6"     # inicio / fin / conector
BORDE_D = "#f47230"
FS = 8.2


class Lienzo:
    """Ayuda mínima para dibujar diagramas de flujo en coordenadas de datos."""

    def __init__(self, ancho, alto, titulo):
        self.fig, self.ax = plt.subplots(figsize=(ancho, alto))
        self.ax.set_xlim(0, ancho)
        self.ax.set_ylim(0, alto)
        self.ax.axis("off")
        self.ax.set_title(titulo, fontsize=12.5, fontweight="bold", color=TEXTO)
        self.nodos = {}

    def caja(self, nombre, x, y, texto, w=2.6, h=0.75, tipo="proc"):
        ax = self.ax
        if tipo == "dec":
            pts = [(x, y + h / 2), (x + w / 2, y), (x, y - h / 2), (x - w / 2, y)]
            ax.add_patch(Polygon(pts, closed=True, fc=RELLENO_D, ec=BORDE_D, lw=1.2, zorder=2))
        else:
            fc = RELLENO_T if tipo in ("term", "con") else RELLENO_P
            estilo = "round,pad=0.02,rounding_size=0.3" if tipo in ("term", "con") else "square,pad=0.02"
            ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle=estilo, fc=fc,
                                        ec=BORDE, lw=1.2, zorder=2))
        ax.text(x, y, texto, ha="center", va="center", fontsize=FS, color=TEXTO, zorder=3, linespacing=1.25)
        self.nodos[nombre] = (x, y, w, h)

    def _borde(self, nombre, lado):
        x, y, w, h = self.nodos[nombre]
        return {"n": (x, y + h / 2), "s": (x, y - h / 2), "e": (x + w / 2, y), "o": (x - w / 2, y)}[lado]

    def flecha(self, a, la, b, lb, texto=None, via=None, pos_texto=0.5):
        """Flecha de a (lado la) a b (lado lb), con puntos intermedios opcionales (via)."""
        p0, p1 = self._borde(a, la), self._borde(b, lb)
        pts = [p0] + (via or []) + [p1]
        for (x0, y0), (x1, y1) in zip(pts[:-2], pts[1:-1]):
            self.ax.plot([x0, x1], [y0, y1], color="#555555", lw=1.0, zorder=1)
        self.ax.annotate("", xy=pts[-1], xytext=pts[-2],
                         arrowprops=dict(arrowstyle="-|>", color="#555555", lw=1.0), zorder=1)
        if texto:
            (x0, y0), (x1, y1) = pts[0], pts[1]
            xm, ym = x0 + (x1 - x0) * pos_texto, y0 + (y1 - y0) * pos_texto
            self.ax.text(xm + 0.08, ym + 0.08, texto, fontsize=FS - 0.5, color=BORDE_D, fontweight="bold",
                         zorder=4)

    def guardar(self, ruta):
        self.fig.tight_layout()
        self.fig.savefig(ruta, dpi=220, pil_kwargs={"quality": 95})
        plt.close(self.fig)


def diagrama_principal(ruta):
    L = Lienzo(13, 17, "Diagrama de flujo: simulación Evento a Evento del clúster de GPUs")
    c = L.caja
    c("ini", 6.5, 16.2, "INICIO", w=1.8, h=0.55, tipo="term")
    c("ci", 6.5, 15.2, "Condiciones iniciales: T = 0; TPLL = 0; TPW = HV; sin TPS(j)\n"
      "GL(m) = capacidad de m (2 u 8); NQ = 0; acumuladores en 0", w=6.4, h=0.8)
    c("d1", 6.5, 13.8, "TPS(j*) ≤ TPLL\ny TPS(j*) ≤ TPW ?\n(j* = menor TPS)", w=3.4, h=1.25, tipo="dec")
    c("d2", 3.0, 12.3, "TPLL ≤ TPW ?", w=2.4, h=0.9, tipo="dec")

    # ---- Llegada ----
    c("l1", 1.6, 10.9, "LLEGADA\nT = TPLL\nIA = generar_IA(); TPLL = T + IA", w=2.9, h=0.95)
    c("l2", 1.6, 9.5, "TPLL > TF ?", w=2.1, h=0.8, tipo="dec")
    c("l3", 1.6, 8.3, "TPLL = HV\n(vaciamiento)", w=2.0, h=0.65)
    c("l4", 1.6, 7.0, "K = generar_K(); c = clase(K)\nNF = generar_NF(c)\nTE = T; RI = 0; ET = 0",
      w=2.9, h=1.0)
    c("l5", 1.6, 5.75, "Agregar al final de la cola\nNQ = NQ + 1", w=2.9, h=0.7)

    # ---- Vence W ----
    c("w1", 5.0, 10.9, "VENCE W\nT = TPW; TPW = HV", w=2.4, h=0.75)

    # ---- Fin(j) ----
    c("f1", 9.9, 12.3, "FIN(j*)\nT = TPS(j*);  TPS(j*) = HV\nGL(m) = GL(m) + ASIG(j*, m)  ∀ m", w=3.5, h=0.95)
    c("f2", 9.9, 10.9, "¿El intento falló?\n(RI(j*) < NF(j*))", w=2.6, h=0.95, tipo="dec")
    c("f3", 9.9, 9.4, "RI(j*) < R ?", w=2.3, h=0.75, tipo="dec")
    c("f4", 9.9, 8.1, "RI(j*) = RI(j*) + 1; TE = T\nel trabajo de j* vuelve al\nfinal de la cola; NQ = NQ + 1", w=2.5, h=0.95)
    c("f5", 12.1, 8.1, "Abandono\nNTA = NTA + 1", w=1.5, h=0.75)
    c("f6", 12.25, 10.9, "Trabajo\nterminado", w=1.3, h=0.7)
    c("f7", 12.1, 6.9, "SET(c) += ET(j*)\nNTC(c) += 1", w=1.5, h=0.75)

    # ---- Común ----
    c("ia", 6.5, 4.4, "INTENTAR ARRANQUES\n(subrutina; reprograma TPW)", w=3.6, h=0.8)
    c("d3", 6.5, 3.0, "TPLL = HV y no quedan\nintentos en ejecución ?", w=3.6, h=1.1, tipo="dec")
    c("res", 6.5, 1.55, "Calcular e imprimir resultados:\nPEC(c), PEL(c), PET(c), PUG, PUG_util, PTR, PGF, PTA", w=5.2, h=0.8)
    c("fin", 6.5, 0.55, "FIN", w=1.5, h=0.5, tipo="term")

    f = L.flecha
    f("ini", "s", "ci", "n")
    f("ci", "s", "d1", "n")
    f("d1", "o", "d2", "n", "No", via=[(3.0, 13.8)])
    f("d1", "e", "f1", "n", "Sí", via=[(9.9, 13.8)])
    f("d2", "o", "l1", "n", "Sí", via=[(1.6, 12.3)])
    f("d2", "e", "w1", "n", "No", via=[(5.0, 12.3)])
    f("l1", "s", "l2", "n")
    f("l2", "s", "l3", "n", "Sí")
    f("l3", "s", "l4", "n")
    f("l2", "o", "l4", "o", "No", via=[(0.1, 9.5), (0.1, 7.0)])
    f("l4", "s", "l5", "n")
    f("l5", "s", "ia", "o", via=[(1.6, 4.4)])
    f("w1", "s", "ia", "n", via=[(5.0, 5.2), (6.5, 5.2)])
    f("f1", "s", "f2", "n")
    f("f2", "s", "f3", "n", "Sí")
    f("f2", "e", "f6", "o", "No", pos_texto=0.0)
    f("f6", "e", "f7", "e", via=[(12.95, 10.9), (12.95, 6.9)])
    f("f3", "s", "f4", "n", "Sí")
    f("f3", "e", "f5", "n", "No", via=[(12.1, 9.4)])
    f("f5", "s", "f7", "n")
    f("f4", "s", "ia", "e", via=[(9.9, 4.4)])
    f("f7", "s", "ia", "e", via=[(12.1, 4.4)])
    f("ia", "s", "d3", "n")
    f("d3", "s", "res", "n", "Sí")
    # Retorno al inicio del ciclo con conectores "A" (evita cruzar las columnas de eventos)
    c("cA1", 3.6, 3.0, "A", w=0.5, h=0.5, tipo="con")
    f("d3", "o", "cA1", "e", "No")
    c("cA2", 4.4, 14.55, "A", w=0.5, h=0.5, tipo="con")
    L.ax.annotate("", xy=(6.5, 14.55), xytext=(4.65, 14.55),
                  arrowprops=dict(arrowstyle="-|>", color="#555555", lw=1.0), zorder=1)
    f("res", "s", "fin", "n")
    L.ax.text(0.1, 2.3, "Estado: GL(m), NQ.\nAtributos del trabajo: K, TE, RI, NF, ET.\nAtributos del intento j: ASIG(j, m)\n"
              "y los del trabajo que ejecuta.\nTEF: TPLL, TPS(j), TPW.\nEmpates: primero Fin(j),\ndespués Llegada y por último Vence W.",
              fontsize=FS, color="#666666", va="top", linespacing=1.4)
    L.guardar(ruta)


def diagrama_subrutinas(ruta):
    L = Lienzo(14, 13.5, "Subrutinas: intentar arranques, arrancar intento, colocación y generadores")
    c = L.caja
    # ---- Intentar arranques ----
    L.ax.text(0.2, 12.9, "INTENTAR ARRANQUES", fontsize=10, fontweight="bold", color=BORDE)
    c("a0", 3.4, 12.3, "NQ > 0 ?", w=1.9, h=0.75, tipo="dec")
    c("a1", 3.4, 11.1, "Primero de la cola: K1, TE1", w=3.0, h=0.55)
    c("a2", 3.4, 9.9, "CL(K1) ?\n(entra local)", w=2.3, h=0.95, tipo="dec")
    c("a3", 6.6, 9.9, "COLOCAR LOCAL(K1)\nARRANCAR(1, local)", w=2.7, h=0.75)
    c("a4", 3.4, 8.4, "T ≥ TE1 + W\ny CR(K1) ?", w=2.4, h=1.05, tipo="dec")
    c("a5", 6.6, 8.4, "COLOCAR REPARTIDO(K1)\nARRANCAR(1, repartido)", w=2.9, h=0.75)
    c("a6", 3.4, 6.9, "POL = BF ?", w=2.0, h=0.8, tipo="dec")
    c("a7", 3.4, 5.4, "¿Existe i > 1 con CL(K(i))?\n(el de menor orden)", w=3.4, h=1.05, tipo="dec")
    c("a8", 6.6, 5.4, "COLOCAR LOCAL(K(i))\nARRANCAR(i, adelantado)", w=2.9, h=0.75)
    c("a9", 3.4, 3.8, "Si NQ > 0 y T < TE1 + W:\nTPW = TE1 + W;  si no, TPW = HV", w=3.8, h=0.75)
    c("a10", 3.4, 2.8, "Retorno", w=1.5, h=0.5, tipo="term")
    f = L.flecha
    f("a0", "s", "a1", "n", "Sí")
    f("a0", "o", "a9", "o", "No", via=[(0.3, 12.3), (0.3, 3.8)])
    f("a1", "s", "a2", "n")
    f("a2", "e", "a3", "o", "Sí")
    f("a3", "n", "a0", "e", via=[(6.6, 12.3)])
    f("a2", "s", "a4", "n", "No")
    f("a4", "e", "a5", "o", "Sí")
    f("a5", "e", "a0", "e", via=[(8.3, 8.4), (8.3, 12.3)])
    f("a4", "s", "a6", "n", "No")
    f("a6", "s", "a7", "n", "Sí")
    f("a6", "o", "a9", "o", "No", via=[(1.0, 6.9), (1.0, 3.8)])
    f("a7", "e", "a8", "o", "Sí")
    f("a8", "s", "a7", "s", via=[(6.6, 4.65), (3.4, 4.65)])
    f("a7", "o", "a9", "n", "No", via=[(1.6, 5.4), (1.6, 4.4), (3.4, 4.4)])
    f("a9", "s", "a10", "n")

    # ---- Arrancar ----
    L.ax.text(9.0, 12.9, "ARRANCAR(i, modo)", fontsize=10, fontweight="bold", color=BORDE)
    c("b1", 11.4, 11.85, "Sacar i de la cola; NQ = NQ − 1\nespera = T − TE(i); ET(i) += espera\n"
      "SEC(c) += espera; NIC(c) += 1\nsi espera > 60: NEL(c) += 1", w=4.6, h=1.3)
    c("b2", 11.4, 10.3, "falla = RI(i) < NF(i)\nDUR = generar_DUR(c, falla)", w=4.6, h=0.75)
    c("b3", 11.4, 9.1, "modo = repartido ?", w=2.6, h=0.8, tipo="dec")
    c("b4", 11.4, 7.75, "D = DUR · (1 + 0,15 · (máquinas usadas − ⌈K/8⌉))\nNTR = NTR + 1", w=4.6, h=0.8)
    c("b5", 11.4, 6.45, "SGU += K · D;  SGK += K · DUR\nsi falla: SGF += K · D", w=4.6, h=0.75)
    c("b6", 11.4, 5.25, "j = posición libre (TPS(j) = HV)\nTPS(j) = T + D;  guardar ASIG(j, m) y el trabajo i en j",
      w=4.6, h=0.8)
    f("b1", "s", "b2", "n")
    f("b2", "s", "b3", "n")
    f("b3", "s", "b4", "n", "Sí")
    f("b3", "o", "b5", "o", "No (D = DUR)", via=[(8.8, 9.1), (8.8, 6.45)])
    f("b4", "s", "b5", "n")
    f("b5", "s", "b6", "n")

    # ---- Colocación y generadores ----
    L.ax.text(0.2, 1.95, "COLOCAR LOCAL(K)  (menor cantidad de máquinas; best fit = la de menos GPUs libres que alcanza)",
              fontsize=9, fontweight="bold", color=BORDE)
    L.ax.text(0.2, 1.55, "K ≤ 2: una máquina de 2 GPUs con K libres; si no hay, una de 8.   2 < K ≤ 8: una máquina de 8 "
              "con K libres.   K > 8: ⌈K/8⌉ máquinas de 8 totalmente libres.   GL(m) −= ASIG(j, m).",
              fontsize=FS, color=TEXTO)
    L.ax.text(0.2, 1.05, "COLOCAR REPARTIDO(K)  (solo el primero de la cola, si T ≥ TE1 + W y CR(K): GPUs libres totales ≥ K)",
              fontsize=9, fontweight="bold", color=BORDE)
    L.ax.text(0.2, 0.65, "Toma GPUs sueltas empezando por las máquinas con más GPUs libres, hasta juntar K.",
              fontsize=FS, color=TEXTO)
    L.ax.text(9.0, 3.6, "GENERADORES (parámetros en results/fdp_params.json)", fontsize=9, fontweight="bold",
              color=BORDE)
    L.ax.text(9.0, 2.6, "generar_IA(): 0 con prob. p0 (envíos simultáneos); si no, empírica\n"
              "generar_K(): distribución empírica de K\n"
              "generar_NF(c): distribución empírica de NF por clase\n"
              "generar_DUR(c, falla): FDP ajustada por clase y resultado\n"
              "    (Fitter: fisk, exponweib, lognorm, lomax; empírica en 3 grupos)",
              fontsize=FS, color=TEXTO, linespacing=1.45)
    L.guardar(ruta)


if __name__ == "__main__":
    diagrama_principal(DIR / "diagrama_flujo.jpg")
    diagrama_subrutinas(DIR / "subrutinas.jpg")
    print("Diagramas generados en", DIR)
