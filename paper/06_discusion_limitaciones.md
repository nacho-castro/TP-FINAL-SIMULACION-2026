# Discusión: limitaciones, alcance y trabajo futuro

<!-- Las secciones "Análisis comparativo" y "Efecto de W, POL, M y R" están en 05_resultados_discusion.md,
     porque dependen de results/tables/escenarios_resumen.csv. -->

## [PENDIENTE: Limitaciones del modelo]

El modelo trata al clúster como un único conjunto de máquinas compartido por todos los equipos. En
Philly, en cambio, las máquinas se dividen en clústeres virtuales asignados a cada equipo, por lo que
la cola y la fragmentación reales no son exactamente las del modelo. Tampoco se distingue entre los
modelos de GPU del inventario, que tienen distinta memoria: solo importa la cantidad de GPUs por
máquina.

La penalización por reparto (15% de duración adicional por cada máquina adicional, sin tope) es un
supuesto del operador y no se estimó con los datos. Los resultados de los escenarios con W finito
son muy sensibles a ella: un trabajo de 128 GPUs repartido entre máquinas de 2 GPUs puede durar
hasta 8,2 veces más que en forma local.

El backfilling se modela sin reserva: un trabajo de atrás se adelanta siempre que entre en forma
local, sin garantizar un instante de arranque al primero de la cola. Es la variante más agresiva y la
que más favorece a los trabajos chicos; con reserva, el efecto sobre los trabajos grandes sería
menor.

Cada reintento vuelve al final de la cola con un nuevo instante de entrada y conserva la cantidad de
GPUs del primer intento. Las fallas no dependen del estado del clúster (por ejemplo, de que el
trabajo se haya repartido), y los intentos cancelados por el usuario (Killed) se tratan como intentos
exitosos, aunque su duración esté recortada.

Por último, las llegadas se modelan como un proceso de renovación: los intervalos son independientes
e idénticamente distribuidos. El flujo real tiene ráfagas y variaciones diarias y semanales que ese
supuesto no reproduce, y la simulación de 10 años repite un comportamiento medido en 136,9 días.

## [PENDIENTE: Limitaciones de las FDP utilizadas]

El dataset abarca unos cuatro meses y medio de un único clúster, con 51,9 días sin registro de
envíos que se excluyeron del cálculo de IA. La tasa de llegadas depende del umbral elegido para esa
exclusión (Tabla 2) y, como el modelo es muy sensible a la carga, ese umbral es una fuente de
incertidumbre relevante.

Las distribuciones paramétricas suavizan los picos de los datos reales: en particular, los intentos
fallidos de las clases 3 y 4 tienen un pico cercano a un minuto que la log-logística y la Lomax no
reproducen (KS de dos muestras de 0,100 y 0,114). Para tres grupos de duración y para IA no se
encontró una distribución paramétrica que cumpliera el criterio, y se usó la distribución empírica,
que no genera valores fuera de los observados. Las distribuciones paramétricas se truncaron en el
máximo observado. Aun así, la media de la duración tiene errores de hasta −8,1% (clase 1 exitosos) y
+9,4% (clase 3 exitosos) respecto de los datos.

NF(c) está censurado por el límite de reintentos del clúster de origen, que produce un pico en
NF = 5. Con R ≤ 4, como en todos los escenarios estudiados, solo importan las probabilidades de
NF = 0 a R y de NF > R, de modo que la censura no afecta los resultados; sí los afectaría en
escenarios con R ≥ 5. Además, K y NF se generan en forma independiente de la duración, y la
duración de cada intento es independiente de la de los intentos anteriores del mismo trabajo.

## [PENDIENTE: Alcance y trabajo futuro]

Los resultados valen para un clúster con la carga y la mezcla de trabajos de Philly en 2017 y para
las reglas de colocación descriptas. Como líneas de trabajo futuro se proponen: (1) estimar la
penalización por reparto con mediciones reales de entrenamiento distribuido y probar una
penalización con tope; (2) evaluar backfilling con reserva para el primero de la cola; (3) modelar
la variación diaria y semanal de las llegadas con un proceso no homogéneo; (4) simular los clústeres
virtuales por equipo, y (5) buscar un mecanismo de control de admisión que evite el colapso cuando la
carga se acerca al umbral de estabilidad.
