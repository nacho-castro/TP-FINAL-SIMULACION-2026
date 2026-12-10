"""
Resultados de los escenarios (fase 3): clasificación de réplicas, tablas y figuras para el paper.

Lee las réplicas que genera codigo.py (results/tables/escenarios_replicas.csv y, si existe,
escenarios_extra_replicas.csv) y produce:

- results/tables/colapso_por_replica.csv: régimen de cada réplica (estable o colapsada) y año del colapso.
- results/tables/resultados_escenarios.csv: por escenario y régimen, media e IC 95% de cada métrica, y
  proporción de réplicas colapsadas con su IC 95% exacto (Clopper-Pearson).
- Graficos/cola_anual.png: trabajos en cola al final de cada año, por réplica (escenarios 1, 3 y 7).
- Graficos/espera_por_clase.png: espera promedio por intento y clase en los escenarios de W y POL.
- Graficos/colapso_por_escenario.png: proporción de réplicas colapsadas por escenario (IC 95% exacto).
- Graficos/utilizacion_por_escenario.png: PUG, PUG_util y GPU-horas fallidas por escenario.

Criterio de colapso (EXTRAS/docs/decisiones.md, D26): una réplica colapsa si al final de algún año hay
más de UMBRAL_COLAPSO trabajos en cola. En las réplicas estables la cola al final de cada año es
casi siempre 0 (aunque puede tener picos transitorios de alrededor de 1.000 trabajos con W = HV) y en
las colapsadas supera los cientos de miles al año 10, así que el umbral no es sensible.

Uso:  python resultados.py
"""

import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
import pandas as pd
from scipy import stats

RAIZ = Path(__file__).resolve().parent
TABLAS = RAIZ / "results" / "tables"
GRAFICOS = RAIZ / "Graficos"

UMBRAL_COLAPSO = 1000            # trabajos en cola al final de un año
ANIOS = 10
COL_NQ = [f"NQ_a{i}" for i in range(1, ANIOS + 1)]
METRICAS = (["PEC_1", "PEC_2", "PEC_3", "PEC_4", "PEL_1", "PEL_2", "PEL_3", "PEL_4",
             "PET_1", "PET_2", "PET_3", "PET_4", "PUG", "PUG_util", "PTR", "PGF", "PTA",
             "PGF_capacidad", "PEC1A_1", "PEC1A_2", "PEC1A_3", "PEC1A_4", "NQ_prom", "NQ_max"] + COL_NQ)

