# -*- coding: utf-8 -*-
"""
TP FINAL SIMULACIÓN - UTN FRBA
Clúster de GPUs compartido: análisis del dataset y ajuste de FDP.

Procesar y ajustar los datasets mediante el uso de Python y Fitter.
El objetivo consiste en:
1. Realizar el procesamiento del dataset (Philly Traces) con Pandas y NumPy.
2. Obtener información estadística descriptiva y visualizaciones con Matplotlib.
3. Ajustar los datos a funciones de densidad de probabilidad (FDP) usando Fitter.
4. Simular arrays de datos con las FDP elegidas y verificar su similitud con los datos originales.

Datos del modelo (ver EXTRAS/docs/decisiones.md):
    IA       : intervalo entre arribos (min)
    K        : GPUs pedidas por trabajo (GPUs del primer intento)
    DUR(c,r) : duración de un intento (min), por clase c y resultado r (exitoso / fallido)
    NF(c)    : cantidad de intentos fallidos por trabajo, por clase

Salidas:
    results/fdp_params.json        parámetros que lee codigo.py
    results/tables/*.csv           limpieza, descriptivos, carga, ajustes, verificación
    Graficos/*.png                 histogramas reales, simulados y comparaciones

Se puede ejecutar como script (python colab.py) o por celdas (# %%) en Colab.
"""

# %% 0. Setup: en Colab clona el repo e instala dependencias; en ambos casos descarga la traza
import os
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")  # acentos correctos en la consola de Windows

REPO_URL = "https://github.com/nacho-castro/TP-FINAL-SIMULACION-2026.git"
NOMBRE_REPO = "TP-FINAL-SIMULACION-2026"
EN_COLAB = "google.colab" in sys.modules

if EN_COLAB:
    if Path.cwd().name != NOMBRE_REPO:
        if not Path(NOMBRE_REPO).exists():
            subprocess.run(["git", "clone", REPO_URL], check=True)
        os.chdir(NOMBRE_REPO)
    os.chdir("ENTREGA")                          # el código y los datos viven en ENTREGA/
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", "requirements.txt"], check=True)
else:
    try:
        os.chdir(Path(__file__).resolve().parent)  # carpeta ENTREGA/
    except NameError:
        pass  # ejecución interactiva: se asume que el directorio actual es ENTREGA/

import hashlib
import tarfile
import urllib.request

URL_TRAZA = "https://media.githubusercontent.com/media/msr-fiddle/philly-traces/master/trace-data.tar.gz"
SHA256_TRAZA = "2037ccf63a725a02be718b0e1aeee6142c90b7f62d0d849295120e9f6ba13d2c"
DIR_RAW = Path("data/raw")
DIR_TRAZA = DIR_RAW / "trace-data"
ARCHIVOS_TRAZA = ("cluster_job_log", "cluster_machine_list")


class _LectorConHash:
    """Envuelve un stream y calcula su SHA-256 a medida que se lee."""

    def __init__(self, f):
        self.f = f
        self.hash = hashlib.sha256()
        self.bytes = 0

    def read(self, size=-1):
        b = self.f.read(size)
        self.hash.update(b)
        self.bytes += len(b)
        return b


def descargar_traza():
    """
    Descarga trace-data.tar.gz (~1 GB) en streaming y extrae solo cluster_job_log y
    cluster_machine_list en data/raw/trace-data/. No guarda el tarball. Verifica el
    SHA-256 publicado en el puntero Git LFS del repo de Philly Traces.
    """
    if all((DIR_TRAZA / a).exists() for a in ARCHIVOS_TRAZA):
        print(f"Traza ya descargada en {DIR_TRAZA}")
        return
    DIR_RAW.mkdir(parents=True, exist_ok=True)
    print("Descargando Philly Traces (~1 GB, se extraen solo 2 archivos)...")
    with urllib.request.urlopen(URL_TRAZA, timeout=120) as resp:
        lector = _LectorConHash(resp)
        with tarfile.open(fileobj=lector, mode="r|gz") as tar:
            for miembro in tar:
                if miembro.isfile() and Path(miembro.name).name in ARCHIVOS_TRAZA:
                    tar.extract(miembro, DIR_RAW, filter="data")
                    print("  extraído:", miembro.name)
        while lector.read(1 << 20):  # leer el resto para completar el hash
            pass
    if lector.hash.hexdigest() != SHA256_TRAZA:
        for a in ARCHIVOS_TRAZA:
            (DIR_TRAZA / a).unlink(missing_ok=True)
        raise RuntimeError("El SHA-256 de la descarga no coincide con el publicado.")
    print(f"Descarga verificada ({lector.bytes / 1e9:.2f} GB, SHA-256 OK)")


descargar_traza()

# %% 1. Importación de bibliotecas y configuración
import json
import warnings

import matplotlib

if not EN_COLAB:
    matplotlib.use("Agg")  # sin ventanas al correr como script
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from fitter import Fitter
from scipy import stats

warnings.filterwarnings("ignore", category=RuntimeWarning)

