# Decisiones de modelado

Registro de las decisiones tomadas por el grupo sobre la consigna y la devolución del profesor.
Fecha: 09/12/2026. Cuando una decisión dependa de los datos, se indica en qué fase se cierra.

Este documento complementa `docs/paper_borrador.md`. Lo que se decide acá tiene que reflejarse
en el paper, en la Tabla 1, en el diagrama de flujo y en `codigo.py`.

---

## 1. Devolución del profesor

### D1. Falla de los intentos: dato NF(c) (opción a)

Se reemplaza el "dato" PF(K) por **NF(c): cantidad de intentos fallidos por trabajo, según la clase**.

- **Qué es:** variable aleatoria discreta (0, 1, 2, ...) que se observa en el dataset por trabajo:
  cantidad de intentos que fallaron según la regla de falla de `CLAUDE.md` (falla si hubo otro
  intento después, o si fue el último y el trabajo terminó `Failed`; `Killed` no es falla).
- **Cómo se genera:** una sola vez por trabajo, al llegar, con `generar_NF(clase)`. Queda como
  atributo NF(i) del trabajo.
- **Cómo se usa:** con RI(i) = reintentos ya usados (0 en el primer intento):
  - el intento actual **falla** si `RI(i) < NF(i)`;
  - si falla y `RI(i) < R`: el trabajo vuelve al final de la cola con `RI(i) = RI(i) + 1`;
  - si falla y `RI(i) = R`: el trabajo se abandona.

  Ejemplo con R = 3 y NF = 5: fallan los intentos con RI = 0, 1, 2, 3 y se abandona tras 4 intentos.
  Con R = 0, cualquier falla implica abandono.
- **Ajuste (fase 1):** como NF es discreta, no se ajusta con Fitter. Se prueba una geométrica
  (y binomial negativa) con `scipy.stats`; si ninguna ajusta bien, se usa la distribución empírica
  por clase. Si ajusta la geométrica, se documenta en el paper que equivale a una Bernoulli
  independiente por intento.
- **Pendiente fase 1:** tratamiento de la censura (en los trabajos que terminaron `Failed`, NF
  observado está limitado por la política de reintentos de Philly). Documentar la decisión y su efecto.
- **Motivo:** NF es una variable aleatoria observable con FDP ajustable, así que es un dato en
  sentido estricto. Además, al conocer la falla al arrancar el intento, se simplifica PGF (ver D3).

### D2. POL como configuración categórica

Texto para la sección de variables del paper:

> La variable de control POL no toma valores numéricos: es una configuración categórica del
> scheduler que admite dos valores, FIFO estricto (FIFO), donde los trabajos arrancan exactamente
> en orden de llegada a la cola, y FIFO con backfilling (BF), donde un trabajo que no es el primero
> puede adelantarse si entra en forma local con las GPUs libres en ese momento. Las demás variables
> de control (M, W y R) son numéricas.

### D3. Clasificación de variables

| Categoría | Variables |
|---|---|
| **Datos** | IA, K, DUR(c) (o DUR(c, resultado), ver D17), NF(c) |
| **Control** | M, POL (categórica: FIFO / BF), W, R |
| **Estado** | GL(m) con m = 1..M; NQ |
| **Atributos del trabajo en cola i** | K(i), TE(i), RI(i), NF(i), ET(i) (espera acumulada del trabajo) |
| **Atributos del intento en ejecución j** | ASIG(j,m), más K, RI, NF y ET del trabajo |
| **TEF** | TPLL, TPS(j), TPW |
| **Acumuladores** | Por clase: NIC(c), SEC(c), NEL(c), NTC(c), SET(c). Globales: SGU, SGK, SGF, NTR, NI, NT, NTA |
| **Parámetros** | CAP(m) / TIPO(m), GT (GPUs totales) |
| **Resultado** | PEC(c), PEL(c), PET(c), PUG, PUG_util, PTR, PGF, PTA |

Justificación del estado:

- **GL(m)** se mantiene. Las condiciones CL(K) y CR(K) dependen de cómo se reparten las GPUs libres
  entre máquinas, no solo del total. Es deducible de ASIG, pero se conserva porque es lo que leen
  todas las decisiones del scheduler; recalcularla desde ASIG en cada evento costaría
  O(intentos en ejecución).
- **NQ** se mantiene. Indica si hay que intentar arrancar trabajos y define a quién se refiere TPW.
- No hace falta un contador de intentos en ejecución: "nadie ejecuta" equivale a ΣGL(m) = GT,
  que es la condición de vaciamiento.

Cambios respecto del borrador:

- **ASIG(j,m)** pasa a ser atributo del intento en ejecución: hace falta para saber qué GPUs
  liberar en Fin(j), pero no describe el sistema por sí sola.
- **RI(i) y RI_EJ(j) se unifican** en un único atributo RI que acompaña al trabajo entre la cola
  y la ejecución.
- **TI(j) se elimina.** Al arrancar un intento ya se conocen su duración real D (con la
  penalización si es repartido) y si falla, así que se acumula en ese momento:
  `SGU += K·D`, `SGK += K·DUR` (sin penalización) y, si falla, `SGF += K·D`. Con vaciamiento
  todos los intentos terminan, por lo que no hay truncamiento.
- **ET(i)** es un atributo del trabajo, no estado: acumula la espera de todos sus pasos por la cola
  y solo se usa para PET(c) (ver D6).
- **K(i), TE(i), RI(i)** se presentan como atributos de las entidades, no como estado del sistema.
- **TPW** vale `TE1 + W` si el primero de la cola todavía no cumplió W; si no, `HV`.

Resultados:

| Resultado | Fórmula |
|---|---|
| PEC(c) | SEC(c) / NIC(c) |
| PEL(c) | 100 · NEL(c) / NIC(c) |
| PET(c) | SET(c) / NTC(c) |
| PUG | 100 · SGU / (GT · T_fin) |
| PUG_util | 100 · SGK / (GT · T_fin) |
| PTR | 100 · NTR / NI |
| PGF | 100 · SGF / SGU |
| PTA | 100 · NTA / NT |

---

## 2. Reglas del modelo

### D4. Máquinas adicionales en la duración repartida

`adicionales = max(0, máquinas usadas − ⌈K/8⌉)` y `duración = DUR · (1 + 0,15 · adicionales)`.

Para K ≤ 8 coincide con "usadas − 1". Para K > 8 evita penalizar un reparto que usa la misma
cantidad de máquinas que la colocación local.

### D5. TE de un reintento

Al volver a la cola, el trabajo recibe **TE = T** (instante de reingreso). Así la cola queda
ordenada por TE, el primero es siempre el de menor TE y TPW = TE1 + W es consistente.

### D6. Medición de PEC y PEL

**Métrica principal:** PEC y PEL se miden **por paso por la cola**: cada intento aporta una
observación de espera (T de arranque − TE). NIC(c) cuenta pasos por la cola, no trabajos. Así no se
mezcla el efecto de R con el de POL y W.

**Métrica secundaria:** **PET(c)**, espera total por trabajo. Cada trabajo acumula en ET(i) la espera
de todos sus pasos por la cola; cuando sale del sistema (termina bien o se abandona) se hace
`SET(c) += ET(i)` y `NTC(c) += 1`.

**Pendiente para el paper:** ajustar la definición de PEL. El borrador dice "porcentaje de trabajos
que espera más de 1 hora", pero se mide por intento: debe decir "porcentaje de intentos (pasos por
la cola) que esperan más de 60 minutos". Lo mismo para PEC ("por intento").

### D7. Trabajos con K > 8 que no es múltiplo de 8

La colocación local exige ⌈K/8⌉ máquinas de 8 totalmente libres, pero el trabajo **ocupa solo K
GPUs** (por ejemplo, K = 12 ocupa 8 + 4 y deja 4 libres). En la fase 1 se mide qué tan frecuente es.

### D8. Generación de K