# Colores (mismos que colab.py; validados con la skill de visualización)
AZUL = "#257de0"        # réplicas estables
NARANJA = "#f47230"     # réplicas colapsadas
RAMPA_CLASES = ["#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]   # clases 1 a 4 (ordinal)
TEXTO, TEXTO_2, GRILLA = "#191919", "#666666", "#e6e6e6"


def cargar_replicas():
    partes = [pd.read_csv(TABLAS / "escenarios_replicas.csv")]
    for nombre in ("escenarios_bfhv_replicas.csv",):  # escenario 10 (fase 4)
        if (TABLAS / nombre).exists():
            partes.append(pd.read_csv(TABLAS / nombre))
    extra = TABLAS / "escenarios_extra_replicas.csv"
    if extra.exists():
        partes.append(pd.read_csv(extra))
    df = pd.concat(partes, ignore_index=True)
    dup = df.duplicated(["escenario", "replica"])
    assert not dup.any(), "hay réplicas repetidas (misma semilla)"
    return df.sort_values(["escenario", "replica"]).reset_index(drop=True)


def clasificar(df):
    # GPU-horas de intentos fallidos como % de la capacidad total (GT · T_fin) = PGF · PUG / 100
    df["PGF_capacidad"] = df["PGF"] * df["PUG"] / 100
    nq = df[COL_NQ].to_numpy(dtype=float)
    supera = np.nan_to_num(nq, nan=0.0) > UMBRAL_COLAPSO
    df["regimen"] = np.where(supera.any(axis=1), "colapsada", "estable")
    primer = np.where(supera.any(axis=1), supera.argmax(axis=1) + 1, 0)
    df["anio_colapso"] = pd.array(np.where(primer > 0, primer, pd.NA), dtype="Int64")
    return df


def media_ic(x):
    x = x.astype(float).dropna()
    n = len(x)
    if n == 0:
        return float("nan"), float("nan")
    if n == 1:
        return float(x.iloc[0]), float("nan")
    t = stats.t.ppf(0.975, n - 1)
    return float(x.mean()), float(t * x.std(ddof=1) / math.sqrt(n))


def resumir(df):
    filas = []
    for num, g in df.groupby("escenario"):
        n, n_col = len(g), int((g["regimen"] == "colapsada").sum())
        anios = sorted(g["anio_colapso"].dropna().astype(int).tolist())
        base = dict(escenario=num, nombre=g["nombre"].iloc[0], replicas=n, colapsadas=n_col,
                    pct_colapsadas=100 * n_col / n,
                    pct_colapsadas_ic_inf=100 * (stats.beta.ppf(0.025, n_col, n - n_col + 1) if n_col > 0 else 0.0),
                    pct_colapsadas_ic_sup=100 * (stats.beta.ppf(0.975, n_col + 1, n - n_col) if n_col < n else 1.0),
                    anios_colapso=" ".join(map(str, anios)))
        for regimen in ("todas", "estable", "colapsada"):
            sub = g if regimen == "todas" else g[g["regimen"] == regimen]
            fila = dict(base, regimen=regimen, n=len(sub))
            for m in METRICAS:
                fila[m], fila[f"{m}_ic95"] = media_ic(sub[m]) if len(sub) else (float("nan"),) * 2
            filas.append(fila)
    return pd.DataFrame(filas)


def numero_es(x, _pos=None):
    """Formato de eje en español: coma decimal y punto de miles."""
    s = f"{x:,.2f}".rstrip("0").rstrip(".")
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def estilo(ax):
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    for lado in ("left", "bottom"):
        ax.spines[lado].set_color("#999999")
    ax.tick_params(colors=TEXTO_2, labelsize=9)
    ax.grid(axis="y", color=GRILLA, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(numero_es))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(numero_es))


def figura_cola_anual(df, ruta):
    escenarios = [(1, "Escenario 1: base (W = 30)"), (3, "Escenario 3: W = 0"),
                  (7, "Escenario 7: clúster reducido (0,8·M0)")]
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2), sharey=True)
    anios = np.arange(0, ANIOS + 1)
    for ax, (num, titulo) in zip(axes, escenarios):
        g = df[df["escenario"] == num]
        for regimen, color, z in (("estable", AZUL, 2), ("colapsada", NARANJA, 3)):
            for _, r in g[g["regimen"] == regimen].iterrows():
                y = np.r_[0.0, r[COL_NQ].to_numpy(dtype=float)] / 1000
                ax.plot(anios, y, color=color, linewidth=1.2, alpha=0.8, zorder=z)
        n_col = int((g["regimen"] == "colapsada").sum())
        ax.set_title(f"{titulo}\n{n_col} de {len(g)} réplicas colapsadas", fontsize=10.5, color=TEXTO)
        ax.set_xlabel("Año simulado", fontsize=9.5, color=TEXTO)
        ax.set_xticks(anios[::2])
        estilo(ax)
    axes[0].set_ylabel("Trabajos en cola al final del año (miles)", fontsize=9.5, color=TEXTO)
    leyenda = [plt.Line2D([], [], color=AZUL, linewidth=2, label="Réplica estable"),
               plt.Line2D([], [], color=NARANJA, linewidth=2, label="Réplica colapsada")]
    axes[0].legend(handles=leyenda, frameon=False, fontsize=9, loc="upper left")
    fig.suptitle("Trabajos en cola al final de cada año, por réplica", fontsize=12.5,
                 fontweight="bold", color=TEXTO)
    fig.text(0.01, 0.01, f"Colapso: más de {UMBRAL_COLAPSO:,} trabajos en cola al final de algún año. "
             "Cada línea es una réplica de 10 años.".replace(",", "."), fontsize=8.5, color=TEXTO_2)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(ruta, dpi=200)
    plt.close(fig)


