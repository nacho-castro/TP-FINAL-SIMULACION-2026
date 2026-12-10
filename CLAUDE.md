# TP Final Simulación 2026: Clúster de GPUs compartido

Materia Simulación, UTN FRBA. Grupo: Ignacio Castro Planas, Facundo Diez Forradellas,
Javier Ignacio De Vergilio y Alan Lionel Figueredo Aguiar.
Repo: https://github.com/nacho-castro/TP-FINAL-SIMULACION-2026 (rama `main`).
Sistema: Windows. Usar `python` o `py`. Hay rutas con espacios, así que siempre van entre comillas.

## Entregables
1. **Análisis del dataset y ajuste de FDP** con Python + Fitter: histogramas reales, FDP elegidas y verificación de los datos simulados contra los reales.
2. **Simulación Evento a Evento** del clúster en Python, con los 9 escenarios.
3. **Paper** (formato UTN, en .docx) con resultados, discusión y conclusiones. Es tan importante como el código.

## Archivos del proyecto
Desde el 10/12/2026 el repo está separado en dos carpetas:
- `ENTREGA/`: solo lo que se entrega a la cátedra. Paper final (`TP Simulacion Cluster GPU - completo.docx`),
  presentación (`Presentacion TP Final.pptx`), `codigo.py` (simulación Evento a Evento escrita igual que el
  diagrama de flujo, sin optimizaciones ni ganchos de test), `colab.py` (hace todo con solo ejecutarlo:
  descarga, limpieza, Fitter, histogramas, `results/fdp_params.json`, corrida de escenarios con `codigo.py`
  si no existe `results/tables/escenarios_replicas.csv`, y gráficos/tablas de resultados), `results/`
  (lo que genera `colab.py`), `Graficos/*.jpg` y `Diagrama/*.jpg`. Nada más: no agregar README,
  requirements, tests ni scripts auxiliares acá. Los scripts usan rutas relativas a `ENTREGA/`.
- `EXTRAS/`: material de trabajo. `TP Simulacion Cluster GPU (borrador original).docx` (**especificación
  oficial; nunca sobrescribirlo**), `docs/paper_borrador.md` (el borrador en Markdown: **leer este, no el
  .docx**; los huecos aparecen como `[PENDIENTE: ...]`), `docs/decisiones.md`, `paper/*.md` (textos por
  sección) y `scripts/` (`armar_docx.py`, `armar_presentacion.py`, `diagrama.py`, que leen de `ENTREGA/`
  y escriben ahí). Además: `scripts/codigo_completo.py` (motor optimizado, ~2,5x más rápido, con el que se
  corrieron los escenarios; da resultados idénticos a `ENTREGA/codigo.py`: si se cambia uno, cambiar el
  otro), `tests/` (desde `EXTRAS/`: `python -m unittest discover -s tests`; incluyen la equivalencia),
  `results/` (entorno de las corridas y CSV parciales), `data/raw/` (Philly Traces, no se commitea),
  `requirements.txt` y `README.md`.
- `TP4-SIMULACION-2026/`: TP anterior (barbería), que es otro repo git. **Es solo referencia de estilo y
  estructura. No modificarlo ni commitearlo.** Ver su `fdp.py`, `codigo.py` y `README.md`.

## Modelo (resumen; ante cualquier duda manda `EXTRAS/docs/paper_borrador.md`)
- M máquinas: 58% con 2 GPUs y 42% con 8 GPUs. Valor base: M0 = 552.
- Cada trabajo pide K GPUs y **arranca solo si consigue las K a la vez**.
- **Colocación local** (se usa la menor cantidad de máquinas):
  - K ≤ 2: una máquina con K GPUs libres. Primero se prueban las de 2 y, si no hay, una de 8.
  - 2 < K ≤ 8: una máquina de 8 con K GPUs libres.
  - K > 8: ⌈K/8⌉ máquinas de 8 totalmente libres.
  - Entre máquinas del mismo tipo se elige la que tiene **menos** GPUs libres (best fit).