K es discreta, por lo que se genera con la **distribución empírica** (tabla de probabilidades
acumuladas y transformada inversa) dentro de `generar_K()`. No se ajusta con Fitter.

### D9. M en los escenarios 7 y 8

Se escala la cantidad real de máquinas de cada tipo (321 de 2 GPUs y 231 de 8, ver D15) y se
redondea. Aprobado por el grupo el 09/12/2026:

| Escenario | M | Máquinas de 2 | Máquinas de 8 | GPUs |
|---|---|---|---|---|
| 7 (0,8 · M0) | 442 | 257 | 185 | 1.994 |
| 1 (base) | 552 | 321 | 231 | 2.490 |
| 8 (1,2 · M0) | 662 | 385 | 277 | 2.986 |

Lo calcula `colab.py` y queda en `results/tables/composicion_cluster.csv`.

### D10. Evaluación de NQ en la Llegada

En la Tabla 1, la condición `NQ = 0` del evento Llegada se evalúa **antes** de encolar al trabajo
que llega. Hay que aclararlo en el paper, porque el borrador dice que las condiciones se evalúan
con el estado ya actualizado.

### D11. Arranques múltiples en Fin(j) y Vence W

Un mismo evento puede arrancar varios trabajos. Se implementa como un **"mientras"**:
arrancar al primero de la cola mientras sea posible (local, o repartido si cumplió W) y, con BF,
recorrer luego el resto de la cola en orden arrancando los que entren local. Se refleja en el
diagrama de flujo y se aclara junto a la Tabla 1.

### D12. Backfilling sin reserva

Con BF, un trabajo de atrás se adelanta si entra local, **sin reservar GPUs** para el primero.
Un trabajo grande puede quedar postergado mientras entren chicos; W mitiga ese efecto. Se declara
como supuesto del modelo, ya que es justamente lo que estudia la pregunta de la introducción.

### D13. Reintentos

R es la cantidad máxima de **reintentos**: con R = 3 un trabajo tiene hasta 4 intentos. Cada intento
genera una DUR nueva; K se mantiene (la del primer intento).

### D14. Definición de las métricas

- **PUG:** incluye la penalización por reparto, porque esas GPUs están ocupadas. El denominador usa
  T_fin, el instante en que termina el vaciamiento.
- **PUG_util:** igual que PUG pero sin la penalización (cuenta K·DUR en lugar de K·D). La diferencia
  PUG − PUG_util mide cuánta capacidad se pierde por repartir.
- **PGF:** GPU-minutos de intentos fallidos sobre GPU-minutos totales (se reporta como %).
- **PTR:** por intento (cada arranque es local o repartido).
- **PTA:** trabajos abandonados sobre trabajos llegados.

---

## 3. Decisiones que dependían de los datos (fase 1)

| # | Tema | Resultado |
|---|---|---|
| D15 | Total de GPUs y composición real | **Resuelto.** 552 máquinas: 321 de 2 GPUs (12 GB) y 231 de 8 GPUs (24 GB), **2.490 GPUs**. El borrador estaba bien; 58/42 es un redondeo (58,15 / 41,85) |
| D16 | FDP de DUR por clase | **Resuelto.** Ajuste por clase y resultado (ver D17). La clase 4 tiene 601 intentos exitosos y 1.845 fallidos: alcanza para ajuste propio |
| D17 | DUR de intentos fallidos vs. exitosos | **Resuelto.** Difieren mucho (medianas: clase 1, 9 vs. 19 min; clase 3, 8 vs. 271 min). Se ajusta DUR por clase y resultado: 8 grupos |
| D18 | Estabilidad: carga ofrecida ρ | **Resuelto (ver D23).** Con los datos (umbral de 60 min, R = 3): ρ = 0,728 (M0), 0,909 (0,8·M0), 0,607 (1,2·M0). Con las FDP definitivas: 0,750 / 0,937 / 0,626 |
| D19 | IA = 0 (envíos en el mismo segundo) | **Resuelto (grupo, 09/12/2026).** Mezcla: con probabilidad **p0 = 0,0871** (proporción real de ceros, sin huecos) IA = 0; si no, IA ~ distribución de los IA > 0 (empírica desde D23). |
| D20 | Censura de NF (ver D1) | **Resuelto.** NF tiene un pico en 5 (límite de reintentos de Philly). Con R ≤ 4 solo importan P(NF = 0..R) y P(NF > R), así que la censura no afecta a los escenarios. Ninguna clase ajusta a una geométrica (chi-cuadrado, p < 0,001): se usa la distribución empírica por clase |
| D22 | Huecos largos en los envíos | **Resuelto (grupo, 09/12/2026): opción (b), umbral 60 min.** Ver abajo |

