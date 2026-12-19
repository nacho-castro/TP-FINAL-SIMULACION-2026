"""
Genera la presentación oral del TP (10 minutos, 4 oradores) con python-pptx.

Salidas:
- ENTREGA/Presentacion TP Final.pptx: diapositivas visuales, con el guion de cada una en las notas del orador.
- EXTRAS/docs/guion_presentacion.md: guion por compañero, con tiempos y pases.

Los números salen de ENTREGA/results/ (resultados_escenarios.csv, limpieza.csv, escenarios_replicas.csv y
fdp_params.json) y de EXTRAS/tests/ (cantidad de pruebas); las figuras, de ENTREGA/Graficos/. Los esquemas
(máquinas, eventos, escenarios) se dibujan con formas de PowerPoint para que se puedan retocar a mano.

Uso:  python EXTRAS/scripts/armar_presentacion.py
"""

import json
import re
import sys
from pathlib import Path

import pandas as pd
from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

RAIZ = Path(__file__).resolve().parents[2]
ENTREGA = RAIZ / "ENTREGA"
SALIDA = ENTREGA / "Presentacion TP Final.pptx"
SALIDA_GUION = RAIZ / "EXTRAS" / "docs" / "guion_presentacion.md"

# Paleta (la de los gráficos del paper: azul = real / estable, naranja = simulado / colapso)
NAVY = RGBColor(0x0E, 0x3D, 0x7E)
NAVY_2 = RGBColor(0x1B, 0x55, 0xA3)
AZUL = RGBColor(0x25, 0x7D, 0xE0)
CELESTE = RGBColor(0xEA, 0xF3, 0xFD)
HIELO = RGBColor(0xC9, 0xDD, 0xF7)
NARANJA = RGBColor(0xF4, 0x72, 0x30)
NARANJA_SUAVE = RGBColor(0xFF, 0xF1, 0xE8)
VERDE = RGBColor(0x2A, 0x9D, 0x8F)
VIOLETA = RGBColor(0x7B, 0x5E, 0xA7)
TEXTO = RGBColor(0x1B, 0x1F, 0x2A)
GRIS = RGBColor(0x5F, 0x66, 0x73)
GRIS_CLARO = RGBColor(0xF2, 0xF4, 0xF7)
BLANCO = RGBColor(0xFF, 0xFF, 0xFF)
F_TIT, F_CUERPO = "Cambria", "Calibri"

W, H = 13.333, 7.5
MARGEN = 0.6
PALABRAS_POR_MINUTO = 130

ORADORES = {
    "Ignacio": "Ignacio Castro Planas",
    "Facundo": "Facundo Diez Forradellas",
    "Javier": "Javier Ignacio De Vergilio",
    "Alan": "Alan Lionel Figueredo Aguiar",
}


# =============================================================================
# Datos (nada se copia a mano)
# =============================================================================
def num(x, d=1):
    s = f"{x:,.{d}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def cargar():
    tablas = ENTREGA / "results" / "tables"
    r = pd.read_csv(tablas / "resultados_escenarios.csv")
    est = r[(r["regimen"] == "estable") & (r["n"] > 0)].set_index("escenario")
    tod = r[r["regimen"] == "todas"].set_index("escenario")
    col = r[(r["regimen"] == "colapsada") & (r["n"] > 0)].set_index("escenario")
    carga = pd.read_csv(tablas / "carga_ofrecida.csv").set_index("factor")
    params = json.loads((ENTREGA / "results" / "fdp_params.json").read_text(encoding="utf-8"))
    limpieza = pd.read_csv(tablas / "limpieza.csv")
    replicas = pd.read_csv(tablas / "escenarios_replicas.csv")
    trabajos = limpieza[limpieza["nivel"] == "trabajo"]
    outliers = limpieza[limpieza["filtro"].str.contains("Outliers")]["motivo"].iloc[0]
    pruebas = sum(len(re.findall(r"^\s*def test", p.read_text(encoding="utf-8"), re.M))
                  for p in (RAIZ / "EXTRAS" / "tests").glob("test*.py"))
    k = params["K"]
    nf0 = {c: params["NF"][c]["probs"][params["NF"][c]["valores"].index(0)] for c in ("1", "4")}
    return dict(
        est=est, tod=tod, col=col,
        rho_R3=carga.loc[1.0, "rho_R3_fdp"], rho_R0=carga.loc[1.0, "rho_R0_fdp"],
        M0=params["cluster"]["M0"], GT=params["cluster"]["GT"],
        n_reg=int(trabajos["filas_antes"].iloc[0]), n_limpio=int(trabajos["filas_despues"].iloc[-1]),
        p_k1=100 * k["probs"][k["valores"].index(1)], k_max=max(k["valores"]),
        top1=float(re.search(r"concentra el ([\d.]+)%", outliers).group(1)),
        falla1=100 * (1 - nf0["1"]), falla4=100 * (1 - nf0["4"]),
        trabajos_corrida=replicas["NT"].mean(), pruebas=pruebas,
    )


# =============================================================================
# Ayudas de dibujo
# =============================================================================
def fondo(slide, color):
    f = slide.background.fill
    f.solid()
    f.fore_color.rgb = color


