"""Base de benchmarks : une ligne par exécution d'une configuration, en colonnes typées.

Sources :

- runs d'entraînement réussis (``record_benchmarks``, appelé par l'ordonnanceur) :
  une ligne ``ideal`` (entraînement), plus une ligne ``noisy`` si les
  paramètres appris ont été évalués sous bruit ;
- lignes ``training`` et ``training_noise`` de la base de résultats ou de son
  export CSV (``convert_flat_rows``, utilisé par ``scripts/import_benchmarks.py``) ;
- plus tard, répétitions et comparaisons inter-matériels (étape 2).

Idempotence (``benchmark_key``) : une ligne issue d'un run a pour clé
``run:<id>:<mode>:<backend>``, quelle que soit la voie par laquelle elle
arrive (enregistrement direct ou import de la base de résultats) ; une ligne
sans run (grille, fichier) a pour clé un hachage de sa configuration et de ses
mesures. Réimporter la même source n'ajoute donc rien.

Fidélité : fidélité classique de Bhattacharyya F = (Σ √(p·t))², déduite de la
distance de Hellinger mesurée, F = (1 - H²)² (choix documenté, la base de
résultats ne conservant pas les probabilités).

Temps : ``wall_time_s`` est la durée réelle du calcul quand elle est connue
(runs v0.4 : chronométrée dans le processus de calcul ; runs plus anciens :
fin moins début du run) ; les lignes importées de la grille n'en ont pas.
``qpu_time_s`` reste vide hors machine réelle ou fiche matériel (étape 2).
"""

import hashlib
import json
import math
from collections.abc import Iterable
from datetime import datetime

import stochastiq
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from stochastiq import (
    NOISE_PROFILES,
    circuit_features,
    distribution_descriptors,
    fidelity_from_hellinger,
    list_distributions,
    reference_distribution,
    resolve_profile,
    transpiled_gate_counts,
)

from ..models import BenchmarkRun, Project, Run
from ..runner import ansatz_key, make_circuit
from .results import fingerprint

MODES = ("ideal", "noisy", "qpu")
IDEAL_BACKEND = "simulateur_ideal"

COLUMNS = [
    "id", "key", "source", "run_id", "project_id", "created_at",
    "ansatz", "ansatz_fingerprint", "loss", "optimizer", "layers", "n_qubits", "shots", "seed", "hyperparams",
    "problem_family", "problem_entropy", "problem_mean_mi", "problem_max_mi", "problem_support", "problem_max_probability",
    "mode", "backend", "calibration", "calibration_source", "repetition_group",
    "fidelity", "tvd", "kl", "hellinger", "best_classical_tvd",
    "wall_time_s", "qpu_time_s", "n1q_transpiled", "n2q_transpiled", "depth_transpiled", "library_version",
]

# Champs qui identifient une ligne sans run (hachage de ``benchmark_key``).
_KEY_FIELDS = (
    "ansatz_fingerprint", "loss", "optimizer", "layers", "n_qubits", "shots", "seed", "hyperparams",
    "problem_family", "problem_entropy", "problem_mean_mi", "mode", "backend", "calibration",
    "repetition_group", "repetition", "tvd", "kl",
)


def profile_name(rates: dict) -> str:
    """Nom du profil de bruit (faible, moyen, fort) ou « personnalise »."""
    for name, values in NOISE_PROFILES.items():
        if all(math.isclose(values[k], rates[k]) for k in values):
            return name
    return "personnalise"


def noisy_backend(rates: dict, topology: str) -> str:
    return f"aer:{profile_name(rates)}:{topology}"


def descriptor_columns(descriptors: dict | None) -> dict:
    """Colonnes ``problem_*`` à partir de ``distribution_descriptors`` (ou de ``problem_features``)."""
    d = descriptors or {}
    return {
        "problem_entropy": d.get("entropy"),
        "problem_mean_mi": d.get("mean_mutual_information"),
        "problem_max_mi": d.get("max_mutual_information"),
        "problem_support": d.get("support_fraction"),
        "problem_max_probability": d.get("max_probability"),
    }


def _metric_columns(metrics: dict) -> dict:
    hellinger = metrics.get("hellinger")
    fidelity = metrics.get("fidelity")
    if fidelity is None and hellinger is not None:
        fidelity = fidelity_from_hellinger(hellinger)
    return {"tvd": metrics["tvd"], "kl": metrics.get("kl"), "hellinger": hellinger, "fidelity": fidelity}


