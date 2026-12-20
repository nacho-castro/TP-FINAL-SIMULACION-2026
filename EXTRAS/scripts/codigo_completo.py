# -*- coding: utf-8 -*-
"""
TP FINAL SIMULACIÓN - UTN FRBA
Clúster de GPUs compartido: colas con localidad, reparto de trabajos y reintentos

Simulación Evento a Evento: VERSIÓN OPTIMIZADA (motor con el que se corrieron los escenarios del paper).

La versión que se entrega es ENTREGA/codigo.py: sigue el diagrama de flujo paso a paso y da exactamente
los mismos resultados con la misma semilla (ver tests/test_simulacion.py, TestEquivalencia), pero es
unas 2,5 veces más lenta. Esta versión agrega, por velocidad: grupos de máquinas por GPUs libres,
borrado diferido en la cola, corridas en paralelo (multiprocessing) y registro del entorno; y, para los
tests, los parámetros verificar y traza. Las decisiones de modelado están en EXTRAS/docs/decisiones.md.

---------------- ESCENARIO ----------------
- Hay M máquinas de 2 y 8 GPUs (base: 321 de 2 y 231 de 8 = 2.490 GPUs).
- Llegan trabajos de entrenamiento. Cada uno pide K GPUs.
- Arranca solo si consigue las K GPUs al mismo tiempo.

Colocación local (usar la menor cantidad de máquinas):
- K <= 2     : una máquina con K libres (primero las de 2, si no una de 8)
- 2 < K <= 8 : una máquina de 8 con K libres
- K > 8      : ceil(K/8) máquinas de 8 totalmente libres (ocupa solo K GPUs)
- Entre máquinas del mismo tipo se elige la de menos GPUs libres (empate: menor índice).

Reglas:
- W: si el primero de la cola espera W min, puede arrancar repartido
     (en GPUs sueltas, tomando primero las máquinas con más libres).
     Duración = DUR * (1 + 0,15 * máquinas adicionales), adicionales = usadas - ceil(K/8)
- POL: FIFO estricto o FIFO con backfilling (uno de atrás se adelanta si entra local).
- R: si un intento falla y quedan reintentos, vuelve al final de la cola (TE nuevo).
     Si no quedan, se abandona.

---------------- VARIABLES ----------------
Datos      : IA, K, DUR(c, resultado), NF(c)          (results/fdp_params.json, generado por colab.py)
Control    : M, POL (categórica: FIFO / BF), W, R
Estado     : GL(m), NQ
Atributos  : trabajo en cola i: K(i), TE(i), RI(i), NF(i), ET(i)
             intento en ejecución j: ASIG(j, m) (+ los atributos del trabajo)
TEF        : TPLL, TPS(j) (heap), TPW
Resultado  : PEC(c), PEL(c), PET(c), PUG, PUG_util, PTR, PGF, PTA

---------------- METODOLOGÍA ----------------
Evento a evento. Unidad: minutos. TF = 10 años (5.256.000 min), con vaciamiento (TPLL = HV).
Ante eventos simultáneos se procesa primero Fin(j), después Llegada y por último Vence W.

Uso:
    python codigo_completo.py --escenarios todos --replicas 10 --tf 5256000
    python codigo_completo.py --escenarios 1 --replicas 1 --tf 100000      (corrida corta)
"""

import argparse
import heapq
import json
import math
import os
import sys
import time
from collections import deque
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy import stats

HV = float("inf")
TF_10_ANIOS = 5_256_000          # min
UMBRAL_PEL = 60                  # min: espera "larga"
ANIO = 525_600                   # min: horizonte de los diagnósticos de estabilidad
PENALIZACION_REPARTO = 0.15      # por máquina adicional
CLASES = (1, 2, 3, 4)
RUTA_PARAMS = Path(__file__).resolve().parents[2] / "ENTREGA" / "Codigo" / "results" / "fdp_params.json"

