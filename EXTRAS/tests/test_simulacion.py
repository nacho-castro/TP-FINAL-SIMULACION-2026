# -*- coding: utf-8 -*-
"""
Tests de la simulación del clúster de GPUs.

Prueban el motor optimizado (EXTRAS/scripts/codigo_completo.py), que tiene los ganchos verificar y traza,
y comprueban que la versión entregada (ENTREGA/codigo.py, la que sigue el diagrama de flujo) da
exactamente los mismos resultados con las mismas semillas (TestEquivalencia).

Ejecutar desde la carpeta EXTRAS:
    python -m unittest discover -s tests -v

Incluye:
- Casos chicos deterministas calculados a mano (IA, K, NF y DUR fijos).
- Reglas de colocación (preferencias, best fit, K > 8 no múltiplo de 8, reparto).
- Invariantes del estado con las FDP reales (GL dentro de rango, GPUs asignadas + libres = total,
  ningún trabajo arranca con menos de K GPUs).
- Chequeos de sentido común (FIFO sin adelantamientos, W = HV => PTR = 0, R = 0 => sin reintentos,
  PUG <= 100%).
"""
import math
import sys
import unittest
from pathlib import Path

EXTRAS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXTRAS / "scripts"))
sys.path.insert(0, str(EXTRAS.parent / "ENTREGA" / "Codigo"))

import codigo_completo as codigo  # noqa: E402
import codigo as codigo_entregado  # noqa: E402
from codigo_completo import HV, simular  # noqa: E402


class GeneradorFijo:
    """
    Generador determinista para casos calculados a mano. Devuelve los valores de cada lista en el
    orden en que la simulación los pide. DUR se pide al arrancar cada intento, en orden de arranque.
    """

    def __init__(self, IA, K, NF, DUR):
        self.IA, self.K, self.NF, self.DUR = list(IA), list(K), list(NF), list(DUR)
        self.pedidos_DUR = []

    def generar_IA(self):
        return self.IA.pop(0)

    def generar_K(self):
        return self.K.pop(0)

    def generar_NF(self, clase):
        return self.NF.pop(0)

    def generar_DUR(self, clase, falla):
        self.pedidos_DUR.append((clase, falla))
        return self.DUR.pop(0)


def inicios(traza):
    """Eventos de inicio de intento: {id_trabajo_y_numero_de_intento: registro}."""
    return [e for e in traza if e["evento"] == "inicio"]