def _rounded(value):
    if isinstance(value, float):
        return round(value, 10)
    if isinstance(value, dict):
        return {k: _rounded(v) for k, v in sorted(value.items())}
    return value


def benchmark_key(row: dict) -> str:
    """Clé d'idempotence d'une ligne (voir la docstring du module)."""
    if row.get("run_id") is not None:
        repetition = f":r{row['repetition']}" if row.get("repetition") is not None else ""
        return f"run:{row['run_id']}:{row['mode']}:{row['backend']}{repetition}"[:120]
    content = {field: _rounded(row.get(field)) for field in _KEY_FIELDS}
    digest = hashlib.sha256(json.dumps(content, sort_keys=True, default=str).encode()).hexdigest()
    return f"row:{digest[:40]}"


# ---- Runs d'entraînement ----


def training_benchmarks(params: dict, result: dict, wall_time_s: float | None = None) -> list[dict]:
    """Lignes ``ideal`` puis ``noisy`` (si évaluée sous bruit) d'un entraînement.

    ``params`` : paramètres du run (avec la distribution cible ``target``) ;
    ``result`` : résultat de ``runner._training``. ``wall_time_s`` sert de
    durée quand le résultat n'a pas de chronométrage (runs antérieurs à la v0.4).
    """
    ref = params["ansatz"]
    circuit = make_circuit(ref, params["n_qubits"], params["layers"])
    features = circuit_features(circuit)
    descriptors = distribution_descriptors(params["target"]) if params.get("target") is not None else result.get("problem_features")
    baselines = result.get("baselines") or {}
    timing = result.get("timing") or {}
    common = {
        "ansatz": ansatz_key(ref),
        "ansatz_fingerprint": fingerprint(ref),
        "loss": result.get("loss", params.get("loss")),
        "optimizer": result.get("optimizer", params.get("optimizer")),
        "layers": params["layers"],
        "n_qubits": params["n_qubits"],
        "shots": params.get("shots"),
        "seed": params.get("seed"),
        "hyperparams": {
            "learning_rate": params.get("learning_rate"),
            "max_iter": params.get("max_iter"),
            "n_iterations": result.get("n_iterations"),
        },
        "problem_family": params.get("problem_family"),
        **descriptor_columns(descriptors),
        "best_classical_tvd": min((b["metrics"]["tvd"] for b in baselines.values()), default=None),
        "library_version": stochastiq.__version__,
    }
    rows = [
        {
            **common,
            "mode": "ideal",
            "backend": IDEAL_BACKEND,
            "calibration": None,
            "calibration_source": None,
            **_metric_columns(result["metrics"]),
            "wall_time_s": timing.get("training_s", wall_time_s),
            "qpu_time_s": None,
            "n1q_transpiled": features["line_n1"],
            "n2q_transpiled": features["line_n2"],
            "depth_transpiled": features["line_depth"],
        }
    ]
    noise = result.get("noise")
    if noise:
        rates = resolve_profile(noise["profile"])
        counts = transpiled_gate_counts(circuit, noise["topology"], params.get("seed"))
        rows.append(
            {
                **common,
                "mode": "noisy",
                "backend": noisy_backend(rates, noise["topology"]),
                "calibration": {**rates, "topology": noise["topology"]},
                "calibration_source": "profil",
                **_metric_columns(noise["metrics"]),
                "wall_time_s": timing.get("noise_s"),
                "qpu_time_s": None,
                "n1q_transpiled": counts["n1"],
                "n2q_transpiled": counts["n2"],
                "depth_transpiled": counts["depth"],
            }
        )
    return rows


