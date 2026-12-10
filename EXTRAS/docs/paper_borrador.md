> Conversión a Markdown de `TP Simulacion Cluster GPU.docx` (borrador del paper). Los `[PENDIENTE: ...]` son los huecos resaltados en amarillo en el .docx original.

**Clúster de GPUs compartido: simulación de colas con localidad, reparto
de trabajos y reintentos**

**Ignacio Castro Planas, Facundo Diez Forradellas, Javier Ignacio De
Vergilio, Alan Lionel Figueredo Aguiar**

***Universidad Tecnológica Nacional, Facultad Regional Buenos Aires***

**Abstract**

*The simulation of a GPU cluster shared by multiple external teams in an
artificial intelligence laboratory is presented. Each training job
requests a number of GPUs and can only start when all of them are
available at the same time. The objective of the study is to evaluate
and compare scenarios that combine operator decisions (number of
machines, queue policy, maximum wait before spreading a job, and
retries), using the Philly Traces dataset from Microsoft Research.*

*The methodology is based on an event-to-event simulation model.
[PENDIENTE: Main results and conclusions, pending]*

**Palabras Clave**

Simulación, Clúster de GPUs, Colas, Localidad, Backfilling, Reintentos,
Metodología Evento a Evento.

**Introducción**

El presente trabajo aborda la simulación de un clúster de M máquinas
compartido por un laboratorio de inteligencia artificial, con un 58% de
máquinas de 2 GPUs y un 42% de 8 GPUs. El clúster recibe trabajos de
entrenamiento de modelos de múltiples equipos externos. Cada trabajo
pide K GPUs y solo puede empezar cuando consigue las K a la vez.

El scheduler intenta ubicar cada trabajo en la menor cantidad posible de
máquinas (colocación local). Como las GPUs libres suelen quedar
fragmentadas, el operador define cuatro reglas: la espera máxima W antes
de permitir que el primero de la cola arranque repartido (con una
duración 15% mayor por cada máquina adicional), la política de cola
(FIFO estricto o FIFO con backfilling), la cantidad de reintentos R y la
cantidad de máquinas M.

El objetivo es comparar distintos escenarios para observar, por ejemplo,
si el backfilling acorta la espera de los trabajos chicos a costa de los
grandes, si ese efecto cambia con W, y cómo impacta R en la relación
entre trabajos abandonados y GPU-horas perdidas.
[PENDIENTE: Antecedentes o estudios relacionados]

**Elementos del Trabajo y metodología**

En una primera etapa se realizó el análisis del sistema. La simulación
extiende los casos vistos en clase: los trabajos ocupan varios puestos a
la vez, los puestos no son intercambiables (importa en qué máquina
están), un temporizador cambia la forma de atención, los reintentos
realimentan la cola, hay dos disciplinas de cola y dos tipos de máquina.
Se aplica la metodología Evento a Evento, con TF = 10 años (5.256.000
minutos) y vaciamiento al finalizar (TPLL = HV).

A continuación, se detalla el análisis realizado.

- Datos: Intervalo entre arribos (IA), GPUs pedidas por trabajo (K),
  Duración de un intento según la clase (DUR(K)), Falla de un intento
  según la clase (PF(K)).

- Variables de Control: Cantidad de máquinas (M), Política de cola
  (POL), Espera máxima antes de repartir (W), Reintentos máximos (R).

- Variables de Estado: GPUs libres por máquina (GL(m)), Trabajos en cola
  (NQ), K(i), TE(i), RI(i), ASIG(j,m), RI_EJ(j), TI(j).

- Variables de Resultado: Promedio de espera en cola por clase (PEC(c)),
  Porcentaje que espera más de 1 hora (PEL(c)), Utilización de GPUs
  (PUG), Trabajos que arrancan repartidos (PTR), GPU-horas en intentos
  fallidos (PGF), Trabajos abandonados (PTA).

Metodología: Evento a Evento.

Tabla de Eventos Futuros: Tiempo Próxima Llegada (TPLL), Tiempo de fin
del intento en la posición j (TPS(j)), Instante en que el primero de la
cola cumple W (TPW).

