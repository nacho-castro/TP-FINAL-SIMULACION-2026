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

Se redondea M y luego se reparte 58% / 42% redondeando la cantidad de máquinas de 2 GPUs:

| Escenario | M | Máquinas de 2 | Máquinas de 8 | GPUs |
|---|---|---|---|---|
| 7 (0,8 · M0) | 442 | 256 | 186 | 2.000 |
| 1 (base) | 552 | 320 | 232 | 2.496 (*) |
| 8 (1,2 · M0) | 662 | 384 | 278 | 2.992 |

(*) A verificar contra `cluster_machine_list` (D15). Si la composición real difiere, esta tabla se recalcula.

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

## 3. Pendientes que se cierran con los datos (fase 1)

| # | Tema | Criterio acordado |
|---|---|---|
| D15 | Total de GPUs (2.490 o 2.496) y composición real de máquinas | Contar en `cluster_machine_list`, usar la cifra real y corregir el paper |
| D16 | FDP de DUR por clase | 4 ajustes con Fitter; si la clase 4 tiene pocos intentos, distribución empírica para esa clase |
| D17 | DUR de intentos fallidos vs. exitosos | Comparar en el EDA; si difieren mucho, ajustar DUR por clase y resultado (aprobado por el grupo) y documentar el criterio usado |
| D18 | Estabilidad: carga ofrecida ρ = λ · E[K · DUR · intentos] / GT | Calcular para M0, 0,8·M0 y 1,2·M0. Si ρ ≥ 1, decidir en grupo antes de la fase 3 |
| D19 | IA = 0 (envíos en lote) | Medir cuántos hay y proponer si se filtran o se modelan; documentar el filtro |
| D20 | Censura de NF (ver D1) | Documentar el tratamiento elegido |

## 4. Herramientas

- Tests con `unittest` (biblioteca estándar), sin `pytest`.
- `python-docx` se agrega a `requirements.txt` recién en la fase 4.
- Localmente hay Python 3.14. Si `fitter` da problemas, la fase 1 se corre en Colab.
- `.claude/settings.json` se versiona; `PROMPT_INICIO.md` no (está en `.gitignore`).

## 5. Para el paper

- **Limitaciones a declarar:** Philly está dividido en *virtual clusters* por equipo y el modelo lo
  trata como un único pool; los intentos `Killed` no cuentan como falla, pero su duración está
  truncada por el usuario; backfilling sin reserva (D12).
- **Referencias:** a la cita de USENIX ATC 2019 le faltan los autores. Completarla desde la fuente
  (no completar de memoria).