# =============================================================================
# ESCENARIOS
# =============================================================================
ESCENARIOS = {
    1: dict(nombre="Base", factor_M=1.0, POL="FIFO", W=30, R=3),
    2: dict(nombre="Nunca repartir (W = HV)", factor_M=1.0, POL="FIFO", W=HV, R=3),
    3: dict(nombre="Repartir enseguida (W = 0)", factor_M=1.0, POL="FIFO", W=0, R=3),
    4: dict(nombre="Espera larga (W = 240)", factor_M=1.0, POL="FIFO", W=240, R=3),
    5: dict(nombre="Backfilling", factor_M=1.0, POL="BF", W=30, R=3),
    6: dict(nombre="Backfilling con W = 0", factor_M=1.0, POL="BF", W=0, R=3),
    7: dict(nombre="Clúster reducido (0,8 M0)", factor_M=0.8, POL="FIFO", W=30, R=3),
    8: dict(nombre="Clúster ampliado (1,2 M0)", factor_M=1.2, POL="FIFO", W=30, R=3),
    9: dict(nombre="Sin reintentos (R = 0)", factor_M=1.0, POL="FIFO", W=30, R=0),
    # Escenario adicional (fase 4): respalda la recomendación final (BF sin reparto).
    10: dict(nombre="Backfilling sin reparto (BF, W = HV)", factor_M=1.0, POL="BF", W=HV, R=3),
}


def cargar_parametros(ruta=RUTA_PARAMS):
    """Lee los parámetros de las FDP generados por colab.py."""
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def composicion(params, factor):
    """Máquinas de 2 y de 8 GPUs para un clúster de factor * M0 (se escala cada tipo y se redondea)."""
    base = params["cluster"]["maquinas_por_tipo"]
    return round(base["2"] * factor), round(base["8"] * factor)


def clase_de(K):
    """Clase de trabajo: 1 (K = 1), 2 (2 a 4), 3 (5 a 8), 4 (K > 8)."""
    if K == 1:
        return 1
    if K <= 4:
        return 2
    if K <= 8:
        return 3
    return 4


# =============================================================================
# SUBRUTINAS GENERADORAS (transformada inversa, mismo método que colab.py)
# =============================================================================