def figura_espera_por_clase(res, ruta):
    casos = [(2, "2: FIFO, W = HV"), (4, "4: FIFO, W = 240"), (1, "1: FIFO, W = 30 (estables)"),
             (3, "3: FIFO, W = 0 (estables)"), (5, "5: BF, W = 30"), (6, "6: BF, W = 0"), (10, "10: BF, W = HV")]
    est = res[res["regimen"] == "estable"].set_index("escenario")
    fig, ax = plt.subplots(figsize=(8, 4.6))
    alto = 0.19
    y0 = np.arange(len(casos))[::-1]
    for c in range(1, 5):
        vals = [est.loc[num, f"PEC_{c}"] for num, _ in casos]
        ics = [est.loc[num, f"PEC_{c}_ic95"] for num, _ in casos]
        y = y0 + (1.5 - (c - 1)) * alto
        ax.barh(y, vals, height=alto * 0.9, color=RAMPA_CLASES[c - 1], xerr=ics,
                error_kw=dict(ecolor="#555555", elinewidth=0.8, capsize=2),
                label=["Clase 1 (K = 1)", "Clase 2 (K = 2 a 4)", "Clase 3 (K = 5 a 8)", "Clase 4 (K > 8)"][c - 1])
    ax.set_xlabel("Espera promedio en cola por intento, PEC (min)", fontsize=9.5, color=TEXTO)
    estilo(ax)
    ax.set_xlim(left=0)
    ax.set_yticks(y0)
    ax.set_yticklabels([t for _, t in casos], fontsize=9.5, color=TEXTO)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRILLA, linewidth=0.8)
    ax.legend(frameon=False, fontsize=9, loc="center right")
    ax.set_title("Espera promedio por clase según W y la política de cola\n"
                 "(media de las réplicas estables, con IC 95%)", fontsize=11.5, fontweight="bold", color=TEXTO)
    fig.tight_layout()
    fig.savefig(ruta, dpi=200)
    plt.close(fig)


def etiqueta(num, nombre):
    return f"{num}. {nombre}"


def figura_colapso(res, ruta):
    """Proporción de réplicas colapsadas por escenario, con IC 95% exacto (Clopper-Pearson)."""
    t = res[res["regimen"] == "todas"].sort_values("escenario")
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    y = np.arange(len(t))[::-1]
    p = t["pct_colapsadas"].to_numpy()
    err = np.vstack([p - t["pct_colapsadas_ic_inf"].to_numpy(), t["pct_colapsadas_ic_sup"].to_numpy() - p])
    colores = [NARANJA if v > 0 else AZUL for v in p]
    ax.barh(y, p, height=0.6, color=colores, xerr=err,
            error_kw=dict(ecolor="#555555", elinewidth=0.8, capsize=3))
    for yi, (_, r) in zip(y, t.iterrows()):
        ax.text(min(r["pct_colapsadas_ic_sup"], 100) + 1.5, yi,
                f"{int(r['colapsadas'])}/{int(r['replicas'])}", va="center", fontsize=8.5, color=TEXTO_2)
    estilo(ax)
    ax.set_yticks(y)
    ax.set_yticklabels([etiqueta(n, m) for n, m in zip(t["escenario"], t["nombre"])], fontsize=9, color=TEXTO)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRILLA, linewidth=0.8)
    ax.set_xlim(0, 112)
    ax.set_xlabel("Réplicas colapsadas (%)", fontsize=9.5, color=TEXTO)
    fig.suptitle("Réplicas de 10 años que colapsan, por escenario", fontsize=11.5, fontweight="bold", color=TEXTO)
    ax.set_title("Barras de error: IC 95% exacto. A la derecha: colapsadas / réplicas.", fontsize=9, color=TEXTO_2)
    fig.tight_layout()
    fig.savefig(ruta, dpi=200)
    plt.close(fig)


