"""
Arma el paper final en .docx a partir del borrador original y de los textos de paper/*.md.

- Nunca modifica el original: lo abre y guarda una COPIA en
  ENTREGA/TP Simulacion Cluster GPU - completo.docx.
- Reemplaza los huecos resaltados ([...]) por el texto de la sección correspondiente de los .md,
  inserta tablas y figuras, y aplica las correcciones de la devolución del profesor
  (paper/02_metodologia_variables.md).
- Los huecos que completa el grupo (antecedentes, emails, agradecimientos) quedan resaltados.

Formato de los .md que entiende:
  ## [PENDIENTE: Título del hueco]   -> sección que reemplaza el hueco "[Título del hueco]"
  ## Otro título                     -> sección con nombre (para inserciones especiales)
  párrafos (líneas seguidas), listas "- " o "1. ", citas "> ", tablas "| a | b |",
  leyendas "Tabla N: ..." e imágenes "![Ilustración N. Título](ruta)". Negrita con **texto**.
  Los comentarios <!-- ... --> se ignoran.

Uso:  python EXTRAS/scripts/armar_docx.py
"""

import re
import sys
from copy import deepcopy
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.text.paragraph import Paragraph

EXTRAS = Path(__file__).resolve().parent.parent
RAIZ = EXTRAS.parent / "ENTREGA"            # figuras y resultados
ORIGINAL = EXTRAS / "TP Simulacion Cluster GPU (borrador original).docx"
SALIDA = RAIZ / "TP Simulacion Cluster GPU - completo.docx"
PAPER = EXTRAS / "paper"
ANCHO_FIG = Cm(7.6)          # ancho de una columna (el cuerpo está a dos columnas)
ANCHO_FIG_ANEXO = Cm(7.6)


# =============================================================================
# Lectura de los .md
# =============================================================================
def leer_secciones(*archivos):
    """Devuelve {clave: [líneas]} donde clave es el texto del hueco o el título de la sección."""
    secciones = {}
    for nombre in archivos:
        texto = (PAPER / nombre).read_text(encoding="utf-8")
        texto = re.sub(r"<!--.*?-->", "", texto, flags=re.S)
        clave = None
        for linea in texto.splitlines():
            m = re.match(r"^##\s+(.*)$", linea)
            if m:
                titulo = m.group(1).strip()
                p = re.match(r"^\[PENDIENTE:\s*(.*?)\]", titulo)
                clave = p.group(1).strip() if p else titulo
                secciones[clave] = []
            elif linea.startswith("# ") or linea.strip() == "---":
                clave = None if linea.startswith("# ") else clave
            elif clave is not None:
                secciones[clave].append(linea)
    return secciones


def bloques(lineas):
    """Convierte líneas de Markdown en bloques: p, li, quote, table, caption, img."""
    salida, buf, tabla = [], [], []

    def cerrar_parrafo():
        if buf:
            salida.append(("p", " ".join(s.strip() for s in buf)))
            buf.clear()

    def cerrar_tabla():
        if tabla:
            filas = [[c.strip() for c in f.strip().strip("|").split("|")] for f in tabla
                     if not re.match(r"^\|\s*-", f.strip())]
            salida.append(("table", filas))
            tabla.clear()

    for linea in lineas + [""]:
        s = linea.strip()
        if s.startswith("|"):
            cerrar_parrafo()
            tabla.append(s)
            continue
        cerrar_tabla()
        if s and salida and salida[-1][0] == "li" and linea[:1] == " " and not buf \
                and not re.match(r"^(- |\d+\. )", s):
            salida[-1] = ("li", salida[-1][1] + " " + s)
        elif not s:
            cerrar_parrafo()
        elif m := re.match(r"^!\[(.*?)\]\((.*?)\)$", s):
            cerrar_parrafo()
            salida.append(("img", m.group(2), m.group(1)))
        elif re.match(r"^(Tabla|Ilustración) \d+[:.]", s):
            cerrar_parrafo()
            salida.append(("caption", s))
        elif re.match(r"^(- |\d+\. )", s):
            cerrar_parrafo()
            salida.append(("li", re.sub(r"^(- |\d+\. )", "", s)))
        elif s.startswith("> "):
            if salida and salida[-1][0] == "quote" and not buf:
                salida[-1] = ("quote", salida[-1][1] + " " + s[2:].strip())
            else:
                cerrar_parrafo()
                salida.append(("quote", s[2:].strip()))
        elif salida and salida[-1][0] == "li" and linea[:1] == " " and not buf:
            salida[-1] = ("li", salida[-1][1] + " " + s)
        else:
            buf.append(s)
    return salida