- **W**: si el primero de la cola lleva W minutos esperando, puede arrancar **repartido** en GPUs sueltas, empezando por las máquinas con **más** GPUs libres. En ese caso dura DUR·(1 + 0,15·máquinas adicionales).
- **POL**: FIFO estricto (`FIFO`) o FIFO con backfilling (`BF`). Con BF, un trabajo de más atrás se adelanta solo si entra local.
- **R**: si un intento falla y quedan reintentos, el trabajo vuelve al **final** de la cola. Si no quedan, se abandona.
- Tabla de Eventos Futuros: TPLL, TPS(j) (fin del intento en la posición j) y TPW (momento en que el primero de la cola cumple W).
- Unidad: minutos. TF = 5.256.000 (10 años), con vaciamiento al final (TPLL = HV).
- Clases de trabajo: 1 (K=1), 2 (2–4), 3 (5–8), 4 (K>8).
- Resultados: PEC(c), PEL(c) (% que espera > 60 min), PUG, PTR, PGF, PTA.
- Escenarios: (1) base: M=552, FIFO, W=30, R=3; (2) W=HV; (3) W=0; (4) W=240; (5) BF; (6) BF con W=0; (7) M=0,8·M0; (8) M=1,2·M0; (9) R=0.

## Dataset: Philly Traces (Microsoft Research)
- Fuente: https://github.com/msr-fiddle/philly-traces (`cluster_job_log` en JSON y `cluster_machine_list` en CSV).
- Guardar los datos en `data/raw/`. **Nunca modificar `data/raw/` ni commitearlo** (agregarlo a `.gitignore`).
- Cómo obtener cada variable:
  - IA: diferencia entre `submitted_time` consecutivos, ordenados.
  - K: GPUs del **primer** intento.
  - DUR(K): `end_time − start_time` de **cada intento**, por clase.
  - PF(K): proporción de intentos fallidos por clase. Un intento falla si hubo otro intento después, o si fue el último y el trabajo terminó `Failed`. `Killed` **no** cuenta como falla.
- Documentar cada filtro de limpieza (nulos, duraciones ≤ 0, outliers) y cuántas filas elimina. Ese dato va al paper.

## Devolución del profesor (propuesta aprobada, 09/12/2026)
La propuesta está aprobada ("Me gustó mucho esta propuesta"). Antes de avanzar hay que corregir la **clasificación de variables**, que va en el paper, el diagrama de flujo y el código.

1. **PF(K) como dato.** Si la falla es un booleano (falla / no falla), no es un dato. El profesor lo marcó con un "ojo".
   - Proponer al grupo alternativas con pros y contras. Por ejemplo: (a) tomar como dato una variable con FDP ajustable, como la cantidad de intentos por trabajo según la clase, y derivar de ahí si cada intento falla; (b) dejar PF(K) como parámetro de una Bernoulli que se usa dentro de una subrutina `falla(clase)`, aclarando que no es un dato en sentido estricto; (c) otra opción que surja del dataset.
   - Que decida el grupo. Después, actualizar la sección de Datos del paper y las subrutinas.
2. **POL como variable de control.** Aclarar en el paper que POL es una **configuración del scheduler** (categórica: FIFO estricto o FIFO con backfilling) y no un valor numérico. No está mal, pero hay que explicitarlo. Las demás variables de control (M, W, R) son numéricas.
3. **Variables de estado.** Hay que depurarlas y quedarse con las **esenciales**: el mínimo que describe el estado del sistema en cualquier T. Lista actual: GL(m), NQ, K(i), TE(i), RI(i), ASIG(j,m), RI_EJ(j), TI(j).
   - Candidatas a redundantes:
     - GL(m) se deduce de ASIG(j,m), o al revés.
     - RI(i) (en la cola) y RI_EJ(j) (en ejecución) son el mismo concepto.
     - TI(j) puede no ser estado si solo sirve para acumular PGF; podría reemplazarse por un acumulador al iniciar o terminar el intento.
     - K(i), TE(i) y RI(i) son atributos de cada trabajo de la cola, no variables de estado del sistema.
   - Proponer una lista mínima y justificar cada variable que quede. Si alguna se mantiene, justificar por qué es necesaria; el profesor acepta mantenerlas si se justifican.
   - Separar con claridad estado, atributos de entidades, TEF (TPLL, TPS(j), TPW) y acumuladores auxiliares.
   - Actualizar en consecuencia el paper, la Tabla 1 y el diagrama de flujo.

