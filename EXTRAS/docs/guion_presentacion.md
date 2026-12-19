# Guion de la presentación oral (10 minutos)

Generado por `EXTRAS/scripts/armar_presentacion.py` junto con `ENTREGA/Presentacion TP Final.pptx`. El mismo texto está en las notas del orador de cada diapositiva. Si cambian el guion, cámbienlo en el script y vuelvan a correrlo, así las notas y este archivo no se desincronizan.

Los tiempos suponen un ritmo de 130 palabras por minuto, que es hablar tranquilo. Es un guion aproximado: no hace falta leerlo, sirve para saber qué decir y cuánto dura cada parte.

## Reparto

| Orador | Diapositivas | Tiempo objetivo | Palabras | Tiempo a 130 palabras/min |
|---|---|---|---|---|
| Ignacio Castro Planas | 1, 2, 3, 4 | 2:30 | 292 | 2:15 |
| Facundo Diez Forradellas | 5, 6 | 2:25 | 292 | 2:15 |
| Javier Ignacio De Vergilio | 7, 8, 9 | 2:30 | 314 | 2:25 |
| Alan Lionel Figueredo Aguiar | 10, 11, 12 | 2:35 | 301 | 2:19 |
| **Total** | 1 a 12 | **10:00** | 1199 | 9:13 |

El texto leído dura un poco menos que el objetivo: la diferencia queda para pausas, cambios de diapositiva y señalar los gráficos.

Consejos: ensayen con cronómetro; el pase al compañero siguiente es la última frase de cada bloque; si van largos, recorten en las diapositivas 6 y 10, que son las que más texto tienen.

## Ignacio Castro Planas (0:00 a 2:30)

### Diapositiva 1: Portada (0:20)

Buenas. Somos Ignacio, Facundo, Javier y Alan. Nuestro trabajo simula un clúster de GPUs compartido, como los que usan los laboratorios de inteligencia artificial para entrenar modelos. Lo hicimos con datos reales de Microsoft y con la metodología Evento a Evento.

### Diapositiva 2: El problema (1:00)

Arranquemos por el problema. Un clúster tiene muchas máquinas: algunas con 2 GPUs y otras con 8. Cada equipo manda trabajos de entrenamiento, y cada trabajo pide una cantidad K de GPUs. La regla clave es que un trabajo solo arranca si consigue todas sus GPUs al mismo tiempo, y en lo posible dentro de una misma máquina. Miren el dibujo: hay seis GPUs libres en total, pero están desparramadas. Un trabajo que pide cuatro no entra en ninguna máquina. Eso se llama fragmentación. Entonces el trabajo tiene dos caminos: esperar a que se libere una máquina, o arrancar repartido en GPUs sueltas de varias máquinas. Repartir tiene un costo: la comunicación entre máquinas lo hace más lento, y suponemos que dura un 15% más por cada máquina extra.

### Diapositiva 3: Cuatro perillas (0:50)

Frente a esto, quien opera el clúster tiene cuatro perillas, que son nuestras variables de control. M, la cantidad de máquinas: probamos el tamaño real, 552, y también un 20% menos y un 20% más. POL, la política de cola: FIFO estricto, donde nadie se adelanta, o backfilling, donde un trabajo de atrás puede adelantarse si entra en una máquina. W, cuánto tiene que esperar el primero de la cola antes de poder repartirse. Y R, cuántas veces se reintenta un trabajo que falla.

### Diapositiva 4: Tres preguntas (0:20)

Con esas perillas queremos responder tres preguntas: si el backfilling ayuda a los trabajos chicos a costa de los grandes, si eso cambia con W, y cuánto cuestan los reintentos.

**Pase:** Facundo les cuenta de dónde salen los datos.

## Facundo Diez Forradellas (2:30 a 4:55)

### Diapositiva 5: Datos reales (1:10)

Gracias. Usamos Philly Traces, un registro público de Microsoft Research con 117.325 trabajos enviados a un clúster real durante cuatro meses y medio de 2017. Después de limpiar los registros incompletos nos quedaron 111.561. Hay tres cosas que nos llamaron la atención. Primero, casi 9 de cada 10 trabajos piden una sola GPU, aunque hay algunos que piden hasta 128. Segundo, la carga está muy concentrada: el 1% de los trabajos más pesados consume más de la mitad del tiempo de GPU: unos pocos trabajos gigantes dominan la carga. Y tercero, las fallas: un trabajo de una GPU falla al menos una vez en el 18% de los casos, pero uno de más de 8 GPUs falla en el 65%. Los trabajos grandes fallan mucho más.

### Diapositiva 6: De los datos al modelo (1:15)