# =============================================================================
# Escritura en el .docx
# =============================================================================
def escribir_runs(par, texto, tam=None):
    """Agrega runs a par interpretando **negrita** y quitando las comillas invertidas."""
    texto = texto.replace("`", "")
    for i, trozo in enumerate(re.split(r"\*\*", texto)):
        if not trozo:
            continue
        r = par.add_run(trozo)
        r.bold = True if i % 2 else None
        if tam:
            r.font.size = tam


def limpiar(par):
    for r in list(par.runs):
        r._r.getparent().remove(r._r)
    for h in par._p.findall(qn("w:hyperlink")):
        par._p.remove(h)


def nuevo_parrafo_despues(par, modelo):
    """Inserta un párrafo vacío después de par, con el formato de párrafo de modelo."""
    p = OxmlElement("w:p")
    if modelo._p.pPr is not None:
        p.append(deepcopy(modelo._p.pPr))
    par._p.addnext(p)
    return Paragraph(p, par._parent)


def insertar_tabla_despues(doc, par, filas):
    tabla = doc.add_table(rows=len(filas), cols=max(len(f) for f in filas))
    tabla.style = doc.tables[0].style
    tabla.alignment = 1
    for i, fila in enumerate(filas):
        for j, celda in enumerate(fila):
            c = tabla.cell(i, j)
            c.text = ""
            p = c.paragraphs[0]
            escribir_runs(p, f"**{celda}**" if i == 0 and "**" not in celda else celda, tam=Pt(7))
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.space_before = Pt(0)
    par._p.addnext(tabla._tbl)
    # párrafo vacío de anclaje después de la tabla, para seguir insertando
    p = OxmlElement("w:p")
    tabla._tbl.addnext(p)
    return Paragraph(p, par._parent)


class Escritor:
    def __init__(self, doc, modelo_texto, modelo_lista, modelo_leyenda):
        self.doc = doc
        self.mt, self.ml, self.mc = modelo_texto, modelo_lista, modelo_leyenda

    def volcar(self, par, bls, reemplazar=True, ancho=ANCHO_FIG):
        """Escribe los bloques: el primero en par (si reemplazar) y el resto a continuación."""
        actual = par
        primero = reemplazar
        for tipo, *datos in bls:
            if primero and tipo in ("p", "quote", "li"):
                limpiar(par)
                escribir_runs(par, datos[0])
                primero = False
                continue
            if primero:
                limpiar(par)
                primero = False
                destino = par
            else:
                destino = None
            if tipo in ("p", "quote"):
                actual = nuevo_parrafo_despues(actual, self.mt)
                escribir_runs(actual, datos[0])
            elif tipo == "li":
                actual = nuevo_parrafo_despues(actual, self.ml)
                escribir_runs(actual, datos[0])
            elif tipo == "caption":
                actual = nuevo_parrafo_despues(actual, self.mc)
                actual.style = self.mc.style
                escribir_runs(actual, datos[0])
            elif tipo == "table":
                actual = insertar_tabla_despues(self.doc, destino or actual, datos[0])
            elif tipo == "img":
                ruta, leyenda = datos
                p = destino or nuevo_parrafo_despues(actual, self.mt)
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.add_run().add_picture(str(RAIZ / ruta), width=ancho)
                actual = nuevo_parrafo_despues(p, self.mc)
                actual.style = self.mc.style
                escribir_runs(actual, leyenda)
        return actual


def buscar(doc, texto, desde=0):
    for i, p in enumerate(doc.paragraphs):
        if i >= desde and texto in p.text:
            return p
    raise KeyError(f"no se encontró en el .docx: {texto!r}")


def reemplazar_en_linea(par, viejo, nuevo):
    """Reemplaza viejo por nuevo dentro del párrafo (une los runs; conserva el formato del primero)."""
    texto = par.text
    assert viejo in texto, f"{viejo!r} no está en {texto[:60]!r}"
    italic = par.runs[0].italic if par.runs else None
    limpiar(par)
    antes, despues = texto.split(viejo, 1)
    escribir_runs(par, antes + nuevo + despues)
    if italic:
        for r in par.runs:
            r.italic = True


def insertar_imagen(esc, par, ruta, ancho=ANCHO_FIG_ANEXO):
    limpiar(par)
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    par.add_run().add_picture(str(RAIZ / ruta), width=ancho)