def texto(slide, x, y, w, h, contenido, tam=16, color=TEXTO, negrita=False, fuente=F_CUERPO,
          alinear=PP_ALIGN.LEFT, ancla=MSO_ANCHOR.TOP, nombre=None, espacio=4):
    """contenido: str o lista de párrafos; cada párrafo es str o lista de (texto, {opciones})."""
    caja_t = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if nombre:
        caja_t.name = nombre
    tf = caja_t.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = ancla
    for i, par in enumerate(contenido if isinstance(contenido, list) else [contenido]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = alinear
        p.space_after = Pt(espacio)
        for t, op in (par if isinstance(par, list) else [(par, {})]):
            r = p.add_run()
            r.text = t
            f = r.font
            f.name = op.get("fuente", fuente)
            f.size = Pt(op.get("tam", tam))
            f.bold = op.get("negrita", negrita)
            f.color.rgb = op.get("color", color)
    return caja_t


def forma(slide, tipo, x, y, w, h, relleno=None, borde=None, grosor=1.25, radio=None, nombre=None):
    s = slide.shapes.add_shape(tipo, Inches(x), Inches(y), Inches(w), Inches(h))
    if radio is not None:
        s.adjustments[0] = radio
    if relleno is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = relleno
    if borde is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = borde
        s.line.width = Pt(grosor)
    s.shadow.inherit = False
    if nombre:
        s.name = nombre
    return s


def caja(slide, x, y, w, h, relleno, borde=None, nombre=None, radio=0.08):
    return forma(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, relleno, borde, radio=radio, nombre=nombre)


def etiqueta(shape, t, tam=16, color=BLANCO, negrita=True, fuente=F_TIT):
    """Texto centrado dentro de una forma (uno o más renglones separados por \n)."""
    tf = shape.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.05)
    tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    for i, linea in enumerate(t.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = linea
        r.font.name = fuente if i == 0 else F_CUERPO
        r.font.size = Pt(tam if i == 0 else max(11, tam * 0.6))
        r.font.bold = negrita if i == 0 else False
        r.font.color.rgb = color
    return shape


def circulo(slide, cx, cy, d, relleno, t, tam=18, color=BLANCO, borde=None, nombre=None):
    s = forma(slide, MSO_SHAPE.OVAL, cx - d / 2, cy - d / 2, d, d, relleno, borde, grosor=2, nombre=nombre)
    return etiqueta(s, t, tam=tam, color=color)


def pastilla(slide, x, y, w, h, relleno, t, tam=14, color=BLANCO, nombre=None):
    s = caja(slide, x, y, w, h, relleno, nombre=nombre, radio=0.5)
    return etiqueta(s, t, tam=tam, color=color, fuente=F_CUERPO)


def flecha(slide, x1, y1, x2, y2, color=GRIS, grosor=2.25):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(grosor)
    ln = c.line._get_or_add_ln()
    cola = ln.makeelement(qn("a:tailEnd"), {"type": "triangle", "w": "med", "len": "med"})
    ln.append(cola)
    return c


def gpu(slide, x, y, lado, libre, color_ocupada=NAVY):
    """Una GPU: cuadrado lleno si está ocupada, vacío con borde si está libre."""
    if libre:
        return forma(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, lado, lado, BLANCO, AZUL, grosor=2, radio=0.15)
    return forma(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, lado, lado, color_ocupada, radio=0.15)


def maquina(slide, x, y, capacidad, libres, lado=0.4, sep=0.1, pad=0.22):
    """Máquina de 2 u 8 GPUs (1 fila de 2 o 2 filas de 4). Devuelve (ancho, alto)."""
    cols = 2 if capacidad == 2 else 4
    filas = capacidad // cols
    w = 2 * pad + cols * lado + (cols - 1) * sep
    h = 2 * pad + 2 * lado + sep + 0.42           # mismo alto para las dos máquinas
    caja(slide, x, y, w, h, GRIS_CLARO, nombre=f"Máquina de {capacidad}")
    y0 = y + pad + (2 * lado + sep - (filas * lado + (filas - 1) * sep)) / 2
    for i in range(capacidad):
        f, c = divmod(i, cols)
        gpu(slide, x + pad + c * (lado + sep), y0 + f * (lado + sep), lado, i >= capacidad - libres)
    texto(slide, x, y + h - 0.42, w, 0.32, f"{capacidad} GPUs", tam=12, color=GRIS, alinear=PP_ALIGN.CENTER)
    return w, h


def waffle(slide, x, y, pct, color_si, color_no, lado=0.21, sep=0.055, nombre=None):
    """Cuadrícula de 10 x 10 GPUs: pct cuadrados de color_si y el resto de color_no."""
    n_si = round(pct)
    for i in range(100):
        f, c = divmod(i, 10)
        forma(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x + c * (lado + sep), y + f * (lado + sep), lado, lado,
              color_si if i < n_si else color_no, radio=0.18)
    return 10 * lado + 9 * sep


def imagen(slide, ruta, x, y, w, h, nombre=None, recorte=(0, 0, 0, 0)):
    """Inserta la imagen ajustada a la caja (x, y, w, h) sin deformarla y centrada en ella.
    recorte = (izquierda, arriba, derecha, abajo) en fracciones: recorte nativo de PowerPoint."""
    ancho, alto = Image.open(ENTREGA / ruta).size
    iz, ar, de, ab = recorte
    rel = (ancho * (1 - iz - de)) / (alto * (1 - ar - ab))
    w2, h2 = (h * rel, h) if w / h > rel else (w, w / rel)
    pic = slide.shapes.add_picture(str(ENTREGA / ruta), Inches(x + (w - w2) / 2), Inches(y + (h - h2) / 2),
                                   Inches(w2), Inches(h2))
    pic.crop_left, pic.crop_top, pic.crop_right, pic.crop_bottom = recorte
    if nombre:
        pic.name = nombre
    return pic


def titulo(slide, t, sub=None, oscuro=False):
    texto(slide, MARGEN, 0.42, W - 2 * MARGEN, 0.75, t, tam=36, negrita=True, fuente=F_TIT,
          color=BLANCO if oscuro else NAVY, nombre="Título")
    if sub:
        texto(slide, MARGEN, 1.13, W - 2 * MARGEN, 0.4, sub, tam=16, color=HIELO if oscuro else GRIS,
              nombre="Subtítulo")


def numero(slide, n, oscuro=False):
    texto(slide, W - MARGEN - 1, H - 0.42, 1, 0.3, f"{n}", tam=11, color=HIELO if oscuro else GRIS,
          alinear=PP_ALIGN.RIGHT, nombre="Número")


def grafico_barras(slide, x, y, w, h, categorias, series, formato='0.0'):
    """Columnas agrupadas nativas, con etiquetas de datos y sin grilla."""
    datos = CategoryChartData()
    datos.categories = categorias
    for nombre, valores, _ in series:
        datos.add_series(nombre, valores)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(x), Inches(y), Inches(w), Inches(h), datos)
    ch = gf.chart
    ch.font.name = F_CUERPO
    ch.font.size = Pt(14)
    ch.font.color.rgb = TEXTO
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.TOP
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(14)
    plot = ch.plots[0]
    plot.gap_width = 70
    plot.overlap = -5
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format = formato
    dl.number_format_is_linked = False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size = Pt(14)
    dl.font.bold = True
    for serie, (_, valores, color) in zip(plot.series, series):
        serie.format.fill.solid()
        serie.format.fill.fore_color.rgb = color
        for punto, v in zip(serie.points, valores):      # coma decimal, sin depender del idioma de Windows
            tf = punto.data_label.text_frame
            tf.text = num(v, 1)
            f = tf.paragraphs[0].runs[0].font
            f.size, f.bold, f.color.rgb = Pt(14), True, TEXTO
            punto.data_label.position = XL_LABEL_POSITION.OUTSIDE_END
    va = ch.value_axis
    va.has_major_gridlines = False
    va.visible = False
    ca = ch.category_axis
    ca.tick_labels.font.size = Pt(14)
    ca.format.line.color.rgb = HIELO
    return gf


