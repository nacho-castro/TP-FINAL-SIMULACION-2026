# Análisis del dataset y ajuste de las FDP

<!-- Fuentes: results/tables/limpieza.csv, estadisticas_descriptivas.csv, sensibilidad_umbral_ia.csv,
     ajustes_candidatas.csv, fdp_elegidas.csv, verificacion_fdp.csv, prueba_nf_geometrica.csv,
     carga_ofrecida.csv; results/fdp_params.json. Figuras: Graficos/. -->

## Ilustraciones 1 a 4 (figuras a insertar)

| Hueco del borrador | Archivo |
|---|---|
| Ilustración 1: Duración de los Intentos | `Graficos/hist_dur_real.png` |
| Ilustración 2: Intervalo de Arribo | `Graficos/hist_ia_real.png` |
| Ilustración 3: Duración de Intentos Simulada | `Graficos/comparacion_dur.png` (real vs. simulado superpuestos) |
| Ilustración 4: Intervalos de Arribo Simulados | `Graficos/comparacion_ia.png` (real vs. simulado superpuestos) |

Para las ilustraciones 3 y 4 se proponen las figuras comparativas en lugar de `hist_dur_simulado.png`
e `hist_ia_simulado.png`, porque permiten verificar visualmente el ajuste. Si el grupo prefiere los
histogramas simulados solos, se reemplazan sin otros cambios.

---

## [PENDIENTE: Análisis de la distribución de duración por clase]

La duración de los intentos presenta colas muy pesadas en las cuatro clases, por lo que los
histogramas se construyen en escala logarítmica (Ilustración 1). En todos los grupos la media supera
ampliamente a la mediana: en los intentos exitosos de la clase 1 la media es de 242,3 minutos y la
mediana de 19,5; en los de la clase 3, de 2.009,7 y 270,6 minutos, respectivamente. Los valores
máximos alcanzan los 86.602 minutos (unos 60 días), de modo que un pequeño número de intentos
concentra gran parte del consumo: el 1% de los trabajos más pesados acumula el 55,9% de los
GPU-minutos.

La duración depende fuertemente del resultado del intento. Los intentos fallidos son mucho más
cortos en mediana que los exitosos: 9,2 frente a 19,5 minutos en la clase 1, 4,1 frente a 16,1 en la
clase 2, 8,0 frente a 270,6 en la clase 3 y 11,7 frente a 77,2 en la clase 4. En los fallidos de las
clases 2 a 4 se observa un pico pronunciado cerca de un minuto, compatible con fallas que ocurren al
iniciar la ejecución. Por este motivo, la duración se modela por separado para cada combinación de
clase y resultado (ocho grupos), y el resultado de cada intento se determina con el dato NF(c).

Varias distribuciones son multimodales: los intentos exitosos de la clase 2 y los fallidos de las
clases 1 y 2 combinan picos de pocos minutos con una masa importante entre 10² y 10⁴ minutos. La
cantidad de observaciones es muy desigual entre clases (de 85.109 intentos exitosos en la clase 1 a
601 en la clase 4), lo que refleja que el 86,7% de los trabajos pide una sola GPU.

## [PENDIENTE: Análisis de la distribución de intervalos de arribo]

Se registraron 111.561 trabajos válidos entre el 07/08/2017 y el 22/12/2017. La serie de envíos
presenta 139 intervalos mayores a 60 minutos que suman 51,9 de los 136,9 días observados; se
interpretan como períodos sin registro y se excluyen, con lo que quedan 111.421 intervalos. El
umbral de 60 minutos se eligió con un análisis de sensibilidad (Tabla 2): entre 30 y 120 minutos la
carga ofrecida al clúster base varía menos de 0,04, mientras que sin el filtro la tasa de llegadas
queda subestimada en un 38%.

| Umbral | Intervalos excluidos | Días excluidos | IA medio (min) | ρ (M = 442) | ρ (M = 552) | ρ (M = 662) |
|---|---|---|---|---|---|---|
| Sin filtro | 0 | 0,0 | 1,767 | 0,565 | 0,452 | 0,377 |
| 30 min | 180 | 53,1 | 1,084 | 0,921 | 0,738 | 0,615 |
| **60 min** | **139** | **51,9** | **1,099** | **0,909** | **0,728** | **0,607** |
| 120 min | 99 | 49,5 | 1,129 | 0,884 | 0,708 | 0,591 |

