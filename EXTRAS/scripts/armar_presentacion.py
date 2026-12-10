"""
Genera la presentación oral del TP (10 minutos) con python-pptx.

Salida: ENTREGA/Presentacion TP Final.pptx
Los números salen de results/tables/resultados_escenarios.csv y results/fdp_params.json; las figuras,
de Graficos/ y Diagrama/ (generadas por colab.py, resultados.py y Diagrama/diagrama.py).
Cada diapositiva tiene notas del orador con el guion.

Uso:  python EXTRAS/scripts/armar_presentacion.py
"""

import json
import sys
from pathlib import Path

import pandas as pd
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

RAIZ = Path(__file__).resolve().parents[2] / "ENTREGA"   # resultados y figuras
SALIDA = RAIZ / "Presentacion TP Final.pptx"

# Paleta (la misma de los gráficos del paper)
NAVY = RGBColor(0x0E, 0x3D, 0x7E)
AZUL = RGBColor(0x25, 0x7D, 0xE0)
CELESTE = RGBColor(0xEA, 0xF3, 0xFD)
NARANJA = RGBColor(0xF4, 0x72, 0x30)
NARANJA_SUAVE = RGBColor(0xFF, 0xF4, 0xEC)
TEXTO = RGBColor(0x19, 0x19, 0x19)
GRIS = RGBColor(0x5A, 0x5A, 0x5A)
BLANCO = RGBColor(0xFF, 0xFF, 0xFF)
HIELO = RGBColor(0xC9, 0xDD, 0xF7)
F_TIT, F_CUERPO = "Cambria", "Calibri"

W, H = 13.333, 7.5
MARGEN = 0.6


# =============================================================================
# Datos (nada se copia a mano)
# =============================================================================
def cargar():
    r = pd.read_csv(RAIZ / "results" / "tables" / "resultados_escenarios.csv")
    est = r[(r["regimen"] == "estable") & (r["n"] > 0)].set_index("escenario")
    tod = r[r["regimen"] == "todas"].set_index("escenario")
    col = r[(r["regimen"] == "colapsada") & (r["n"] > 0)].set_index("escenario")
    params = json.loads((RAIZ / "results" / "fdp_params.json").read_text(encoding="utf-8"))
    return est, tod, col, params


def num(x, d=1):
    s = f"{x:,.{d}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


# =============================================================================
# Ayudas de dibujo
# =============================================================================
def fondo(slide, color):
    f = slide.background.fill
    f.solid()
    f.fore_color.rgb = color


def texto(slide, x, y, w, h, contenido, tam=16, color=TEXTO, negrita=False, fuente=F_CUERPO,
          alinear=PP_ALIGN.LEFT, ancla=MSO_ANCHOR.TOP, italica=False, nombre=None, espacio=6):
    """contenido: str o lista de párrafos; cada párrafo es str o lista de (texto, {opciones})."""
    caja = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if nombre:
        caja.name = nombre
    tf = caja.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = ancla
    parrafos = contenido if isinstance(contenido, list) else [contenido]
    for i, par in enumerate(parrafos):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = alinear
        p.space_after = Pt(espacio)
        trozos = par if isinstance(par, list) else [(par, {})]
        for t, op in trozos:
            r = p.add_run()
            r.text = t
            f = r.font
            f.name = op.get("fuente", fuente)
            f.size = Pt(op.get("tam", tam))
            f.bold = op.get("negrita", negrita)
            f.italic = op.get("italica", italica)
            f.color.rgb = op.get("color", color)
    return caja


def caja(slide, x, y, w, h, relleno, borde=None, redondeada=True, nombre=None):
    forma = MSO_SHAPE.ROUNDED_RECTANGLE if redondeada else MSO_SHAPE.RECTANGLE
    s = slide.shapes.add_shape(forma, Inches(x), Inches(y), Inches(w), Inches(h))
    if redondeada:
        s.adjustments[0] = 0.08
    s.fill.solid()
    s.fill.fore_color.rgb = relleno
    if borde is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = borde
        s.line.width = Pt(1.25)
    s.shadow.inherit = False
    if nombre:
        s.name = nombre
    return s