# =============================================================================
# Diapositivas. Cada una devuelve (orador, segundos, guion, pase al siguiente o None).
# =============================================================================
def d_portada(s, D):
    fondo(s, NAVY)
    ocupadas = {1, 4, 6, 9, 11, 14, 16, 19}
    for i in range(20):
        f, c = divmod(i, 5)
        forma(s, MSO_SHAPE.ROUNDED_RECTANGLE, 8.55 + c * 0.82, 1.15 + f * 0.82, 0.66, 0.66,
              NARANJA if i in ocupadas else NAVY_2, radio=0.15, nombre=f"GPU {i + 1}")
    texto(s, MARGEN + 0.1, 2.0, 7.6, 2.5,
          ["Clúster de GPUs compartido",
           [("Cuándo esperar, cuándo repartir y cuántas veces reintentar", {"tam": 22, "negrita": False,
                                                                            "fuente": F_CUERPO, "color": HIELO})]],
          tam=46, negrita=True, fuente=F_TIT, color=BLANCO, espacio=10, nombre="Título")
    texto(s, MARGEN + 0.1, 5.25, 12, 1.2,
          [" · ".join(ORADORES.values()),
           "Simulación · UTN Facultad Regional Buenos Aires · 2026"], tam=15, color=HIELO, nombre="Autores")
    return ("Ignacio", 20,
            "Buenas. Somos Ignacio, Facundo, Javier y Alan. Nuestro trabajo simula un clúster de GPUs compartido, "
            "como los que usan los laboratorios de inteligencia artificial para entrenar modelos. Lo hicimos con "
            "datos reales de Microsoft y con la metodología Evento a Evento.", None)


def d_problema(s, D):
    titulo(s, "Hay GPUs libres, pero el trabajo no entra")
    # Leyenda
    gpu(s, MARGEN, 1.32, 0.24, False)
    texto(s, MARGEN + 0.33, 1.3, 1.3, 0.3, "ocupada", tam=13, color=GRIS)
    gpu(s, MARGEN + 1.45, 1.32, 0.24, True)
    texto(s, MARGEN + 1.78, 1.3, 1.3, 0.3, "libre", tam=13, color=GRIS)
    # Trabajo nuevo
    caja(s, MARGEN, 2.05, 2.75, 2.55, NARANJA_SUAVE, nombre="Trabajo nuevo")
    texto(s, MARGEN, 2.2, 2.75, 0.35, "Trabajo nuevo", tam=16, negrita=True, color=NARANJA,
          alinear=PP_ALIGN.CENTER)
    for i in range(4):
        f, c = divmod(i, 2)
        forma(s, MSO_SHAPE.ROUNDED_RECTANGLE, MARGEN + 0.85 + c * 0.55, 2.75 + f * 0.55, 0.45, 0.45, NARANJA,
              radio=0.15)
    texto(s, MARGEN, 3.95, 2.75, 0.4, "pide 4 GPUs juntas", tam=16, alinear=PP_ALIGN.CENTER)
    flecha(s, MARGEN + 2.85, 3.32, 3.95, 3.32, color=NARANJA, grosor=3)
    # Cuatro máquinas: 1 + 1 + 3 + 1 = 6 GPUs libres, ninguna con 4
    x = 4.1
    for cap, libres in [(2, 1), (2, 1), (8, 3), (8, 1)]:
        w, h = maquina(s, x, 2.25, cap, libres)
        x += w + 0.22
    texto(s, 4.1, 4.3, 8.6, 0.5,
          [[("6 GPUs libres", {"negrita": True, "color": AZUL}),
            (" en total, pero ninguna máquina tiene 4", {})]], tam=20, alinear=PP_ALIGN.CENTER)
    # Dos caminos
    for i, (tit, sub, color, tinte) in enumerate([
            ("Esperar", "a que se libere una máquina", NAVY, CELESTE),
            ("Repartir", "en GPUs sueltas: tarda +15% por cada máquina extra", NARANJA, NARANJA_SUAVE)]):
        x = MARGEN + i * 6.2
        caja(s, x, 5.2, 5.9, 1.45, tinte, nombre=f"Camino {tit}")
        texto(s, x + 0.35, 5.3, 5.3, 1.25, [[(tit, {"tam": 26, "negrita": True, "fuente": F_TIT, "color": color})],
                                           [(sub, {"tam": 16})]], ancla=MSO_ANCHOR.MIDDLE, espacio=2)
    return ("Ignacio", 60,
            "Arranquemos por el problema. Un clúster tiene muchas máquinas: algunas con 2 GPUs y otras con 8. Cada "
            "equipo manda trabajos de entrenamiento, y cada trabajo pide una cantidad K de GPUs. La regla clave es "
            "que un trabajo solo arranca si consigue todas sus GPUs al mismo tiempo, y en lo posible dentro de una "
            "misma máquina. Miren el dibujo: hay seis GPUs libres en total, pero están desparramadas. Un trabajo "
            "que pide cuatro no entra en ninguna máquina. Eso se llama fragmentación. Entonces el trabajo tiene "
            "dos caminos: esperar a que se libere una máquina, o arrancar repartido en GPUs sueltas de varias "
            "máquinas. Repartir tiene un costo: la comunicación entre máquinas lo hace más lento, y suponemos que "
            "dura un 15% más por cada máquina extra.", None)


