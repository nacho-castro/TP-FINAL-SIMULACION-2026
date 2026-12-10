# [PENDIENTE: Antecedentes o estudios relacionados]

<!-- No se redacta todavía: la consigna prohíbe inventar referencias. Abajo hay una propuesta de dónde
     buscar; el párrafo se escribe cuando el grupo haya leído y verificado las fuentes. -->

## Propuesta de búsqueda

Ninguna de estas fuentes fue verificada en este trabajo: son **candidatas** que hay que buscar, leer
y citar con los datos bibliográficos tomados de la fuente original.

| Tema del antecedente | Dónde buscar | Qué aportaría al paper |
|---|---|---|
| El dataset y sus características | Artículo de USENIX ATC 2019 que ya figura en Referencias ("Analysis of Large-Scale Multi-Tenant GPU Clusters for DNN Training Workloads"). Página del artículo en usenix.org (proceedings de ATC '19) | Autores completos (faltan en la referencia actual), descripción de Philly, efecto de la localidad y de las fallas. Es el antecedente principal |
| Backfilling en clústeres de cómputo | Google Scholar o dblp: "EASY backfilling", "backfilling IBM SP2", "Parallel Workloads Archive" | Origen del backfilling y su efecto conocido sobre trabajos chicos y grandes (pregunta central de la introducción) |
| Schedulers de GPUs para entrenamiento de redes neuronales | Proceedings de USENIX OSDI y NSDI (2018–2020): buscar "GPU cluster scheduler deep learning" | Trabajos que tratan localidad, reparto entre máquinas y equidad, para contrastar el supuesto de penalización del 15% |
| Metodología de simulación | Bibliografía de la cátedra (apuntes de Simulación, UTN FRBA) y libros clásicos de simulación de eventos discretos disponibles en la biblioteca | Respaldo de la metodología Evento a Evento, réplicas, intervalos de confianza y números aleatorios comunes |

## Sugerencia de estructura del párrafo (sin referencias, a completar)

> El dataset utilizado fue analizado por sus autores en [REF ATC 2019], donde se estudia [...]. El
> backfilling es una técnica conocida en clústeres de cómputo de alto rendimiento [REF], que [...].
> Trabajos más recientes sobre schedulers de GPUs [REF] abordan [...]. El presente trabajo se
> diferencia en que [...].