def hardware_benchmarks(params: dict, result: dict, group_prefix: str) -> list[dict]:
    """Lignes d'une comparaison inter-matériels : l'entraînement idéal, puis une ligne par fiche et par répétition.

    Les répétitions d'une même fiche partagent ``repetition_group``
    (``<group_prefix>:<fiche>``) ; le snapshot de calibration est la fiche
    (éventuellement perturbée par la dérive simulée) utilisée pour la répétition.
    """
    ref = params["ansatz"]
    circuit = make_circuit(ref, params["n_qubits"], params["layers"])
    features = circuit_features(circuit)
    ideal = result["ideal"]
    common = {
        "ansatz": ansatz_key(ref),
        "ansatz_fingerprint": fingerprint(ref),
        "loss": ideal["loss"],
        "optimizer": ideal["optimizer"],
        "layers": params["layers"],
        "n_qubits": params["n_qubits"],
        "seed": params.get("seed"),
        "hyperparams": {
            "learning_rate": params.get("learning_rate"),
            "max_iter": params.get("max_iter"),
            "n_iterations": ideal["n_iterations"],
        },
        "problem_family": params.get("problem_family"),
        **descriptor_columns(result.get("problem_features")),
        "best_classical_tvd": min((b["metrics"]["tvd"] for b in result["baselines"].values()), default=None),
        "library_version": stochastiq.__version__,
    }
    rows = [
        {
            **common,
            "shots": params.get("shots"),
            "mode": "ideal",
            "backend": IDEAL_BACKEND,
            "calibration": None,
            "calibration_source": None,
            **_metric_columns(ideal["metrics"]),
            "wall_time_s": ideal.get("time_s"),
            "qpu_time_s": None,
            "n1q_transpiled": features["line_n1"],
            "n2q_transpiled": features["line_n2"],
            "depth_transpiled": features["line_depth"],
        }
    ]
    for machine in result["machines"]:
        compiled = machine["compile"]
        for repetition in machine["repetitions"]:
            rows.append(
                {
                    **common,
                    "shots": params.get("eval_shots"),
                    "mode": "noisy",
                    "backend": f"fiche:{machine['id']}",
                    "calibration": repetition["calibration"],
                    "calibration_source": "fiche",
                    "repetition_group": f"{group_prefix}:{machine['id']}",
                    "repetition": repetition["index"],
                    **_metric_columns(repetition["metrics"]),
                    "wall_time_s": repetition.get("time_s"),
                    "qpu_time_s": machine["cost"]["evaluation_qpu_s"],
                    "n1q_transpiled": compiled["n1q"],
                    "n2q_transpiled": compiled["n2q"],
                    "depth_transpiled": compiled["depth"],
                }
            )
    return rows


def record_benchmarks(db: Session, run: Run) -> int:
    """Ajoute à la session les lignes d'un run réussi (entraînement ou comparaison inter-matériels).

    Retourne le nombre de lignes ajoutées (0 pour les autres types de runs).
    """
    if run.kind not in ("training", "hardware_compare") or run.status != "done" or not run.result:
        return 0
    if run.kind == "hardware_compare":
        rows = hardware_benchmarks(run.params, run.result, f"run:{run.id}")
    else:
        wall = None
        if run.started_at and run.finished_at:
            wall = (run.finished_at - run.started_at).total_seconds()
        rows = training_benchmarks(run.params, run.result, wall)
    for row in rows:
        row.update(source="run", run_id=run.id, project_id=run.project_id, created_at=run.finished_at)
    added, _ = save_benchmarks(db, rows)
    return added


# ---- Lignes de la base de résultats (table ou export CSV) ----


def _clean(value):
    """NaN (pandas) et chaînes vides deviennent None."""
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, str) and value == "":
        return None
    return value


def _int(value):
    value = _clean(value)
    return None if value is None else int(float(value))


def _float(value):
    value = _clean(value)
    return None if value is None else float(value)


_reference_cache: dict[tuple[str, int], float] = {}


def _reference_max_mi(family: str | None, n_qubits: int) -> float | None:
    """Information mutuelle maximale d'une distribution de référence de la grille (graine 0)."""
    if family not in list_distributions():
        return None
    key = (family, n_qubits)
    if key not in _reference_cache:
        try:
            _reference_cache[key] = distribution_descriptors(reference_distribution(family, n_qubits, seed=0))["max_mutual_information"]
        except ValueError:
            _reference_cache[key] = None
    return _reference_cache[key]