def d_perillas(s, D):
    M0 = D["M0"]
    titulo(s, "Cuatro perillas para el operador", "Las variables de control del modelo")
    perillas = [
        ("M", "Máquinas", "cuántas hay", [f"{round(0.8 * M0)}", f"{M0}", f"{round(1.2 * M0)}"], VERDE),
        ("POL", "Política de cola", "quién arranca primero", ["FIFO", "Backfilling"], AZUL),
        ("W", "Espera W", "antes de repartirse (min)", ["0", "30", "240", "nunca"], NARANJA),
        ("R", "Reintentos", "si un intento falla", ["0", "3"], VIOLETA),
    ]
    ancho = (W - 2 * MARGEN - 3 * 0.3) / 4
    for i, (sig, nom, desc, valores, color) in enumerate(perillas):
        x = MARGEN + i * (ancho + 0.3)
        caja(s, x, 1.85, ancho, 4.85, GRIS_CLARO, nombre=f"Perilla {sig}")
        circulo(s, x + ancho / 2, 2.85, 1.25, color, sig, tam=30 if len(sig) == 1 else 24)
        texto(s, x + 0.2, 3.7, ancho - 0.4, 0.5, nom, tam=20, negrita=True, fuente=F_TIT, alinear=PP_ALIGN.CENTER)
        texto(s, x + 0.2, 4.2, ancho - 0.4, 0.4, desc, tam=15, color=GRIS, alinear=PP_ALIGN.CENTER)
        # Valores simulados como pastillas
        por_fila = 2 if len(valores) == 4 else len(valores)
        pw = 1.15 if por_fila == 2 else 0.78
        if len(valores) == 2 and len(max(valores, key=len)) > 4:
            pw = 1.15
        for j, v in enumerate(valores):
            f, c = divmod(j, por_fila)
            total = por_fila * pw + (por_fila - 1) * 0.12
            pastilla(s, x + (ancho - total) / 2 + c * (pw + 0.12), 4.85 + f * 0.67, pw, 0.55, color, v,
                     tam=14 if len(v) > 5 else 16)
        texto(s, x, 6.2, ancho, 0.35, "valores simulados", tam=12, color=GRIS, alinear=PP_ALIGN.CENTER)
    return ("Ignacio", 50,
            f"Frente a esto, quien opera el clúster tiene cuatro perillas, que son nuestras variables de control. "
            f"M, la cantidad de máquinas: probamos el tamaño real, {M0}, y también un 20% menos y un 20% más. POL, "
            f"la política de cola: FIFO estricto, donde nadie se adelanta, o backfilling, donde un trabajo de atrás "
            f"puede adelantarse si entra en una máquina. W, cuánto tiene que esperar el primero de la cola antes de "
            f"poder repartirse. Y R, cuántas veces se reintenta un trabajo que falla.", None)


def d_preguntas(s, D):
    titulo(s, "Tres preguntas")
    preguntas = [("¿El backfilling ayuda a los trabajos chicos a costa de los grandes?", AZUL),
                 ("¿Ese efecto cambia según W?", NARANJA),
                 ("¿Cuánto cuestan los reintentos?", VIOLETA)]
    for i, (q, color) in enumerate(preguntas):
        y = 1.75 + i * 1.7
        caja(s, MARGEN, y, W - 2 * MARGEN, 1.4, GRIS_CLARO, nombre=f"Pregunta {i + 1}")
        circulo(s, MARGEN + 0.85, y + 0.7, 0.95, color, str(i + 1), tam=28)
        texto(s, MARGEN + 1.7, y, W - 2 * MARGEN - 2.0, 1.4, q, tam=26, fuente=F_TIT, ancla=MSO_ANCHOR.MIDDLE)
    return ("Ignacio", 20,
            "Con esas perillas queremos responder tres preguntas: si el backfilling ayuda a los trabajos chicos a "
            "costa de los grandes, si eso cambia con W, y cuánto cuestan los reintentos.",
            "Facundo les cuenta de dónde salen los datos.")


def d_datos(s, D):
    titulo(s, "Datos reales: Philly Traces (Microsoft)",
           f"{num(D['n_reg'], 0)} trabajos de un clúster real, agosto a diciembre de 2017")
    cols = [
        (f"{num(D['p_k1'], 0)}%", AZUL, f"pide 1 sola GPU (el resto, hasta {D['k_max']})"),
        (f"{num(D['top1'], 0)}%", NARANJA, "del tiempo de GPU lo consume el 1% de los trabajos"),
        (f"{num(D['falla1'], 0)}% → {num(D['falla4'], 0)}%", VIOLETA,
         "falla al menos una vez: trabajos de 1 GPU contra los de más de 8"),
    ]
    ancho = (W - 2 * MARGEN - 2 * 0.45) / 3
    for i, (v, color, desc) in enumerate(cols):
        x = MARGEN + i * (ancho + 0.45)
        texto(s, x, 1.75, ancho, 0.95, v, tam=48, negrita=True, fuente=F_TIT, color=color, alinear=PP_ALIGN.CENTER)
        texto(s, x + 0.15, 2.7, ancho - 0.3, 0.75, desc, tam=16, alinear=PP_ALIGN.CENTER)
        lado_w = 10 * 0.21 + 9 * 0.055
        if i < 2:
            waffle(s, x + (ancho - lado_w) / 2, 3.75, D["p_k1"] if i == 0 else D["top1"], color,
                   HIELO)
        else:
            # Dos barras: proporción de trabajos que falla al menos una vez
            base, alto_max = 6.25, 2.5
            for j, (pct, et) in enumerate([(D["falla1"], "1 GPU"), (D["falla4"], "más de 8")]):
                bx = x + ancho / 2 - 1.15 + j * 1.3
                alto = alto_max * pct / 100
                forma(s, MSO_SHAPE.RECTANGLE, bx, base - alto, 1.0, alto, color if j else HIELO)
                texto(s, bx - 0.2, base - alto - 0.42, 1.4, 0.35, f"{num(pct, 0)}%", tam=16, negrita=True,
                      alinear=PP_ALIGN.CENTER)
                texto(s, bx - 0.2, base + 0.08, 1.4, 0.3, et, tam=13, color=GRIS, alinear=PP_ALIGN.CENTER)
    return ("Facundo", 70,
            f"Gracias. Usamos Philly Traces, un registro público de Microsoft Research con {num(D['n_reg'], 0)} "
            f"trabajos enviados a un clúster real durante cuatro meses y medio de 2017. Después de limpiar los "
            f"registros incompletos nos quedaron {num(D['n_limpio'], 0)}. Hay tres cosas que nos llamaron la "
            f"atención. Primero, casi 9 de cada 10 trabajos piden una sola GPU, aunque hay algunos que piden hasta "
            f"{D['k_max']}. Segundo, la carga está muy concentrada: el 1% de los trabajos más pesados consume más "
            f"de la mitad del tiempo de GPU: unos pocos trabajos gigantes dominan la carga. Y tercero, las fallas: un trabajo de una GPU falla al menos una vez "
            f"en el {num(D['falla1'], 0)}% de los casos, pero uno de más de 8 GPUs falla en el "
            f"{num(D['falla4'], 0)}%. Los trabajos grandes fallan mucho más.", None)


