# Paper: exhaustive, parameter-matched benchmark of QCBMs

`main.tex` is an arXiv-style preprint built only from the data in this repository.
Every number in the text is a macro defined in `numbers.tex`, and every figure and
generated table comes from `scripts/make_figures.py`. Do not edit `numbers.tex`,
`table_*.tex` or `figures/*.pdf` by hand: regenerate them.

## Reproduce

From the repository root (PowerShell, Python virtual environment of the project):

```powershell
# 1. Exhaustive grid, seed 0 (already in data/validation/grid.csv)
.venv\Scripts\python scripts\validate_recommender.py build --workers 10
# 2. Same grid, seeds 1 to 4 (about 1.5 h with 10 workers)
.venv\Scripts\python scripts\validate_recommender.py build --grid data\paper\grid_seeds.csv --seeds 1 2 3 4 --workers 10 --yes
# 3. Classical baselines at a matched budget, on the 5-seed means
.venv\Scripts\python -c "import pandas as pd; pd.concat([pd.read_csv('data/validation/grid.csv'), pd.read_csv('data/paper/grid_seeds.csv')]).to_csv('data/paper/grid_all.csv', index=False)"
.venv\Scripts\python -X utf8 scripts\compare_classical.py --grid data\paper\grid_all.csv --out data\paper\classical --workers 10
# 4. Figures, tables and numbers (the leave-one-out step is cached in data\paper\cache)
.venv\Scripts\python -X utf8 paper\scripts\make_figures.py
# 4b. Section "Learning from samples": numbers and Table 6, from data\exploration\sample-size\ and studies\quantum-circuit-6\
.venv\Scripts\python -X utf8 paper\scripts\sample_numbers.py
# 5. PDF
cd paper; tectonic main.tex
```

The noise analysis reads `data/results_grid.csv` (reference grid with three noise profiles).

## To complete before submission

- Affiliation and corresponding e-mail (in red on the title page).
- Author order and contributions.
- arXiv category: `quant-ph` (cross-list `cs.LG`).