def convert_flat_rows(rows: Iterable[dict], source: str | None = None) -> list[dict]:
    """Lignes de benchmarks à partir de lignes plates de la base de résultats (``results.flatten`` ou CSV).

    Seules les lignes ``training`` et ``training_noise`` sont converties. Une
    ligne ``training_noise`` reprend la configuration (perte, optimiseur,
    hyperparamètres) de la ligne ``training`` qui la précède pour le même run
    ou la même configuration de grille. ``source`` force la source (sinon
    celle de la ligne, « grid » ou « run », ou « import »).
    """
    converted = []
    trainings: dict[tuple, dict] = {}
    for flat in rows:
        row_type = _clean(flat.get("type"))
        if row_type not in ("training", "training_noise"):
            continue
        run_id = _int(flat.get("run_id"))
        n_qubits = _int(flat["n_qubits"])
        family = _clean(flat.get("problem_family"))
        origin = _clean(flat.get("source"))
        pair = ("run", run_id) if run_id is not None else (
            "config", flat.get("ansatz_fingerprint"), n_qubits, _int(flat["layers"]), family, _float(flat.get("problem_entropy"))
        )
        created = _clean(flat.get("created_at"))
        base = {
            "source": source or (origin if origin in ("grid", "run") else "import"),
            "run_id": run_id,
            "project_id": _int(flat.get("project_id")),
            "created_at": datetime.fromisoformat(created) if isinstance(created, str) else created,
            "ansatz": flat["ansatz"],
            "ansatz_fingerprint": flat["ansatz_fingerprint"],
            "layers": _int(flat["layers"]),
            "n_qubits": n_qubits,
            "problem_family": family,
            "problem_entropy": _float(flat.get("problem_entropy")),
            "problem_mean_mi": _float(flat.get("problem_mean_mutual_information")),
            "problem_max_mi": _reference_max_mi(family, n_qubits) if origin == "grid" else None,
            "problem_support": _float(flat.get("problem_support_fraction")),
            "problem_max_probability": _float(flat.get("problem_max_probability")),
            "library_version": _clean(flat.get("library_version")) or stochastiq.__version__,
            "wall_time_s": None,
            "qpu_time_s": None,
        }
        if row_type == "training":
            row = {
                **base,
                "loss": _clean(flat.get("q_loss")),
                "optimizer": _clean(flat.get("q_optimizer")),
                "shots": _int(flat.get("q_shots")),
                "seed": _int(flat.get("q_seed")),
                "hyperparams": {
                    "learning_rate": _float(flat.get("q_learning_rate")),
                    "max_iter": _int(flat.get("q_max_iter")),
                    "n_iterations": _int(flat.get("q_n_iterations")),
                },
                "mode": "ideal",
                "backend": IDEAL_BACKEND,
                "calibration": None,
                "calibration_source": None,
                **_metric_columns({"tvd": _float(flat["q_tvd"]), "kl": _float(flat.get("q_kl")), "hellinger": _float(flat.get("q_hellinger"))}),
                "best_classical_tvd": _float(flat.get("q_best_baseline_tvd")),
                "n1q_transpiled": _int(flat.get("circuit_line_n1")),
                "n2q_transpiled": _int(flat.get("circuit_line_n2")),
                "depth_transpiled": _int(flat.get("circuit_line_depth")),
            }
            trainings[pair] = row
        else:
            training = trainings.get(pair, {})
            rates = {k: _float(flat.get(f"noise_{k}")) for k in ("p1", "p2", "readout")}
            topology = _clean(flat.get("noise_topology"))
            row = {
                **base,
                "loss": training.get("loss"),
                "optimizer": training.get("optimizer"),
                "shots": training.get("shots"),
                "seed": _int(flat.get("q_seed")),
                "hyperparams": training.get("hyperparams", {}),
                "mode": "noisy",
                "backend": noisy_backend(rates, topology),
                "calibration": {**rates, "topology": topology},
                "calibration_source": "profil",
                **_metric_columns(
                    {"tvd": _float(flat["q_tvd_noisy"]), "kl": _float(flat.get("q_kl_noisy")), "hellinger": _float(flat.get("q_hellinger_noisy"))}
                ),
                "best_classical_tvd": training.get("best_classical_tvd"),
                "n1q_transpiled": _int(flat.get("q_n1")),
                "n2q_transpiled": _int(flat.get("q_n2")),
                "depth_transpiled": _int(flat.get("circuit_line_depth")) if topology == "line" else None,
            }
        converted.append(row)
    return converted


# ---- Écriture et lecture ----