# =============================================================================
# Armado
# =============================================================================
def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sec = leer_secciones("00_abstract.md", "02_metodologia_variables.md", "03_entorno.md", "04_analisis_fdp.md",
                         "05_resultados_discusion.md", "06_discusion_limitaciones.md", "07_conclusiones.md")
    doc = docx.Document(str(ORIGINAL))
    modelo_texto = buscar(doc, "En cada evento las condiciones se evalúan")
    modelo_lista = buscar(doc, "Variables de Control:")
    modelo_leyenda = buscar(doc, "Tabla 1: Tabla de Eventos Independientes")
    esc = Escritor(doc, modelo_texto, modelo_lista, modelo_leyenda)

    # Todas las referencias a párrafos se toman antes de insertar nada.
    P = {k: buscar(doc, k) for k in [
        "[Main results and conclusions, pending]", "Datos: Intervalo entre arribos", "Variables de Control:",
        "Variables de Estado:", "Variables de Resultado:", "Tabla de Eventos Futuros:",
        "Referencias de la tabla:", "IA se obtiene como la diferencia", "[Entorno y bibliotecas utilizadas]",
        "[Insertar: Histograma de duración de los intentos]", "[Insertar: Histograma de intervalos de arribo]",
        "[Análisis de la distribución de duración por clase]", "[Análisis de la distribución de intervalos de arribo]",
        "[Procedimiento de ajuste de las FDP", "[Insertar: Histograma de duración simulada]",
        "[Insertar: Histograma de intervalos de arribo simulados]", "Ilustración 4. Intervalos de Arribo Simulados",
        "[FDP seleccionadas]", "Se plantean nueve escenarios",
        "[Descripción general de los resultados obtenidos]", "[Resultados del escenario base]",
        "[Resultados de los escenarios de espera máxima", "[Resultados de los escenarios de tamaño",
        "[Análisis comparativo entre escenarios]", "[Efecto de W, la política de cola, M y R]",
        "[Limitaciones del modelo]", "[Limitaciones de las FDP utilizadas]", "[Alcance y trabajo futuro]",
        "[Principales hallazgos]", "[Comparación de métricas entre escenarios]",
        "[Conclusión final y recomendación]", "[Insertar: Diagrama de flujo]", "[Insertar: Subrutinas]",
        "[Insertar: Imagen adicional]", "Ilustración 7. [Título]"]}

    # ---- Abstract ----
    abstract = " ".join(t for _, t in bloques(sec["Main results and conclusions, pending"]))
    reemplazar_en_linea(P["[Main results and conclusions, pending]"], "[Main results and conclusions, pending]",
                        abstract)

    # ---- Clasificación de variables (devolución del profesor) ----
    items = [t for tipo, t in bloques(sec["Reemplazo de la lista de variables"]) if tipo == "li"]
    assert len(items) == 5, items
    for par, txt in zip([P["Datos: Intervalo entre arribos"], P["Variables de Control:"],
                         P["Variables de Estado:"]], items[:3]):
        limpiar(par)
        escribir_runs(par, txt)
    atributos = nuevo_parrafo_despues(P["Variables de Estado:"], modelo_lista)
    escribir_runs(atributos, items[3])
    limpiar(P["Variables de Resultado:"])
    escribir_runs(P["Variables de Resultado:"], items[4])
    esc.volcar(P["Variables de Resultado:"], bloques(sec["Párrafo de justificación (nuevo, a continuación de la lista)"]),
               reemplazar=False)
    tef = P["Tabla de Eventos Futuros:"]
    extra = " ".join(t for _, t in bloques(sec["Cambio en la Tabla de Eventos Futuros"]) if "Sin cambios" in t)
    extra = extra.split("Se aclara que", 1)[1].strip()
    escribir_runs(tef, " " + extra[0].upper() + extra[1:])
    esc.volcar(P["Referencias de la tabla:"], bloques(sec["Aclaraciones junto a la Tabla 1"]), reemplazar=False)
    datos = P["IA se obtiene como la diferencia"]
    nuevo = " ".join(t for _, t in bloques(sec["Reemplazo en la descripción de los datos"]))
    texto = datos.text
    i, j = texto.index("IA se obtiene"), texto.index("Las clases son")
    limpiar(datos)
    escribir_runs(datos, texto[:i] + nuevo + " " + texto[j:])

    # ---- Entorno ----
    entorno = " ".join(t for _, t in bloques(sec["Entorno y bibliotecas utilizadas"]))
    reemplazar_en_linea(P["[Entorno y bibliotecas utilizadas]"], "[Entorno y bibliotecas utilizadas]", entorno)

    # ---- Figuras 1 a 4 ----
    for clave, ruta in [("[Insertar: Histograma de duración de los intentos]", "Graficos/hist_dur_real.jpg"),
                        ("[Insertar: Histograma de intervalos de arribo]", "Graficos/hist_ia_real.jpg"),
                        ("[Insertar: Histograma de duración simulada]", "Graficos/comparacion_dur.jpg"),
                        ("[Insertar: Histograma de intervalos de arribo simulados]", "Graficos/comparacion_ia.jpg")]:
        insertar_imagen(esc, P[clave], ruta, ANCHO_FIG)

    # ---- Secciones de texto que reemplazan huecos ----
    for clave, nombre in [
        ("[Análisis de la distribución de duración por clase]", "Análisis de la distribución de duración por clase"),
        ("[Análisis de la distribución de intervalos de arribo]", "Análisis de la distribución de intervalos de arribo"),
        ("[Procedimiento de ajuste de las FDP",
         "Procedimiento de ajuste de las FDP: depuración, herramienta, distribuciones candidatas y criterio de selección"),
        ("[Descripción general de los resultados obtenidos]", "Descripción general de los resultados obtenidos"),
        ("[Resultados del escenario base]", "Resultados del escenario base"),
        ("[Resultados de los escenarios de espera máxima",
         "Resultados de los escenarios de espera máxima y backfilling (2 a 6)"),
        ("[Resultados de los escenarios de tamaño",
         "Resultados de los escenarios de tamaño del clúster y reintentos (7 a 9)"),
        ("[Análisis comparativo entre escenarios]", "Análisis comparativo entre escenarios"),
        ("[Efecto de W, la política de cola, M y R]", "Efecto de W, la política de cola, M y R"),
        ("[Limitaciones del modelo]", "Limitaciones del modelo"),
        ("[Limitaciones de las FDP utilizadas]", "Limitaciones de las FDP utilizadas"),
        ("[Alcance y trabajo futuro]", "Alcance y trabajo futuro"),
        ("[Principales hallazgos]", "Principales hallazgos"),
        ("[Comparación de métricas entre escenarios]", "Comparación de métricas entre escenarios"),
        ("[Conclusión final y recomendación]", "Conclusión final y recomendación"),
    ]:
        esc.volcar(P[clave], bloques(sec[nombre]))

    esc.volcar(P["Ilustración 4. Intervalos de Arribo Simulados"],
               bloques(sec["Párrafo después de las ilustraciones 3 y 4 (verificación)"]), reemplazar=False)
    fdp = [t for tipo, t in bloques(sec["FDP seleccionadas"]) if tipo == "quote"][0]
    fdp = re.search(r"\(\*\*(.*?)\*\*\)", fdp).group(1)
    reemplazar_en_linea(P["[FDP seleccionadas]"], "[FDP seleccionadas]", fdp)
    esc.volcar(P["Se plantean nueve escenarios"], bloques(sec["Párrafo después de los escenarios"]), reemplazar=False)

    # ---- Anexo: diagramas y figuras de resultados ----
    insertar_imagen(esc, P["[Insertar: Diagrama de flujo]"], "Diagrama/diagrama_flujo.jpg")
    insertar_imagen(esc, P["[Insertar: Subrutinas]"], "Diagrama/subrutinas.jpg")
    figs = [b for b in bloques(sec["Figuras de resultados (Anexo)"]) if b[0] == "img"]
    insertar_imagen(esc, P["[Insertar: Imagen adicional]"], figs[0][1])
    leyenda7 = P["Ilustración 7. [Título]"]
    limpiar(leyenda7)
    escribir_runs(leyenda7, figs[0][2])
    actual = leyenda7
    for _, ruta, leyenda in figs[1:]:
        p = nuevo_parrafo_despues(actual, modelo_texto)
        insertar_imagen(esc, p, ruta)
        actual = nuevo_parrafo_despues(p, modelo_leyenda)
        actual.style = modelo_leyenda.style
        escribir_runs(actual, leyenda)

    doc.save(str(SALIDA))

    # Huecos que quedan (los completa el grupo)
    restantes = [p.text.strip()[:90] for p in doc.paragraphs if re.search(r"\[[^\]]*\]", p.text)
                 and any(r.font.highlight_color is not None for r in p.runs)]
    print(f"Guardado: {SALIDA}")
    print("Huecos resaltados que quedan:")
    for t in restantes:
        print("  -", t)


if __name__ == "__main__":
    main()