def d_fdp(s, D):
    titulo(s, "De los datos al modelo", "Real (azul) contra simulado (naranja)")
    datos = [("IA", "Intervalo entre arribos"), ("K", "GPUs por trabajo"),
             ("DUR", "Duración de cada intento"), ("NF", "Fallas por trabajo")]
    for i, (sig, nom) in enumerate(datos):
        y = 1.85 + i * 0.88
        circulo(s, MARGEN + 0.38, y + 0.36, 0.72, NAVY, sig, tam=16 if len(sig) < 3 else 14)
        texto(s, MARGEN + 0.95, y + 0.1, 3.0, 0.55, nom, tam=17, ancla=MSO_ANCHOR.MIDDLE)
    caja(s, MARGEN, 5.55, 3.85, 1.3, NARANJA_SUAVE, nombre="Criterio")
    texto(s, MARGEN + 0.25, 5.6, 3.4, 1.2,
          [[("Forma", {"negrita": True, "color": NARANJA}), (" (KS) ", {}),
            ("y media", {"negrita": True, "color": NARANJA}), (" dentro de ±10%", {})],
           [("si ninguna cumple: los datos tal cual", {"tam": 14, "color": GRIS})]],
          tam=16, ancla=MSO_ANCHOR.MIDDLE, espacio=2)
    imagen(s, "Graficos/comparacion_dur.jpg", 4.75, 1.65, 8.0, 5.3, nombre="Duración real vs simulada")
    return ("Facundo", 75,
            "De estos datos salen cuatro variables: el intervalo entre arribos, las GPUs que pide cada trabajo, la "
            "duración de cada intento y la cantidad de fallas por trabajo. Para las continuas usamos Fitter, que "
            "prueba catorce distribuciones. Pero con colas tan pesadas, la distribución que mejor copiaba la forma "
            "podía errar la media hasta en un 60%, y la media es lo que define cuánta carga recibe el clúster. Por "
            "eso pedimos dos condiciones: buena forma, medida con Kolmogorov-Smirnov, y la media dentro de un 10%. "
            "Si ninguna cumplía, usamos los datos tal cual, con su distribución empírica: así quedaron el intervalo "
            "entre arribos y tres de los ocho grupos de duración. Acá ven los histogramas "
            "reales en azul contra los simulados en naranja. Un detalle que nos marcó el profesor: la falla no la "
            "modelamos como un sí o no con probabilidad fija, sino con la cantidad de intentos fallidos de cada "
            "trabajo, que sí es un dato del dataset.",
            "Javier sigue con el modelo.")


def d_modelo(s, D):
    titulo(s, "Cómo simulamos", "Evento a Evento: cada evento actualiza el estado")
    cx, cy = 3.95, 4.55
    circulo(s, cx, cy, 2.3, NAVY, "Estado\nGL(m) · NQ", tam=26, nombre="Estado")
    texto(s, cx + 1.3, cy - 0.45, 2.6, 0.9, ["GL(m): GPUs libres por máquina", "NQ: trabajos en cola"],
          tam=13, color=GRIS, espacio=2)
    eventos = [(cx, 2.3, "Llegada", "TPLL"), (1.45, 6.15, "Fin de intento", "TPS(j)"),
               (6.45, 6.15, "Vence W", "TPW")]
    for ex, ey, nom, tef in eventos:
        circulo(s, ex, ey, 1.45, BLANCO, f"{nom}\n{tef}", tam=17, color=NAVY, borde=AZUL, nombre=f"Evento {nom}")
        dx, dy = cx - ex, cy - ey
        dist = (dx ** 2 + dy ** 2) ** 0.5
        ux, uy = dx / dist, dy / dist
        flecha(s, ex + ux * 0.78, ey + uy * 0.78, cx - ux * 1.2, cy - uy * 1.2, color=AZUL, grosor=3)
    datos = [("10 años", "simulados en cada corrida"),
             (f"{num(D['trabajos_corrida'] / 1e6, 1)} M", "de trabajos por corrida"),
             (f"{D['pruebas']}", "pruebas automáticas del código")]
    for i, (v, l) in enumerate(datos):
        y = 1.85 + i * 1.65
        caja(s, 8.35, y, 4.35, 1.4, CELESTE, nombre=f"Dato {i + 1}")
        texto(s, 8.65, y, 3.9, 1.4, [[(v, {"tam": 36, "negrita": True, "fuente": F_TIT, "color": NAVY})],
                                     [(l, {"tam": 16})]], ancla=MSO_ANCHOR.MIDDLE, espacio=0)
    return ("Javier", 60,
            f"El modelo es Evento a Evento y tiene tres eventos: la llegada de un trabajo, el fin de un intento y lo "
            f"que llamamos Vence W, el momento en que el primero de la cola cumple su espera máxima y puede "
            f"repartirse. Para describir el sistema en cualquier instante alcanzan dos variables de estado: las GPUs "
            f"libres en cada máquina y la cantidad de trabajos en cola. Lo demás, como cuántas GPUs pide un trabajo "
            f"o cuántos reintentos lleva, son atributos de cada trabajo. Usamos números aleatorios comunes: con la "
            f"misma semilla, todos los escenarios reciben la misma secuencia de trabajos, así la comparación es "
            f"justa. Simulamos diez años, que son unos "
            f"{num(D['trabajos_corrida'] / 1e6, 1)} millones de trabajos por corrida, y verificamos el código con "
            f"{D['pruebas']} pruebas automáticas, incluidos casos chicos que calculamos a mano.", None)