Tabla 2: Sensibilidad al umbral de exclusión de intervalos entre arribos (ρ calculada con los datos y R = 3)

El intervalo entre arribos tiene una media de 1,099 minutos (λ = 0,910 trabajos por minuto), una
mediana de 0,133 minutos y un desvío de 2,366 minutos. Su coeficiente de variación (2,15) es muy
superior al de una exponencial, lo que indica llegadas en ráfagas. Además, el 8,71% de los
intervalos vale cero: son trabajos enviados en el mismo segundo. El histograma (Ilustración 2)
muestra la resolución de un segundo del registro en los valores más chicos y un pico cerca de los
10 minutos, asociado a envíos periódicos.

## [PENDIENTE: Procedimiento de ajuste de las FDP: depuración, herramienta, distribuciones candidatas y criterio de selección]

**Depuración.** Sobre los 117.325 trabajos de la traza se aplicaron los filtros de la Tabla 3. No se
eliminaron valores extremos de duración: forman parte de la carga real del clúster, y los valores
generados se truncan en el máximo observado.

| Nivel | Filtro | Antes | Eliminadas | Después |
|---|---|---|---|---|
| Trabajo | Instante de envío nulo | 117.325 | 0 | 117.325 |
| Trabajo | Sin intentos registrados | 117.325 | 5.236 | 112.089 |
| Trabajo | Primer intento sin GPUs (K = 0) | 112.089 | 338 | 111.751 |
| Trabajo | Seguía en ejecución al tomar la traza | 111.751 | 190 | 111.561 |
| Intento | Sin instante de inicio o de fin | 157.233 | 5.565 | 151.668 |
| Intento | Duración ≤ 0 | 151.668 | 34 | 151.634 |
| Intento | Valores extremos de duración | 151.634 | 0 | 151.634 |
| Intervalo | IA > 60 min (período sin registro) | 111.560 | 139 | 111.421 |

Tabla 3: Filtros de depuración del dataset

**Herramienta y candidatas.** Las variables continuas (IA > 0 y la duración de cada uno de los ocho
grupos) se ajustaron con la biblioteca Fitter, que estima por máxima verosimilitud los parámetros de
14 distribuciones candidatas de scipy.stats: exponencial, gamma, lognormal, Weibull, Weibull
exponenciada, log-logística (fisk), Burr XII, Pareto generalizada, Pareto, Lomax, gaussiana inversa,
log-Laplace, beta prima y Weibull inversa.

**Criterio de selección.** Elegir solo por bondad de ajuste resultó insuficiente: con colas tan
pesadas, la distribución de mejor forma podía desviar la media de la duración hasta un 60%, y con
ella la carga del clúster. Elegir solo por la media llevaba a distribuciones con una forma
completamente distinta (por ejemplo, una exponencial con estadístico KS = 0,77). Por eso se aplicó
un criterio en dos pasos:

1. **Forma:** se conservan las candidatas cuyo estadístico de Kolmogorov-Smirnov no supera en más
   de 0,02 al mejor de su grupo. Se usa KS en lugar del error cuadrático del histograma, que depende
   de la elección de los intervalos.
2. **Media:** de esas, se conservan las que reproducen la media real con un error de hasta ±10%,
   medido sobre 1.000.000 de valores generados exactamente como en la simulación (transformada
   inversa de la FDP truncada en [0, máximo observado]). Para IA la tolerancia es de ±2%, porque la
   tasa de llegadas entra en forma directa en la carga y el modelo resultó muy sensible a ella.

Entre las candidatas que cumplen ambas condiciones se elige la de menor KS, y la elegida se verifica
con otro 1.000.000 de valores independientes. Si ninguna candidata cumple, se usa la distribución
empírica, generada por transformada inversa sobre los datos. Las variables discretas (K y NF(c)) se
generan con su distribución empírica. Para NF(c) se probó además una distribución geométrica, que
equivaldría a una probabilidad de falla constante por intento; la prueba chi-cuadrado la rechazó en
las cuatro clases (p < 0,001), entre otras razones porque NF presenta un pico en 5 originado por el
límite de reintentos del propio clúster de origen.

