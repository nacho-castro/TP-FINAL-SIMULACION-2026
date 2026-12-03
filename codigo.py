"""
TP FINAL SIMULACIÓN - UTN FRBA
Clúster de GPUs compartido: colas con localidad, reparto de trabajos y reintentos

---------------- ESCENARIO ----------------
- Hay M máquinas: 58% tienen 2 GPUs y 42% tienen 8 GPUs.
- Llegan trabajos de entrenamiento. Cada uno pide K GPUs.
- Arranca solo si consigue las K GPUs al mismo tiempo.

Colocación local (usar la menor cantidad de máquinas):
- K <= 2     : una máquina con K libres (primero las de 2, si no una de 8)
- 2 < K <= 8 : una máquina de 8 con K libres
- K > 8      : [K/8] máquinas de 8 totalmente libres
- Entre máquinas del mismo tipo se elige la de menos GPUs libres.

Reglas:
- W: si el primero de la cola espera W min, puede arrancar repartido
     (en GPUs sueltas, tomando primero las máquinas con más libres).
     Duración = DUR * (1 + 0.15 * máquinas adicionales)
- POL: FIFO estricto o FIFO con backfilling (uno de atrás se adelanta
       si entra local).
- R: si un intento falla y quedan reintentos, vuelve al final de la cola.
     Si no quedan, se abandona.

---------------- OBJETIVO ----------------
Comparar escenarios variando M, POL, W y R.

---------------- DATASET ----------------
Philly Traces (Microsoft): https://github.com/msr-fiddle/philly-traces
- cluster_job_log (JSON): 117.325 trabajos (07/08/2017 a 22/12/2017)
- cluster_machine_list (CSV): máquinas y sus GPUs

fdp a obtener:
- IA     : diferencia entre envíos consecutivos
- K      : GPUs del primer intento
- DUR(K) : end_time - start_time de cada intento, por clase
- PF(K)  : proporción de intentos fallidos por clase
           (falla si hubo otro intento después, o si fue el último y
           terminó Failed. Killed NO es falla)

Clases:
- 1: K = 1
- 2: 2 <= K <= 4
- 3: 5 <= K <= 8
- 4: K > 8

---------------- METODOLOGÍA ----------------
Evento a evento. Unidad: minutos. TF = 10 años (5.256.000 min).
Al llegar a TF se hace vaciamiento (TPLL = HV).

---------------- VARIABLES ----------------
Datos:
- IA, K, DUR(K), PF(K)

Control:
- M, POL, W, R

Resultado:
- PEC(c): promedio de espera en cola por clase [min]
- PEL(c): % de trabajos por clase que esperan más de 1 hora
- PUG   : % de utilización de GPUs
- PTR   : % de trabajos que arrancan repartidos
- PGF   : % de GPU-horas gastadas en intentos fallidos
- PTA   : % de trabajos abandonados

Estado:
- GL(m)      : GPUs libres en la máquina m
- NQ         : trabajos en cola
- K(i), TE(i): GPUs pedidas e instante de entrada a la cola
- RI(i)

