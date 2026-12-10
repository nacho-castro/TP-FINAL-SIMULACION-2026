# Metodología: corrección de la clasificación de variables (devolución del profesor)

<!-- No es un [PENDIENTE] del borrador: reemplaza texto ya escrito. Fuente: docs/decisiones.md (D1 a D14).
     Se propone reemplazar la lista de variables y dos frases de la sección "Elementos del Trabajo y
     metodología". Requiere aprobación del grupo. -->

## Reemplazo de la lista de variables

- **Datos:** intervalo entre arribos (IA), GPUs pedidas por trabajo (K), duración de un intento
  según la clase y el resultado (DUR(c, resultado)) y cantidad de intentos fallidos por trabajo según
  la clase (NF(c)).

- **Variables de control:** cantidad de máquinas (M), espera máxima antes de repartir (W),
  reintentos máximos (R) y política de cola (POL). M, W y R son numéricas. POL no toma valores
  numéricos: es una configuración categórica del scheduler que admite dos valores, FIFO estricto
  (FIFO), donde los trabajos arrancan exactamente en orden de llegada a la cola, y FIFO con
  backfilling (BF), donde un trabajo que no es el primero puede adelantarse si entra en forma local
  con las GPUs libres en ese momento.

- **Variables de estado:** GPUs libres por máquina (GL(m), m = 1..M) y trabajos en cola (NQ).

- **Atributos de las entidades:** cada trabajo en cola i tiene K(i), TE(i) (instante de entrada a
  la cola), RI(i) (reintentos ya usados), NF(i) (intentos que fallarán, generado al llegar) y ET(i)
  (espera acumulada). Cada intento en ejecución j conserva esos atributos y agrega ASIG(j,m), las
  GPUs que ocupa en cada máquina.

- **Variables de resultado:** promedio de espera en cola por intento según la clase (PEC(c)),
  porcentaje de intentos que esperan más de 60 minutos según la clase (PEL(c)), espera total
  promedio por trabajo según la clase (PET(c)), utilización de GPUs (PUG), utilización útil sin la
  penalización por reparto (PUG_util), porcentaje de intentos que arrancan repartidos (PTR),
  porcentaje de GPU-horas consumidas en intentos fallidos (PGF) y porcentaje de trabajos abandonados
  (PTA).

## Párrafo de justificación (nuevo, a continuación de la lista)

El estado del sistema queda descripto por GL(m) y NQ. Se conserva GL(m) porque las condiciones de
colocación local CL(K) y repartida CR(K) dependen de cómo se distribuyen las GPUs libres entre las
máquinas y no solo de su total; aunque podría deducirse de ASIG(j,m), es la información que consultan
todas las decisiones del scheduler. NQ determina si corresponde intentar arranques y a qué trabajo se
refiere TPW. Las variables K, TE, RI, NF y ET son atributos de cada trabajo, y ASIG(j,m) es un
atributo del intento en ejecución, necesario para liberar las GPUs en el evento Fin(j). Los
reintentos usados se representan con un único atributo RI, que acompaña al trabajo entre la cola y
la ejecución. No hace falta registrar el instante de inicio de cada intento: al arrancar ya se
conocen su duración y si falla, por lo que las GPU-horas totales y las de intentos fallidos se
acumulan en ese momento.

La falla de un intento no se modela con una probabilidad fija por intento. Para cada trabajo se
genera al llegar la cantidad de intentos que fallarán, NF(c), a partir de su distribución
observada en el dataset; el intento falla si RI < NF. Si falla y RI < R, el trabajo vuelve al final
de la cola con RI + 1 y un nuevo instante de entrada; si RI = R, se abandona.

## Reemplazo en la descripción de los datos

> IA se obtiene como la diferencia entre envíos consecutivos, K como las GPUs del primer intento,
> DUR(c, resultado) como la duración de cada intento según la clase y si falló, y NF(c) como la
> cantidad de intentos fallidos de cada trabajo según la clase. Un intento se considera fallido si
> hubo otro intento posterior del mismo trabajo, o si fue el último y el trabajo terminó con estado
> Failed; los intentos cancelados por el usuario (Killed) no se consideran fallas.

## Aclaraciones junto a la Tabla 1

> La condición NQ = 0 del evento Llegada se evalúa antes de agregar a la cola el trabajo que llega.
> En los eventos Fin(j) y Vence W, la condición [A] se evalúa en forma repetida: se arrancan
> trabajos mientras sea posible (el primero de la cola en forma local, o repartido si ya cumplió W, y
> con BF los siguientes que entren en forma local). Con BF, el adelantamiento no reserva GPUs para el
> primero de la cola. Si dos eventos coinciden en el tiempo, se procesa primero Fin(j), después
> Llegada y por último Vence W. Las máquinas adicionales de un trabajo repartido son las que usa por
> encima de la colocación local mínima, ⌈K/8⌉.

## Cambio en la Tabla de Eventos Futuros

Sin cambios: TPLL, TPS(j) y TPW. Se aclara que TPW = TE1 + W si el primero de la cola todavía no
cumplió la espera W y, en otro caso, TPW = HV.

**Pendiente fuera de este documento:** el diagrama de flujo y las subrutinas (Ilustraciones 5 y 6)
no existen todavía en `Diagrama/` y tienen que reflejar estos cambios.
