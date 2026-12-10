# Resultados y discusión (análisis comparativo)

<!-- Fuentes: results/tables/resultados_escenarios.csv (media ± IC 95% por escenario y régimen),
     colapso_por_replica.csv, carga_ofrecida.csv; docs/decisiones.md D25 y D26.
     Figuras: Graficos/cola_anual.png, espera_por_clase.png, colapso_por_escenario.png,
     utilizacion_por_escenario.png. Esperas en minutos. -->

## Párrafo después de los escenarios

Se agregó un décimo escenario, (10) backfilling sin reparto (POL = BF, W = HV), para evaluar la
configuración que se recomienda en las conclusiones. M0 = 552 máquinas corresponde a 321 máquinas de
2 GPUs y 231 de 8 GPUs (2.490 GPUs), según el inventario del dataset. Cada escenario se corrió con 10
réplicas de 10 años (semillas 2026 a 2035); los escenarios 1 y 3 se extendieron a 50 réplicas
(semillas 2026 a 2075) por su comportamiento metaestable, descripto en Resultados. Las métricas se
informan como media ± semiamplitud del intervalo de confianza del 95% (t de Student). Una réplica se
considera colapsada si al final de algún año quedan más de 1.000 trabajos en cola; en las réplicas
estables ese valor nunca superó los 42 trabajos, y en las colapsadas superó los 165.000 al año 10.
La proporción de réplicas colapsadas se informa con su intervalo exacto de Clopper-Pearson, y el
resto de las métricas se calcula sobre las réplicas estables.

## [PENDIENTE: Descripción general de los resultados obtenidos]

La Tabla 6 resume los diez escenarios. El hallazgo principal es que el clúster puede funcionar en
dos regímenes muy distintos. En el régimen estable, la cola está casi siempre vacía y la espera
promedio es de segundos a pocos minutos. En el régimen colapsado, la cola crece sin límite: la espera
promedio supera los 300.000 minutos y más de la mitad de los intentos esperan más de una hora. El
paso de un régimen al otro lo provoca el reparto de trabajos: un trabajo repartido dura más (15% por
cada máquina adicional), esa capacidad perdida agranda la cola y, con W finito, una cola más larga
hace que el primero cumpla W y se reparta con más frecuencia. Los escenarios que permiten repartir
con FIFO estricto (1 y 3) colapsaron en alrededor de un tercio de las réplicas, y el clúster
reducido (7) en todas (Ilustración 9).

La utilización de GPUs (PUG) es prácticamente la misma en todos los escenarios estables con M0 y
R = 3 (73,5% a 73,7%), porque la carga ofrecida es la misma (ρ = 0,75) y el clúster logra atenderla.
Lo mismo ocurre con el porcentaje de GPU-horas en intentos fallidos (PGF ≈ 37,2%) y con el de
trabajos abandonados (PTA = 6,81%), que dependen de los datos de falla y de R, pero no de la
política de cola ni de W. Las diferencias entre esos escenarios aparecen, por lo tanto, en la espera
(Tabla 7) y en la probabilidad de colapso.

| Escenario | Colapsadas | PUG (%) | PUG_util (%) | PTR (%) | PGF (%) | PTA (%) |
|---|---|---|---|---|---|---|
| 1. Base (FIFO, W = 30) | 17/50 | 73,6 ± 0,1 | 73,5 ± 0,1 | 0,046 ± 0,005 | 37,2 ± 0,1 | 6,81 ± 0,00 |
| 2. FIFO, W = HV | 0/10 | 73,5 ± 0,3 | 73,5 ± 0,3 | 0,000 ± 0,000 | 37,2 ± 0,1 | 6,81 ± 0,01 |
| 3. FIFO, W = 0 | 18/50 | 73,7 ± 0,2 | 73,5 ± 0,1 | 0,061 ± 0,006 | 37,2 ± 0,1 | 6,81 ± 0,00 |
| 4. FIFO, W = 240 | 0/10 | 73,5 ± 0,3 | 73,5 ± 0,3 | 0,011 ± 0,005 | 37,2 ± 0,1 | 6,81 ± 0,01 |
| 5. BF, W = 30 | 0/10 | 73,7 ± 0,4 | 73,4 ± 0,3 | 0,027 ± 0,005 | 37,2 ± 0,1 | 6,81 ± 0,01 |
| 6. BF, W = 0 | 0/10 | 73,7 ± 0,3 | 73,5 ± 0,3 | 0,058 ± 0,011 | 37,2 ± 0,2 | 6,81 ± 0,01 |
| 7. 0,8·M0 (*) | 10/10 | 98,4 ± 0,3 | 48,0 ± 0,2 | 18,733 ± 0,028 | 37,4 ± 0,4 | 6,81 ± 0,01 |
| 8. 1,2·M0 | 0/10 | 61,3 ± 0,2 | 61,3 ± 0,2 | 0,000 ± 0,000 | 37,2 ± 0,1 | 6,81 ± 0,01 |
| 9. R = 0 | 0/10 | 38,8 ± 0,2 | 38,8 ± 0,2 | 0,000 ± 0,000 | 31,3 ± 0,1 | 22,70 ± 0,01 |
| 10. BF, W = HV | 0/10 | 73,5 ± 0,3 | 73,5 ± 0,3 | 0,000 ± 0,000 | 37,2 ± 0,1 | 6,81 ± 0,01 |

