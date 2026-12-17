"""
TP FINAL SIMULACIÓN - UTN FRBA
Clúster de GPUs compartido: colas con localidad, reparto de trabajos y reintentos.

Modelo de simulación Evento a Evento. El código sigue el diagrama de flujo (Diagrama/diagrama_flujo.jpg)
y el de subrutinas (Diagrama/subrutinas.jpg).

Este archivo solo DEFINE el modelo (constantes, escenarios, generadores y la simulación). No corre nada
al importarlo: los escenarios se corren desde Simulacion.ipynb, que hace `import codigo`.

Escenario
- Hay M máquinas de 2 y 8 GPUs (base: 321 de 2 y 231 de 8 = 2.490 GPUs).
- Llegan trabajos de entrenamiento. Cada uno pide K GPUs y arranca solo si consigue las K a la vez.

Colocación local (la menor cantidad de máquinas):
- K <= 2     : una máquina con K libres (primero las de 2; si no hay, una de 8)
- 2 < K <= 8 : una máquina de 8 con K libres
- K > 8      : ceil(K/8) máquinas de 8 totalmente libres
- Entre máquinas del mismo tipo, la de menos GPUs libres (best fit; empate: menor número de máquina).

Reglas:
- W  : si el primero de la cola lleva W min esperando desde que entró a la cola (TE), puede arrancar
       repartido en GPUs sueltas (primero las máquinas con más libres).
       Duración = DUR * (1 + 0,15 * máquinas adicionales), con máquinas adicionales = máquinas usadas - ceil(K/8).
- POL: FIFO estricto ("FIFO") o FIFO con backfilling sin reserva ("BF": uno de atrás se adelanta si entra local).
- R  : si un intento falla y quedan reintentos, el trabajo vuelve al final de la cola (TE = T).
       Si no quedan, se abandona.

Variables
Datos      : IA, K, NF(c), DUR(c, falla)       (results/fdp_params.json, generado por colab.py)
Control    : M, POL (categórica: FIFO / BF), W, R
Estado     : GL(m), NQ
Atributos  : trabajo en cola: K, c, TE, RI, NF, ET
             intento en ejecución j: ASIG(j, m) y el trabajo que ejecuta (K, c, RI, NF, ET)
TEF        : TPLL, TPS(j), TPW
Resultados : PEC(c), PEL(c) y PTR se calculan por intento; PET(c) y PTA por trabajo; PUG, PUG_util, PGF.
             La penalidad por reparto (% de la capacidad) es PUG - PUG_util.

Unidad: minutos. TF = 10 años (5.256.000 min), con vaciamiento (TPLL = HV).
Ante eventos simultáneos se procesa primero Fin(j), después Llegada y por último Vence W.

Uso:  python codigo.py      (corre una réplica del escenario base y muestra los resultados)
"""

import heapq
import json
import math
import time
from collections import deque
from pathlib import Path

import numpy as np
from scipy import stats

HV = float("inf")
TF = 5_256_000                   # min (10 años)
ANIO = 525_600                   # min
UMBRAL_PEL = 60                  # min: espera "larga"
PENALIZACION_REPARTO = 0.15      # por máquina adicional
CLASES = (1, 2, 3, 4)
RUTA_PARAMS = Path("results") / "fdp_params.json"   # relativo a la carpeta ENTREGA/

# ====================================================================================================
# Escenarios (variables de control)
# ====================================================================================================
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
    10: dict(nombre="Backfilling sin reparto (BF, W = HV)", factor_M=1.0, POL="BF", W=HV, R=3),
    11: dict(nombre="Un reintento (R = 1)", factor_M=1.0, POL="FIFO", W=30, R=1),
    12: dict(nombre="Clúster reducido sin reparto (0,8 M0, W = HV)", factor_M=0.8, POL="FIFO", W=HV, R=3),
}