### D21. Criterio de selección de FDP (aprobado por el grupo, 09/12/2026)

1. Fitter ajusta 14 candidatas por máxima verosimilitud.
2. **Forma:** se conservan las candidatas con KS ≤ KS_mínimo + 0,02. Se usa KS y no SSE porque el SSE
   depende de los bins y, con colas tan pesadas, casi todos los datos caen en el primero.
3. **Media:** de esas, se conservan las que reproducen la media real con error ≤ 10% (**≤ 2% para IA**,
   ver D23), calculada con
   **1.000.000 de valores** generados tal como en la simulación (transformada inversa de la FDP
   truncada en [0, máximo observado]). La media de DUR determina la carga del clúster.
4. Entre las que cumplen ambas condiciones, gana la de menor KS.
5. **Verificación:** la elegida se vuelve a generar con otro 1.000.000 de valores independientes; si el
   error de la media supera el 10%, se descarta. Con colas pesadas la media converge lento: con
   muestras del tamaño de los datos (601 a 85.109) aparecían errores de hasta 17% que eran solo ruido.
6. Si ninguna cumple, se usa la **distribución empírica** (transformada inversa sobre los datos).

Motivo: con solo el paso 3, para "DUR clase 1 fallidos" ganaba una exponencial con KS = 0,77
(media correcta, forma completamente distinta). Con solo el paso 2, la media de DUR quedaba
corrida hasta un 60%, y con ella la carga ρ.

Resultado: IA > 0 con distribución empírica (D23); DUR con 5 FDP paramétricas y 3 empíricas (clase 1 fallidos,
clase 2 exitosos y clase 2 fallidos, que son multimodales); K y NF empíricas por ser discretas.
Detalle en `results/tables/fdp_elegidas.csv`, `ajustes_candidatas.csv` y `verificacion_fdp.csv`.

### D22. Huecos largos en los envíos (resuelto: opción b, umbral 60 min)

Hay intervalos de horas o días sin ningún envío, repartidos en todos los meses. Se interpretan como
períodos sin registro y se excluyen de IA (filtro registrado en `results/tables/limpieza.csv`). Sensibilidad
(`results/tables/sensibilidad_umbral_ia.csv`, ρ con los datos y R = 3):

| Umbral | Intervalos excluidos | Días excluidos (de 136,9) | IA medio | ρ 0,8·M0 | ρ M0 | ρ 1,2·M0 |
|---|---|---|---|---|---|---|
| sin filtro | 0 | 0 | 1,767 | 0,565 | 0,452 | 0,377 |
| 30 min | 180 (0,16%) | 53,1 | 1,084 | 0,921 | 0,738 | 0,615 |
| **60 min** | **139 (0,12%)** | **51,9** | **1,099** | **0,909** | **0,728** | **0,607** |
| 120 min | 99 (0,09%) | 49,5 | 1,129 | 0,884 | 0,708 | 0,591 |

Entre 30 y 120 min, ρ varía menos de 0,04: el resultado no depende del umbral exacto, sino de excluir
los huecos de días. Se elige 60 min: está por encima del pico de envíos periódicos cada 10 min y por
debajo de los huecos largos.

### D23. Carga resultante de las FDP (resuelto por el grupo: opción a)