Tabla 6: Resultados por escenario (media ± IC 95% de las réplicas estables; (*) en el escenario 7 todas las réplicas colapsan y se informan sus medias)

## [PENDIENTE: Resultados del escenario base]

En el escenario base (M0, FIFO estricto, W = 30 minutos, R = 3) colapsaron 17 de las 50 réplicas
(34,0%, IC 95%: 21,2% a 48,8%). Los colapsos ocurrieron en distintos años, del primero al noveno
(Ilustración 7): el sistema puede funcionar varios años con la cola casi vacía y, ante una ráfaga de
llegadas, pasar al régimen colapsado sin recuperarse. Se trata de un comportamiento metaestable.

En las 33 réplicas estables el desempeño es muy bueno: la espera promedio por intento va de
0,17 ± 0,02 minutos en la clase 1 a 0,31 ± 0,03 minutos en la clase 4, menos del 0,01% de los
intentos espera más de una hora, solo el 0,046% de los intentos arranca repartido y la utilización
es de 73,6%. En las 17 réplicas colapsadas, en cambio, la espera promedio de la clase 1 es de
361.756 minutos (unos 251 días), el 61,6% de los intentos espera más de una hora y el 11,7% arranca
repartido. La utilización sube al 90,4%, pero la utilización útil (sin la penalización por reparto)
cae al 55,3%: el clúster está más ocupado y atiende menos trabajo.

## [PENDIENTE: Resultados de los escenarios de espera máxima y backfilling (2 a 6)]

Con FIFO estricto, el valor de W determina tanto la espera como el riesgo de colapso. Sin reparto
(escenario 2, W = HV) ninguna de las 10 réplicas colapsó, pero la espera promedio sube a unos
2,5 minutos en las clases 1 a 3 y a 2,9 ± 0,9 minutos en la clase 4, y entre el 1,1% y el 1,3% de
los intentos espera más de una hora. Con W = 240 minutos (escenario 4) los resultados son parecidos
(1,6 a 1,9 minutos) y el reparto es muy poco frecuente (0,011% de los intentos). Con W = 0
(escenario 3), en cambio, colapsaron 18 de las 50 réplicas (36,0%, IC 95%: 22,9% a 50,8%), una
proporción similar a la del escenario base. Sus réplicas estables tienen las esperas más cortas con
FIFO (0,014 minutos), lo que muestra que el reparto inmediato reduce la espera mientras el sistema no
colapsa, pero vuelve frágil al clúster.

Con backfilling (escenarios 5, 6 y 10) ninguna réplica colapsó y la espera de los trabajos chicos
prácticamente desaparece: la de la clase 1 es menor a 0,002 minutos en los tres casos (Tabla 7,
Ilustración 8). La espera crece con el tamaño del trabajo: con W = 30 va de 0,001 minutos en la
clase 1 a 0,38 ± 0,11 en la clase 4, y con W = HV, de cero a 3,9 ± 1,5 minutos. El
backfilling también reduce el reparto: con W = 30, el porcentaje de intentos repartidos baja de
0,046% con FIFO a 0,027%, porque los trabajos que entran en forma local se adelantan y la cola se
mantiene más corta.

