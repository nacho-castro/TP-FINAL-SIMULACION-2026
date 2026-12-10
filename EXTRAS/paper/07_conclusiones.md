# Conclusión

<!-- Fuente: results/tables/resultados_escenarios.csv (ver 05_resultados_discusion.md, Tablas 6 y 7).
     Responde las preguntas de la Introducción y cierra con la recomendación de M, POL, W y R. -->

## [PENDIENTE: Principales hallazgos]

El modelo de simulación permitió estudiar un clúster de GPUs compartido con la carga y la mezcla de
trabajos de Philly Traces, y comparar diez configuraciones del scheduler a lo largo de 10 años
simulados. El hallazgo principal es que, con la carga observada (ρ = 0,75 en el clúster base), el
clúster es metaestable cuando se permite repartir trabajos con FIFO estricto: puede funcionar años
con esperas de segundos y, ante una ráfaga de llegadas, entrar en un régimen de colapso del que no
sale, porque la penalización por reparto consume la capacidad que necesitaría para recuperarse. Así
ocurrió en el 34% de las réplicas del escenario base y en el 36% de las del escenario con W = 0.

Respecto de las preguntas planteadas en la Introducción:

- **¿El backfilling acorta la espera de los trabajos chicos a costa de los grandes?** Acorta mucho
  la espera de los chicos: la de la clase 1 pasa de 2,5 minutos a cero sin reparto, y de 0,17 a
  0,001 minutos con W = 30. Para los trabajos de más de 8 GPUs la espera media es algo mayor
  (por ejemplo, 3,9 frente a 2,9 minutos sin reparto), aunque la diferencia no resultó
  estadísticamente significativa con 10 réplicas. Además, el backfilling evitó el colapso en todas
  las réplicas, lo que beneficia también a los trabajos grandes.
- **¿Ese efecto cambia con W?** Sí. El contraste entre clases es mayor sin reparto (W = HV), donde
  los trabajos grandes solo arrancan cuando se liberan máquinas completas, y casi desaparece con
  W = 0, donde el primero de la cola puede repartirse enseguida (0,064 minutos de espera en la
  clase 4).
- **¿Cómo afecta R a la relación entre abandonos y GPU-horas perdidas?** Con R = 3 se abandona el
  6,81% de los trabajos y los intentos fallidos consumen el 27,4% de la capacidad; con R = 0 se
  abandona el 22,70% y los intentos fallidos consumen el 12,2%. Los reintentos rescatan unos 16 de
  cada 100 trabajos a cambio de unos 15 puntos porcentuales de capacidad dedicados a intentos que
  fallan.

## [PENDIENTE: Comparación de métricas entre escenarios]

La utilización útil (73,5%), el porcentaje de GPU-horas fallidas (37,2%) y el de trabajos
abandonados (6,81%) son iguales en todos los escenarios estables con M0 y R = 3: ninguna política
atiende más trabajo que otra, y las diferencias aparecen en la espera y en el riesgo de colapso.
Entre los escenarios que no colapsaron con M0 y R = 3, la espera de la clase 1 va de 2,5 minutos
(FIFO sin reparto) a 0,001 minutos o menos (cualquier variante con backfilling), y la de la clase 4,
de 0,064 minutos (BF con W = 0) a 3,9 minutos (BF sin reparto). El clúster reducido colapsa siempre,
con una utilización útil del 48,0%, y el ampliado elimina la espera a costa de bajar la utilización
al 61,3%.

## [PENDIENTE: Conclusión final y recomendación]

Se recomienda operar el clúster con **M = M0 = 552 máquinas, backfilling (POL = BF), sin reparto
(W = HV) y R = 3 reintentos** (escenario 10). Con esta configuración ninguna réplica colapsó, la
espera promedio es menor a un minuto en las clases 1 a 3 y de 3,9 ± 1,5 minutos en la clase 4,
despreciable frente a duraciones medias de cientos de minutos, y la utilización es del 73,5%, la
misma que en el resto de los escenarios estables. Se prefiere W = HV frente a W = 0 o W = 30 con
backfilling, que tienen esperas algo menores para la clase 4, porque elimina por completo el
mecanismo de colapso por reparto, mientras que con W finito el colapso no puede descartarse con 10
réplicas. No se recomienda reducir el clúster, que colapsó en todas las réplicas, ni ampliarlo,
porque M0 ya ofrece esperas de segundos. Sobre R, se mantiene R = 3 porque reduce los abandonos de
22,70% a 6,81%; si el costo de las GPU-horas fallidas fuera prioritario, convendría estudiar valores
intermedios (R = 1 o 2), que no se simularon en este trabajo.