class TestCasoManoFIFO(unittest.TestCase):
    """
    Clúster: m0 = máquina de 2 GPUs, m1 = máquina de 8 GPUs (GT = 10). POL = FIFO, W = HV, R = 3.
    TF = 50. Llegadas en T = 0, 1, 2, 3, 4 (IA = 1, 1, 1, 1, 100 -> la sexta sería en 104 > TF).

    Trabajo  K  clase  NF
      1      1    1    0
      2      4    2    0
      3      1    1    1   (el primer intento falla)
      4      8    3    0
      5      2    2    0

    Cálculo a mano (GL = [m0, m1]):
      T=0  J1 llega, cola vacía, K=1: primero máquinas de 2 -> m0. GL=[1,8]. DUR=10 -> fin 10.
      T=1  J2 llega, K=4: máquina de 8 con >= 4 -> m1. GL=[1,4]. DUR=5 -> fin 6.
      T=2  J3 llega, K=1: m0 (GL 1). GL=[0,4]. Falla (RI=0 < NF=1). DUR=3 -> fin 5.
      T=3  J4 llega, K=8: no entra local (m1 tiene 4). Encola: TE=3. W = HV -> TPW = HV.
      T=4  J5 llega, cola no vacía y FIFO -> encola (TE=4).
      T=5  Fin J3 (falló, RI=0 < R=3): vuelve al final de la cola con TE=5, RI=1. GL=[1,4].
           Primero = J4 (K=8): no entra. FIFO -> nadie se adelanta.
      T=6  Fin J2: GL=[1,8]. J4 arranca en m1 (espera 3). DUR=20 -> fin 26. GL=[1,0].
           Primero = J5 (K=2): m0 tiene 1, m1 tiene 0 -> no entra.
      T=10 Fin J1: GL=[2,0]. J5 arranca en m0 (espera 6). DUR=4 -> fin 14. GL=[0,0].
           Primero = J3 (K=1): no entra.
      T=14 Fin J5: GL=[2,0]. J3 arranca en m0 (espera 14-5 = 9), no falla (RI=1 = NF). DUR=2 -> fin 16.
      T=16 Fin J3. T=26 Fin J4. Fin del vaciamiento: T_fin = 26.

    Resultados:
      Esperas por intento: clase 1: 0, 0, 9 -> PEC = 3; clase 2: 0, 6 -> 3; clase 3: 3 -> 3. PEL = 0.
      Espera total por trabajo: clase 1: J1 = 0, J3 = 9 -> PET = 4,5; clase 2: 3; clase 3: 3.
      GPU-min: 1·10 + 4·5 + 1·3 + 8·20 + 2·4 + 1·2 = 203. Fallidos: 1·3 = 3.
      PUG = 203 / (10 · 26) = 78,0769%. PGF = 3 / 203 = 1,4778%. PTR = 0. PTA = 0.
    """

    def setUp(self):
        self.gen = GeneradorFijo(IA=[1, 1, 1, 1, 100], K=[1, 4, 1, 8, 2], NF=[0, 0, 1, 0, 0],
                                 DUR=[10, 5, 3, 20, 4, 2])
        self.traza = []
        self.res = simular(n2=1, n8=1, POL="FIFO", W=HV, R=3, TF=50, gen=self.gen,
                           verificar=True, traza=self.traza)

    def test_inicios(self):
        esperado = [  # (T, trabajo, espera, asignación)
            (0, 1, 0, [(0, 1)]), (1, 2, 0, [(1, 4)]), (2, 3, 0, [(0, 1)]),
            (6, 4, 3, [(1, 8)]), (10, 5, 6, [(0, 2)]), (14, 3, 9, [(0, 1)]),
        ]
        obtenido = [(e["T"], e["trabajo"], e["espera"], e["asig"]) for e in inicios(self.traza)]
        self.assertEqual(obtenido, esperado)

    def test_resultados(self):
        r = self.res
        self.assertAlmostEqual(r["T_fin"], 26)
        self.assertEqual((r["NT"], r["NI"], r["NTA"], r["NTR"]), (5, 6, 0, 0))
        for c in (1, 2, 3):
            self.assertAlmostEqual(r[f"PEC_{c}"], 3)
            self.assertAlmostEqual(r[f"PEL_{c}"], 0)
        self.assertAlmostEqual(r["PET_1"], 4.5)
        self.assertAlmostEqual(r["PET_2"], 3)
        self.assertAlmostEqual(r["PET_3"], 3)
        self.assertAlmostEqual(r["PUG"], 100 * 203 / 260)
        self.assertAlmostEqual(r["PUG_util"], 100 * 203 / 260)
        self.assertAlmostEqual(r["PGF"], 100 * 3 / 203)
        self.assertAlmostEqual(r["PTR"], 0)
        self.assertAlmostEqual(r["PTA"], 0)
        self.assertTrue(math.isnan(r["PEC_4"]))  # no hubo trabajos de clase 4

    def test_falla_se_decide_por_NF(self):
        # (clase, falla) pedidos a generar_DUR en orden de arranque: solo el primer intento de J3 falla
        self.assertEqual(self.gen.pedidos_DUR,
                         [(1, False), (2, False), (1, True), (3, False), (2, False), (1, False)])


