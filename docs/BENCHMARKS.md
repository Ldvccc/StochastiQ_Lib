# Base de benchmarks

La base de benchmarks (table `benchmark_runs`, migration 0006) enregistre chaque exécution d'une configuration QCBM en colonnes typées. Elle alimente la recommandation (k plus proches voisins, front de Pareto) et la validation. La base de résultats (`results`) et l'IA de prédiction v0.3 ne changent pas.

## Contenu d'une ligne

| Groupe | Colonnes |
|---|---|
| Identification | `key` (idempotence), `source` (`run`, `grid`, `import`), `run_id`, `project_id`, `created_at` (horodatage UTC) |
| Configuration | `ansatz`, `ansatz_fingerprint`, `loss`, `optimizer`, `layers`, `n_qubits`, `shots` (vide = probabilités exactes), `seed`, `hyperparams` (JSON : pas d'apprentissage, itérations maximales et réalisées) |
| Distribution cible | `problem_family`, `problem_entropy` (normalisée), `problem_mean_mi` et `problem_max_mi` (information mutuelle moyenne et maximale entre deux bits, en bits), `problem_support`, `problem_max_probability` |
| Exécution | `mode` (`ideal`, `noisy`, `qpu`), `backend`, `calibration` (JSON), `calibration_source` (`profil`, `fiche`, `api`), `repetition_group` |
| Mesures | `fidelity`, `tvd`, `kl`, `hellinger`, `best_classical_tvd` |
| Coût | `wall_time_s`, `qpu_time_s`, `n1q_transpiled`, `n2q_transpiled`, `depth_transpiled` |

Jamais de probabilités brutes : seulement des descripteurs de la distribution.

## Définitions

- **Fidélité** : fidélité classique de Bhattacharyya, F = (Σ √(p·t))², entre 0 et 1. Elle se déduit de la distance de Hellinger mesurée : F = (1 − H²)². *Choix de l'auteur du code, à valider : la base de résultats ne garde pas les probabilités, et c'est la définition la plus courante pour comparer deux distributions classiques.*
- **Mode `ideal`** : entraînement en simulation exacte ou par tirages (`backend = simulateur_ideal`). Portes et profondeur après transpilation : circuit transpilé sur une ligne (portes cx, rz, sx, x), comme dans `circuit_features`.
- **Mode `noisy`** : les paramètres appris en simulation idéale sont évalués sous un bruit simulé (`backend = aer:<profil>:<topologie>`). Le snapshot de calibration est le profil utilisé (`p1`, `p2`, `readout`, topologie), avec `calibration_source = profil`. Il n'y a pas d'entraînement sous bruit.
- **Mode `qpu`** : prévu pour une machine réelle, non utilisé (aucune connexion à une machine réelle dans ce prototype).
- **Durée** : `wall_time_s` est chronométrée dans le processus de calcul pour les runs à partir de la v0.4. Pour un run plus ancien, c'est la fin moins le début du run ; les lignes de la grille importée n'ont pas de durée.
- **`qpu_time_s`** : vide en simulation idéale ou bruitée par profil. Il est estimé pour les évaluations sur fiche matériel (voir `docs/ROBUSTESSE.md`).

## Sources et idempotence

- **Runs** : chaque run d'entraînement réussi ajoute sa ligne `ideal`, et sa ligne `noisy` s'il a été évalué sous bruit. Un échec à cette étape ne change pas l'état du run.
- **Import** : `scripts/import_benchmarks.py` importe la base de résultats (`--from-results`), un export CSV (`--csv`, par exemple `data/results_grid.csv`) ou un run d'entraînement enregistré en JSON (`--run-json`). `--export` produit un CSV ou un Parquet.
- **Clés** : une ligne issue d'un run a pour clé `run:<id>:<mode>:<backend>`, si bien qu'un run déjà enregistré n'est pas dupliqué par l'import de la base de résultats. Une ligne sans run a pour clé un hachage de sa configuration et de ses mesures. Réimporter la même source n'ajoute rien : la grille complète (3024 lignes) s'importe en 20 s environ, puis 0 ligne au second passage.
- **Rapports de recommandation en JSON** : non importés. Ils ne contiennent que des prédictions et des renvois vers des entraînements, pas la configuration complète d'un benchmark.

## Lignes utilisables par la recommandation

Lignes sans projet (grille, imports) et lignes des projets qui partagent leurs résultats (`share_results`). Le projet du mode local partage les siens.

## Lecture par l'API

- `GET /projects/{id}/benchmarks?limit=&offset=` : lignes du projet, les plus récentes d'abord.
- `GET /projects/{id}/benchmarks/summary` : nombre de lignes utilisables par la recommandation, par mode et par source.