def figura_utilizacion(res, ruta):
    """PUG, PUG_util y GPU-horas fallidas (% de capacidad): réplicas estables (colapsadas en el 7)."""
    filas = []
    for num, g in res.groupby("escenario"):
        reg = "estable" if (g["regimen"] == "estable").any() and int(g["n"][g["regimen"] == "estable"].iloc[0]) > 0 \
            else "colapsada"
        filas.append(g[g["regimen"] == reg].iloc[0].to_dict() | dict(reg_usado=reg))
    t = pd.DataFrame(filas).sort_values("escenario")
    fig, ax = plt.subplots(figsize=(9, 4.8))
    x = np.arange(len(t))
    ancho = 0.27
    series = [("PUG", "PUG (total, con penalización)", "#0e3d7e"),
              ("PUG_util", "PUG_util (sin penalización por reparto)", "#338ced"),
              ("PGF_capacidad", "GPU-horas en intentos fallidos (% de capacidad)", NARANJA)]
    for i, (m, lab, col) in enumerate(series):
        ax.bar(x + (i - 1) * ancho, t[m], width=ancho * 0.92, color=col, label=lab,
               yerr=t[f"{m}_ic95"].fillna(0), error_kw=dict(ecolor="#555555", elinewidth=0.8, capsize=2))
    estilo(ax)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{n}" + ("*" if r == "colapsada" else "") for n, r in zip(t["escenario"], t["reg_usado"])],
                       fontsize=9.5, color=TEXTO)
    ax.set_xlabel("Escenario", fontsize=9.5, color=TEXTO)
    ax.set_ylabel("% de la capacidad (GPU · tiempo)", fontsize=9.5, color=TEXTO)
    ax.set_ylim(0, 125)
    ax.set_yticks([0, 20, 40, 60, 80, 100])
    ax.legend(frameon=False, fontsize=8.5, loc="upper center", ncol=2)
    ax.set_title("Utilización de GPUs por escenario (media de las réplicas estables, IC 95%)",
                 fontsize=11.5, fontweight="bold", color=TEXTO)
    fig.text(0.01, 0.01, "* Escenario 7: todas las réplicas colapsan; se muestran sus medias (no son valores "
             "de estado estacionario).", fontsize=8, color=TEXTO_2)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(ruta, dpi=200)
    plt.close(fig)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    df = clasificar(cargar_replicas())
    df[["escenario", "nombre", "replica", "semilla", "regimen", "anio_colapso", "NQ_max"] + COL_NQ].to_csv(
        TABLAS / "colapso_por_replica.csv", index=False)
    res = resumir(df)
    res.to_csv(TABLAS / "resultados_escenarios.csv", index=False)
    figura_cola_anual(df, GRAFICOS / "cola_anual.png")
    figura_espera_por_clase(res, GRAFICOS / "espera_por_clase.png")
    figura_colapso(res, GRAFICOS / "colapso_por_escenario.png")
    figura_utilizacion(res, GRAFICOS / "utilizacion_por_escenario.png")

    # Chequeo de la separación entre regímenes (justifica el umbral)
    est, col = df[df["regimen"] == "estable"], df[df["regimen"] == "colapsada"]
    print(f"Cola al final de año, máximo en réplicas estables: {est[COL_NQ].max().max():,.0f}")
    print(f"Pico de cola (NQ_max) en réplicas estables: {est['NQ_max'].max():,.0f}")
    print(f"NQ al año 10 mínimo en réplicas colapsadas: {col['NQ_a10'].min():,.0f}")
    pd.set_option("display.width", 220)
    print(res[res["regimen"] != "todas"][["escenario", "regimen", "n", "colapsadas", "anios_colapso",
                                          "PEC_1", "PEC_4", "PEL_1", "PUG", "PUG_util", "PTR", "PGF", "PTA"]]
          .round(3).to_string(index=False))


if __name__ == "__main__":
    main()