## Párrafo después de las ilustraciones 3 y 4 (verificación)

La Tabla 4 compara los datos reales con 1.000.000 de valores generados por cada FDP elegida. Todas
las medias quedan dentro de la tolerancia, con errores entre −8,1% y +9,4% para la duración y de
−0,14% para IA. Las distribuciones paramétricas suavizan los picos de los histogramas reales
(Ilustración 3), en especial en los intentos fallidos de las clases 3 y 4, cuyo estadístico KS de
dos muestras es de 0,100 y 0,114.

| Variable | FDP elegida | Parámetros | KS | Media real | Media simulada | Error |
|---|---|---|---|---|---|---|
| IA | Mezcla: 0 con prob. p0; si no, empírica | p0 = 0,0871; 101.719 valores | – | 1,099 | 1,097 | −0,1% |
| K | Empírica discreta | 15 valores (1 a 128) | – | 1,742 | 1,740 | −0,1% |
| DUR c1 exitosos | Log-logística (fisk) | c = 0,835; loc = 0,01667; scale = 15,24 | 0,094 | 242,3 | 222,7 | −8,1% |
| DUR c1 fallidos | Empírica | 37.081 valores | – | 402,9 | 407,4 | +1,1% |
| DUR c2 exitosos | Empírica | 5.048 valores | – | 1.043,7 | 1.046,2 | +0,2% |
| DUR c2 fallidos | Empírica | 10.300 valores | – | 545,0 | 544,3 | −0,1% |
| DUR c3 exitosos | Weibull exponenciada | a = 1,489; c = 0,3202; loc = 0,01667; scale = 252,4 | 0,058 | 2.009,7 | 2.198,1 | +9,4% |
| DUR c3 fallidos | Log-logística (fisk) | c = 0,529; loc = 0,01667; scale = 8,271 | 0,102 | 618,5 | 632,7 | +2,3% |
| DUR c4 exitosos | Lognormal | s = 2,984; loc = 0,01477; scale = 73,93 | 0,092 | 1.027,4 | 1.043,9 | +1,6% |
| DUR c4 fallidos | Lomax | c = 0,348; loc = 0,01667; scale = 1,145 | 0,094 | 407,0 | 410,4 | +0,8% |
| NF c1 | Empírica discreta | 27 valores | – | 0,417 | 0,418 | +0,2% |
| NF c2 | Empírica discreta | 23 valores | – | 1,405 | 1,408 | +0,2% |
| NF c3 | Empírica discreta | 29 valores | – | 1,674 | 1,676 | +0,1% |
| NF c4 | Empírica discreta | 14 valores | – | 1,750 | 1,750 | 0,0% |

Tabla 4: FDP seleccionadas y verificación (duraciones e IA en minutos; KS del ajuste)

Para IA > 0, la mejor candidata (gaussiana inversa, KS = 0,080) generaba una media 7,7% menor que la
real. Aunque cumplía la tolerancia general, ese sesgo aumentaba la tasa de llegadas lo suficiente
para llevar el clúster base a la zona inestable (ver Resultados), por lo que se aplicó la tolerancia
de ±2% y se adoptó la distribución empírica.

Con las FDP elegidas, la carga ofrecida al clúster (GPU-minutos demandados por minuto sobre las GPUs
disponibles, con R = 3 y sin penalización por reparto) es la de la Tabla 5:

| Clúster | GPUs | ρ con los datos | ρ con las FDP |
|---|---|---|---|
| 0,8·M0 = 442 máquinas | 1.994 | 0,909 | 0,937 |
| M0 = 552 máquinas | 2.490 | 0,728 | 0,750 |
| 1,2·M0 = 662 máquinas | 2.986 | 0,607 | 0,626 |

Tabla 5: Carga ofrecida (R = 3)

## [PENDIENTE: FDP seleccionadas] (frase en línea)

> Una vez obtenidas las funciones de densidad de probabilidad (**una mezcla de masa en cero y
> distribución empírica para IA; distribuciones empíricas discretas para K y NF(c); las
> distribuciones log-logística, Weibull exponenciada, lognormal y Lomax para cinco de los ocho grupos
> de DUR, y distribuciones empíricas para los tres restantes; ver Tabla 4**), se implementarán las
> subrutinas generadoras de valores aleatorios.