SEMILLA = 42
DIR_PROC = Path("data/processed")
DIR_RES = Path("results")
DIR_TAB = DIR_RES / "tables"
DIR_GRAF = Path("Graficos")
for d in (DIR_PROC, DIR_TAB, DIR_GRAF):
    d.mkdir(parents=True, exist_ok=True)

CLASES = {1: (1, 1), 2: (2, 4), 3: (5, 8), 4: (9, None)}
NOMBRE_CLASE = {1: "Clase 1 (K = 1)", 2: "Clase 2 (K = 2 a 4)",
                3: "Clase 3 (K = 5 a 8)", 4: "Clase 4 (K > 8)"}
NOMBRE_RES = {False: "exitosos", True: "fallidos"}


def clase_de(k):
    """Clase de trabajo según las GPUs pedidas K."""
    if k == 1:
        return 1
    if k <= 4:
        return 2
    if k <= 8:
        return 3
    return 4


# Estilo de gráficos: azul = datos reales, naranja = datos simulados (en todas las figuras)
COLOR_REAL = "#257de0"
COLOR_SIM = "#f47230"
plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 200, "savefig.bbox": "tight",
    "font.size": 9, "axes.titlesize": 9.5, "axes.labelsize": 9,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": "#999999", "axes.labelcolor": "#191919",
    "xtick.color": "#666666", "ytick.color": "#666666",
    "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.6,
    "axes.axisbelow": True, "legend.frameon": False,
})


def guardar(fig, nombre):
    """Guarda la figura en Graficos/ (y la muestra si se corre en Colab)."""
    fig.savefig(DIR_GRAF / nombre)
    if EN_COLAB:
        plt.show()
    plt.close(fig)
    print(f"[Gráfico guardado: Graficos/{nombre}]")


def miles(n):
    """Entero con punto como separador de miles (formato del paper)."""
    return f"{n:,}".replace(",", ".")


def titulo(texto):
    print("\n" + "=" * 70 + f"\n{texto}\n" + "=" * 70)


# %% 2. Carga de datos y resumen
maquinas = pd.read_csv(DIR_TRAZA / "cluster_machine_list", skipinitialspace=True)
maquinas.columns = ["machineId", "gpus", "mem_gpu"]

with open(DIR_TRAZA / "cluster_job_log", encoding="utf-8") as f:
    log = json.load(f)

filas_t, filas_i = [], []
for j in log:
    intentos = j["attempts"]
    n = len(intentos)
    k = sum(len(d["gpus"]) for d in intentos[0]["detail"]) if n else np.nan
    nf = 0
    for i, a in enumerate(intentos):
        # Regla de falla: hubo otro intento después, o fue el último y el trabajo terminó Failed.
        # Killed no cuenta como falla.
        falla = (i < n - 1) or (j["status"] == "Failed")
        nf += falla
        filas_i.append((j["jobid"], i, a["start_time"], a["end_time"],
                        sum(len(d["gpus"]) for d in a["detail"]), falla))
    filas_t.append((j["jobid"], j["status"], j["vc"], j["user"], j["submitted_time"], n, k, nf,
                    n > 0 and intentos[-1]["end_time"] in (None, "None")))

trabajos = pd.DataFrame(filas_t, columns=["jobid", "status", "vc", "user", "submitted", "n_intentos",
                                          "k", "nf", "corriendo"])
intentos = pd.DataFrame(filas_i, columns=["jobid", "intento", "start", "end", "gpus", "falla"])
FMT = "%Y-%m-%d %H:%M:%S"
trabajos["submitted"] = pd.to_datetime(trabajos["submitted"], format=FMT, errors="coerce")
intentos["start"] = pd.to_datetime(intentos["start"], format=FMT, errors="coerce")
intentos["end"] = pd.to_datetime(intentos["end"], format=FMT, errors="coerce")

titulo("RESUMEN DEL DATASET")
print(f"cluster_machine_list: {maquinas.shape[0]} filas x {maquinas.shape[1]} columnas; "
      f"nulos: {int(maquinas.isna().sum().sum())}")
print(f"cluster_job_log: {len(trabajos)} trabajos, {len(intentos)} intentos")
print("Nulos por columna (trabajos):", trabajos.isna().sum().to_dict())
print("Nulos por columna (intentos):", intentos.isna().sum().to_dict())
print(f"Rango de submitted_time: {trabajos['submitted'].min()} -> {trabajos['submitted'].max()}")
print("Estado final de los trabajos:", trabajos["status"].value_counts().to_dict())
print("Virtual clusters:", trabajos["vc"].nunique())

# %% 3. Composición real del clúster
titulo("COMPOSICIÓN DEL CLÚSTER")
composicion = (maquinas.groupby(["gpus", "mem_gpu"]).size().rename("maquinas").reset_index())
composicion["porcentaje"] = (100 * composicion["maquinas"] / len(maquinas)).round(2)
print(composicion.to_string(index=False))

M0 = len(maquinas)
MAQ_POR_TIPO = {int(g): int(n) for g, n in maquinas["gpus"].value_counts().sort_index().items()}
assert set(MAQ_POR_TIPO) == {2, 8}, "Se esperaban solo máquinas de 2 y 8 GPUs"
GT0 = int(maquinas["gpus"].sum())
print(f"M0 = {M0} máquinas, GT = {GT0} GPUs")

