# Clúster de GPUs compartido: material de trabajo

Simulación (UTN FRBA, 2026). La entrega está en `../ENTREGA/` (paper, presentación, `codigo.py`,
`colab.py`, `results/`, `Graficos/` y `Diagrama/`). Esta carpeta tiene todo lo demás.

| Archivo / carpeta | Qué es |
|---|---|
| `scripts/codigo_completo.py` | Motor optimizado de la simulación (con el que se corrieron los escenarios). Da los mismos resultados que `ENTREGA/codigo.py` y es unas 2,5 veces más rápido |
| `scripts/armar_docx.py`, `armar_presentacion.py`, `diagrama.py` | Generan el .docx final, la presentación y los diagramas en `ENTREGA/` |
| `tests/` | Pruebas (`unittest`), incluida la equivalencia entre `codigo.py` y `codigo_completo.py` |
| `results/` | Entorno de las corridas y CSV parciales de cada tanda de escenarios |
| `docs/`, `paper/` | Borrador del paper, decisiones de modelado y textos por sección |
| `data/raw/` | Philly Traces (no se commitea; lo descarga `ENTREGA/colab.py`) |
| `requirements.txt` | Dependencias (incluye python-docx y python-pptx para los scripts) |

## Cómo reproducir

```
pip install -r requirements.txt
cd ../ENTREGA
python colab.py                       # todo: datos, FDP, escenarios (si faltan) y gráficos
cd ../EXTRAS
python -m unittest discover -s tests  # pruebas
python scripts/codigo_completo.py --escenarios todos --replicas 10   # corrida rápida en paralelo
```