| **Evento** | **E.F.N.C.** | **E.F.C** | **Condición**               |
|------------|--------------|-----------|-----------------------------|
| Llegada    | Llegada      | Fin(j)    | (NQ = 0 o POL = BF) y CL(K) |
|            |              | Vence W   | NQ = 0 y no CL(K)           |
| Fin(j)     | \-           | Fin(j')   | NQ \> 0 y \[A\]             |
|            |              | Vence W   | NQ \> 0 y T \< TE1 + W      |
| Vence W    | \-           | Fin(j')   | NQ \> 0 y \[A\]             |
|            |              | Vence W   | NQ \> 0 y T \< TE1 + W      |

Tabla 1: Tabla de Eventos Independientes

Referencias de la tabla: \[A\] = CL(K1) o (T ≥ TE1 + W y CR(K1)) o (POL
= BF y existe i \> 1 con CL(K(i))). CL(K): el trabajo cabe local. CR(K):
cabe repartido (GPUs libres totales ≥ K). K1 y TE1: GPUs e instante de
entrada del primero de la cola.

Los datos provienen de Philly Traces, de Microsoft Research (Project
Fiddle): un subconjunto anonimizado de 117.325 trabajos de entrenamiento
enviados entre el 07/08/2017 y el 22/12/2017, junto con el inventario de
máquinas. IA se obtiene como la diferencia entre envíos consecutivos, K
como las GPUs del primer intento, DUR(K) como la duración de cada
intento por clase y PF(K) como la proporción de intentos fallidos por
clase. Las clases son: 1 GPU, 2 a 4, 5 a 8 y más de 8.

El procesamiento del dataset se realiza en Python.
[PENDIENTE: Entorno y bibliotecas utilizadas]

A partir del dataset, se obtuvieron los siguientes histogramas:

[PENDIENTE: Insertar: Histograma de duración de los intentos]

Ilustración 1: Duración de los Intentos

[PENDIENTE: Insertar: Histograma de intervalos de arribo]

Ilustración 2: Intervalo de Arribo

[PENDIENTE: Análisis de la distribución de duración por clase]

[PENDIENTE: Análisis de la distribución de intervalos de arribo]

[PENDIENTE: Procedimiento de ajuste de las FDP: depuración, herramienta, distribuciones candidatas y criterio de selección]

Histogramas resultantes de la simulación de datos:

[PENDIENTE: Insertar: Histograma de duración simulada]

Ilustración 3. Duración de Intentos Simulada

[PENDIENTE: Insertar: Histograma de intervalos de arribo simulados]

Ilustración 4. Intervalos de Arribo Simulados

Una vez obtenidas las funciones de densidad de probabilidad
([PENDIENTE: FDP seleccionadas]), se implementarán las
subrutinas generadoras de valores aleatorios.

En cada evento las condiciones se evalúan con el estado ya actualizado.
Al arrancar un trabajo local, TPS(j) = T + DUR; si arranca repartido,
TPS(j) = T + DUR \* (1 + 0,15 \* máquinas adicionales). Al terminar se
liberan las GPUs; si el intento falló y quedan reintentos, el trabajo
vuelve al final de la cola, y si no, se abandona.

Se plantean nueve escenarios, con valores base M = 552 (2.490 GPUs),
FIFO estricto, W = 30 min y R = 3: (1) base; (2) nunca repartir, W = HV;
(3) repartir enseguida, W = 0; (4) espera larga, W = 240 min; (5)
backfilling; (6) backfilling con W = 0; (7) clúster reducido, M = 0,8 ×
M0; (8) clúster ampliado, M = 1,2 × M0; (9) sin reintentos, R = 0. Los
valores son orientativos y se ajustan al construir el modelo.

**Resultados**

[PENDIENTE: Descripción general de los resultados obtenidos]

[PENDIENTE: Resultados del escenario base]

[PENDIENTE: Resultados de los escenarios de espera máxima y backfilling (2 a 6)]

[PENDIENTE: Resultados de los escenarios de tamaño del clúster y reintentos (7 a 9)]

**Discusión**

[PENDIENTE: Análisis comparativo entre escenarios]

[PENDIENTE: Efecto de W, la política de cola, M y R]

[PENDIENTE: Limitaciones del modelo]

[PENDIENTE: Limitaciones de las FDP utilizadas]

[PENDIENTE: Alcance y trabajo futuro]

**Conclusión**

[PENDIENTE: Principales hallazgos]

[PENDIENTE: Comparación de métricas entre escenarios]

**Anexo**

[PENDIENTE: Conclusión final y recomendación]

**Agradecimientos**

Agradecemos a [PENDIENTE: docentes y colaboradores] por
los conocimientos enseñados y la guía para la realización de este
trabajo.

**Referencias**

Microsoft Research, Project Fiddle, “Philly Traces”. \[En línea\].
Disponible en: https://github.com/msr-fiddle/philly-traces

“Analysis of Large-Scale Multi-Tenant GPU Clusters for DNN Training
Workloads”, USENIX ATC, 2019.

**Datos de Contacto**

Universidad Tecnológica Nacional

Ignacio Castro Planas, icastroplanas@frba.utn.edu.ar

Facundo Diez Forradellas,

[PENDIENTE: email]

Javier Ignacio De Vergilio,

[PENDIENTE: email]

Alan Lionel Figueredo Aguiar,

[PENDIENTE: email]

[PENDIENTE: Insertar: Diagrama de flujo]

Ilustración 5. Diagrama de Flujo

[PENDIENTE: Insertar: Subrutinas]

Ilustración 6. Subrutinas

[PENDIENTE: Insertar: Imagen adicional]

Ilustración 7. [PENDIENTE: Título]