def muestrear(spec, n, rng):
    """
    Genera n valores según la especificación de fdp_params.json:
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


class _Flujo:
    """Flujo de valores de una variable: genera por lotes (vectorizado) y entrega de a uno."""

    __slots__ = ("spec", "rng", "tam", "buf", "i")

    def __init__(self, spec, rng, tam):
        self.spec, self.rng, self.tam = spec, rng, tam
        self.buf, self.i = [], 0

    def siguiente(self):
        if self.i >= len(self.buf):
            self.buf, self.i = muestrear(self.spec, self.tam, self.rng).tolist(), 0
        v = self.buf[self.i]
        self.i += 1
        return v


class Generador:
    """
    Subrutinas generar_IA(), generar_K(), generar_NF(clase) y generar_DUR(clase, falla).
    Cada variable tiene su propio flujo de números aleatorios (derivado de la semilla), así que con la
    misma semilla todos los escenarios reciben la misma secuencia de trabajos (números aleatorios
    comunes), lo que reduce la varianza al comparar escenarios.
    """

    def __init__(self, params, semilla, tam_lote=8192):
        hijos = iter(np.random.SeedSequence(semilla).spawn(14))

        def flujo(spec):
            return _Flujo(spec, np.random.default_rng(next(hijos)), tam_lote)

        self._IA = flujo(params["IA"])
        self._K = flujo(params["K"])
        self._NF = {c: flujo(params["NF"][str(c)]) for c in CLASES}
        self._DUR = {(c, falla): flujo(params["DUR"][str(c)]["fallido" if falla else "exitoso"])
                     for c in CLASES for falla in (False, True)}

    def generar_IA(self):
        return self._IA.siguiente()

    def generar_K(self):
        return int(self._K.siguiente())

    def generar_NF(self, clase):
        return int(self._NF[clase].siguiente())

    def generar_DUR(self, clase, falla):
        return self._DUR[(clase, falla)].siguiente()


# =============================================================================
# SIMULACIÓN EVENTO A EVENTO
# =============================================================================

# Atributos de un trabajo en cola (lista mutable)
_ORDEN, _K, _CLASE, _TE, _RI, _NF, _ET, _ID, _EN_COLA = range(9)


def simular(n2, n8, POL, W, R, TF, gen, verificar=False, traza=None):
    """
    Simula el clúster con n2 máquinas de 2 GPUs y n8 de 8 GPUs.

    POL       : "FIFO" o "BF"
    W         : espera máxima del primero de la cola antes de poder repartir (HV = nunca)
    R         : reintentos máximos
    TF        : tiempo final de llegadas (después hay vaciamiento)
    gen       : objeto con generar_IA, generar_K, generar_NF(clase), generar_DUR(clase, falla)
    verificar : chequea los invariantes del estado después de cada evento (lento; para tests)
    traza     : lista donde se registran los eventos (para tests), o None

    Devuelve un dict con los resultados.
    """
    if POL not in ("FIFO", "BF"):
        raise ValueError("POL debe ser 'FIFO' o 'BF'")
    BF = POL == "BF"
    generar_IA, generar_K = gen.generar_IA, gen.generar_K
    generar_NF, generar_DUR = gen.generar_NF, gen.generar_DUR
    heappush, heappop = heapq.heappush, heapq.heappop

    # ---------------- Estado ----------------
    CAP = [2] * n2 + [8] * n8               # capacidad de cada máquina (parámetro)
    M = n2 + n8
    GT = 2 * n2 + 8 * n8
    GL = CAP[:]                             # GL(m): GPUs libres en la máquina m
    C2 = [set() for _ in range(3)]          # C2[g]: máquinas de 2 GPUs con g libres
    C8 = [set() for _ in range(9)]          # C8[g]: máquinas de 8 GPUs con g libres
    CUBO = [C2 if c == 2 else C8 for c in CAP]
    for m in range(M):
        CUBO[m][CAP[m]].add(m)
    GLT = GT                                # GPUs libres totales (= suma de GL)

    cola = deque()                          # cola FIFO (con borrado diferido de los adelantados)
    colaK = {}                              # K -> subcola FIFO de los trabajos que piden K (para BF)
    NQ = 0

    # ---------------- TEF ----------------
    T = 0.0
    TPLL = 0.0
    TPW = HV
    TPS = []                                # heap de (TPS(j), orden, trabajo, ASIG(j), falla)

    # ---------------- Acumuladores ----------------
    NT = NI = NTR = NTA = 0
    SGU = SGK = SGF = 0.0
    NIC = [0] * 5
    SEC = [0.0] * 5
    NEL = [0] * 5
    NTC = [0] * 5
    SET = [0.0] * 5
    SNQ = 0.0                               # integral de NQ en el tiempo (diagnóstico)
    NIC1A = [0] * 5                         # intentos iniciados durante el primer año
    SEC1A = [0.0] * 5                       # suma de esperas de esos intentos
    NQ_ANUAL = []                           # NQ al cumplirse cada año (mientras hay llegadas)
    proximo_corte = ANIO
    NQ_MAX = 0
    orden_cola = 0                          # número de entrada a la cola
    orden_evento = 0                        # desempate del heap

    # ---------------- Subrutinas del estado ----------------
    def ocupar(m, x):
        nonlocal GLT
        g = GL[m]
        cubo = CUBO[m]
        cubo[g].remove(m)
        GL[m] = g - x
        cubo[g - x].add(m)
        GLT -= x

    def liberar(asig):
        nonlocal GLT
        for m, x in asig:
            g = GL[m]
            cubo = CUBO[m]
            cubo[g].remove(m)
            GL[m] = g + x
            cubo[g + x].add(m)
            GLT += x

    def k_max_local():
        """Mayor K que entra local: CL(K) <=> K <= k_max_local()."""
        g8 = 8
        while g8 > 0 and not C8[g8]:
            g8 -= 1
        g2 = 2 if C2[2] else (1 if C2[1] else 0)
        return max(g2, g8, 8 * len(C8[8]))

    def colocar_local(K):
        """Colocación local con best fit. Supone CL(K). Devuelve ASIG = [(m, GPUs)]."""
        if K <= 2:
            for g in range(K, 3):
                if C2[g]:
                    m = min(C2[g])
                    ocupar(m, K)
                    return [(m, K)]
        if K <= 8:
            for g in range(K, 9):
                if C8[g]:
                    m = min(C8[g])
                    ocupar(m, K)
                    return [(m, K)]
        asig, resto = [], K
        for m in sorted(C8[8])[:(K + 7) // 8]:
            x = min(8, resto)
            ocupar(m, x)
            asig.append((m, x))
            resto -= x
        return asig

    def colocar_repartido(K):
        """Reparto en GPUs sueltas, primero las máquinas con más libres. Supone CR(K)."""
        asig, resto = [], K
        for g in range(8, 0, -1):
            candidatas = (C8[g] | C2[g]) if g <= 2 else C8[g]
            for m in sorted(candidatas):
                x = min(g, resto)
                ocupar(m, x)
                asig.append((m, x))
                resto -= x
                if resto == 0:
                    return asig
        raise AssertionError("colocar_repartido sin GPUs suficientes")

    def encolar(e):
        nonlocal NQ, NQ_MAX, orden_cola
        e[_ORDEN] = orden_cola
        orden_cola += 1
        e[_EN_COLA] = True
        cola.append(e)
        if BF:
            colaK.setdefault(e[_K], deque()).append(e)
        NQ += 1
        if NQ > NQ_MAX:
            NQ_MAX = NQ

    def primero():
        while not cola[0][_EN_COLA]:       # descartar los que arrancaron por backfilling
            cola.popleft()
        return cola[0]

    def arrancar(e, asig, repartido, adelantado):
        """Inicio de un intento: acumula esperas y GPU-min y programa TPS(j)."""
        nonlocal NQ, NI, NTR, SGU, SGK, SGF, orden_evento
        K, c = e[_K], e[_CLASE]
        e[_EN_COLA] = False
        NQ -= 1
        espera = T - e[_TE]
        NIC[c] += 1
        SEC[c] += espera
        if espera > UMBRAL_PEL:
            NEL[c] += 1
        e[_ET] += espera
        if T <= ANIO:
            NIC1A[c] += 1
            SEC1A[c] += espera
        falla = e[_RI] < e[_NF]
        DUR = generar_DUR(c, falla)
        if repartido:
            adicionales = max(0, len(asig) - (K + 7) // 8)
            D = DUR * (1 + PENALIZACION_REPARTO * adicionales)
            NTR += 1
        else:
            D = DUR
        NI += 1
        SGU += K * D
        SGK += K * DUR
        if falla:
            SGF += K * D
        heappush(TPS, (T + D, orden_evento, e, asig, falla))
        orden_evento += 1
        if verificar:
            assert sum(x for _, x in asig) == K, "un intento arrancó con una cantidad de GPUs distinta de K"
        if traza is not None:
            traza.append(dict(evento="inicio", T=T, trabajo=e[_ID], orden_cola=e[_ORDEN], K=K, espera=espera,
                              asig=list(asig), repartido=repartido, adelantado=adelantado, duracion=D,
                              falla=falla))

    def intentar_arranques():
        """Arranca al primero mientras se pueda; con BF, adelanta los que entran local. Reprograma TPW."""
        nonlocal TPW
        while NQ > 0:
            e = primero()
            K = e[_K]
            if K <= k_max_local():
                cola.popleft()
                arrancar(e, colocar_local(K), False, False)
            elif T >= e[_TE] + W and GLT >= K:
                cola.popleft()
                arrancar(e, colocar_repartido(K), True, False)
            else:
                break
        if BF and NQ > 0:
            while True:
                kmax = k_max_local()
                elegido = None
                for K, sub in colaK.items():
                    if K <= kmax:
                        while sub and not sub[0][_EN_COLA]:
                            sub.popleft()
                        if sub and (elegido is None or sub[0][_ORDEN] < elegido[_ORDEN]):
                            elegido = sub[0]
                if elegido is None:
                    break
                arrancar(elegido, colocar_local(elegido[_K]), False, True)
        if NQ > 0:
            limite = primero()[_TE] + W
            TPW = limite if T < limite else HV
        else:
            TPW = HV

    def chequear_invariantes():
        asignadas = sum(x for (_, _, _, asig, _) in TPS for _, x in asig)
        assert asignadas + GLT == GT, "GPUs asignadas + libres != total"
        assert sum(GL) == GLT, "GLT desactualizado"
        for m in range(M):
            assert 0 <= GL[m] <= CAP[m], f"GL({m}) fuera de rango"
            assert m in CUBO[m][GL[m]], f"máquina {m} en el grupo equivocado"
        assert sum(map(len, C2)) + sum(map(len, C8)) == M
        assert NQ == sum(1 for e in cola if e[_EN_COLA]), "NQ desactualizado"

    # ---------------- Bucle principal ----------------
    while True:
        tps = TPS[0][0] if TPS else HV
        t_prox = min(tps, TPLL, TPW)
        while t_prox >= proximo_corte and proximo_corte <= TF:
            NQ_ANUAL.append(NQ)             # NQ no cambia entre eventos
            proximo_corte += ANIO
        if tps <= TPLL and tps <= TPW:
            if tps == HV:
                break                       # sin eventos pendientes: fin del vaciamiento
            SNQ += NQ * (tps - T)
            T = tps
            # ---- Evento Fin(j) ----
            _, _, e, asig, falla = heappop(TPS)
            liberar(asig)
            if falla and e[_RI] < R:
                # El reintento entra como registro nuevo: el anterior puede seguir referenciado
                # (marcado fuera de cola) en las colas con borrado diferido.
                e = e[:]
                e[_RI] += 1
                e[_TE] = T
                encolar(e)
                if traza is not None:
                    traza.append(dict(evento="reintento", T=T, trabajo=e[_ID], TE=e[_TE], RI=e[_RI]))
            else:
                if falla:
                    NTA += 1
                c = e[_CLASE]
                SET[c] += e[_ET]
                NTC[c] += 1
                if traza is not None:
                    traza.append(dict(evento="fin", T=T, trabajo=e[_ID],
                                      resultado="abandono" if falla else "exito"))
        elif TPLL <= TPW:
            SNQ += NQ * (TPLL - T)
            T = TPLL
            # ---- Evento Llegada ----
            IA = generar_IA()
            TPLL = T + IA
            if TPLL > TF:
                TPLL = HV                   # vaciamiento
            K = generar_K()
            c = clase_de(K)
            NF = generar_NF(c)
            NT += 1
            encolar([0, K, c, T, 0, NF, 0.0, NT, True])
            if traza is not None:
                traza.append(dict(evento="llegada", T=T, trabajo=NT, K=K, NF=NF))
        else:
            SNQ += NQ * (TPW - T)
            T = TPW
            # ---- Evento Vence W ----
            TPW = HV
        intentar_arranques()
        if verificar:
            chequear_invariantes()

    # ---------------- Resultados ----------------
    def div(a, b):
        return a / b if b else float("nan")

    res = dict(NT=NT, NI=NI, NTR=NTR, NTA=NTA, T_fin=T, GT=GT,
               PUG=100 * div(SGU, GT * T), PUG_util=100 * div(SGK, GT * T),
               PTR=100 * div(NTR, NI), PGF=100 * div(SGF, SGU), PTA=100 * div(NTA, NT),
               NQ_prom=div(SNQ, T), NQ_max=NQ_MAX)
    for c in CLASES:
        res[f"PEC_{c}"] = div(SEC[c], NIC[c])
        res[f"PEL_{c}"] = 100 * div(NEL[c], NIC[c])
        res[f"PET_{c}"] = div(SET[c], NTC[c])
        res[f"NIC_{c}"] = NIC[c]
        res[f"PEC1A_{c}"] = div(SEC1A[c], NIC1A[c])
    for i, nq in enumerate(NQ_ANUAL, start=1):
        res[f"NQ_a{i}"] = nq
    return res


# =============================================================================
# ESCENARIOS Y RÉPLICAS
# =============================================================================
METRICAS = (["PEC_1", "PEC_2", "PEC_3", "PEC_4", "PEL_1", "PEL_2", "PEL_3", "PEL_4",
             "PET_1", "PET_2", "PET_3", "PET_4", "PUG", "PUG_util", "PTR", "PGF", "PTA",
             "PEC1A_1", "PEC1A_2", "PEC1A_3", "PEC1A_4", "NQ_prom", "NQ_max", "NT", "NI", "T_fin"]
            + [f"NQ_a{i}" for i in range(1, 11)])


def correr_replica(args):
    """Corre una réplica de un escenario. args = (escenario, réplica, TF, semilla_base, ruta_params)."""
    num, replica, TF, semilla_base, ruta = args
    params = cargar_parametros(ruta)
    esc = ESCENARIOS[num]
    n2, n8 = composicion(params, esc["factor_M"])
    gen = Generador(params, semilla_base + replica)   # misma semilla en todos los escenarios
    t0 = time.perf_counter()
    res = simular(n2, n8, esc["POL"], esc["W"], esc["R"], TF, gen)
    res.update(escenario=num, nombre=esc["nombre"], replica=replica, semilla=semilla_base + replica,
               M=n2 + n8, segundos=time.perf_counter() - t0)
    return res


def resumir(filas):
    """Media e intervalo de confianza del 95% (t de Student) por escenario."""
    import pandas as pd
    df = pd.DataFrame(filas)
    salida = []
    for num, g in df.groupby("escenario"):
        n = len(g)
        fila = dict(escenario=num, nombre=g["nombre"].iloc[0], replicas=n)
        t = stats.t.ppf(0.975, n - 1) if n > 1 else float("nan")
        for m in METRICAS:
            if m not in g:
                continue                    # p. ej., NQ_a10 en corridas cortas
            x = g[m].astype(float)
            fila[m] = x.mean()
            fila[f"{m}_ic95"] = t * x.std(ddof=1) / math.sqrt(n) if n > 1 else float("nan")
        salida.append(fila)
    return pd.DataFrame(salida)


def hardware():
    """Modelo de procesador, núcleos físicos y memoria (Windows; en otro sistema devuelve lo disponible)."""
    info = dict(procesador_modelo=None, nucleos_fisicos=None, memoria_gb=None)
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        info["procesador_modelo"] = winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
        import ctypes

        class _MEM(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = _MEM()
        m.dwLength = ctypes.sizeof(_MEM)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        info["memoria_gb"] = round(m.ullTotalPhys / 2**30, 1)
        buf = ctypes.c_ulong(0)
        ctypes.windll.kernel32.GetLogicalProcessorInformationEx(0, None, ctypes.byref(buf))
        raw = ctypes.create_string_buffer(buf.value)
        if ctypes.windll.kernel32.GetLogicalProcessorInformationEx(0, raw, ctypes.byref(buf)):
            n, off = 0, 0
            while off < buf.value:
                size = int.from_bytes(raw.raw[off + 4:off + 8], "little")
                n += 1
                off += size
            info["nucleos_fisicos"] = n
    except Exception:
        pass
    return info


def guardar_entorno(ruta, a, segundos, filas):
    """Registra versiones, hardware y tiempos de la corrida (para la sección Entorno del paper)."""
    import platform
    import matplotlib
    import pandas as pd
    import scipy
    try:
        from importlib.metadata import version
        v_fitter = version("fitter")
    except Exception:
        v_fitter = None
    entorno = dict(python=platform.python_version(), sistema=platform.platform(), procesador=platform.processor(),
                   **hardware(),
                   nucleos_logicos=os.cpu_count(), procesos=a.procesos, numpy=np.__version__, pandas=pd.__version__,
                   scipy=scipy.__version__, matplotlib=matplotlib.__version__, fitter=v_fitter,
                   escenarios=sorted({f['escenario'] for f in filas}), replicas=a.replicas, primera_replica=a.desde,
                   tf_min=a.tf,
                   semilla_base=a.semilla, segundos_totales=segundos,
                   segundos_por_corrida_prom=float(np.mean([f['segundos'] for f in filas])),
                   trabajos_por_corrida_prom=float(np.mean([f['NT'] for f in filas])))
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(entorno, f, ensure_ascii=False, indent=1)


def main():
    p = argparse.ArgumentParser(description="Simulación del clúster de GPUs (evento a evento)")
    p.add_argument("--escenarios", nargs="+", required=True, help="números 1 a 10, o 'todos'")
    p.add_argument("--replicas", type=int, default=10)
    p.add_argument("--desde", type=int, default=0,
                   help="índice de la primera réplica (semilla = semilla base + réplica); sirve para agregar réplicas")
    p.add_argument("--tf", type=float, default=TF_10_ANIOS, help="tiempo final en minutos")
    p.add_argument("--semilla", type=int, default=2026)
    p.add_argument("--procesos", type=int, default=os.cpu_count())
    p.add_argument("--salida", default="results/tables/escenarios",
                   help="prefijo de los CSV (se agrega _replicas.csv y _resumen.csv)")
    a = p.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    nums = list(ESCENARIOS) if a.escenarios == ["todos"] else [int(x) for x in a.escenarios]

    tareas = [(n, r, a.tf, a.semilla, str(RUTA_PARAMS)) for n in nums for r in range(a.desde, a.desde + a.replicas)]
    print(f"{len(tareas)} corridas (escenarios {nums}, {a.replicas} réplicas desde la {a.desde}, TF = {a.tf:,.0f} min) "
          f"en {a.procesos} procesos")
    t0 = time.perf_counter()
    with Pool(a.procesos) as pool:
        filas = []
        for res in pool.imap_unordered(correr_replica, tareas):
            filas.append(res)
            print(f"  escenario {res['escenario']} réplica {res['replica']}: {res['segundos']:.1f} s "
                  f"(NT = {res['NT']:,}, PUG = {res['PUG']:.1f}%, NQ máx = {res['NQ_max']:,})", flush=True)
    print(f"Tiempo total: {time.perf_counter() - t0:.1f} s")

    import pandas as pd
    Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
    guardar_entorno(f"{a.salida}_entorno.json", a, time.perf_counter() - t0, filas)
    pd.DataFrame(filas).sort_values(["escenario", "replica"]).to_csv(f"{a.salida}_replicas.csv", index=False)
    resumen = resumir(filas)
    resumen.to_csv(f"{a.salida}_resumen.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_columns", 50):
        print(resumen[["escenario", "nombre", "PEC_1", "PEC_4", "PEL_1", "PUG", "PTR", "PGF", "PTA"]].round(2))


if __name__ == "__main__":
    main()