# Escenarios de tamaño: se escala cada tipo de máquina y se redondea (EXTRAS/docs/decisiones.md, D9)
escalas = []
for f in (0.8, 1.0, 1.2):
    n2, n8 = round(MAQ_POR_TIPO[2] * f), round(MAQ_POR_TIPO[8] * f)
    escalas.append(dict(factor=f, M=n2 + n8, maq_2=n2, maq_8=n8, GT=2 * n2 + 8 * n8))
escalas = pd.DataFrame(escalas)
print(escalas.to_string(index=False))
escalas.to_csv(DIR_TAB / "composicion_cluster.csv", index=False)

# %% 4. Limpieza (cada filtro queda registrado con la cantidad de filas que elimina)
titulo("LIMPIEZA DE DATOS")
registro = []


def filtrar(df, mascara_eliminar, nivel, filtro, motivo):
    eliminadas = int(mascara_eliminar.sum())
    registro.append(dict(nivel=nivel, filtro=filtro, filas_antes=len(df), eliminadas=eliminadas,
                         filas_despues=len(df) - eliminadas, motivo=motivo))
    return df[~mascara_eliminar].copy()


tv = trabajos
tv = filtrar(tv, tv["submitted"].isna(), "trabajo", "submitted_time nulo",
             "Sin instante de envío no se puede calcular IA")
tv = filtrar(tv, tv["n_intentos"] == 0, "trabajo", "Sin intentos registrados",
             "No se conoce K (GPUs del primer intento)")
tv = filtrar(tv, tv["k"] == 0, "trabajo", "Primer intento sin GPUs (K = 0)",
             "El detalle de GPUs del primer intento está vacío")
tv = filtrar(tv, tv["corriendo"], "trabajo", "Seguía corriendo al tomar la traza",
             "Duración del último intento y NF incompletos (censurados)")
tv["k"] = tv["k"].astype(int)
tv["clase"] = tv["k"].map(clase_de)

iv = intentos[intentos["jobid"].isin(tv["jobid"])].merge(tv[["jobid", "k", "clase"]], on="jobid")
iv["dur"] = (iv["end"] - iv["start"]).dt.total_seconds() / 60
iv = filtrar(iv, iv["start"].isna() | iv["end"].isna(), "intento", "Sin start_time o end_time",
             "Error de registro: no se puede calcular la duración")
iv = filtrar(iv, iv["dur"] <= 0, "intento", "Duración <= 0", "Duración no física")