def d_escenarios(s, D):
    titulo(s, "Diez escenarios, una perilla por vez",
           f"Base: {D['M0']} máquinas · FIFO · W = 30 min · R = 3")
    colores = {"base": NAVY, "W": NARANJA, "POL": AZUL, "M": VERDE, "R": VIOLETA}
    esc = [("1", "Base", "", "base"), ("2", "Nunca repartir", "W = nunca", "W"),
           ("3", "Repartir enseguida", "W = 0", "W"), ("4", "Espera larga", "W = 240", "W"),
           ("5", "Backfilling", "BF", "POL"), ("6", "Backfilling", "BF · W = 0", "POL"),
           ("7", "Clúster reducido", "M − 20%", "M"), ("8", "Clúster ampliado", "M + 20%", "M"),
           ("9", "Sin reintentos", "R = 0", "R"), ("10", "Backfilling", "BF · W = nunca", "POL")]
    aw = (W - 2 * MARGEN - 4 * 0.25) / 5
    for i, (k, nom, cambio, perilla) in enumerate(esc):
        f, c = divmod(i, 5)
        x, y = MARGEN + c * (aw + 0.25), 1.8 + f * 2.25
        color = colores[perilla]
        caja(s, x, y, aw, 2.0, GRIS_CLARO, nombre=f"Escenario {k}")
        circulo(s, x + 0.5, y + 0.5, 0.65, color, k, tam=18)
        texto(s, x + 0.25, y + 0.95, aw - 0.4, 0.4, nom, tam=16, negrita=True)
        texto(s, x + 0.25, y + 1.38, aw - 0.4, 0.45, cambio or "caso de referencia", tam=16,
              color=color if cambio else GRIS, negrita=bool(cambio))
    for j, (p, nom) in enumerate([("W", "W: espera"), ("POL", "POL: política"), ("M", "M: máquinas"),
                                   ("R", "R: reintentos")]):
        x = MARGEN + j * 2.15
        forma(s, MSO_SHAPE.OVAL, x, 6.47, 0.24, 0.24, colores[p])
        texto(s, x + 0.33, 6.42, 1.8, 0.35, nom, tam=14, color=GRIS)
    texto(s, 9.3, 6.42, 3.43, 0.35, "10 réplicas × 10 años (50 en 1 y 3)", tam=14, color=GRIS,
          alinear=PP_ALIGN.RIGHT)
    return ("Javier", 45,
            f"Armamos diez escenarios. Todos parten del caso base: {D['M0']} máquinas, FIFO estricto, W de 30 "
            f"minutos y tres reintentos. Cada escenario mueve una perilla, y el color indica cuál: los naranjas solo "
            f"cambian W, los azules prueban el backfilling, los verdes el tamaño del clúster y el violeta los "
            f"reintentos. Cada uno se "
            f"corrió diez veces con semillas distintas, y los escenarios 1 y 3, cincuenta veces, por lo que les "
            f"muestro ahora.", None)


def d_colapso(s, D):
    base = D["tod"].loc[1]
    titulo(s, "El clúster puede colapsar")
    texto(s, MARGEN, 1.45, 4.4, 1.2, f"{num(base['pct_colapsadas'], 0)}%", tam=72, negrita=True, fuente=F_TIT,
          color=NARANJA)
    texto(s, MARGEN, 2.65, 4.5, 0.8,
          ["de las réplicas del caso base colapsó",
           [(f"{int(base['colapsadas'])} de {int(base['replicas'])}", {"color": GRIS, "tam": 16})]], tam=18)
    # Círculo vicioso: 4 pasos en rombo
    pasos = [(2.6, 4.05, "Se reparte"), (3.85, 5.05, "Tarda más"), (2.6, 6.05, "Crece la cola"),
             (1.35, 5.05, "Vence W")]
    for px, py, t in pasos:
        pastilla(s, px - 0.82, py - 0.27, 1.64, 0.54, NARANJA_SUAVE, t, tam=15, color=NARANJA)
    flechas = [((3.2, 4.33), (3.75, 4.77)), ((3.75, 5.33), (3.2, 5.77)), ((2.0, 5.77), (1.45, 5.33)),
               ((1.45, 4.77), (2.0, 4.33))]
    for (x1, y1), (x2, y2) in flechas:
        flecha(s, x1, y1, x2, y2, color=NARANJA, grosor=2.5)
    imagen(s, "Graficos/cola_anual.jpg", 5.3, 1.4, 7.45, 5.6, nombre="Cola por año (escenario base)",
           recorte=(0, 0.085, 0.637, 0.07))
    return ("Javier", 45,
            f"El hallazgo más importante fue inesperado. En el caso base colapsó el "
            f"{num(base['pct_colapsadas'], 0)}% de las réplicas: el clúster anduvo bien durante años y, de golpe, la "
            f"cola empezó a crecer sin freno. En el gráfico, cada línea naranja es una réplica que colapsó. ¿Por qué "
            f"pasa? Es un círculo vicioso: un trabajo repartido tarda más, eso agranda la cola, el primero cumple W "
            f"más seguido y se reparte otra vez. En colapso el clúster está ocupado al "
            f"{num(D['col'].loc[1, 'PUG'], 0)}%, pero solo el {num(D['col'].loc[1, 'PUG_util'], 0)}% es trabajo "
            f"útil: el resto se pierde en la penalización por repartir. Con W igual a cero pasó lo mismo.",
            "Alan les cuenta cómo se evita.")


