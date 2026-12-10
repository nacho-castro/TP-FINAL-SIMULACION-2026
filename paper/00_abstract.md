# Abstract (resultados y conclusiones)

<!-- Reemplaza el hueco en línea "[Main results and conclusions, pending]" del Abstract.
     Va en inglés. Números de results/tables/resultados_escenarios.csv. -->

## [PENDIENTE: Main results and conclusions, pending]

Ten scenarios were simulated, each over 10 years with independent replications. With the observed
load (ρ = 0.75), the cluster proved metastable when jobs may be spread across machines under strict
FIFO: 34% of the base-scenario replications collapsed, as the slowdown of spread jobs consumed the
capacity needed to recover. Backfilling prevented collapse in every replication and reduced the
average wait of single-GPU jobs to 0.001 minutes or less, with a small, non-significant increase for
jobs larger than 8 GPUs. Retries reduced abandoned jobs from 22.7% to 6.8% at the cost of 15
percentage points of cluster capacity spent on failed attempts. The recommended configuration is
552 machines, FIFO with backfilling, no spreading and up to 3 retries.
