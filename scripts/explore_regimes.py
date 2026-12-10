r"""Exploration : dans quels régimes un QCBM peut-il battre les références classiques fortes ?

Deux expériences, à budget de paramètres égal (références classiques d'au
plus autant de paramètres que le circuit, ``classical_baselines(…,
max_parameters=…)``) :

1. ``scaling`` : distribution exacte connue, n = 4 à 12 qubits. Le QCBM
   (hardware_efficient, 3 couches, 6n paramètres, KL/Adam, 300 itérations,
   meilleure de deux graines) est comparé à la meilleure référence. Question :
   l'écart se resserre-t-il quand n grandit ?
2. ``samples`` : apprentissage sur N échantillons (n = 8). Le QCBM et les
   références sont ajustés sur l'histogramme empirique, puis évalués par la
   TVD à la vraie distribution. La table exacte devient l'histogramme
   lui-même (2^n - 1 paramètres, hors budget, donnée pour comparaison).
   Question : le petit nombre de paramètres du QCBM le protège-t-il du
   surapprentissage ?

Cibles : gaussienne, bimodale, log-normale, Boltzmann d'Ising (β = 1,
graine 0) et ``quantum_native``, distribution de mesure du même circuit
(hardware_efficient, 3 couches) à angles aléatoires : le terrain du QCBM par
construction, qui sert de témoin.

La bibliothèque limite les distributions à 8 qubits (produit) : ce script
relève cette limite pour lui seul (``distributions.MAX_QUBITS``).

Sorties : ``data/exploration/regimes/{scaling,samples}.csv`` et
``summary.md``. Durée : environ une heure avec 10 processus (n = 12 domine).

    .venv\Scripts\python -X utf8 scripts\explore_regimes.py --workers 10
"""

import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ANSATZ, LAYERS = "hardware_efficient", 3
MAX_ITER, LEARNING_RATE, SEEDS = 300, 0.1, (0, 1)
TARGETS = ("gaussian", "bimodal", "lognormal", "ising", "quantum_native")
SCALING_QUBITS = (4, 6, 8, 10, 12)
SAMPLE_QUBITS = 8
SAMPLE_SIZES = (100, 1000, 10000)
SAMPLE_DRAWS = 2
RELATIVE = 0.1


def _lift_cap() -> None:
    import stochastiq.distributions as distributions

    distributions.MAX_QUBITS = max(distributions.MAX_QUBITS, max(SCALING_QUBITS))


def target(name: str, n: int) -> np.ndarray:
    """Distribution cible exacte sur 2^n états (formules de ``stochastiq.distributions``, sans plafond)."""
    size = 2**n
    x = np.arange(size, dtype=float)
    if name == "gaussian":
        w = np.exp(-((x - (size - 1) / 2) ** 2) / (2 * (size / 6) ** 2))
    elif name == "bimodal":
        w = sum(np.exp(-((x - m) ** 2) / (2 * (size / 10) ** 2)) for m in (size / 4, 3 * size / 4))
    elif name == "lognormal":
        centers = (x + 0.5) * np.exp(1.5) / size
        w = np.exp(-(np.log(centers) ** 2) / (2 * 0.25)) / centers
    elif name == "ising":
        rng = np.random.default_rng(0)
        couplings = np.triu(rng.normal(size=(n, n)), k=1)
        spins = 1 - 2 * ((np.arange(size)[:, None] >> np.arange(n)) & 1)
        energy = -np.einsum("si,ij,sj->s", spins, couplings, spins)
        w = np.exp(-(energy - energy.min()))
    elif name == "quantum_native":
        from qiskit.quantum_info import Statevector
        from stochastiq import build_ansatz

        circuit = build_ansatz(ANSATZ, n, LAYERS)
        theta = np.random.default_rng(1000 + n).uniform(0, 2 * np.pi, circuit.num_parameters)
        w = Statevector(circuit.assign_parameters(theta)).probabilities()
    else:
        raise ValueError(name)
    return w / w.sum()


def tvd(p, q) -> float:
    return float(0.5 * np.abs(np.asarray(p) - np.asarray(q)).sum())