def save_benchmarks(db: Session, rows: list[dict]) -> tuple[int, int]:
    """Ajoute à la session les lignes absentes (clé d'idempotence) ; retourne (ajoutées, ignorées)."""
    keyed = {}
    for row in rows:
        key = row.get("key") or benchmark_key(row)
        keyed.setdefault(key, row)
    existing = set()
    keys = list(keyed)
    for start in range(0, len(keys), 500):
        existing.update(db.scalars(select(BenchmarkRun.key).where(BenchmarkRun.key.in_(keys[start : start + 500]))))
    added = 0
    for key, row in keyed.items():
        if key in existing:
            continue
        values = {column: row.get(column) for column in COLUMNS if column not in ("id", "key")}
        values["hyperparams"] = values["hyperparams"] or {}
        if values["created_at"] is None:
            values.pop("created_at")
        db.add(BenchmarkRun(key=key, **values))
        added += 1
    return added, len(rows) - added


def eligible_benchmarks_query():
    """Lignes utilisables par la recommandation : grille, imports et projets qui partagent leurs résultats."""
    shared = select(Project.id).where(Project.share_results.is_(True))
    return (
        select(BenchmarkRun)
        .where(or_(BenchmarkRun.project_id.is_(None), BenchmarkRun.project_id.in_(shared)))
        .order_by(BenchmarkRun.id)
    )


def as_dict(benchmark: BenchmarkRun) -> dict:
    row = {column: getattr(benchmark, column) for column in COLUMNS}
    row["created_at"] = benchmark.created_at.isoformat() if benchmark.created_at else None
    return row


def benchmarks_frame(db: Session, eligible_only: bool = True, project_id: int | None = None):
    """Tableau pandas de la base de benchmarks (lignes éligibles par défaut, ou celles d'un projet)."""
    import pandas as pd

    query = eligible_benchmarks_query() if eligible_only else select(BenchmarkRun).order_by(BenchmarkRun.id)
    if project_id is not None:
        query = select(BenchmarkRun).where(BenchmarkRun.project_id == project_id).order_by(BenchmarkRun.id)
    return pd.DataFrame([as_dict(b) for b in db.scalars(query)], columns=COLUMNS)


def repetition_stats(frame, threshold: float = 0.02):
    """Moyenne ± écart-type par groupe de répétitions, et instabilité (écart-type de la TVD > ``threshold``).

    ``frame`` : tableau de ``benchmarks_frame``. Retourne un tableau pandas
    (une ligne par ``repetition_group``) : backend, nombre de répétitions,
    première et dernière date, moyennes et écarts-types de la TVD et de la
    fidélité, ``unstable``.
    """
    import pandas as pd

    rows = frame[frame["repetition_group"].notna()]
    if rows.empty:
        return pd.DataFrame(
            columns=["repetition_group", "backend", "n", "first", "last", "tvd_mean", "tvd_std", "fidelity_mean", "fidelity_std", "unstable"]
        )
    grouped = rows.groupby("repetition_group")
    stats = grouped.agg(
        backend=("backend", "first"),
        n=("tvd", "size"),
        first=("created_at", "min"),
        last=("created_at", "max"),
        tvd_mean=("tvd", "mean"),
        tvd_std=("tvd", "std"),
        fidelity_mean=("fidelity", "mean"),
        fidelity_std=("fidelity", "std"),
    ).reset_index()
    stats[["tvd_std", "fidelity_std"]] = stats[["tvd_std", "fidelity_std"]].fillna(0.0)
    stats["unstable"] = (stats["n"] > 1) & (stats["tvd_std"] > threshold)
    return stats


def seed_benchmarks(sessions, csv_path) -> int:
    """Importe l'export de la grille si la base de benchmarks n'a aucune ligne de grille ; retourne le nombre ajouté.

    Appelé au démarrage de l'API (réglage ``BENCHMARKS_SEED_CSV``), pour que la
    recommandation V0 fonctionne dès une installation neuve. Fichier absent :
    rien n'est fait.
    """
    import logging
    from pathlib import Path

    import pandas as pd

    path = Path(csv_path)
    if not path.is_file():
        return 0
    with sessions() as db:
        if db.scalar(select(BenchmarkRun.id).where(BenchmarkRun.source == "grid").limit(1)) is not None:
            return 0
        added, _ = save_benchmarks(db, convert_flat_rows(pd.read_csv(path).to_dict(orient="records")))
        db.commit()
    logging.getLogger(__name__).info("Base de benchmarks : %s lignes de grille importées depuis %s.", added, path)
    return added
