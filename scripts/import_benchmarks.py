"""Import des résultats déjà produits dans la base de benchmarks (idempotent).

Sources acceptées :

- ``--from-results`` : lignes ``training`` et ``training_noise`` de la base de
  résultats (table ``results``) de la même base : grille de référence et runs ;
- ``--csv FICHIER`` : export CSV de la base de résultats (``data/results_grid.csv``,
  ``build_results.py --export``), autant de fois que nécessaire ;
- ``--run-json FICHIER`` : run d'entraînement enregistré en JSON (réponse de
  ``GET /projects/{id}/runs/{run_id}``, ou liste de telles réponses), par
  exemple venu d'une autre installation.

Les rapports de recommandation exportés en JSON ne sont pas importés : ils ne
contiennent que des prédictions et des renvois vers des entraînements, pas
la configuration complète d'un benchmark.

Relancer l'import n'ajoute rien de nouveau (clé d'idempotence, voir
``stochastiq_api.ml.benchmarks``).

Utilisation, depuis la racine du dépôt (PowerShell) :

    .venv\\Scripts\\python scripts\\import_benchmarks.py --csv data\\results_grid.csv
    .venv\\Scripts\\python scripts\\import_benchmarks.py --from-results
    .venv\\Scripts\\python scripts\\import_benchmarks.py --run-json run-12.json
    .venv\\Scripts\\python scripts\\import_benchmarks.py --export benchmarks.csv
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import select

from stochastiq_api.config import Settings
from stochastiq_api.db import make_engine, make_sessionmaker, upgrade_database
from stochastiq_api.ml.benchmarks import benchmarks_frame, convert_flat_rows, save_benchmarks, training_benchmarks
from stochastiq_api.ml.results import flatten
from stochastiq_api.models import Result


def rows_from_results(db) -> list[dict]:
    query = select(Result).where(Result.type.in_(("training", "training_noise"))).order_by(Result.id)
    return convert_flat_rows(flatten(result) for result in db.scalars(query))


def rows_from_csv(path: Path) -> list[dict]:
    import pandas as pd

    frame = pd.read_csv(path)
    missing = {"type", "ansatz", "ansatz_fingerprint", "n_qubits", "layers"} - set(frame.columns)
    if missing:
        raise ValueError(f"{path} : colonnes manquantes ({', '.join(sorted(missing))}) ; attendu : export de la base de résultats.")
    return convert_flat_rows(frame.to_dict(orient="records"), source="import" if "source" not in frame.columns else None)


def rows_from_run_json(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    runs = data if isinstance(data, list) else [data]
    rows = []
    for run in runs:
        if run.get("kind") != "training" or run.get("status") != "done" or not run.get("result"):
            print(f"  run {run.get('id')} ignoré (entraînement réussi attendu).")
            continue
        for row in training_benchmarks(run["params"], run["result"]):
            finished = run.get("finished_at")
            row.update(source="import", run_id=None, project_id=None, created_at=datetime.fromisoformat(finished) if finished else None)
            # Configuration d'une autre base : le numéro de run d'origine n'est gardé qu'à titre indicatif.
            row["hyperparams"] = {**row["hyperparams"], "origin_run_id": run.get("id")}
            rows.append(row)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Import des résultats déjà produits dans la base de benchmarks.")
    parser.add_argument("--database-url", default=None, help="Base à remplir (par défaut : DATABASE_URL).")
    parser.add_argument("--from-results", action="store_true", help="Importer la base de résultats de la même base.")
    parser.add_argument("--csv", action="append", default=[], help="Export CSV de la base de résultats (répétable).")
    parser.add_argument("--run-json", action="append", default=[], help="Run d'entraînement en JSON (répétable).")
    parser.add_argument("--export", default=None, help="Exporter la base de benchmarks (.csv ou .parquet) puis s'arrêter.")
    args = parser.parse_args()

    database_url = args.database_url or Settings().database_url
    upgrade_database(database_url)
    sessions = make_sessionmaker(make_engine(database_url))

    if args.export:
        path = Path(args.export)
        with sessions() as db:
            frame = benchmarks_frame(db, eligible_only=False)
        if path.suffix == ".csv":
            frame.to_csv(path, index=False)
        elif path.suffix == ".parquet":
            frame.to_parquet(path, index=False)
        else:
            sys.exit("Format d'export : .csv ou .parquet.")
        print(f"{len(frame)} lignes exportées dans {path}.")
        return 0

    if not (args.from_results or args.csv or args.run_json):
        parser.error("indiquez au moins une source : --from-results, --csv ou --run-json.")

    total_added = total_skipped = 0
    with sessions() as db:
        sources = []
        if args.from_results:
            sources.append(("base de résultats", rows_from_results(db)))
        sources += [(f"CSV {p}", rows_from_csv(Path(p))) for p in args.csv]
        sources += [(f"JSON {p}", rows_from_run_json(Path(p))) for p in args.run_json]
        for label, rows in sources:
            added, skipped = save_benchmarks(db, rows)
            db.commit()
            total_added += added
            total_skipped += skipped
            print(f"{label} : {added} lignes ajoutées, {skipped} déjà présentes.")
    print(f"Total : {total_added} ajoutées, {total_skipped} déjà présentes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