def d_backfilling(s, D):
    est, tod = D["est"], D["tod"]
    titulo(s, "Backfilling: los chicos dejan de esperar", "Espera promedio por clase, sin reparto (minutos)")
    clases = ["1 GPU", "2 a 4", "5 a 8", "más de 8"]
    grafico_barras(s, MARGEN, 1.7, 7.7, 5.2, clases,
                   [("FIFO estricto", [est.loc[2, f"PEC_{c}"] for c in range(1, 5)], HIELO),
                    ("Backfilling", [est.loc[10, f"PEC_{c}"] for c in range(1, 5)], AZUL)])
    colapsos_bf = sum(int(tod.loc[e, "colapsadas"]) for e in (5, 6, 10))
    replicas_bf = sum(int(tod.loc[e, "replicas"]) for e in (5, 6, 10))
    tarjetas = [(f"{num(est.loc[2, 'PEC_1'], 1)} → {num(est.loc[10, 'PEC_1'], 0)}", "min de espera, trabajos de 1 GPU",
                 AZUL, CELESTE),
                (f"{num(est.loc[2, 'PEC_4'], 1)} → {num(est.loc[10, 'PEC_4'], 1)}",
                 "min, más de 8 GPUs: diferencia no significativa", GRIS, GRIS_CLARO),
                (f"{colapsos_bf} de {replicas_bf}", "réplicas colapsadas con backfilling", NAVY, CELESTE)]
    for i, (v, l, color, tinte) in enumerate(tarjetas):
        y = 1.8 + i * 1.72
        caja(s, 8.65, y, 4.08, 1.5, tinte, nombre=f"Hallazgo {i + 1}")
        texto(s, 8.95, y, 3.6, 1.5, [[(v, {"tam": 32, "negrita": True, "fuente": F_TIT, "color": color})],
                                     [(l, {"tam": 15})]], ancla=MSO_ANCHOR.MIDDLE, espacio=0)
    return ("Alan", 60,
            f"Gracias. La primera pregunta era sobre el backfilling. El gráfico compara FIFO estricto con "
            f"backfilling, los dos sin reparto. Para los trabajos de una GPU, la espera promedio baja de "
            f"{num(est.loc[2, 'PEC_1'], 1)} minutos a prácticamente cero. Para los de más de 8 GPUs sube un poco, "
            f"de {num(est.loc[2, 'PEC_4'], 1)} a {num(est.loc[10, 'PEC_4'], 1)} minutos, pero esa diferencia no es "
            f"estadísticamente significativa. Y hay algo más: con backfilling ninguna réplica colapsó, con ningún "
            f"valor de W, porque la cola se mantiene corta y casi nunca hace falta repartir. Sobre la segunda "
            f"pregunta: el efecto depende de W. Sin reparto la diferencia entre chicos y grandes es máxima; con W "
            f"igual a cero casi desaparece.", None)


def d_reintentos(s, D):
    est = D["est"]
    titulo(s, "Reintentar salva trabajos, pero gasta capacidad", "Caso base (R = 3) contra sin reintentos (R = 0), en %")
    grafico_barras(s, MARGEN, 1.7, 7.7, 5.2, ["Trabajos abandonados", "Capacidad gastada en fallas"],
                   [("R = 3", [est.loc[1, "PTA"], est.loc[1, "PGF_capacidad"]], VIOLETA),
                    ("R = 0", [est.loc[9, "PTA"], est.loc[9, "PGF_capacidad"]], NARANJA)])
    d_pta = est.loc[9, "PTA"] - est.loc[1, "PTA"]
    d_cap = est.loc[1, "PGF_capacidad"] - est.loc[9, "PGF_capacidad"]
    for i, (v, l, color, tinte) in enumerate([
            (f"{num(d_pta, 0)} de 100", "trabajos se salvan gracias a los reintentos", VIOLETA, GRIS_CLARO),
            (f"+{num(d_cap, 0)} puntos", "de capacidad se van en intentos que fallan", NARANJA, NARANJA_SUAVE)]):
        y = 2.05 + i * 2.2
        caja(s, 8.65, y, 4.08, 1.85, tinte, nombre=f"Costo {i + 1}")
        texto(s, 8.95, y, 3.6, 1.85, [[(v, {"tam": 36, "negrita": True, "fuente": F_TIT, "color": color})],
                                      [(l, {"tam": 16})]], ancla=MSO_ANCHOR.MIDDLE, espacio=2)
    return ("Alan", 50,
            f"La tercera pregunta: los reintentos. Con tres reintentos se abandona el {num(est.loc[1, 'PTA'], 1)}% de "
            f"los trabajos; sin reintentos, el {num(est.loc[9, 'PTA'], 1)}%. O sea, reintentar salva unos "
            f"{num(d_pta, 0)} de cada 100 trabajos. Pero tiene un costo: con tres reintentos, el "
            f"{num(est.loc[1, 'PGF_capacidad'], 1)}% de la capacidad del clúster se gasta en intentos que terminan "
            f"fallando, contra el {num(est.loc[9, 'PGF_capacidad'], 1)}% sin reintentos. Además, los reintentos "
            f"agregan carga: sin ellos, la carga del clúster baja de {num(D['rho_R3'], 2)} a "
            f"{num(D['rho_R0'], 2)}. Es un intercambio, y "
            f"depende de qué le importe más a quien opera el clúster.", None)