# ====================================================================================================
# Parámetros, composición del clúster y clases
# ====================================================================================================
def cargar_parametros(ruta=RUTA_PARAMS):
    """Lee los parámetros de las FDP generados por colab.py."""
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def composicion(params, factor):
    """Máquinas de 2 y de 8 GPUs para un clúster de factor * M0."""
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

# ====================================================================================================
# Subrutinas generadoras (transformada inversa, mismo método que colab.py)
# ====================================================================================================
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


class Generador:
    """
    Subrutinas generar_IA(), generar_K(), generar_NF(clase) y generar_DUR(clase, falla).
    Cada variable tiene su propio flujo de números aleatorios (derivado de la semilla): con la misma
    semilla todos los escenarios reciben la misma secuencia de trabajos (números aleatorios comunes).
    Por velocidad, los valores se generan de a LOTE y se entregan de a uno.
    """
    LOTE = 8192

    def __init__(self, params, semilla):
        claves = (["IA", "K"] + [("NF", c) for c in CLASES]
                  + [("DUR", c, falla) for c in CLASES for falla in (False, True)])
        specs = ([params["IA"], params["K"]] + [params["NF"][str(c)] for c in CLASES]
                 + [params["DUR"][str(c)]["fallido" if falla else "exitoso"]
                    for c in CLASES for falla in (False, True)])
        semillas = np.random.SeedSequence(semilla).spawn(len(claves))
        self.spec = dict(zip(claves, specs))
        self.rng = {clave: np.random.default_rng(s) for clave, s in zip(claves, semillas)}
        self.pendientes = {clave: [] for clave in claves}

    def _siguiente(self, clave):
        if not self.pendientes[clave]:
            lote = muestrear(self.spec[clave], self.LOTE, self.rng[clave]).tolist()
            self.pendientes[clave] = lote[::-1]          # se entregan en orden con pop()
        return self.pendientes[clave].pop()

    def generar_IA(self):
        return self._siguiente("IA")

    def generar_K(self):
        return int(self._siguiente("K"))

    def generar_NF(self, clase):
        return int(self._siguiente(("NF", clase)))

    def generar_DUR(self, clase, falla):
        return self._siguiente(("DUR", clase, falla))