def run_qcbm(task: tuple) -> dict:
    """QCBM entraîné sur ``fit`` (cible exacte ou histogramme), évalué contre ``truth``."""
    _lift_cap()
    from stochastiq import build_ansatz, train_qcbm

    experiment, name, n, size, draw, seed = task
    truth = target(name, n)
    fit = truth if size is None else sample(truth, size, draw)
    circuit = build_ansatz(ANSATZ, n, LAYERS)
    result = train_qcbm(circuit, fit, loss="kl", optimizer="adam", max_iter=MAX_ITER, learning_rate=LEARNING_RATE, seed=seed)
    return {
        "experiment": experiment, "target": name, "n_qubits": n, "n_samples": size, "draw": draw,
        "model": "qcbm", "seed": seed, "n_parameters": circuit.num_parameters,
        "fit_tvd": tvd(result["probabilities"], fit), "tvd": tvd(result["probabilities"], truth),
    }


def run_classical(task: tuple) -> list[dict]:
    _lift_cap()
    from stochastiq import build_ansatz, classical_baselines

    experiment, name, n, size, draw, _ = task
    truth = target(name, n)
    fit = truth if size is None else sample(truth, size, draw)
    budget = build_ansatz(ANSATZ, n, LAYERS).num_parameters
    baselines = classical_baselines(fit, max_parameters=budget)
    rows = [
        {
            "experiment": experiment, "target": name, "n_qubits": n, "n_samples": size, "draw": draw,
            "model": b, "seed": None, "n_parameters": r["n_parameters"],
            "fit_tvd": tvd(r["probabilities"], fit), "tvd": tvd(r["probabilities"], truth),
        }
        for b, r in baselines.items()
    ]
    if size is not None and "exact_table" not in baselines:
        rows.append({
            "experiment": experiment, "target": name, "n_qubits": n, "n_samples": size, "draw": draw,
            "model": "histogram", "seed": None, "n_parameters": 2**n - 1, "fit_tvd": 0.0, "tvd": tvd(fit, truth),
        })
    return rows


def sample(truth: np.ndarray, size: int, draw: int) -> np.ndarray:
    counts = np.random.default_rng(10_000 * draw + size).multinomial(size, truth)
    return counts / size


def run(task: tuple):
    return run_qcbm(task) if task[-1] is not None else run_classical(task)


def outcome(qcbm: float, classical: float) -> str:
    if qcbm < (1 - RELATIVE) * classical:
        return "QCBM"
    if qcbm > (1 + RELATIVE) * classical:
        return "classique"
    return "équivalents"


def tasks(experiments: list[str]) -> list[tuple]:
    out = []
    for name in TARGETS:
        if "scaling" in experiments:
            for n in SCALING_QUBITS:
                out += [("scaling", name, n, None, None, s) for s in SEEDS] + [("scaling", name, n, None, None, None)]
        if "samples" in experiments:
            for size in SAMPLE_SIZES:
                for draw in range(SAMPLE_DRAWS):
                    out += [("samples", name, SAMPLE_QUBITS, size, draw, s) for s in SEEDS]
                    out += [("samples", name, SAMPLE_QUBITS, size, draw, None)]
    # Les plus longs d'abord (QCBM à beaucoup de qubits).
    return sorted(out, key=lambda t: (t[-1] is None, -t[2]))