# Outliers: no se eliminan, porque la cola pesada concentra la mayor parte de la carga
gpumin_trabajo = (iv.groupby("jobid")["dur"].sum() * tv.set_index("jobid")["k"]).dropna()
top1 = gpumin_trabajo.sort_values(ascending=False).head(len(gpumin_trabajo) // 100).sum()
pct_top1 = 100 * top1 / gpumin_trabajo.sum()
registro.append(dict(nivel="intento", filtro="Outliers de duración", filas_antes=len(iv), eliminadas=0,
                     filas_despues=len(iv),
                     motivo=f"No se eliminan: el 1% de trabajos más pesados concentra el {pct_top1:.1f}% "
                            f"de los GPU-minutos. Los valores generados se truncan en el máximo observado."))

tv.to_csv(DIR_PROC / "trabajos.csv", index=False)
iv.to_csv(DIR_PROC / "intentos.csv", index=False)

# %% 5. Variables del modelo, huecos de registro en IA y estadísticas descriptivas
titulo("VARIABLES DEL MODELO")
envios = tv["submitted"].sort_values()
IA_TODOS = (envios.diff().dt.total_seconds().dropna() / 60).to_numpy()

# Huecos de registro (EXTRAS/docs/decisiones.md, D22): unos pocos intervalos de horas o días sin ningún envío
# ocupan más de un tercio del período observado. Se tratan como períodos sin registro y se excluyen
# de IA. El umbral se justifica con el análisis de sensibilidad de la sección 6.
UMBRAL_HUECO_IA = 60  # min
UMBRALES_SENSIBILIDAD = (30, 60, 120)
huecos = IA_TODOS > UMBRAL_HUECO_IA
registro.append(dict(nivel="intervalo", filtro=f"IA > {UMBRAL_HUECO_IA} min (hueco de registro)",
                     filas_antes=len(IA_TODOS), eliminadas=int(huecos.sum()),
                     filas_despues=int((~huecos).sum()),
                     motivo=f"Suman {IA_TODOS[huecos].sum() / 1440:.1f} de "
                            f"{IA_TODOS.sum() / 1440:.1f} días observados; se interpretan como períodos "
                            f"sin registro. Ver results/tables/sensibilidad_umbral_ia.csv"))
IA = IA_TODOS[~huecos]
P0_IA = float((IA == 0).mean())  # proporción de envíos simultáneos (mismo segundo)

limpieza = pd.DataFrame(registro)
print(limpieza[["nivel", "filtro", "filas_antes", "eliminadas", "filas_despues"]].to_string(index=False))
limpieza.to_csv(DIR_TAB / "limpieza.csv", index=False)

K = tv["k"].to_numpy()
DUR = {(c, r): g["dur"].to_numpy() for (c, r), g in iv.groupby(["clase", "falla"])}
NF = {c: g["nf"].to_numpy() for c, g in tv.groupby("clase")}

print(f"Huecos IA > {UMBRAL_HUECO_IA} min excluidos: {int(huecos.sum())}")
print(f"IA = 0 (envíos en el mismo segundo): {(IA == 0).sum()} -> p0 = {P0_IA:.4f}")
print("K:", dict(sorted(pd.Series(K).value_counts().items())))
print("Trabajos por clase:", tv["clase"].value_counts().sort_index().to_dict())
print(f"K > 8 no múltiplo de 8: {int(((K > 8) & (K % 8 != 0)).sum())}")


def describir(nombre, x):
    return dict(variable=nombre, n=len(x), media=x.mean(), desvio=x.std(), minimo=x.min(),
                mediana=np.median(x), p90=np.percentile(x, 90), p99=np.percentile(x, 99), maximo=x.max())


descriptivos = [describir("IA", IA), describir("IA > 0", IA[IA > 0])]
descriptivos += [describir(f"DUR c{c} {NOMBRE_RES[r]}", x) for (c, r), x in DUR.items()]
descriptivos += [describir(f"NF c{c}", x.astype(float)) for c, x in NF.items()]
descriptivos = pd.DataFrame(descriptivos)
print(descriptivos.round(2).to_string(index=False))
descriptivos.to_csv(DIR_TAB / "estadisticas_descriptivas.csv", index=False)

# %% 6. Carga ofrecida rho = lambda * E[GPU-min por trabajo] / GT
titulo("CARGA OFRECIDA")
LAMBDA = 1 / IA.mean()  # tasa de llegadas sin los huecos de registro
media_dur = {key: x.mean() for key, x in DUR.items()}


def gpumin_esperado(R, medias=None):
    """E[GPU-min por trabajo] con R reintentos, DUR por clase y resultado (sin penalización)."""
    medias = media_dur if medias is None else medias
    total = 0.0
    for c, g in tv.groupby("clase"):
        nf, k = g["nf"].to_numpy(), g["k"].to_numpy()
        n_fallidos = np.minimum(nf, R + 1)   # si NF > R: R+1 intentos fallidos y abandono
        exito = (nf <= R).astype(float)
        total += len(g) / len(tv) * np.mean(k * (n_fallidos * medias[(c, True)]
                                                 + exito * medias[(c, False)]))
    return total


observado = gpumin_trabajo.reindex(tv["jobid"]).fillna(0).mean()
carga = []
for _, e in escalas.iterrows():
    fila = dict(factor=e["factor"], M=e["M"], GT=e["GT"], rho_observado=LAMBDA * observado / e["GT"])
    for R in (3, 0):
        fila[f"rho_R{R}"] = LAMBDA * gpumin_esperado(R) / e["GT"]
    carga.append(fila)
carga = pd.DataFrame(carga)
print(f"lambda = {LAMBDA:.4f} trabajos/min (IA medio {1 / LAMBDA:.3f} min)")
print(carga.round(3).to_string(index=False))
carga.to_csv(DIR_TAB / "carga_ofrecida.csv", index=False)

# Sensibilidad de rho al umbral de huecos (R = 3)
sensibilidad = []
for u in (None,) + UMBRALES_SENSIBILIDAD:
    m = IA_TODOS > u if u is not None else np.zeros(len(IA_TODOS), bool)
    lam = 1 / IA_TODOS[~m].mean()
    fila = dict(umbral_min=u if u is not None else "sin filtro", excluidos=int(m.sum()),
                pct_intervalos=100 * m.mean(), dias_excluidos=IA_TODOS[m].sum() / 1440,
                ia_media=1 / lam, lambda_por_min=lam, p0=float((IA_TODOS[~m] == 0).mean()))
    for _, e in escalas.iterrows():
        fila[f"rho_M{int(e['M'])}"] = lam * gpumin_esperado(3) / e["GT"]
    sensibilidad.append(fila)
sensibilidad = pd.DataFrame(sensibilidad)
print("\nSensibilidad al umbral de huecos (R = 3):")
print(sensibilidad.round(3).to_string(index=False))
sensibilidad.to_csv(DIR_TAB / "sensibilidad_umbral_ia.csv", index=False)

# %% 7. Histogramas de los datos reales
X_MIN_DUR = 1 / 60  # 1 segundo: resolución de los timestamps


def bins_log(x_min, x_max, n=40):
    return np.logspace(np.log10(x_min), np.log10(x_max), n + 1)


def hist_log(ax, x, bins, color, etiqueta=None, linea=False):
    """Histograma con bins logarítmicos; el eje y es la proporción de observaciones."""
    pesos = np.full(len(x), 1 / len(x))
    if linea:
        ax.hist(x, bins=bins, weights=pesos, histtype="step", color=color, linewidth=2, label=etiqueta)
    else:
        ax.hist(x, bins=bins, weights=pesos, color=color, alpha=0.85, edgecolor="white",
                linewidth=0.4, label=etiqueta)
    ax.set_xscale("log")


def figura_dur(datos, color, titulo_fig, nombre, extra=None):
    """8 paneles: filas = resultado (exitosos / fallidos), columnas = clase."""
    fig, axes = plt.subplots(2, 4, figsize=(13, 6.4), sharex=True)
    bins = bins_log(X_MIN_DUR, max(x.max() for x in DUR.values()) * 1.01)
    for fila, r in enumerate((False, True)):
        for col, c in enumerate(range(1, 5)):
            ax = axes[fila, col]
            hist_log(ax, datos[(c, r)], bins, color, "Real" if extra else None)
            if extra:
                hist_log(ax, extra[(c, r)], bins, COLOR_SIM, "Simulado", linea=True)
            ax.set_title(f"{NOMBRE_CLASE[c]}\nintentos {NOMBRE_RES[r]}, n = {miles(len(DUR[(c, r)]))}")
            if fila == 1:
                ax.set_xlabel("Duración del intento (min, escala log)")
            if col == 0:
                ax.set_ylabel("Proporción de intentos")
    if extra:
        axes[0, 0].legend(loc="upper right")
    fig.suptitle(titulo_fig, fontsize=11, fontweight="bold")
    fig.tight_layout()
    guardar(fig, nombre)


def figura_ia(x, color, titulo_fig, nombre, extra=None):
    fig, ax = plt.subplots(figsize=(7, 4))
    bins = bins_log(X_MIN_DUR, max(x.max(), extra.max() if extra is not None else 0) * 1.01)
    hist_log(ax, x[x > 0], bins, color, "Real" if extra is not None else None)
    nota = f"IA = 0 (envíos simultáneos): {100 * (x == 0).mean():.1f}% del total, no se muestran en escala log"
    if extra is not None:
        hist_log(ax, extra[extra > 0], bins, COLOR_SIM, "Simulado", linea=True)
        ax.legend()
        nota = (f"IA = 0: real {100 * (x == 0).mean():.1f}%, simulado {100 * (extra == 0).mean():.1f}% "
                f"(no se muestran en escala log)")
    ax.set_xlabel("Intervalo entre arribos (min, escala log)")
    ax.set_ylabel("Proporción de los intervalos con IA > 0")
    ax.set_title(titulo_fig, fontsize=11, fontweight="bold")
    ax.text(0.0, -0.2, nota, transform=ax.transAxes, fontsize=8, color="#666666")
    guardar(fig, nombre)


figura_dur(DUR, COLOR_REAL, "Duración de los intentos (datos reales)", "hist_dur_real.png")
figura_ia(IA, COLOR_REAL, f"Intervalo entre arribos (datos reales, n = {miles(len(IA))})",
          "hist_ia_real.png")

# %% 8. Ajuste de FDP con Fitter
# Criterio (EXTRAS/docs/decisiones.md, D21):
#   1) Fitter ajusta las candidatas por máxima verosimilitud.
#   2) Forma: se conservan las candidatas con estadístico KS <= KS_mínimo + KS_MARGEN. Se usa KS
#      porque no depende de los bins, a diferencia del SSE, que con colas tan pesadas acumula casi
#      todos los datos en el primer bin.
#   3) Media: de esas, se conservan las que reproducen la media real con error <= TOL_MEDIA, calculando
#      la media con N_MC valores generados tal como en la simulación (transformada inversa de la FDP
#      truncada en [0, máximo observado]). La media de DUR determina la carga del clúster.
#   4) Entre las que cumplen ambas condiciones, se elige la de menor KS.
#   5) Verificación: la elegida se vuelve a generar con otros N_MC valores independientes; si el error
#      de la media supera TOL_MEDIA, se descarta (colas pesadas: la media converge lento).
#   6) Si ninguna cumple, se usa la distribución empírica (transformada inversa sobre los datos).
titulo("AJUSTE DE FDP")
CANDIDATAS = ["expon", "gamma", "lognorm", "weibull_min", "exponweib", "fisk", "burr12", "genpareto",
              "pareto", "lomax", "invgauss", "loglaplace", "betaprime", "invweibull"]
KS_MARGEN = 0.02
TOL_MEDIA = 0.10
# IA: tolerancia más estricta (EXTRAS/docs/decisiones.md, D23). lambda entra linealmente en la carga y el
# modelo cambia de estable a colapsado entre rho = 0,75 y 0,81, así que IA no puede sesgar lambda.
TOL_MEDIA_IA = 0.02
N_MC = 1_000_000


def muestrear(spec, n, rng):
    """
    Genera n valores por transformada inversa (mismo método que codigo.py):
    - parametrica:       x = F^-1(F(0) + U * (F(x_max) - F(0)))   FDP truncada en [0, x_max]
    - empirica:          x = valores_ordenados[floor(U * n)]
    - empirica_discreta: x = valores[i], con i el primer índice cuya probabilidad acumulada supera U
    - geometrica:        cantidad de fracasos antes del primer éxito, con probabilidad p
    - mezcla_cero:       con probabilidad p0, x = 0; si no, x ~ spec["positivos"]
    """
    tipo = spec["tipo"]
    if tipo == "mezcla_cero":
        cero = rng.random(n) < spec["p0"]
        x = muestrear(spec["positivos"], n, rng)
        x[cero] = 0.0
        return x
    if tipo == "geometrica":
        return rng.geometric(spec["p"], n) - 1
    u = rng.random(n)
    if tipo == "parametrica":
        dist = getattr(stats, spec["dist"])(*spec["args"])
        f0, fmax = dist.cdf(0.0), dist.cdf(spec["x_max"])
        return dist.ppf(f0 + u * (fmax - f0))
    valores = np.asarray(spec["valores"])
    if tipo == "empirica":
        return valores[(u * len(valores)).astype(int)]
    acumulada = np.cumsum(spec["probs"])
    return valores[np.minimum(np.searchsorted(acumulada, u, side="right"), len(valores) - 1)]


def media_generada(spec, semilla):
    return muestrear(spec, N_MC, np.random.default_rng(semilla)).mean()


def ajustar(nombre, x, tol=TOL_MEDIA):
    f = Fitter(x, distributions=CANDIDATAS, timeout=600, bins=100)
    f.fit()
    filas = []
    for d in CANDIDATAS:
        if d not in f.fitted_param or not np.isfinite(f.df_errors.loc[d, "ks_statistic"]):
            continue
        spec = dict(tipo="parametrica", dist=d, args=[float(a) for a in f.fitted_param[d]],
                    x_max=float(x.max()))
        media = media_generada(spec, SEMILLA)
        filas.append(dict(variable=nombre, dist=d, ks=f.df_errors.loc[d, "ks_statistic"],
                          sse=f.df_errors.loc[d, "sumsquare_error"], aic=f.df_errors.loc[d, "aic"],
                          media_real=x.mean(), media_fdp=media, error_media=media / x.mean() - 1,
                          args=spec["args"]))
    tabla = pd.DataFrame(filas).sort_values("ks").reset_index(drop=True)
    tabla["apta_forma"] = tabla["ks"] <= tabla["ks"].min() + KS_MARGEN
    tabla["apta_media"] = tabla["error_media"].abs() <= tol
    tabla["error_media_verif"] = np.nan
    spec = None
    for i, fila in tabla[tabla["apta_forma"] & tabla["apta_media"]].iterrows():
        candidata = dict(tipo="parametrica", dist=fila["dist"], shapes=getattr(stats, fila["dist"]).shapes,
                         args=fila["args"], x_max=float(x.max()), ks=float(fila["ks"]))
        err_verif = media_generada(candidata, SEMILLA + 1) / x.mean() - 1  # muestra independiente
        tabla.loc[i, "error_media_verif"] = err_verif
        if abs(err_verif) <= tol:
            candidata["error_media"] = float(err_verif)
            spec = candidata
            break
    if spec is None:
        spec = dict(tipo="empirica", valores=np.round(np.sort(x), 4).tolist(),
                    motivo=f"Ninguna candidata con KS <= KS_min + {KS_MARGEN} conserva la media "
                           f"con error <= {tol:.0%} (n = {N_MC:,} valores generados)")
    spec.update(n=int(len(x)), media_real=float(x.mean()))
    print(f"\n--- {nombre} (n = {len(x)}, media real = {x.mean():.3f}) ---")
    print(tabla.head(6)[["dist", "ks", "media_fdp", "error_media", "error_media_verif"]]
          .round(4).to_string(index=False))
    print(">>> Elegida:", spec.get("dist", "EMPÍRICA"),
          "" if spec["tipo"] == "parametrica" else f"({spec['motivo']})")
    return spec, tabla.drop(columns="args")


tablas_ajuste = []

# IA: mezcla. Con probabilidad p0 el envío es simultáneo al anterior (IA = 0); si no, IA ~ FDP
# ajustada solo sobre los IA > 0 (EXTRAS/docs/decisiones.md, D19).
spec_IA_pos, t = ajustar("IA > 0", IA[IA > 0], tol=TOL_MEDIA_IA)
tablas_ajuste.append(t)
spec_IA = dict(tipo="mezcla_cero", p0=P0_IA, positivos=spec_IA_pos, n=int(len(IA)),
               media_real=float(IA.mean()))

spec_DUR = {}
for (c, r), x in DUR.items():
    spec_DUR[(c, r)], t = ajustar(f"DUR c{c} {NOMBRE_RES[r]}", x)
    tablas_ajuste.append(t)
pd.concat(tablas_ajuste).to_csv(DIR_TAB / "ajustes_candidatas.csv", index=False)

# K: variable discreta, distribución empírica (no se ajusta con Fitter)
valores_K, cuenta_K = np.unique(K, return_counts=True)
spec_K = dict(tipo="empirica_discreta", valores=valores_K.tolist(),
              probs=(cuenta_K / cuenta_K.sum()).tolist())

# NF: discreta. Se prueba una geométrica por clase (chi-cuadrado); si se rechaza, empírica.
spec_NF, pruebas_NF = {}, []
for c, x in NF.items():
    p = 1 / (1 + x.mean())                       # MLE de la geométrica en {0, 1, 2, ...}
    tope = 6
    obs = np.array([(x == v).sum() for v in range(tope)] + [(x >= tope).sum()])
    esp = len(x) * np.append(p * (1 - p) ** np.arange(tope), (1 - p) ** tope)
    chi2, pvalor = stats.chisquare(obs, esp, ddof=1)
    valores, cuenta = np.unique(x, return_counts=True)
    if pvalor >= 0.05:
        spec_NF[c] = dict(tipo="geometrica", p=float(p))
    else:
        spec_NF[c] = dict(tipo="empirica_discreta", valores=valores.tolist(),
                          probs=(cuenta / cuenta.sum()).tolist())
    pruebas_NF.append(dict(clase=c, n=len(x), p_geom=p, chi2=chi2, p_valor=pvalor,
                           elegida=spec_NF[c]["tipo"]))
pruebas_NF = pd.DataFrame(pruebas_NF)
print("\n--- NF por clase: prueba de geometría ---")
print(pruebas_NF.round(4).to_string(index=False))
pruebas_NF.to_csv(DIR_TAB / "prueba_nf_geometrica.csv", index=False)

# %% 9. Simulación de datos con las FDP elegidas y verificación contra los reales
titulo(f"VERIFICACIÓN: DATOS REALES VS. SIMULADOS (n simulado = {miles(N_MC)})")
rng = np.random.default_rng(SEMILLA + 2)
sim_IA = muestrear(spec_IA, N_MC, rng)
sim_DUR = {key: muestrear(spec, N_MC, rng) for key, spec in spec_DUR.items()}
sim_K = muestrear(spec_K, N_MC, rng)
sim_NF = {c: muestrear(spec, N_MC, rng) for c, spec in spec_NF.items()}

verif = []
for nombre, real, sim in ([("IA", IA, sim_IA), ("IA > 0", IA[IA > 0], sim_IA[sim_IA > 0])] +
                          [(f"DUR c{c} {NOMBRE_RES[r]}", DUR[(c, r)], sim_DUR[(c, r)]) for (c, r) in DUR]):
    verif.append(dict(variable=nombre, n_real=len(real), media_real=real.mean(), media_sim=sim.mean(),
                      error_media=sim.mean() / real.mean() - 1,
                      mediana_real=np.median(real), mediana_sim=np.median(sim),
                      p90_real=np.percentile(real, 90), p90_sim=np.percentile(sim, 90),
                      p99_real=np.percentile(real, 99), p99_sim=np.percentile(sim, 99),
                      ks_2muestras=stats.ks_2samp(real, sim).statistic))
for nombre, real, sim in [("K", K, sim_K)] + [(f"NF c{c}", NF[c], sim_NF[c]) for c in NF]:
    verif.append(dict(variable=nombre, n_real=len(real), media_real=real.mean(), media_sim=sim.mean(),
                      error_media=sim.mean() / real.mean() - 1))
verif = pd.DataFrame(verif)
print(f"p0 (IA = 0): real {P0_IA:.4f}, simulado {(sim_IA == 0).mean():.4f}")
print(verif.round(3).to_string(index=False))
verif.to_csv(DIR_TAB / "verificacion_fdp.csv", index=False)
fuera = verif[verif["variable"].str.startswith(("IA", "DUR")) & (verif["error_media"].abs() > TOL_MEDIA)]
assert fuera.empty, f"Medias simuladas fuera de tolerancia:\n{fuera}"

# Carga que resulta de las FDP elegidas (la que verá la simulación), comparada con la de los datos
LAMBDA_FDP = 1 / sim_IA.mean()
media_dur_fdp = {key: x.mean() for key, x in sim_DUR.items()}
for R in (3, 0):
    carga[f"rho_R{R}_fdp"] = LAMBDA_FDP * gpumin_esperado(R, media_dur_fdp) / carga["GT"]
print(f"\nCarga con las FDP elegidas: lambda = {LAMBDA_FDP:.4f}/min (datos: {LAMBDA:.4f})")
print(carga.round(3).to_string(index=False))
carga.to_csv(DIR_TAB / "carga_ofrecida.csv", index=False)

figura_dur(sim_DUR, COLOR_SIM, "Duración de los intentos (datos simulados)", "hist_dur_simulado.png")
figura_ia(sim_IA, COLOR_SIM, f"Intervalo entre arribos (datos simulados, n = {miles(N_MC)})",
          "hist_ia_simulado.png")
figura_dur(DUR, COLOR_REAL, "Duración de los intentos: datos reales vs. simulados",
           "comparacion_dur.png", extra=sim_DUR)
figura_ia(IA, COLOR_REAL, "Intervalo entre arribos: datos reales vs. simulados", "comparacion_ia.png",
          extra=sim_IA)

# K y NF: barras agrupadas (real / simulado)
fig, axes = plt.subplots(1, 5, figsize=(15, 3.6), gridspec_kw={"width_ratios": [2.2, 1, 1, 1, 1]})
ancho = 0.4
pos = np.arange(len(valores_K))
for desplaz, datos, color, etiqueta in ((-ancho / 2, K, COLOR_REAL, "Real"),
                                        (ancho / 2, sim_K, COLOR_SIM, "Simulado")):
    prop = np.array([(datos == v).mean() for v in valores_K])
    axes[0].bar(pos + desplaz, prop, ancho, color=color, label=etiqueta)
axes[0].set_xticks(pos, valores_K)
axes[0].set_yscale("log")
axes[0].set_xlabel("K (GPUs pedidas)")
axes[0].set_ylabel("Proporción de trabajos (escala log)")
axes[0].set_title("GPUs pedidas por trabajo")
axes[0].legend()
for i, c in enumerate(range(1, 5), start=1):
    tope = 6
    pos = np.arange(tope + 1)
    for desplaz, datos, color in ((-ancho / 2, NF[c], COLOR_REAL), (ancho / 2, sim_NF[c], COLOR_SIM)):
        prop = [(datos == v).mean() for v in range(tope)] + [(datos >= tope).mean()]
        axes[i].bar(pos + desplaz, prop, ancho, color=color)
    axes[i].set_xticks(pos, [str(v) for v in range(tope)] + [f"≥{tope}"])
    axes[i].set_xlabel("NF (intentos fallidos)")
    axes[i].set_title(NOMBRE_CLASE[c])
axes[1].set_ylabel("Proporción de trabajos")
fig.suptitle("GPUs pedidas y fallas por trabajo: datos reales vs. simulados", fontsize=11, fontweight="bold")
fig.tight_layout()
guardar(fig, "comparacion_k_nf.png")

# %% 10. Guardado de parámetros para codigo.py
fdp_params = {
    "fuente": {"dataset": "Philly Traces (Microsoft Research, Project Fiddle)",
               "url": URL_TRAZA, "sha256": SHA256_TRAZA},
    "unidad_tiempo": "min",
    "generacion": {
        "parametrica": "x = F^-1(F(0) + U * (F(x_max) - F(0))), con F de scipy.stats.<dist>(*args)",
        "empirica": "x = valores[floor(U * n)]",
        "empirica_discreta": "x = valores[i], i = primer índice con probabilidad acumulada > U",
        "geometrica": "fracasos antes del primer éxito con probabilidad p",
        "mezcla_cero": "con probabilidad p0, x = 0; si no, x ~ positivos",
    },
    "cluster": {"M0": M0, "maquinas_por_tipo": {str(k): v for k, v in MAQ_POR_TIPO.items()}, "GT": GT0},
    "clases": {str(c): {"k_min": a, "k_max": b} for c, (a, b) in CLASES.items()},
    "IA": spec_IA,
    "K": spec_K,
    "DUR": {str(c): {"exitoso": spec_DUR[(c, False)], "fallido": spec_DUR[(c, True)]} for c in range(1, 5)},
    "NF": {str(c): spec_NF[c] for c in range(1, 5)},
    "carga_ofrecida": {"umbral_hueco_ia_min": UMBRAL_HUECO_IA, "lambda_por_min": LAMBDA,
                       "rho_R3_datos": {str(int(m)): float(v) for m, v in zip(carga["M"], carga["rho_R3"])},
                       "rho_R3_fdp": {str(int(m)): float(v) for m, v in zip(carga["M"], carga["rho_R3_fdp"])}},
}
with open(DIR_RES / "fdp_params.json", "w", encoding="utf-8") as f:
    json.dump(fdp_params, f, ensure_ascii=False, indent=1)
print("\n[Parámetros guardados en results/fdp_params.json]")

# %% 11. Resumen: FDP elegidas
titulo("FDP ELEGIDAS")


def describir_spec(spec):
    if spec["tipo"] == "parametrica":
        nombres = (spec["shapes"].split(", ") if spec["shapes"] else []) + ["loc", "scale"]
        return spec["dist"], ", ".join(f"{n}={a:.4g}" for n, a in zip(nombres, spec["args"]))
    if spec["tipo"] == "geometrica":
        return "geométrica", f"p={spec['p']:.4f}"
    if spec["tipo"] == "mezcla_cero":
        dist, params = describir_spec(spec["positivos"])
        return f"mezcla: 0 o {dist}", f"p0={spec['p0']:.4f}; {params}"
    return "empírica", f"{len(spec['valores'])} valores"


resumen = []
for nombre, spec in ([("IA", spec_IA), ("K", spec_K)] +
                     [(f"DUR c{c} {NOMBRE_RES[r]}", spec_DUR[(c, r)]) for (c, r) in DUR] +
                     [(f"NF c{c}", spec_NF[c]) for c in NF]):
    dist, params = describir_spec(spec)
    fila_v = verif[verif["variable"] == nombre].iloc[0]
    ks = spec.get("ks", spec.get("positivos", {}).get("ks", np.nan))
    resumen.append(dict(variable=nombre, fdp=dist, parametros=params, ks=ks,
                        media_real=fila_v["media_real"], media_sim=fila_v["media_sim"],
                        error_media=fila_v["error_media"]))
resumen = pd.DataFrame(resumen)
print(resumen.round(4).to_string(index=False))
resumen.to_csv(DIR_TAB / "fdp_elegidas.csv", index=False)