Con la tolerancia general (±10%), cada FDP cumplía, pero los errores se sumaban en la misma dirección: la mezcla de IA
genera una media 7,9% menor (λ 8,6% mayor) y DUR clase 3 exitosos da +9,4%. Resultado
(`results/tables/carga_ofrecida.csv`, R = 3):

| Clúster | ρ con los datos | ρ con IA gaussiana inversa | ρ con las FDP definitivas |
|---|---|---|---|
| 0,8·M0 (1.994 GPUs) | 0,909 | **1,016** | 0,937 |
| M0 (2.490 GPUs) | 0,728 | 0,814 | 0,750 |
| 1,2·M0 (2.986 GPUs) | 0,607 | 0,679 | 0,626 |

Con ρ ≥ 1 en el escenario 7, la cola crece sin límite.

**Evidencia de la fase 2:** la simulación muestra que el umbral de estabilidad está entre ρ = 0,75 y
0,81 (ver D25). Con el λ de las FDP actuales, el escenario base colapsa; con el λ de los datos, es
estable. Alternativas:

- **(a)** Tolerancia más estricta para IA (por ejemplo, ±2%): la gaussiana inversa no la cumple y
  IA > 0 pasa a la distribución empírica. λ simulado = λ de los datos.
- **(b)** Recalibrar la escala de la gaussiana inversa para igualar la media (se conserva una FDP
  paramétrica, pero se aparta del ajuste de máxima verosimilitud).
- **(c)** Dejarlo así: el escenario base colapsa y sus medias dependen de TF.

**Decisión (grupo, 09/12/2026): opción (a).** Tolerancia de ±2% para IA: ninguna candidata la cumple
(la mejor, la gaussiana inversa, da −7,9%) y IA > 0 usa la distribución empírica. Error de la media
de IA simulada: −0,14%. El ±2% se justifica porque λ entra linealmente en ρ y el modelo cambia de
estable a colapsado entre ρ = 0,75 y 0,81.

## 3bis. Convenciones de la simulación (fase 2)

### D24. Detalles de implementación

- Primera llegada en T = 0 (TPLL = 0, como en el TP4). Una llegada con TPLL > TF se descarta
  (TPLL = HV) y empieza el vaciamiento.
- Eventos simultáneos: primero Fin(j), después Llegada y por último Vence W.
- Empates entre máquinas con las mismas GPUs libres: menor índice (máquinas de 2 GPUs primero).
- Cola: FIFO global más una subcola por valor de K (solo con BF), con borrado diferido de los
  trabajos adelantados. Un reintento entra como registro nuevo (si no, podía quedar dos veces en la
  cola: lo detectaron los tests de invariantes).
- Cada variable aleatoria tiene su propio flujo de números aleatorios derivado de la semilla
  (`numpy.random.SeedSequence.spawn`). Con la misma semilla, todos los escenarios reciben la misma
  secuencia de trabajos (números aleatorios comunes). Réplica r usa la semilla 2026 + r.
- Diagnósticos adicionales: NQ promedio (integral en el tiempo) y NQ máximo.

### D25. Colapso por reparto (hallazgo de la fase 2)

Con FIFO y W finito, si se forma cola el primero casi siempre ya esperó más que W y arranca
repartido. La penalización (15% por máquina adicional, sin tope) puede multiplicar la duración: un
K = 128 repartido en máquinas de 2 GPUs dura hasta 8,2 veces más. Esa capacidad perdida agranda la
cola y realimenta el reparto. Corridas de diagnóstico (1 réplica, TF = 1.000.000 min):

| ρ (FDP) | Escenario | PUG | PUG_util | PTR | PEC clase 1 (min) | NQ máx |
|---|---|---|---|---|---|---|
| 0,81 | 1 Base (W = 30) | 92,8% | 46,7% | 17,0% | 155.773 | 305.449 |
| 0,81 | 2 W = HV | 75,5% | 75,5% | 0% | 43 | 1.353 |
| 0,81 | 5 Backfilling | 89,7% | 65,5% | 2,3% | 15 | 10.993 |
| 0,75 | 1 Base (W = 30) | 69,5% | 69,3% | 0,06% | 0,2 | 104 |