## Puntos a confirmar con el grupo (preguntar, no asumir)
1. "Máquinas adicionales" en la duración repartida: ¿es (máquinas usadas − 1) o (máquinas usadas − mínimo local)?
2. M=552 con 58%/42% da 320×2 + 232×8 = 2.496 GPUs, pero el borrador dice 2.490. Verificar contra `cluster_machine_list`.
3. ¿Un reintento vuelve a la cola con un TE nuevo o conserva el original? Afecta a PEC y a W.
4. ¿PEC/PEL se miden por trabajo (primer arranque) o por intento?
5. ¿Las FDP de DUR van por clase (4 ajustes) o con otro esquema?

## Estructura
```
ENTREGA/   colab.py  codigo.py  results/  Graficos/*.jpg  Diagrama/*.jpg
           TP Simulacion Cluster GPU - completo.docx  Presentacion TP Final.pptx
EXTRAS/    docs/  paper/*.md  scripts/ (codigo_completo.py, armar_*.py, diagrama.py)  tests/  results/
           data/raw/ (no se commitea)  requirements.txt  README.md  borrador original .docx  pautas (no se commitea)
```

## Convenciones de código
- Seguir el estilo del TP4: nombres de la cátedra (T, TF, TPLL, TPS, HV, NQ, GL, ...), subrutinas `generar_IA()`, `generar_K()`, `generar_DUR(clase)`, `falla(clase)`, comentarios y docstrings en español.
- Usar `numpy.random.default_rng(seed)` con semilla fija y configurable. Para cada escenario, correr varias réplicas con semillas distintas y reportar media ± IC 95%.
- Los parámetros de las FDP se leen de un archivo (`results/fdp_params.json`) que genera `colab.py`. No copiarlos a mano.
- Rendimiento: 10 años son unos 3 millones de trabajos. Usar `heapq` para los eventos, perfilar primero con un TF corto y dar el tiempo estimado antes de largar las corridas largas.
- Dependencias en `requirements.txt`: numpy, pandas, scipy, matplotlib, fitter.

## Colab
`ENTREGA/colab.py` tiene que correr en Colab. La primera celda clona el repo, entra a `ENTREGA/`, instala numpy, pandas, scipy, matplotlib y fitter, y descarga Philly Traces en `../EXTRAS/data/raw/`. Las rutas son relativas a `ENTREGA/`.

## Verificación (obligatoria antes de reportar resultados)
- Tests: GL(m) nunca es negativo ni supera la capacidad de la máquina; GPUs asignadas + libres = total en todo momento; ningún trabajo arranca con menos de K GPUs; con FIFO estricto nadie se adelanta.
- Casos chicos deterministas (2–3 máquinas, IA y DUR fijos) calculados a mano y comparados contra el código.
- Chequeos de sentido común: PUG ≤ 100%; con W=HV, PTR=0; con R=0, ningún trabajo reintenta.
- Comparar los histogramas reales contra los simulados de cada FDP, igual que en el TP4.

## Paper
- **Nunca inventar resultados, citas ni referencias.** Cada número del paper tiene que salir de un archivo en `results/`. Si algo no se calculó, se deja como `[PENDIENTE]`.
- Redactar en `EXTRAS/paper/` (un .md por sección), en español, con tono académico y el mismo formato que el borrador. El Abstract va en inglés.
- Conclusiones: responder las preguntas de la introducción (¿el backfilling acorta la espera de los trabajos chicos a costa de los grandes? ¿cambia con W? ¿cómo afecta R a la relación entre abandonos y GPU-horas perdidas?) y cerrar con una recomendación concreta de M, POL, W y R.
- Para el .docx final: `python EXTRAS/scripts/armar_docx.py` genera una **copia** (`ENTREGA/TP Simulacion Cluster GPU - completo.docx`) con python-docx, reemplazando los huecos resaltados e insertando las figuras. **Nunca sobrescribir el .docx original.**
- Los datos de contacto y los agradecimientos que faltan los completa el grupo.

## Forma de trabajo
- Una fase por vez: 0) setup → 1) EDA + FDP → 2) simulación + tests → 3) escenarios → 4) paper.
- Antes de cada fase, proponer un plan y esperar el OK.
- Commit al cerrar cada fase, con un mensaje en español. **No hacer push sin preguntar.**
- Si la consigna es ambigua, preguntar en lugar de decidir en silencio.
