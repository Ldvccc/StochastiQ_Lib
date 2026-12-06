"""Répétitions espacées dans le temps d'une même configuration sur une fiche matériel.

L'ansatz est entraîné une fois en simulation idéale, puis ses paramètres
appris sont évalués ``--repetitions`` fois sur la fiche, à ``--interval-minutes``
minutes d'intervalle. Chaque répétition est enregistrée dans la base de
benchmarks, avec son horodatage et le snapshot de calibration utilisé, sous
un même ``repetition_group``. À la fin, le script affiche la moyenne ±
l'écart-type de la TVD et de la fidélité, et marque la configuration
« instable » si l'écart-type de la TVD dépasse ``--threshold``.

Sur une fiche simulée, deux répétitions ne diffèrent que par les tirages
(graine ``seed + r``) et par la dérive simulée (``--drift``, écart relatif des
taux d'erreur et des temps de cohérence). L'espacement réel dans le temps
n'a d'intérêt qu'avec une machine réelle, ou une fiche rechargée à chaque
répétition (``--profile`` vers un fichier JSON mis à jour entre deux
répétitions, relu à chaque fois).

Utilisation, depuis la racine du dépôt (PowerShell) :

    .venv\\Scripts\\python scripts\\repeat_benchmark.py --profile ibm_heron_like --distribution gaussian --n-qubits 4 --repetitions 5 --drift 0.1
    .venv\\Scripts\\python scripts\\repeat_benchmark.py --profile ma_fiche.json --repetitions 6 --interval-minutes 60
"""

import argparse
import sys
import time
import uuid
from datetime import datetime, timezone

from stochastiq import list_ansatz, list_distributions, reference_distribution

from stochastiq_api.config import Settings
from stochastiq_api.db import make_engine, make_sessionmaker, upgrade_database
from stochastiq_api.hardware_compare import run_hardware_compare
from stochastiq_api.ml.benchmarks import benchmarks_frame, hardware_benchmarks, repetition_stats, save_benchmarks


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Répétitions espacées dans le temps d'une configuration sur une fiche matériel.")
    parser.add_argument("--database-url", default=None, help="Base de benchmarks (par défaut : DATABASE_URL).")
    parser.add_argument("--profile", default="ibm_heron_like", help="Fiche : identifiant (ibm_heron_like...) ou fichier JSON.")
    parser.add_argument("--ansatz", default="hardware_efficient", choices=list_ansatz())
    parser.add_argument("--distribution", default="gaussian", choices=list_distributions())
    parser.add_argument("--n-qubits", type=int, default=4)
    parser.add_argument("--layers", type=int, default=2)
    parser.add_argument("--loss", default="kl", choices=["kl", "mmd"])
    parser.add_argument("--optimizer", default="adam", choices=["adam", "spsa", "cobyla"])
    parser.add_argument("--max-iter", type=int, default=200)
    parser.add_argument("--learning-rate", type=float, default=0.1)
    parser.add_argument("--shots", type=int, default=1000, help="Tirages par évaluation (0 : distribution exacte).")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--interval-minutes", type=float, default=0.0, help="Attente entre deux répétitions.")
    parser.add_argument("--drift", type=float, default=0.0, help="Dérive simulée : écart relatif (0,1 = 10 %%).")
    parser.add_argument("--threshold", type=float, default=0.02, help="Écart-type de la TVD au-delà duquel la configuration est instable.")
    args = parser.parse_args(argv)
    if args.repetitions < 1:
        parser.error("--repetitions doit valoir au moins 1.")
    return args


def main(argv=None) -> int:
    args = parse_args(argv)
    database_url = args.database_url or Settings().database_url
    upgrade_database(database_url)
    sessions = make_sessionmaker(make_engine(database_url))

    target = reference_distribution(args.distribution, args.n_qubits, seed=0).tolist()
    params = {
        "ansatz": args.ansatz, "n_qubits": args.n_qubits, "layers": args.layers, "target": target,
        "problem_family": args.distribution, "loss": args.loss, "optimizer": args.optimizer,
        "max_iter": args.max_iter, "learning_rate": args.learning_rate, "shots": None, "seed": args.seed,
        "profiles": [args.profile], "eval_shots": args.shots or None, "repetitions": 1,
        "drift": args.drift, "instability_threshold": args.threshold,
    }
    group = f"repeat:{uuid.uuid4().hex[:12]}"
    print(f"Groupe de répétitions : {group}")
    first = None
    for r in range(args.repetitions):
        if r > 0 and args.interval_minutes > 0:
            print(f"  attente de {args.interval_minutes} min avant la répétition {r + 1}...", flush=True)
            time.sleep(args.interval_minutes * 60)
        # Une répétition par appel, de rang r : mêmes graines (tirages seed + r, dérive seed · 1000 + r)
        # que la répétition r d'un run « hardware_compare ».
        if first is None:
            result = first = run_hardware_compare(params)
        else:
            result = _reevaluate(first, params, r)
        rows = hardware_benchmarks(params, result, group)
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        machine_rows = [row for row in rows if row["mode"] == "noisy"]
        for row in machine_rows:
            row.update(source="repetition", run_id=None, project_id=None, created_at=now, repetition=r)
        keep = machine_rows if r > 0 else rows
        if r == 0:
            rows[0].update(source="repetition", run_id=None, project_id=None, created_at=now)
        with sessions() as db:
            save_benchmarks(db, keep)
            db.commit()
        tvd = machine_rows[0]["tvd"]
        print(f"  répétition {r + 1}/{args.repetitions} ({now:%Y-%m-%d %H:%M:%S} UTC) : TVD {tvd:.4f}", flush=True)

    with sessions() as db:
        stats = repetition_stats(benchmarks_frame(db, eligible_only=False), args.threshold)
    row = stats[stats["repetition_group"] == f"{group}:{first['machines'][0]['id']}"].iloc[0]
    verdict = "INSTABLE" if row["unstable"] else "stable"
    print(
        f"TVD {row['tvd_mean']:.4f} ± {row['tvd_std']:.4f}, fidélité {row['fidelity_mean']:.4f} ± {row['fidelity_std']:.4f} "
        f"sur {int(row['n'])} répétitions : {verdict} (seuil {args.threshold})."
    )
    return 0


def _reevaluate(first: dict, params: dict, r: int) -> dict:
    """Nouvelle évaluation des paramètres appris (répétition r), sans réentraîner."""
    from stochastiq_api.hardware_compare import evaluate_profile
    from stochastiq_api.runner import make_circuit

    circuit = make_circuit(params["ansatz"], params["n_qubits"], params["layers"])
    settings = {**params, "first_repetition": r, "n_iterations": first["ideal"]["n_iterations"]}
    machine = evaluate_profile(circuit, first["params"], params["target"], params["profiles"][0], settings)
    return {**first, "machines": [machine]}


if __name__ == "__main__":
    sys.exit(main())