| Escenario | Clase 1 | Clase 2 | Clase 3 | Clase 4 | PEL clase 4 (%) |
|---|---|---|---|---|---|
| 2. FIFO, W = HV | 2,506 ± 0,783 | 2,445 ± 0,770 | 2,536 ± 0,812 | 2,920 ± 0,883 | 1,33 ± 0,33 |
| 4. FIFO, W = 240 | 1,586 ± 0,408 | 1,561 ± 0,410 | 1,622 ± 0,421 | 1,934 ± 0,450 | 1,14 ± 0,25 |
| 1. Base (FIFO, W = 30) | 0,168 ± 0,017 | 0,170 ± 0,017 | 0,211 ± 0,021 | 0,311 ± 0,027 | 0,01 ± 0,00 |
| 3. FIFO, W = 0 | 0,014 ± 0,008 | 0,014 ± 0,008 | 0,014 ± 0,008 | 0,016 ± 0,009 | 0,01 ± 0,01 |
| 10. BF, W = HV | 0,000 ± 0,000 | 0,061 ± 0,043 | 0,688 ± 0,308 | 3,931 ± 1,508 | 0,95 ± 0,28 |
| 5. BF, W = 30 | 0,001 ± 0,001 | 0,026 ± 0,011 | 0,163 ± 0,052 | 0,378 ± 0,108 | 0,05 ± 0,04 |
| 6. BF, W = 0 | 0,001 ± 0,001 | 0,008 ± 0,007 | 0,034 ± 0,032 | 0,064 ± 0,052 | 0,03 ± 0,03 |
| 8. 1,2·M0 | 0,000 ± 0,000 | 0,000 ± 0,000 | 0,000 ± 0,000 | 0,000 ± 0,000 | 0,00 ± 0,00 |
| 9. R = 0 | 0,000 ± 0,000 | 0,000 ± 0,000 | 0,000 ± 0,000 | 0,000 ± 0,000 | 0,00 ± 0,00 |

Tabla 7: Espera promedio en cola por intento, PEC(c), en minutos, y porcentaje de intentos de la clase 4 que esperan más de 60 minutos (réplicas estables; en los escenarios 1 y 3 solo las estables)

## [PENDIENTE: Resultados de los escenarios de tamaño del clúster y reintentos (7 a 9)]

Con el clúster reducido (escenario 7, 442 máquinas y 1.994 GPUs) la carga ofrecida sube a 0,94 y
las 10 réplicas colapsan durante el primer año. Al final de ese año ya hay unos 170.000 trabajos en
cola y al final del décimo, unos 1,9 millones. La espera promedio supera los 1,3 millones de minutos
y el 99% de los intentos espera más de una hora. El 18,7% de los intentos arranca repartido: la
utilización llega al 98,4%, pero la utilización útil es de apenas el 48,0%, de modo que casi la
mitad de la capacidad se pierde en la penalización por reparto. Estos valores crecen con TF y no
representan un estado estacionario; se informan solo para describir el régimen colapsado.

Con el clúster ampliado (escenario 8, 662 máquinas y 2.986 GPUs) la carga baja a 0,63, ninguna
réplica colapsa y la espera es prácticamente nula en todas las clases (menos de 0,001 minutos). El
costo es una utilización menor, de 61,3%.

Sin reintentos (escenario 9, R = 0) cada trabajo cuyo primer intento falla se abandona. El
porcentaje de trabajos abandonados sube de 6,81% a 22,70%, y la carga baja a 0,40, por lo que la
utilización cae al 38,8% y ningún trabajo espera: en las 10 réplicas el máximo de trabajos en cola
fue 1, que corresponde al trabajo que llega y arranca en el mismo instante. Las GPU-horas en intentos
fallidos bajan del 37,2% al 31,3% de las GPU-horas usadas, y del 27,4% al 12,2% de la capacidad
total del clúster.

## [PENDIENTE: Análisis comparativo entre escenarios]

La comparación entre escenarios muestra que la decisión más importante no es la política de cola
sino si se permite repartir con FIFO estricto. Las configuraciones con FIFO y W de 0 o 30 minutos
logran, mientras son estables, esperas de segundos, pero colapsan en alrededor de un tercio de las
réplicas de 10 años (Ilustración 9). Las configuraciones sin reparto o con reparto muy tardío
(W = HV o W = 240) no colapsaron, a cambio de esperas de algunos minutos. Con backfilling no colapsó
ninguna réplica, con cualquier W.