De estos datos salen cuatro variables: el intervalo entre arribos, las GPUs que pide cada trabajo, la duración de cada intento y la cantidad de fallas por trabajo. Para las continuas usamos Fitter, que prueba catorce distribuciones. Pero con colas tan pesadas, la distribución que mejor copiaba la forma podía errar la media hasta en un 60%, y la media es lo que define cuánta carga recibe el clúster. Por eso pedimos dos condiciones: buena forma, medida con Kolmogorov-Smirnov, y la media dentro de un 10%. Si ninguna cumplía, usamos los datos tal cual, con su distribución empírica: así quedaron el intervalo entre arribos y tres de los ocho grupos de duración. Acá ven los histogramas reales en azul contra los simulados en naranja. Un detalle que nos marcó el profesor: la falla no la modelamos como un sí o no con probabilidad fija, sino con la cantidad de intentos fallidos de cada trabajo, que sí es un dato del dataset.

**Pase:** Javier sigue con el modelo.

## Javier Ignacio De Vergilio (4:55 a 7:25)

### Diapositiva 7: Cómo simulamos (1:00)

El modelo es Evento a Evento y tiene tres eventos: la llegada de un trabajo, el fin de un intento y lo que llamamos Vence W, el momento en que el primero de la cola cumple su espera máxima y puede repartirse. Para describir el sistema en cualquier instante alcanzan dos variables de estado: las GPUs libres en cada máquina y la cantidad de trabajos en cola. Lo demás, como cuántas GPUs pide un trabajo o cuántos reintentos lleva, son atributos de cada trabajo. Usamos números aleatorios comunes: con la misma semilla, todos los escenarios reciben la misma secuencia de trabajos, así la comparación es justa. Simulamos diez años, que son unos 4,8 millones de trabajos por corrida, y verificamos el código con 23 pruebas automáticas, incluidos casos chicos que calculamos a mano.

### Diapositiva 8: Diez escenarios (0:45)

Armamos diez escenarios. Todos parten del caso base: 552 máquinas, FIFO estricto, W de 30 minutos y tres reintentos. Cada escenario mueve una perilla, y el color indica cuál: los naranjas solo cambian W, los azules prueban el backfilling, los verdes el tamaño del clúster y el violeta los reintentos. Cada uno se corrió diez veces con semillas distintas, y los escenarios 1 y 3, cincuenta veces, por lo que les muestro ahora.

### Diapositiva 9: El colapso (0:45)

El hallazgo más importante fue inesperado. En el caso base colapsó el 34% de las réplicas: el clúster anduvo bien durante años y, de golpe, la cola empezó a crecer sin freno. En el gráfico, cada línea naranja es una réplica que colapsó. ¿Por qué pasa? Es un círculo vicioso: un trabajo repartido tarda más, eso agranda la cola, el primero cumple W más seguido y se reparte otra vez. En colapso el clúster está ocupado al 90%, pero solo el 55% es trabajo útil: el resto se pierde en la penalización por repartir. Con W igual a cero pasó lo mismo.

**Pase:** Alan les cuenta cómo se evita.

## Alan Lionel Figueredo Aguiar (7:25 a 10:00)

### Diapositiva 10: Backfilling (1:00)

Gracias. La primera pregunta era sobre el backfilling. El gráfico compara FIFO estricto con backfilling, los dos sin reparto. Para los trabajos de una GPU, la espera promedio baja de 2,5 minutos a prácticamente cero. Para los de más de 8 GPUs sube un poco, de 2,9 a 3,9 minutos, pero esa diferencia no es estadísticamente significativa. Y hay algo más: con backfilling ninguna réplica colapsó, con ningún valor de W, porque la cola se mantiene corta y casi nunca hace falta repartir. Sobre la segunda pregunta: el efecto depende de W. Sin reparto la diferencia entre chicos y grandes es máxima; con W igual a cero casi desaparece.

### Diapositiva 11: Reintentos (0:50)

La tercera pregunta: los reintentos. Con tres reintentos se abandona el 6,8% de los trabajos; sin reintentos, el 22,7%. O sea, reintentar salva unos 16 de cada 100 trabajos. Pero tiene un costo: con tres reintentos, el 27,4% de la capacidad del clúster se gasta en intentos que terminan fallando, contra el 12,2% sin reintentos. Además, los reintentos agregan carga: sin ellos, la carga del clúster baja de 0,75 a 0,40. Es un intercambio, y depende de qué le importe más a quien opera el clúster.

### Diapositiva 12: Cierre (0:45)

Para cerrar, tres ideas. Lo que más pesa no es la política de cola sino permitir repartir con FIFO estricto, porque eso abre la puerta al colapso. El backfilling protege contra ese colapso y deja la espera de los trabajos chicos en cero. Y los reintentos son un intercambio entre trabajos abandonados y capacidad perdida. De todo lo que simulamos, la combinación que mejor se comportó fue backfilling sin reparto: ninguna réplica colapsó y la espera fue de menos de 4 minutos. La principal limitación es que el 15% de penalización por repartir es un supuesto nuestro, no un dato. Muchas gracias, quedamos abiertos a preguntas.