def circulo(slide, x, y, d, relleno, etiqueta, tam=18, color=BLANCO):
    s = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    s.fill.solid()
    s.fill.fore_color.rgb = relleno
    s.line.fill.background()
    s.shadow.inherit = False
    tf = s.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = etiqueta
    r.font.name = F_TIT
    r.font.size = Pt(tam)
    r.font.bold = True
    r.font.color.rgb = color
    return s


def imagen(slide, ruta, x, y, w=None, h=None, nombre=None):
    """Inserta la imagen ajustada a la caja (x, y, w, h) sin deformarla y centrada en ella."""
    ancho, alto = Image.open(RAIZ / ruta).size
    rel = ancho / alto
    if w and h:
        if w / h > rel:
            w2, h2 = h * rel, h
        else:
            w2, h2 = w, w / rel
        x, y, w, h = x + (w - w2) / 2, y + (h - h2) / 2, w2, h2
    elif w:
        h = w / rel
    else:
        w = h * rel
    pic = slide.shapes.add_picture(str(RAIZ / ruta), Inches(x), Inches(y), Inches(w), Inches(h))
    if nombre:
        pic.name = nombre
    return pic


def titulo(slide, t, sub=None):
    texto(slide, MARGEN, 0.45, W - 2 * MARGEN, 0.8, t, tam=34, negrita=True, fuente=F_TIT, color=NAVY,
          nombre="Título")
    if sub:
        texto(slide, MARGEN, 1.2, W - 2 * MARGEN, 0.45, sub, tam=16, color=GRIS, nombre="Subtítulo")


def pie(slide, n, oscuro=False):
    texto(slide, W - MARGEN - 3, H - 0.45, 3, 0.3, f"{n}", tam=11, color=HIELO if oscuro else GRIS,
          alinear=PP_ALIGN.RIGHT, nombre="Número")
    texto(slide, MARGEN, H - 0.45, 8, 0.3, "Clúster de GPUs compartido · Simulación 2026 · UTN FRBA", tam=11,
          color=HIELO if oscuro else GRIS, nombre="Pie")


def notas(slide, t):
    slide.notes_slide.notes_text_frame.text = t