Esta ventaja del backfilling se explica porque mantiene la cola corta. Con FIFO estricto, un trabajo
grande al frente de la cola bloquea a todos los que vienen detrás aunque haya GPUs libres para
ellos; mientras tanto la cola crece y el primero cumple W, de modo que el reparto se vuelve
frecuente. Con backfilling, los trabajos que entran en forma local se adelantan, la cola se vacía
rápidamente y el reparto queda reservado para pocos casos. La utilización útil y el porcentaje de
GPU-horas fallidas son iguales en todos los escenarios estables con M0 y R = 3 (Ilustración 10):
ninguna política atiende más trabajo que otra, solo cambia cuánto espera cada trabajo y cuán
probable es el colapso.

Un punto a tener en cuenta es que las métricas de los escenarios 1 y 3 se calculan sobre las réplicas
estables, por lo que describen al sistema condicionado a no colapsar y no deben compararse sin esa
aclaración con las de los escenarios que no colapsan. Además, que ninguna de las 10 réplicas de un
escenario colapse no descarta el colapso: con 10 réplicas, el intervalo de confianza de la
proporción de colapsos llega hasta el 30,8%. En los escenarios con W = HV (2 y 10) el mecanismo de
colapso descripto no puede actuar, porque ningún trabajo se reparte y la carga ofrecida (0,75) es
menor que 1. En los escenarios 8 y 9 el reparto está permitido, pero la carga es tan baja (0,63 y
0,40) que casi nunca se forma cola: menos del 0,001% de los intentos arranca repartido.

## [PENDIENTE: Efecto de W, la política de cola, M y R]

**Espera máxima W.** Con FIFO estricto, bajar W reduce la espera de las réplicas estables
(de 2,5 minutos con W = HV a 0,17 con W = 30 y 0,014 con W = 0, en la clase 1), pero introduce el
riesgo de colapso. El efecto no es gradual: con W = 240 no se observaron colapsos y con W = 30 o
W = 0 colapsó alrededor de un tercio de las réplicas.

**Política de cola POL.** El backfilling acorta la espera de los trabajos chicos: en la clase 1
pasa de 2,5 minutos a cero con W = HV, y de 0,17 a 0,001 minutos con W = 30. Para la
clase 4 la espera media es algo mayor con backfilling (3,9 ± 1,5 frente a 2,9 ± 0,9 minutos con
W = HV; 0,38 ± 0,11 frente a 0,31 ± 0,03 con W = 30; 0,064 ± 0,052 frente a 0,016 ± 0,009 con
W = 0), aunque con 10 réplicas los intervalos se superponen y la diferencia no es estadísticamente
significativa. El efecto depende de W: sin reparto (W = HV) el contraste entre clases es máximo,
porque los trabajos de la clase 4 solo pueden arrancar cuando se liberan máquinas de 8 GPUs completas
y los chicos los adelantan; con W = 0 el primero de la cola puede repartirse enseguida y la espera
de la clase 4 baja a 0,064 minutos.

**Cantidad de máquinas M.** El sistema es muy sensible a M. Con 0,8·M0 la carga ofrecida (0,94) es
menor que 1, pero con FIFO y W = 30 la penalización por reparto la
lleva por encima de la capacidad y el clúster colapsa en el primer año. Con 1,2·M0 la espera
desaparece, pero un 20% más de máquinas solo mejora esperas que en M0 ya eran de segundos para las
réplicas estables, y la utilización baja de 73,6% a 61,3%.

**Reintentos R.** Los reintentos agregan carga: con R = 0 la carga ofrecida baja de 0,75 a 0,40 y
la espera desaparece. Pero el efecto principal de R es sobre la relación entre abandonos y GPU-horas
perdidas. Con R = 3 se abandona el 6,81% de los trabajos y el 27,4% de la
capacidad del clúster se consume en intentos fallidos; con R = 0 se abandona el 22,70% y los
intentos fallidos consumen el 12,2% de la capacidad. Permitir tres reintentos completa unos 16 de
cada 100 trabajos que de otro modo se abandonarían, a cambio de destinar unos 15 puntos porcentuales
más de la capacidad a intentos que fallan.

## Figuras de resultados (Anexo)

![Ilustración 7. Trabajos en cola al final de cada año, por réplica (escenarios 1, 3 y 7)](Graficos/cola_anual.png)

![Ilustración 8. Espera promedio por clase según W y la política de cola](Graficos/espera_por_clase.png)

![Ilustración 9. Proporción de réplicas que colapsan, por escenario](Graficos/colapso_por_escenario.png)

![Ilustración 10. Utilización de GPUs y GPU-horas en intentos fallidos, por escenario](Graficos/utilizacion_por_escenario.png)