class TestCasoManoBackfilling(unittest.TestCase):
    """
    Mismo caso que TestCasoManoFIFO, con POL = BF. Las duraciones de cada trabajo son las mismas,
    pero cambia el orden de arranque (y por lo tanto el orden de la lista DUR).

      T=4  J5 llega (K=2): hay cola, pero con BF entra local -> m1 (GL 4, la única con >= 2).
           GL=[0,2]. Espera 0. DUR=4 -> fin 8.
      T=5  Fin J3 (falló): vuelve a la cola (TE=5). GL=[1,2]. J4 (K=8) no entra.
           Backfilling: J3 (K=1) entra en m0. Espera 0. No falla. DUR=2 -> fin 7. GL=[0,2].
      T=6  Fin J2: GL=[0,6]. J4 no entra.
      T=7  Fin J3: GL=[1,6].
      T=8  Fin J5: GL=[1,8]. J4 arranca en m1 (espera 8-3 = 5). DUR=20 -> fin 28.
      T=10 Fin J1. T=28 Fin J4: T_fin = 28.

    Resultados: PEC: clase 1 = 0, clase 2 = 0, clase 3 = 5 (el backfilling acortó la espera de los
    chicos a costa del grande). PUG = 203 / (10 · 28) = 72,5%.
    """

    def test_caso(self):
        gen = GeneradorFijo(IA=[1, 1, 1, 1, 100], K=[1, 4, 1, 8, 2], NF=[0, 0, 1, 0, 0],
                            DUR=[10, 5, 3, 4, 2, 20])
        traza = []
        r = simular(n2=1, n8=1, POL="BF", W=HV, R=3, TF=50, gen=gen, verificar=True, traza=traza)
        esperado = [(0, 1, 0, [(0, 1)]), (1, 2, 0, [(1, 4)]), (2, 3, 0, [(0, 1)]),
                    (4, 5, 0, [(1, 2)]), (5, 3, 0, [(0, 1)]), (8, 4, 5, [(1, 8)])]
        self.assertEqual([(e["T"], e["trabajo"], e["espera"], e["asig"]) for e in inicios(traza)], esperado)
        self.assertAlmostEqual(r["T_fin"], 28)
        self.assertAlmostEqual(r["PEC_1"], 0)
        self.assertAlmostEqual(r["PEC_2"], 0)
        self.assertAlmostEqual(r["PEC_3"], 5)
        self.assertAlmostEqual(r["PUG"], 100 * 203 / 280)


