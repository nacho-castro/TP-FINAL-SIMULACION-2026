# Entorno y bibliotecas utilizadas

<!-- Fuente: results/tables/escenarios_bfhv_entorno.json (incluye el modelo del procesador) y
     results/tables/escenarios_entorno.json. Reemplaza el hueco en línea "[Entorno y bibliotecas utilizadas]"
     del párrafo "El procesamiento del dataset se realiza en Python." -->

## [PENDIENTE: Entorno y bibliotecas utilizadas]

Se utilizó Python 3.14.7 con las bibliotecas NumPy 2.5.4 (generación de números aleatorios con
semilla fija), pandas 3.1.2 (lectura y depuración del dataset), SciPy 1.18.1 (distribuciones y
pruebas estadísticas), Fitter 1.8.1 (ajuste de las FDP) y Matplotlib 3.11.2 (gráficos). El análisis
del dataset está en colab.py, que puede ejecutarse en Google Colab, y la simulación en codigo.py,
verificada con 21 pruebas automáticas (unittest) que incluyen casos chicos calculados a mano. Las
corridas se hicieron en una computadora con Windows 10, un procesador Intel Core i7-8665U (4 núcleos,
8 hilos) y 32 GB de memoria, con 4 réplicas en paralelo. Cada réplica de 10 años procesa unos 4,8
millones de trabajos y demora unos 78 segundos en promedio. El código y los resultados están en el
repositorio del grupo.