Con el λ de los datos (ρ = 0,73 en M0), los escenarios 1 a 6, 8 y 9 son estables y el 7 colapsa
(PEC se duplica de TF = 1M a 2M). En un sistema inestable las medias crecen con TF y no
representan un estado estacionario.

**Decisión (grupo, 09/12/2026):** el escenario 7 se reporta como **inestable**. No se informan sus
medias de 10 años como valores de estado estacionario; se reportan PUG frente a PUG_util, PTR, la
cola al final de cada año (NQ_a1 a NQ_a10) y la espera durante el primer año (PEC1A), que es un
horizonte fijo comparable entre escenarios.

### D26. Metaestabilidad y forma de reportar (grupo, 09/12/2026)

Las corridas de 10 años muestran que con FIFO y W finito el clúster base (ρ = 0,75) es
**metaestable**: funciona años con cola casi vacía y, ante una ráfaga, entra en el régimen de
colapso por reparto (D25) y no se recupera. En las 10 primeras réplicas colapsaron 1 del
escenario 1 y 5 del escenario 3; ninguna de los escenarios 2, 4, 5, 6, 8 y 9; todas las del 7.

Decisión:

- **Criterio de colapso:** más de 1.000 trabajos en cola al final de algún año. En las réplicas
  estables la cola a fin de año nunca pasa de unos pocos trabajos (con picos transitorios de hasta
  unos 1.000 con W = HV); en las colapsadas supera los 450.000 al año 10.
- **Reporte:** por escenario, cantidad de réplicas colapsadas y año del colapso; métricas con media
  ± IC 95% **solo sobre las réplicas estables**; el régimen colapsado se describe aparte (como el
  escenario 7). La media sobre todas las réplicas se conserva en el CSV, pero no se usa en el paper.
- **Réplicas extra:** 40 réplicas más de los escenarios 1 y 3 (réplicas 10 a 49, semillas 2036 a
  2075) para estimar la proporción de colapsos con 50 réplicas.
- Implementación: `resultados.py` → `results/tables/colapso_por_replica.csv` y
  `results/tables/resultados_escenarios.csv`.

### D27. Escenario 10 y recomendación final (fase 4, 10/12/2026)

Para respaldar la recomendación con datos simulados se agregó el escenario 10: backfilling sin
reparto (M0, POL = BF, W = HV, R = 3), con 10 réplicas (semillas 2026 a 2035). Resultado: 0 de 10
réplicas colapsadas, PEC clase 1 = 0 y clase 4 = 3,9 ± 1,5 min, PUG = 73,5%. Implementación:
`ESCENARIOS[10]` en `codigo.py`, salida en `results/tables/escenarios_bfhv_*`, leída por
`resultados.py`. Recomendación del paper: M0, BF, W = HV, R = 3.

## 4. Herramientas

- Tests con `unittest` (biblioteca estándar), sin `pytest`.
- `python-docx` se agregó a `requirements.txt` en la fase 4 (armado del .docx con `paper/armar_docx.py`).
- Localmente hay Python 3.14. Si `fitter` da problemas, la fase 1 se corre en Colab.
- `.claude/settings.json` se versiona; `PROMPT_INICIO.md` no (está en `.gitignore`).

## 5. Para el paper

- **Limitaciones a declarar:** Philly está dividido en *virtual clusters* por equipo y el modelo lo
  trata como un único pool; los intentos `Killed` no cuentan como falla, pero su duración está
  truncada por el usuario; backfilling sin reserva (D12); el flujo de llegadas real no es
  estacionario (la carga mensual varía entre 0,19 y 0,73) y el modelo usa un λ constante; los
  ajustes de DUR tienen KS entre 0,06 y 0,10 y tres grupos usan la distribución empírica.
- **Referencias:** a la cita de USENIX ATC 2019 le faltan los autores. Completarla desde la fuente
  (no completar de memoria).