class TestCasoManoRepartoYAbandono(unittest.TestCase):
    """
    Clúster: m0 y m1 de 2 GPUs, m2 de 8 GPUs (GT = 12). POL = FIFO, W = 5, R = 0. TF = 50.
    Llegadas en T = 0, 1, 2 (IA = 1, 1, 1000).

    Trabajo  K  clase  NF
      1      2    2    0
      2      7    3    0
      3      3    2    1

      T=0  J1 (K=2): máquinas de 2 con GL 2: m0 y m1 -> menor índice, m0. GL=[0,2,8]. DUR=100.
      T=1  J2 (K=7): m2. GL=[0,2,1]. DUR=50 -> fin 51.
      T=2  J3 (K=3): necesita una máquina de 8 con >= 3; m2 tiene 1 -> encola. TE=2, TPW = 7.
      T=7  Vence W: no entra local, pero hay 3 GPUs libres (CR). Reparto empezando por las máquinas
           con más GPUs libres: m1 (2) y m2 (1). Usa 2 máquinas; mínimo local = ceil(3/8) = 1 ->
           1 máquina adicional -> duración = 20 · 1,15 = 23 -> fin 30. Espera 5. Falla (RI=0 < NF=1).
      T=30 Fin J3: falló y R = 0 -> se abandona.
      T=51 Fin J2. T=100 Fin J1: T_fin = 100.

    Resultados:
      PEC: clase 2 = (0 + 5) / 2 = 2,5; clase 3 = 0. PET: clase 2 = 2,5.
      GPU-min: 2·100 + 7·50 + 3·23 = 619 (sin penalización: 610). Fallidos: 69.
      PUG = 619 / 1200 = 51,5833%. PUG_util = 610 / 1200 = 50,8333%. PGF = 69 / 619 = 11,147%.
      PTR = 1/3 = 33,33%. PTA = 1/3 = 33,33%.
    """

    def test_caso(self):
        gen = GeneradorFijo(IA=[1, 1, 1000], K=[2, 7, 3], NF=[0, 0, 1], DUR=[100, 50, 20])
        traza = []
        r = simular(n2=2, n8=1, POL="FIFO", W=5, R=0, TF=50, gen=gen, verificar=True, traza=traza)
        ini = inicios(traza)
        self.assertEqual([(e["T"], e["trabajo"], e["asig"], e["repartido"]) for e in ini],
                         [(0, 1, [(0, 2)], False), (1, 2, [(2, 7)], False), (7, 3, [(1, 2), (2, 1)], True)])
        self.assertAlmostEqual(ini[2]["duracion"], 23)
        self.assertAlmostEqual(r["T_fin"], 100)
        self.assertAlmostEqual(r["PEC_2"], 2.5)
        self.assertAlmostEqual(r["PEC_3"], 0)
        self.assertAlmostEqual(r["PET_2"], 2.5)
        self.assertAlmostEqual(r["PUG"], 100 * 619 / 1200)
        self.assertAlmostEqual(r["PUG_util"], 100 * 610 / 1200)
        self.assertAlmostEqual(r["PGF"], 100 * 69 / 619)
        self.assertAlmostEqual(r["PTR"], 100 / 3)
        self.assertAlmostEqual(r["PTA"], 100 / 3)
        self.assertEqual(r["NTA"], 1)

    def test_W_cero_reparte_al_llegar(self):
        # Con W = 0, J3 reparte en el mismo instante en que llega (T = 2), sin esperar.
        gen = GeneradorFijo(IA=[1, 1, 1000], K=[2, 7, 3], NF=[0, 0, 0], DUR=[100, 50, 20])
        traza = []
        simular(n2=2, n8=1, POL="FIFO", W=0, R=0, TF=50, gen=gen, verificar=True, traza=traza)
        j3 = inicios(traza)[2]
        self.assertEqual((j3["T"], j3["espera"], j3["repartido"]), (2, 0, True))

    def test_W_HV_nunca_reparte(self):
        # Con W = HV, J3 espera a que termine J2 (T = 51) y arranca local en m2.
        gen = GeneradorFijo(IA=[1, 1, 1000], K=[2, 7, 3], NF=[0, 0, 0], DUR=[100, 50, 20])
        traza = []
        r = simular(n2=2, n8=1, POL="FIFO", W=HV, R=0, TF=50, gen=gen, verificar=True, traza=traza)
        j3 = inicios(traza)[2]
        self.assertEqual((j3["T"], j3["asig"], j3["repartido"]), (51, [(2, 3)], False))
        self.assertEqual(r["PTR"], 0)