# =============================================================================
# Diapositivas
# =============================================================================
def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    est, tod, col, params = cargar()
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(W), Inches(H)
    vacio = prs.slide_layouts[6]
    GT = params["cluster"]["GT"]
    M0 = params["cluster"]["M0"]
    m2, m8 = params["cluster"]["maquinas_por_tipo"]["2"], params["cluster"]["maquinas_por_tipo"]["8"]
    p_k1 = params["K"]["probs"][params["K"]["valores"].index(1)]
    rho = params["carga_ofrecida"]["rho_R3_fdp"]
    n = 0

    # ---- 1. Portada ----
    s = prs.slides.add_slide(vacio); n += 1
    fondo(s, NAVY)
    for i, (dx, dy) in enumerate([(9.4, 1.2), (10.5, 1.2), (11.6, 1.2), (9.4, 2.3), (10.5, 2.3), (11.6, 2.3)]):
        caja(s, dx, dy, 0.85, 0.85, AZUL if i not in (1, 5) else NARANJA, nombre=f"GPU {i + 1}")
    texto(s, MARGEN + 0.2, 2.2, 8.4, 2.2,
          ["Clúster de GPUs compartido",
           [("Simulación de colas con localidad, reparto de trabajos y reintentos", {"tam": 22, "negrita": False,
                                                                                     "fuente": F_CUERPO,
                                                                                     "color": HIELO})]],
          tam=44, negrita=True, fuente=F_TIT, color=BLANCO, nombre="Título")
    texto(s, MARGEN + 0.2, 4.9, 11, 1.2,
          ["Ignacio Castro Planas · Facundo Diez Forradellas · Javier Ignacio De Vergilio · Alan Lionel Figueredo Aguiar",
           "Simulación · UTN Facultad Regional Buenos Aires · 2026"], tam=16, color=HIELO, nombre="Autores")
    notas(s, "Presentación del grupo y del tema. Simulamos un clúster de GPUs compartido por varios equipos de "
             "inteligencia artificial, con datos reales de Microsoft (Philly Traces), para decidir cómo conviene "
             "configurar su scheduler.")

    # ---- 2. El problema ----
    s = prs.slides.add_slide(vacio); n += 1
    titulo(s, "Cada trabajo necesita todas sus GPUs a la vez",
           "El scheduler decide dónde y cuándo arranca cada trabajo de entrenamiento")
    stats = [(f"{M0}", f"máquinas: {m2} de 2 GPUs y {m8} de 8 GPUs"),
             (f"{num(GT, 0)}", "GPUs en total"),
             (f"{num(100 * p_k1, 1)}%", "de los trabajos pide 1 sola GPU; el resto, de 2 a 128")]
    for i, (v, l) in enumerate(stats):
        y = 1.95 + i * 1.6
        caja(s, MARGEN, y, 5.2, 1.35, CELESTE, nombre=f"Dato {i + 1}")
        texto(s, MARGEN + 0.3, y + 0.15, 1.9, 1.05, v, tam=36, negrita=True, fuente=F_TIT, color=NAVY,
              ancla=MSO_ANCHOR.MIDDLE)
        texto(s, MARGEN + 2.3, y + 0.15, 2.75, 1.05, l, tam=15, color=TEXTO, ancla=MSO_ANCHOR.MIDDLE)
    texto(s, 6.5, 1.95, 6.2, 0.4, "Las cuatro decisiones del operador (variables de control)", tam=18,
          negrita=True, color=NAVY)
    decisiones = [("M", "Cantidad de máquinas", "0,8·M0, M0 o 1,2·M0"),
                  ("POL", "Política de cola", "FIFO estricto o FIFO con backfilling (categórica)"),
                  ("W", "Espera antes de repartir", "Si el primero espera W, arranca en GPUs sueltas: "
                                                    "+15% de duración por máquina adicional"),
                  ("R", "Reintentos máximos", "Si un intento falla, vuelve al final de la cola")]
    for i, (sig, nom, desc) in enumerate(decisiones):
        y = 2.55 + i * 1.12
        circulo(s, 6.5, y, 0.8, NARANJA if sig == "W" else NAVY, sig, tam=16 if len(sig) > 1 else 20)
        texto(s, 7.5, y - 0.02, 5.2, 0.95,
              [[(nom, {"negrita": True, "tam": 16, "color": TEXTO})], [(desc, {"tam": 14, "color": GRIS})]],
              espacio=2)
    pie(s, n)
    notas(s, "El clúster tiene 552 máquinas de dos tipos. Un trabajo pide K GPUs y solo arranca si consigue las K "
             "a la vez. El scheduler intenta ubicarlo en la menor cantidad de máquinas. Como las GPUs libres quedan "
             "fragmentadas, el operador tiene cuatro perillas: cuántas máquinas comprar, la política de cola, "
             "cuánto esperar antes de repartir un trabajo en GPUs sueltas (que lo hace más lento) y cuántos "
             "reintentos permitir cuando un intento falla.")

    # ---- 3. Datos y FDP ----
    s = prs.slides.add_slide(vacio); n += 1
    titulo(s, "Datos reales: Philly Traces (Microsoft Research)",
           "117.325 trabajos enviados entre agosto y diciembre de 2017")
    items = [("IA", "Intervalo entre arribos", "media 1,099 min; 8,7% son envíos simultáneos"),
             ("K", "GPUs pedidas", "distribución empírica (1 a 128)"),
             ("DUR", "Duración del intento", "por clase y resultado: 8 grupos con colas muy pesadas"),
             ("NF", "Intentos fallidos por trabajo", "empírica por clase (reemplaza a PF(K))")]
    for i, (sig, nom, desc) in enumerate(items):
        y = 1.95 + i * 1.05
        circulo(s, MARGEN, y, 0.75, NAVY, sig, tam=13 if len(sig) > 2 else 16)
        texto(s, MARGEN + 0.95, y - 0.02, 4.6, 0.95,
              [[(nom, {"negrita": True, "tam": 16})], [(desc, {"tam": 14, "color": GRIS})]], espacio=2)
    caja(s, MARGEN, 6.2, 5.6, 0.75, NARANJA_SUAVE, nombre="Criterio")
    texto(s, MARGEN + 0.2, 6.25, 5.3, 0.65,
          [[("Criterio de ajuste (Fitter): ", {"negrita": True}),
            ("mejor forma (KS) y media dentro de ±10%; si ninguna cumple, empírica", {})]],
          tam=14, ancla=MSO_ANCHOR.MIDDLE)
    imagen(s, "Graficos/comparacion_dur.png", 6.5, 1.85, w=6.25, h=5.15, nombre="Comparación DUR")
    pie(s, n)
    notas(s, "Usamos las trazas públicas de Microsoft. Después de depurar quedaron 111.561 trabajos. Las duraciones "
             "tienen colas muy pesadas: el 1% de los trabajos consume más de la mitad de los GPU-minutos. Por eso "
             "no alcanzaba con el mejor ajuste por forma: también exigimos que la FDP reproduzca la media, porque "
             "la media define la carga del clúster. Siguiendo la devolución del profesor, la falla ya no es un "
             "booleano: el dato es NF, la cantidad de intentos fallidos de cada trabajo. A la derecha, los "
             "histogramas reales contra los simulados.")

    # ---- 4. Modelo ----
    s = prs.slides.add_slide(vacio); n += 1
    titulo(s, "Modelo Evento a Evento", "10 años simulados (TF = 5.256.000 min) con vaciamiento al final")
    bloques = [("Eventos y TEF", "Llegada (TPLL), Fin del intento j (TPS(j)) y Vence W (TPW)"),
               ("Estado", "GL(m): GPUs libres por máquina; NQ: trabajos en cola"),
               ("Atributos", "Del trabajo: K, TE, RI, NF, ET. Del intento: ASIG(j, m)"),
               ("Resultados", "PEC(c), PEL(c), PUG, PTR, PGF y PTA, con media ± IC 95%")]
    for i, (t, d) in enumerate(bloques):
        y = 1.95 + i * 1.2
        caja(s, MARGEN, y, 6.6, 1.0, CELESTE, nombre=f"Bloque {t}")
        texto(s, MARGEN + 0.25, y + 0.12, 6.1, 0.8,
              [[(t, {"negrita": True, "color": NAVY, "tam": 16})], [(d, {"tam": 14})]], espacio=2)
    texto(s, MARGEN, 6.8, 6.6, 0.4, "Verificado con 21 pruebas automáticas y casos calculados a mano",
          tam=13, italica=True, color=GRIS)
    imagen(s, "Diagrama/diagrama_flujo.png", 7.6, 1.6, w=5.2, h=5.45, nombre="Diagrama de flujo")
    pie(s, n)
    notas(s, "La metodología es Evento a Evento con tres eventos: llegada, fin de un intento y vencimiento de la "
             "espera W del primero de la cola. Corregimos la clasificación de variables según la devolución: el "
             "estado son solo las GPUs libres por máquina y la cantidad de trabajos en cola; lo demás son "
             "atributos de cada trabajo. El código se verificó con pruebas automáticas, incluyendo que nunca se "
             "asignan más GPUs de las que hay.")

    # ---- 5. Escenarios ----
    s = prs.slides.add_slide(vacio); n += 1
    titulo(s, "Diez escenarios sobre el caso base",
           "Base: M0 = 552, FIFO estricto, W = 30 min, R = 3. Cada escenario cambia una decisión")
    esc = [("1", "Base", "FIFO · W = 30"), ("2", "Nunca repartir", "W = HV"), ("3", "Repartir enseguida", "W = 0"),
           ("4", "Espera larga", "W = 240"), ("5", "Backfilling", "BF · W = 30"), ("6", "BF inmediato", "BF · W = 0"),
           ("7", "Clúster reducido", "0,8·M0"), ("8", "Clúster ampliado", "1,2·M0"), ("9", "Sin reintentos", "R = 0"),
           ("10", "BF sin reparto", "BF · W = HV")]
    for i, (k, nom, conf) in enumerate(esc):
        fila, c = divmod(i, 5)
        x, y = MARGEN + c * 2.45, 2.05 + fila * 2.35
        nuevo = k == "10"
        caja(s, x, y, 2.2, 2.0, NARANJA_SUAVE if nuevo else CELESTE, nombre=f"Escenario {k}")
        circulo(s, x + 0.2, y + 0.2, 0.6, NARANJA if nuevo else NAVY, k, tam=16)
        texto(s, x + 0.2, y + 0.95, 1.9, 1.0, [[(nom, {"negrita": True, "tam": 15})], [(conf, {"tam": 14,
                                                                                              "color": GRIS})]],
              espacio=2)
    texto(s, MARGEN, 6.75, 12, 0.35, "10 réplicas de 10 años por escenario (50 en los escenarios 1 y 3). "
                                     "El escenario 10 se agregó para evaluar la recomendación final.",
          tam=13, italica=True, color=GRIS)
    pie(s, n)
    notas(s, "Planteamos los nueve escenarios de la propuesta y agregamos un décimo para respaldar la "
             "recomendación. Cada escenario se corrió diez veces con semillas distintas durante diez años "
             "simulados, unos 4,8 millones de trabajos por corrida. Los escenarios 1 y 3 se extendieron a 50 "
             "réplicas por lo que vamos a ver ahora.")

    # ---- 6. Metaestabilidad ----
    s = prs.slides.add_slide(vacio); n += 1
    p1 = tod.loc[1]
    titulo(s, "Repartir con FIFO estricto vuelve frágil al clúster",
           "La cola puede estar vacía durante años y, tras una ráfaga, crecer sin límite")
    caja(s, MARGEN, 1.95, 3.6, 2.4, NARANJA_SUAVE, nombre="Dato colapso")
    texto(s, MARGEN + 0.25, 2.05, 3.1, 1.2, f"{num(p1['pct_colapsadas'], 0)}%", tam=60, negrita=True,
          fuente=F_TIT, color=NARANJA)
    texto(s, MARGEN + 0.25, 3.25, 3.1, 1.0,
          f"de las réplicas del escenario base colapsa ({int(p1['colapsadas'])} de {int(p1['replicas'])})",
          tam=15)
    c1 = col.loc[1]
    texto(s, MARGEN, 4.65, 3.6, 2.3,
          [[("Por qué: ", {"negrita": True}), ("un trabajo repartido dura más, la cola crece, el primero cumple W "
                                               "más seguido y se reparte otra vez.", {})],
           [("En colapso: ", {"negrita": True}),
            (f"PUG {num(c1['PUG'], 0)}%, pero útil solo {num(c1['PUG_util'], 0)}%", {})]],
          tam=14)
    imagen(s, "Graficos/cola_anual.png", 4.5, 1.9, w=8.3, h=5.0, nombre="Cola anual")
    pie(s, n)
    notas(s, f"El hallazgo principal: con FIFO estricto y reparto permitido el sistema es metaestable. En el "
             f"escenario base colapsó el {num(p1['pct_colapsadas'], 0)}% de las réplicas, en años distintos. La "
             f"causa es una realimentación: repartir alarga los trabajos un 15% por máquina adicional; eso "
             f"agranda la cola, el primero cumple W y se reparte de nuevo. En colapso el clúster está ocupado al "
             f"{num(c1['PUG'], 0)}% pero solo hace trabajo útil en el {num(c1['PUG_util'], 0)}%. Con W = 0 pasó lo "
             f"mismo, y el clúster reducido colapsó en todas las réplicas.")

    # ---- 7. Backfilling ----
    s = prs.slides.add_slide(vacio); n += 1
    titulo(s, "El backfilling elimina la espera de los trabajos chicos",
           "Espera promedio por clase (réplicas estables, IC 95%)")
    imagen(s, "Graficos/espera_por_clase.png", MARGEN, 1.85, w=7.6, h=5.1, nombre="Espera por clase")
    hall = [("0 de 10", "réplicas colapsadas con backfilling, con cualquier W"),
            (f"{num(est.loc[2, 'PEC_1'], 1)} → {num(est.loc[10, 'PEC_1'], 0)} min",
             "espera de la clase 1 sin reparto (FIFO → BF)"),
            (f"{num(est.loc[2, 'PEC_4'], 1)} → {num(est.loc[10, 'PEC_4'], 1)} min",
             "clase 4 (K > 8): algo mayor, no significativa")]
    for i, (v, l) in enumerate(hall):
        y = 1.95 + i * 1.65
        caja(s, 8.6, y, 4.1, 1.4, CELESTE, nombre=f"Hallazgo BF {i + 1}")
        texto(s, 8.85, y + 0.12, 3.6, 1.2,
              [[(v, {"negrita": True, "tam": 26, "fuente": F_TIT, "color": NAVY})], [(l, {"tam": 14})]],
              espacio=2)
    pie(s, n)
    notas(s, "Respondemos la primera pregunta: el backfilling acorta mucho la espera de los trabajos chicos, que "
             "pasa prácticamente a cero. Para los trabajos de más de 8 GPUs la espera media sube un poco, pero con "
             "10 réplicas la diferencia no es significativa. El efecto depende de W: sin reparto el contraste entre "
             "clases es máximo, y con W = 0 casi desaparece. Además, con backfilling no colapsó ninguna réplica, "
             "porque la cola se mantiene corta.")

    # ---- 8. Reintentos ----
    s = prs.slides.add_slide(vacio); n += 1
    titulo(s, "Reintentar rescata trabajos, pero consume capacidad",
           "Escenario base (R = 3) contra sin reintentos (R = 0)")
    columnas = [("R = 3", est.loc[1], NAVY, CELESTE), ("R = 0", est.loc[9], NARANJA, NARANJA_SUAVE)]
    for j, (et, fila, color, tinte) in enumerate(columnas):
        x = MARGEN + j * 6.2
        caja(s, x, 1.95, 5.8, 4.6, tinte, nombre=f"Columna {et}")
        texto(s, x + 0.35, 2.1, 5.1, 0.6, et, tam=26, negrita=True, fuente=F_TIT, color=color)
        for i, (v, l) in enumerate([(f"{num(fila['PTA'], 1)}%", "de los trabajos se abandona"),
                                    (f"{num(fila['PGF_capacidad'], 1)}%",
                                     "de la capacidad se gasta en intentos fallidos")]):
            y = 2.9 + i * 1.75
            texto(s, x + 0.35, y, 5.1, 1.6, [[(v, {"tam": 48, "negrita": True, "fuente": F_TIT, "color": color})],
                                             [(l, {"tam": 16})]], espacio=0)
    d_pta = est.loc[9, "PTA"] - est.loc[1, "PTA"]
    d_cap = est.loc[1, "PGF_capacidad"] - est.loc[9, "PGF_capacidad"]
    texto(s, MARGEN, 6.7, 12, 0.4, f"Los reintentos completan unos {num(d_pta, 0)} de cada 100 trabajos, a cambio de "
                                   f"{num(d_cap, 0)} puntos de capacidad dedicados a intentos que fallan",
          tam=15, italica=True, color=GRIS)
    pie(s, n)
    notas(s, "Tercera pregunta: cómo afecta R a la relación entre abandonos y GPU-horas perdidas. Con tres "
             "reintentos se abandona menos del 7% de los trabajos, pero más de un cuarto de la capacidad del "
             "clúster se gasta en intentos que terminan fallando. Sin reintentos se abandona casi uno de cada "
             "cuatro trabajos. Es un trade-off: elegimos mantener R = 3 y dejamos como trabajo futuro probar "
             "valores intermedios.")

    # ---- 9. Recomendación ----
    s = prs.slides.add_slide(vacio); n += 1
    fondo(s, NAVY)
    texto(s, MARGEN, 0.5, W - 2 * MARGEN, 0.8, "Recomendación: backfilling sin reparto", tam=34, negrita=True,
          fuente=F_TIT, color=BLANCO, nombre="Título")
    texto(s, MARGEN, 1.25, W - 2 * MARGEN, 0.45, "Escenario 10: la configuración más robusta de las simuladas",
          tam=16, color=HIELO)
    reco = [("M", f"{M0}", "máquinas (M0)"), ("POL", "BF", "FIFO con backfilling"),
            ("W", "HV", "nunca repartir"), ("R", "3", "reintentos")]
    for i, (sig, v, l) in enumerate(reco):
        x = MARGEN + i * 3.08
        caja(s, x, 2.0, 2.8, 2.3, RGBColor(0x1B, 0x55, 0xA3), nombre=f"Recomendación {sig}")
        texto(s, x + 0.25, 2.15, 2.3, 0.4, sig, tam=15, color=HIELO, negrita=True)
        texto(s, x + 0.25, 2.55, 2.3, 1.0, v, tam=48, negrita=True, fuente=F_TIT, color=BLANCO)
        texto(s, x + 0.25, 3.6, 2.3, 0.5, l, tam=15, color=HIELO)
    e10 = est.loc[10]
    res = [(f"{int(tod.loc[10, 'colapsadas'])} de {int(tod.loc[10, 'replicas'])}", "réplicas colapsadas"),
           (f"{num(e10['PEC_4'], 1)} min", "espera promedio de la clase 4 (la clase 1 no espera)"),
           (f"{num(e10['PUG'], 1)}%", "de utilización, igual que los demás escenarios estables")]
    for i, (v, l) in enumerate(res):
        x = MARGEN + i * 4.1
        texto(s, x, 4.75, 3.8, 1.6, [[(v, {"tam": 30, "negrita": True, "fuente": F_TIT, "color": NARANJA})],
                                     [(l, {"tam": 15, "color": BLANCO})]], espacio=2)
    pie(s, n, oscuro=True)
    notas(s, "Recomendamos mantener las 552 máquinas, usar backfilling y no repartir trabajos, con tres "
             "reintentos. Ninguna réplica colapsó, la espera es nula para los trabajos chicos y de unos cuatro "
             "minutos para los grandes, que duran cientos de minutos. No conviene achicar el clúster, que "
             "colapsa siempre, ni agrandarlo, porque las esperas ya son de segundos. Preferimos no repartir porque "
             "elimina por completo el mecanismo de colapso.")

    # ---- 10. Cierre ----
    s = prs.slides.add_slide(vacio); n += 1
    titulo(s, "Conclusiones y trabajo futuro")
    concl = [("1", "Lo que más importa no es la política de cola, sino si se permite repartir con FIFO estricto"),
             ("2", "El backfilling protege contra el colapso y deja la espera de los trabajos chicos en cero"),
             ("3", "R define el equilibrio entre abandonos y capacidad gastada en fallas")]
    for i, (k, t) in enumerate(concl):
        y = 1.6 + i * 1.05
        circulo(s, MARGEN, y, 0.7, NAVY, k, tam=18)
        texto(s, MARGEN + 0.95, y, 11, 0.7, t, tam=18, ancla=MSO_ANCHOR.MIDDLE)
    caja(s, MARGEN, 4.95, W - 2 * MARGEN, 1.3, CELESTE, nombre="Trabajo futuro")
    texto(s, MARGEN + 0.3, 5.12, W - 2 * MARGEN - 0.6, 1.0,
          [[("Trabajo futuro", {"negrita": True, "color": NAVY, "tam": 17})],
           "Medir la penalización real por reparto · Backfilling con reserva · Llegadas no estacionarias · "
           "Valores intermedios de R · Clústeres virtuales por equipo"], tam=15, espacio=4)
    pie(s, n)
    notas(s, "Cerramos con los tres mensajes y las líneas de trabajo futuro. La principal limitación es que la "
             "penalización por reparto es un supuesto del operador: los resultados con W finito son muy sensibles "
             "a ella. Quedamos a disposición para preguntas.")

    prs.save(str(SALIDA))
    print(f"Guardado: {SALIDA} ({n} diapositivas)")


if __name__ == "__main__":
    main()