# ====================================================================================================
# Simulación evento a evento
# ====================================================================================================
def simular(n2, n8, POL, W, R, TF, gen):
    """
    Simula el clúster con n2 máquinas de 2 GPUs (m = 0 .. n2-1) y n8 de 8 GPUs (m = n2 .. M-1).
    gen: objeto con generar_IA(), generar_K(), generar_NF(clase) y generar_DUR(clase, falla).
    Devuelve un dict con los resultados.
    """
    M = n2 + n8
    CAP = np.array([2] * n2 + [8] * n8)     # capacidad de cada máquina
    GT = int(CAP.sum())                     # GPUs totales

    # ---------------- Condiciones iniciales ----------------
    # Estado
    GL = CAP.copy()                         # GL(m): GPUs libres en la máquina m
    NQ = 0                                  # trabajos en cola
    cola = deque()                          # trabajos en cola, en orden de llegada
    # TEF
    T = 0.0
    TPLL = 0.0
    TPW = HV
    TPS = []                                # heap de (TPS(j), nro, trabajo, ASIG(j), falla)
    nro_intento = 0                         # desempate entre TPS(j) iguales
    # Acumuladores
    NT = NI = NTR = NTA = 0                 # trabajos, intentos, intentos repartidos, abandonos
    SGU = SGK = SGF = 0.0                   # GPU-min usados, GPU-min sin penalización, GPU-min fallidos
    NIC = [0] * 5                           # intentos iniciados por clase
    SEC = [0.0] * 5                         # suma de esperas por clase
    NEL = [0] * 5                           # intentos con espera > 60 min por clase
    NTC = [0] * 5                           # trabajos terminados por clase
    SET = [0.0] * 5                         # suma de esperas totales por trabajo, por clase
    # Diagnóstico de estabilidad (para detectar réplicas en que la cola crece sin límite)
    SNQ = 0.0                               # integral de NQ en el tiempo
    NQ_MAX = 0
    NQ_ANUAL = []                           # NQ al cumplirse cada año simulado
    proximo_anio = ANIO
    NIC1A = [0] * 5                         # intentos iniciados en el primer año, por clase
    SEC1A = [0.0] * 5                       # suma de sus esperas

    # ---------------- Subrutinas de colocación ----------------
    def CL(K):
        """¿Entra local? (con las GPUs libres de ahora)"""
        if K <= 2:
            return GL[:n2].max(initial=0) >= K or GL[n2:].max(initial=0) >= K
        if K <= 8:
            return GL[n2:].max(initial=0) >= K
        return np.count_nonzero(GL[n2:] == 8) >= math.ceil(K / 8)

    def CR(K):
        """¿Entra repartido? (GPUs libres totales >= K)"""
        return GL.sum() >= K

    def mejor_ajuste(desde, hasta, K):
        """Máquina entre desde y hasta-1 con menos GPUs libres entre las que tienen al menos K (o None)."""
        libres = GL[desde:hasta]
        candidatas = np.flatnonzero(libres >= K)
        if candidatas.size == 0:
            return None
        return desde + int(candidatas[np.argmin(libres[candidatas])])

    def colocar_local(K):
        """Colocación local. Supone CL(K). Ocupa las GPUs y devuelve ASIG = [(m, GPUs)]."""
        if K <= 2:
            m = mejor_ajuste(0, n2, K)
            if m is None:
                m = mejor_ajuste(n2, M, K)
            asig = [(m, K)]
        elif K <= 8:
            asig = [(mejor_ajuste(n2, M, K), K)]
        else:
            libres8 = n2 + np.flatnonzero(GL[n2:] == 8)[:math.ceil(K / 8)]
            asig, resto = [], K
            for m in libres8.tolist():
                x = min(8, resto)
                asig.append((m, x))
                resto -= x
        for m, x in asig:
            GL[m] -= x
        return asig

    def colocar_repartido(K):
        """Reparto en GPUs sueltas, primero las máquinas con más libres. Supone CR(K)."""
        asig, resto = [], K
        for m in np.argsort(-GL, kind="stable").tolist():
            x = min(int(GL[m]), resto)
            asig.append((m, x))
            resto -= x
            if resto == 0:
                break
        for m, x in asig:
            GL[m] -= x
        return asig

    # ---------------- Subrutinas de arranque ----------------
    def arrancar(e, asig, repartido):
        """Inicio de un intento del trabajo e (ya sacado de la cola) en las GPUs ASIG."""
        nonlocal NQ, NI, NTR, SGU, SGK, SGF, nro_intento
        K, c = e["K"], e["c"]
        NQ -= 1
        espera = T - e["TE"]
        e["ET"] += espera
        SEC[c] += espera
        NIC[c] += 1
        if espera > UMBRAL_PEL:
            NEL[c] += 1
        if T <= ANIO:
            NIC1A[c] += 1
            SEC1A[c] += espera
        falla = e["RI"] < e["NF"]
        DUR = gen.generar_DUR(c, falla)
        if repartido:
            adicionales = max(0, len(asig) - math.ceil(K / 8))
            D = DUR * (1 + PENALIZACION_REPARTO * adicionales)
            NTR += 1
        else:
            D = DUR
        NI += 1
        SGU += K * D
        SGK += K * DUR
        if falla:
            SGF += K * D
        heapq.heappush(TPS, (T + D, nro_intento, e, asig, falla))     # TPS(j) = T + D
        nro_intento += 1

    def intentar_arranques():
        """Arranca al primero de la cola mientras se pueda; con BF, adelanta los que entran local."""
        nonlocal TPW
        while NQ > 0:
            e = cola[0]
            if CL(e["K"]):
                cola.popleft()
                arrancar(e, colocar_local(e["K"]), repartido=False)
            elif T >= e["TE"] + W and CR(e["K"]):
                cola.popleft()
                arrancar(e, colocar_repartido(e["K"]), repartido=True)
            else:
                break
        if POL == "BF":
            i = 1                           # el primero ya se probó: busca desde el segundo
            while i < len(cola):
                e = cola[i]
                if CL(e["K"]):
                    del cola[i]
                    arrancar(e, colocar_local(e["K"]), repartido=False)
                else:
                    i += 1
        if NQ > 0 and T < cola[0]["TE"] + W:
            TPW = cola[0]["TE"] + W
        else:
            TPW = HV

    # ---------------- Bucle principal ----------------
    while True:
        tps = TPS[0][0] if TPS else HV      # TPS(j*): el menor
        while min(tps, TPLL, TPW) >= proximo_anio and proximo_anio <= TF:
            NQ_ANUAL.append(NQ)             # NQ no cambia entre eventos
            proximo_anio += ANIO

        if tps <= TPLL and tps <= TPW:
            # ---- Evento FIN(j*) ----
            SNQ += NQ * (tps - T)
            T = tps
            _, _, e, asig, falla = heapq.heappop(TPS)
            for m, x in asig:
                GL[m] += x
            if falla and e["RI"] < R:
                e["RI"] += 1                # reintento: vuelve al final de la cola
                e["TE"] = T
                cola.append(e)
                NQ += 1
            else:
                if falla:
                    NTA += 1                # abandono
                SET[e["c"]] += e["ET"]
                NTC[e["c"]] += 1

        elif TPLL <= TPW:
            # ---- Evento LLEGADA ----
            SNQ += NQ * (TPLL - T)
            T = TPLL
            IA = gen.generar_IA()
            TPLL = T + IA
            if TPLL > TF:
                TPLL = HV                   # vaciamiento
            K = gen.generar_K()
            c = clase_de(K)
            NF = gen.generar_NF(c)
            NT += 1
            cola.append(dict(K=K, c=c, TE=T, RI=0, NF=NF, ET=0.0))
            NQ += 1

        else:
            # ---- Evento VENCE W ----
            SNQ += NQ * (TPW - T)
            T = TPW
            TPW = HV

        NQ_MAX = max(NQ_MAX, NQ)
        intentar_arranques()

        if TPLL == HV and not TPS:
            break                           # no llegan más trabajos y no queda nada en ejecución

    assert NQ == 0, "quedaron trabajos en cola que no pueden arrancar"

    while proximo_anio <= TF:               # años que se cumplen después del último evento
        NQ_ANUAL.append(NQ)
        proximo_anio += ANIO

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

# ====================================================================================================
# Réplica de un escenario
# ====================================================================================================
def correr_replica(num, replica, TF=TF, semilla_base=2026, params=None):
    """Corre la réplica `replica` del escenario `num` (semilla = semilla_base + réplica)."""
    params = params or cargar_parametros()
    esc = ESCENARIOS[num]
    n2, n8 = composicion(params, esc["factor_M"])
    gen = Generador(params, semilla_base + replica)
    t0 = time.perf_counter()
    res = simular(n2, n8, esc["POL"], esc["W"], esc["R"], TF, gen)
    res.update(escenario=num, nombre=esc["nombre"], replica=replica, semilla=semilla_base + replica,
               M=n2 + n8, segundos=time.perf_counter() - t0)
    return res

# ====================================================================================================
# Prueba: `python codigo.py` corre una réplica del escenario base.
# Este bloque NO se ejecuta cuando Simulacion.ipynb hace `import codigo`.
# ====================================================================================================
if __name__ == "__main__":
    res = correr_replica(1, 0)
    for clave, valor in res.items():
        print(f"{clave:>12}: {valor}")