class TestColocacion(unittest.TestCase):
    """Reglas de colocación local con duraciones largas (todos siguen corriendo al colocar el siguiente)."""

    def asignaciones(self, n2, n8, K):
        n = len(K)
        gen = GeneradorFijo(IA=[1] * (n - 1) + [1000], K=K, NF=[0] * n, DUR=[500] * n)
        traza = []
        simular(n2=n2, n8=n8, POL="FIFO", W=HV, R=3, TF=50, gen=gen, verificar=True, traza=traza)
        return [e["asig"] for e in inicios(traza)]

    def test_k_chicos_prefieren_maquinas_de_2_y_best_fit(self):
        # m0, m1 de 2 GPUs; m2 de 8 GPUs.
        # J1 K=1 -> m0 (empate en GL=2, menor índice). J2 K=1 -> m0 (best fit: GL 1 < 2).
        # J3 K=2 -> m1. J4 K=1 -> ya no hay máquinas de 2 libres -> m2.
        self.assertEqual(self.asignaciones(2, 1, [1, 1, 2, 1]), [[(0, 1)], [(0, 1)], [(1, 2)], [(2, 1)]])

    def test_k_medianos_solo_en_maquinas_de_8_con_best_fit(self):
        # m0 de 2 GPUs; m1, m2 de 8. J1 K=4 -> m1. J2 K=3 -> m1 (GL 4, best fit frente a m2 con 8).
        self.assertEqual(self.asignaciones(1, 2, [4, 3]), [[(1, 4)], [(1, 3)]])

    def test_k_grande_no_multiplo_de_8(self):
        # m0..m2 de 8 GPUs. J1 K=12 -> 2 máquinas totalmente libres (m0 con 8 y m1 con 4).
        # J2 K=4 -> m1 (GL 4, best fit frente a m2 con 8).
        self.assertEqual(self.asignaciones(0, 3, [12, 4]), [[(0, 8), (1, 4)], [(1, 4)]])


class TestReglasConFDPReales(unittest.TestCase):
    """Corridas cortas con las FDP reales y chequeo de invariantes después de cada evento."""

    @classmethod
    def setUpClass(cls):
        cls.params = codigo.cargar_parametros()

    def correr(self, POL, W, R, semilla=1, n2=20, n8=15, TF=3000):
        traza = []
        gen = codigo.Generador(self.params, semilla)
        r = simular(n2=n2, n8=n8, POL=POL, W=W, R=R, TF=TF, gen=gen, verificar=True, traza=traza)
        return r, traza

    def test_invariantes_en_todas_las_configuraciones(self):
        # verificar=True chequea en cada evento: 0 <= GL(m) <= capacidad, GPUs asignadas + libres =
        # total, y que cada intento arranque con exactamente K GPUs.
        for POL in ("FIFO", "BF"):
            for W in (0, 30, HV):
                for R in (0, 3):
                    with self.subTest(POL=POL, W=W, R=R):
                        r, _ = self.correr(POL, W, R)
                        self.assertGreater(r["NT"], 0)
                        self.assertLessEqual(r["PUG"], 100)
                        self.assertLessEqual(r["PUG_util"], r["PUG"] + 1e-9)

    def test_fifo_estricto_nadie_se_adelanta(self):
        # orden_cola = número de entrada a la cola (un reintento recibe uno nuevo al reingresar)
        for W in (0, 30, HV):
            with self.subTest(W=W):
                _, traza = self.correr("FIFO", W, 3)
                ini = inicios(traza)
                orden = [e["orden_cola"] for e in ini]
                self.assertEqual(orden, sorted(orden))
                self.assertFalse(any(e["adelantado"] for e in ini))

    def test_backfilling_adelanta_solo_trabajos_locales(self):
        _, traza = self.correr("BF", 30, 3, n2=5, n8=4)
        adelantados = [e for e in inicios(traza) if e["adelantado"]]
        self.assertTrue(adelantados, "con esta carga debería haber adelantamientos")
        self.assertTrue(all(not e["repartido"] for e in adelantados))

    def test_W_HV_no_reparte(self):
        r, _ = self.correr("FIFO", HV, 3)
        self.assertEqual(r["PTR"], 0)

    def test_R_cero_sin_reintentos(self):
        r, traza = self.correr("FIFO", 30, 0)
        self.assertFalse(any(e["evento"] == "reintento" for e in traza))
        self.assertEqual(r["NI"], r["NT"])  # un solo intento por trabajo

    def test_reintentos_vuelven_al_final_con_TE_nuevo(self):
        _, traza = self.correr("FIFO", 30, 3)
        reintentos = [e for e in traza if e["evento"] == "reintento"]
        self.assertTrue(reintentos)
        for e in reintentos:
            self.assertEqual(e["TE"], e["T"])

    def test_misma_semilla_mismo_resultado(self):
        r1, _ = self.correr("BF", 30, 3, semilla=7)
        r2, _ = self.correr("BF", 30, 3, semilla=7)
        self.assertEqual(r1.keys(), r2.keys())
        for clave in r1:
            if isinstance(r1[clave], float) and math.isnan(r1[clave]):
                self.assertTrue(math.isnan(r2[clave]), clave)
            else:
                self.assertEqual(r1[clave], r2[clave], clave)