def best_per_group(frame: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    """Par groupe : meilleure graine du QCBM (sur la perte d'ajustement) et meilleure référence (idem)."""
    qcbm = frame[frame["model"] == "qcbm"]
    qcbm = qcbm.loc[qcbm.groupby(keys)["fit_tvd"].idxmin()].set_index(keys)
    classical = frame[~frame["model"].isin(["qcbm", "histogram"])]
    classical = classical.loc[classical.groupby(keys)["fit_tvd"].idxmin()].set_index(keys)
    out = pd.DataFrame({
        "qcbm_tvd": qcbm["tvd"], "qcbm_parameters": qcbm["n_parameters"],
        "classical": classical["model"], "classical_tvd": classical["tvd"], "classical_parameters": classical["n_parameters"],
    })
    # Meilleure référence choisie en connaissant la vraie distribution (borne optimiste pour le classique).
    out["classical_oracle_tvd"] = frame[~frame["model"].isin(["qcbm", "histogram"])].groupby(keys)["tvd"].min()
    histogram = frame[frame["model"] == "histogram"]
    if len(histogram):
        out["histogram_tvd"] = histogram.set_index(keys)["tvd"]
    out["outcome"] = [outcome(q, c) for q, c in out[["qcbm_tvd", "classical_tvd"]].itertuples(index=False)]
    return out.reset_index()


def report(scaling: pd.DataFrame | None, samples: pd.DataFrame | None) -> str:
    lines = ["# Régimes QCBM contre références classiques fortes (même budget de paramètres)", ""]
    lines += [f"QCBM : {ANSATZ}, {LAYERS} couches (6n paramètres), KL/Adam, {MAX_ITER} itérations, meilleure de {len(SEEDS)} graines.",
              f"Issue : QCBM meilleur si sa TVD < {1 - RELATIVE:.1f} × celle de la meilleure référence, classique si > {1 + RELATIVE:.1f} ×.", ""]
    if scaling is not None:
        table = best_per_group(scaling, ["target", "n_qubits"])
        lines += ["## 1. Passage à l'échelle (distribution exacte)", "",
                  "| Cible | Qubits | QCBM (TVD, param.) | Meilleure référence (TVD, param.) | Issue |", "|---|---|---|---|---|"]
        lines += [f"| {r.target} | {r.n_qubits} | {r.qcbm_tvd:.4f} ({r.qcbm_parameters}) | {r.classical} {r.classical_tvd:.4f} ({r.classical_parameters}) | {r.outcome} |"
                  for r in table.itertuples()]
        lines += [""]
    if samples is not None:
        table = best_per_group(samples, ["target", "n_samples", "draw"])
        mean = table.groupby(["target", "n_samples"]).agg(
            qcbm_tvd=("qcbm_tvd", "mean"), classical_tvd=("classical_tvd", "mean"), histogram_tvd=("histogram_tvd", "mean"),
            oracle_tvd=("classical_oracle_tvd", "mean"),
            classical=("classical", lambda s: "/".join(sorted(set(s)))), qcbm_wins=("outcome", lambda s: int((s == "QCBM").sum())),
        ).reset_index()
        lines += [f"## 2. Apprentissage sur N échantillons ({SAMPLE_QUBITS} qubits, TVD à la vraie distribution, moyenne de {SAMPLE_DRAWS} tirages)", "",
                  "| Cible | N | QCBM | Meilleure référence (choisie sur l'échantillon) | Meilleure référence a posteriori | Histogramme (2^n − 1 param.) | Tirages gagnés par le QCBM |", "|---|---|---|---|---|---|---|"]
        lines += [f"| {r.target} | {int(r.n_samples)} | {r.qcbm_tvd:.4f} | {r.classical} {r.classical_tvd:.4f} | {r.oracle_tvd:.4f} | {r.histogram_tvd:.4f} | {r.qcbm_wins}/{SAMPLE_DRAWS} |"
                  for r in mean.itertuples()]
        lines += [""]
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--experiments", default="scaling,samples")
    parser.add_argument("--out", default=str(ROOT / "data/exploration/regimes"))
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--report-only", action="store_true", help="Refaire summary.md à partir des CSV existants.")
    args = parser.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    experiments = args.experiments.split(",")

    if not args.report_only:
        todo = tasks(experiments)
        print(f"{len(todo)} tâches…", flush=True)
        rows = []
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(run, t): t for t in todo}
            for i, future in enumerate(as_completed(futures), 1):
                result = future.result()
                rows += result if isinstance(result, list) else [result]
                t = futures[future]
                print(f"[{i}/{len(todo)}] {t[0]} {t[1]} n={t[2]} N={t[3]} tirage={t[4]} graine={t[5]}", flush=True)
        frame = pd.DataFrame(rows)
        for experiment in experiments:
            frame[frame["experiment"] == experiment].to_csv(out / f"{experiment}.csv", index=False)

    loaded = {e: pd.read_csv(out / f"{e}.csv") for e in ("scaling", "samples") if (out / f"{e}.csv").exists()}
    text = report(loaded.get("scaling"), loaded.get("samples"))
    (out / "summary.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