def d_cierre(s, D):
    est, tod = D["est"], D["tod"]
    fondo(s, NAVY)
    titulo(s, "Lo que nos llevamos", oscuro=True)
    ideas = ["Repartir con FIFO estricto abre la puerta al colapso",
             "El backfilling evita el colapso y deja a los chicos sin espera",
             "Los reintentos cambian abandonos por capacidad perdida"]
    for i, t in enumerate(ideas):
        y = 1.65 + i * 1.0
        circulo(s, MARGEN + 0.4, y + 0.38, 0.75, NARANJA, str(i + 1), tam=22)
        texto(s, MARGEN + 1.1, y, 11, 0.76, t, tam=24, color=BLANCO, ancla=MSO_ANCHOR.MIDDLE)
    caja(s, MARGEN, 4.85, 7.9, 1.85, NAVY_2, nombre="Mejor comportamiento")
    e10 = est.loc[10]
    texto(s, MARGEN + 0.35, 4.85, 7.3, 1.85,
          [[("Lo que mejor se comportó en la simulación", {"tam": 15, "color": HIELO})],
           [("Backfilling sin reparto", {"tam": 26, "negrita": True, "fuente": F_TIT, "color": BLANCO})],
           [(f"{int(tod.loc[10, 'colapsadas'])} de {int(tod.loc[10, 'replicas'])} colapsos · "
             f"espera menor a {num(e10['PEC_4'] + 0.05, 0)} min · {num(e10['PUG'], 1)}% de uso",
             {"tam": 17, "color": BLANCO})]], ancla=MSO_ANCHOR.MIDDLE, espacio=2)
    texto(s, 8.9, 4.85, 3.83, 1.85, [[("¡Gracias!", {"tam": 22, "color": HIELO})],
                                     [("¿Preguntas?", {"tam": 40, "negrita": True, "fuente": F_TIT,
                                                       "color": BLANCO})]],
          alinear=PP_ALIGN.RIGHT, ancla=MSO_ANCHOR.MIDDLE, espacio=0)
    return ("Alan", 45,
            f"Para cerrar, tres ideas. Lo que más pesa no es la política de cola sino permitir repartir con FIFO "
            f"estricto, porque eso abre la puerta al colapso. El backfilling protege contra ese colapso y deja la "
            f"espera de los trabajos chicos en cero. Y los reintentos son un intercambio entre trabajos abandonados "
            f"y capacidad perdida. De todo lo que simulamos, la combinación que mejor se comportó fue backfilling "
            f"sin reparto: ninguna réplica colapsó y la espera fue de menos de "
            f"{num(e10['PEC_4'] + 0.05, 0)} minutos. La principal limitación es que el 15% de penalización por "
            f"repartir es un supuesto nuestro, no un dato. Muchas gracias, quedamos abiertos a preguntas.", None)


DIAPOSITIVAS = [
    ("Portada", d_portada), ("El problema", d_problema), ("Cuatro perillas", d_perillas),
    ("Tres preguntas", d_preguntas), ("Datos reales", d_datos), ("De los datos al modelo", d_fdp),
    ("Cómo simulamos", d_modelo), ("Diez escenarios", d_escenarios), ("El colapso", d_colapso),
    ("Backfilling", d_backfilling), ("Reintentos", d_reintentos), ("Cierre", d_cierre),
]


# =============================================================================
# Guion
# =============================================================================
def mmss(seg):
    return f"{int(seg // 60)}:{int(round(seg % 60)):02d}"


def palabras(t):
    return len(t.split())


def escribir_guion(filas):
    total = sum(f["seg"] for f in filas)
    total_pal = sum(f["pal"] for f in filas)
    L = ["# Guion de la presentación oral (10 minutos)", "",
         "Generado por `EXTRAS/scripts/armar_presentacion.py` junto con `ENTREGA/Presentacion TP Final.pptx`. "
         "El mismo texto está en las notas del orador de cada diapositiva. Si cambian el guion, cámbienlo en el "
         "script y vuelvan a correrlo, así las notas y este archivo no se desincronizan.", "",
         f"Los tiempos suponen un ritmo de {PALABRAS_POR_MINUTO} palabras por minuto, que es hablar tranquilo. "
         "Es un guion aproximado: no hace falta leerlo, sirve para saber qué decir y cuánto dura cada parte.", "",
         "## Reparto", "", "| Orador | Diapositivas | Tiempo objetivo | Palabras | Tiempo a 130 palabras/min |",
         "|---|---|---|---|---|"]
    for corto, largo in ORADORES.items():
        mias = [f for f in filas if f["orador"] == corto]
        seg = sum(f["seg"] for f in mias)
        pal = sum(f["pal"] for f in mias)
        L.append(f"| {largo} | {', '.join(str(f['n']) for f in mias)} | {mmss(seg)} | {pal} | "
                 f"{mmss(60 * pal / PALABRAS_POR_MINUTO)} |")
    L += [f"| **Total** | 1 a {len(filas)} | **{mmss(total)}** | {total_pal} | "
          f"{mmss(60 * total_pal / PALABRAS_POR_MINUTO)} |", "",
          "El texto leído dura un poco menos que el objetivo: la diferencia queda para pausas, cambios de "
          "diapositiva y señalar los gráficos.", "",
          "Consejos: ensayen con cronómetro; el pase al compañero siguiente es la última frase de cada bloque; "
          "si van largos, recorten en las diapositivas 6 y 10, que son las que más texto tienen.", ""]
    inicio = 0
    for corto, largo in ORADORES.items():
        mias = [f for f in filas if f["orador"] == corto]
        seg = sum(f["seg"] for f in mias)
        L += [f"## {largo} ({mmss(inicio)} a {mmss(inicio + seg)})", ""]
        for f in mias:
            L += [f"### Diapositiva {f['n']}: {f['titulo']} ({mmss(f['seg'])})", "", f["guion"], ""]
            if f["pase"]:
                L += [f"**Pase:** {f['pase']}", ""]
        inicio += seg
    SALIDA_GUION.write_text("\n".join(L), encoding="utf-8")


# =============================================================================
def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    D = cargar()
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(W), Inches(H)
    vacio = prs.slide_layouts[6]
    filas = []
    for n, (nombre, dibujar) in enumerate(DIAPOSITIVAS, start=1):
        s = prs.slides.add_slide(vacio)
        orador, seg, guion, pase = dibujar(s, D)
        if n > 1:
            numero(s, n, oscuro=dibujar is d_cierre)
        completo = guion + (f" {pase}" if pase else "")
        s.notes_slide.notes_text_frame.text = f"[{ORADORES[orador]} · {mmss(seg)}]\n\n{completo}"
        filas.append(dict(n=n, titulo=nombre, orador=orador, seg=seg, guion=guion, pase=pase,
                          pal=palabras(completo)))
    prs.save(str(SALIDA))
    escribir_guion(filas)
    total = sum(f["seg"] for f in filas)
    print(f"Guardado: {SALIDA} ({len(filas)} diapositivas, {mmss(total)} objetivo)")
    print(f"Guardado: {SALIDA_GUION}")
    for corto in ORADORES:
        pal = sum(f["pal"] for f in filas if f["orador"] == corto)
        print(f"  {corto:<8} {pal:>4} palabras ~ {mmss(60 * pal / PALABRAS_POR_MINUTO)}")


if __name__ == "__main__":
    main()