class TestGenerador(unittest.TestCase):
    """Las subrutinas generadoras reproducen lo que guardó colab.py en fdp_params.json."""

    @classmethod
    def setUpClass(cls):
        cls.params = codigo.cargar_parametros()
        cls.gen = codigo.Generador(cls.params, semilla=123)
        cls.N = 200_000

    def test_IA_proporcion_de_ceros(self):
        ia = [self.gen.generar_IA() for _ in range(self.N)]
        p0 = sum(x == 0 for x in ia) / self.N
        self.assertAlmostEqual(p0, self.params["IA"]["p0"], delta=0.005)
        self.assertTrue(all(x >= 0 for x in ia))

    def test_K_valores_y_clases(self):
        ks = [self.gen.generar_K() for _ in range(self.N)]
        self.assertTrue(set(ks) <= set(self.params["K"]["valores"]))
        self.assertAlmostEqual(ks.count(1) / self.N, self.params["K"]["probs"][0], delta=0.005)
        self.assertEqual([codigo.clase_de(k) for k in (1, 2, 4, 5, 8, 9, 16)], [1, 2, 2, 3, 3, 4, 4])

    def test_DUR_no_negativa_y_acotada(self):
        for c in range(1, 5):
            for falla, nombre in ((False, "exitoso"), (True, "fallido")):
                spec = self.params["DUR"][str(c)][nombre]
                x_max = spec.get("x_max", max(spec.get("valores", [0])))
                d = [self.gen.generar_DUR(c, falla) for _ in range(20_000)]
                self.assertGreaterEqual(min(d), 0)
                self.assertLessEqual(max(d), x_max + 1e-6)

    def test_composicion_de_escenarios(self):
        self.assertEqual(codigo.composicion(self.params, 1.0), (321, 231))
        self.assertEqual(codigo.composicion(self.params, 0.8), (257, 185))
        self.assertEqual(codigo.composicion(self.params, 1.2), (385, 277))


if __name__ == "__main__":
    unittest.main()


class TestEquivalencia(unittest.TestCase):
    """ENTREGA/codigo.py (la versión del diagrama) da los mismos resultados que el motor optimizado."""

    def test_mismos_resultados_en_todos_los_escenarios(self):
        params = codigo.cargar_parametros()
        for num in codigo.ESCENARIOS:
            with self.subTest(escenario=num):
                a = codigo.correr_replica((num, 0, 60_000, 2026, str(codigo.RUTA_PARAMS)))
                b = codigo_entregado.correr_replica(num, 0, 60_000, params=params)
                a.pop("segundos"), b.pop("segundos")
                self.mismos(a, b)

    def mismos(self, a, b):
        self.assertEqual(set(a), set(b))
        for k, v in a.items():
            if isinstance(v, float) and math.isnan(v):
                self.assertTrue(math.isnan(b[k]), k)
            else:
                self.assertEqual(v, b[k], k)

    def test_mismo_caso_a_mano(self):
        args = dict(IA=[1, 1, 1, 1, 100], K=[1, 4, 8, 2, 1], NF=[0, 0, 1, 0, 0], DUR=[10, 5, 3, 7, 4, 6, 2])
        a = simular(1, 1, "FIFO", 2, 3, 50, GeneradorFijo(**args))
        b = codigo_entregado.simular(1, 1, "FIFO", 2, 3, 50, GeneradorFijo(**args))
        self.mismos(a, b)
