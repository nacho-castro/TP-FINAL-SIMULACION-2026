# Clúster de GPUs compartido: entrega del TP Final

Simulación (UTN FRBA, 2026). Grupo: Ignacio Castro Planas, Facundo Diez Forradellas,
Javier Ignacio De Vergilio y Alan Lionel Figueredo Aguiar.

## Contenido

| Archivo / carpeta | Qué es |
|---|---|
| `TP Simulacion Cluster GPU - completo.docx` | Paper en formato UTN |
| `Presentacion TP Final.pptx` | Presentación para la exposición oral (con notas del orador) |
| `colab.py` | Análisis del dataset y ajuste de FDP con Fitter (se puede correr en Google Colab) |
| `codigo.py` | Simulación Evento a Evento del clúster y corrida de los escenarios |
| `resultados.py` | Clasificación de réplicas (estables / colapsadas), tablas y gráficos de resultados |
| `tests/` | Pruebas de la simulación (`unittest`) |
| `results/` | Parámetros de las FDP (`fdp_params.json`) y tablas de resultados (CSV) |
| `Graficos/` | Histogramas reales y simulados, y gráficos de resultados |
| `Diagrama/` | Diagrama de flujo y subrutinas |
| `requirements.txt` | Dependencias de Python |

## Dataset

Philly Traces, de Microsoft Research: <https://github.com/msr-fiddle/philly-traces>
(`cluster_job_log` y `cluster_machine_list`). No se incluye en el repositorio: `colab.py` lo
descarga en `data/raw/` y verifica su SHA-256.

## Cómo reproducir

Todos los comandos se corren desde esta carpeta (`ENTREGA/`):

```
pip install -r requirements.txt
python colab.py                                  # descarga los datos y ajusta las FDP
python -m unittest discover -s tests             # pruebas de la simulación
python codigo.py --escenarios todos --replicas 10
python resultados.py
```

Las corridas usan semillas fijas (2026 + número de réplica). Una réplica de 10 años demora
alrededor de 1 a 2 minutos.
