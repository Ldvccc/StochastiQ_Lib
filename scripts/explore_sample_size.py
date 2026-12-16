r"""Exploration : sur des échantillons bruts, combien de données et combien de cases avant que le QCBM se détache ?

Données : ``examples/data/two_assets_daily_returns_10000.csv`` (générées, deux
facteurs de risque corrélés ; les 1 000 et 3 000 premières lignes sont des
sous-ensembles emboîtés), intervalles -7:7 et -3:3. Pour chaque nombre de
qubits (6 : 64 cases, 8 : 256 cases), chaque taille et chaque partage
entraînement / test (30 % mis de côté, graines 0 à 4) :

- QCBM : data_reuploading, 4 couches, KL, Adam, ``--max-iter`` itérations, graine = graine du partage ;
- références à budget égal (``classical_baselines(…, max_parameters=…)``, table exacte à part) ;
- hors budget, ce qu'un analyste utiliserait : histogramme brut, histogramme lissé (+1/2 par
  case), KDE gaussienne à noyau produit dont la largeur (facteur de la règle de Scott) est
  choisie par validation croisée en 5 plis sur la seule partie d'entraînement.

Mesures sur la partie de test : TVD, log-vraisemblance négative moyenne par échantillon
(infinie si un échantillon de test tombe sur une case de probabilité nulle) ; erreur
d'entraînement (TVD) pour séparer l'échec d'optimisation du surapprentissage.

Sorties : ``<out>/results.json`` et ``<out>/summary.md``. Durée : environ 10 minutes avec
6 processus à 200 itérations ; 1 000 itérations à 8 qubits : compter une demi-heure.

    .venv\Scripts\python -X utf8 scripts\explore_sample_size.py --workers 6
    .venv\Scripts\python -X utf8 scripts\explore_sample_size.py --qubits 8 --sizes 1000 3000 --max-iter 1000 --out data\exploration\sample-size\long
    .venv\Scripts\python -X utf8 scripts\explore_sample_size.py --qubits 8 --sizes 1000 3000 --starts 3 --out data\exploration\sample-size\starts3
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.special import ndtr

ROOT = Path(__file__).resolve().parents[1]
RANGES = [(-7.0, 7.0), (-3.0, 3.0)]
FACTORS = (0.25, 0.35, 0.5, 0.7, 1.0, 1.4, 2.0)
BUDGET = ("rbm", "mps", "autoregressive", "chow_liu", "independent")
MODELS = ("qcbm", "histogram", "histogram_smoothed", "kde", *BUDGET)


def kde_cells(train: np.ndarray, bits: int, h: np.ndarray) -> np.ndarray:
    """Masse de chaque case sous une KDE gaussienne à noyau produit, renormalisée sur le domaine (ordre de ``from_samples``)."""
    levels = 2**bits
    per_var = []
    for v, (lo, hi) in enumerate(RANGES):
        cdf = ndtr((np.linspace(lo, hi, levels + 1)[None, :] - train[:, v, None]) / h[v])
        per_var.append(np.diff(cdf, axis=1))
    joint = np.einsum("ni,nj->ij", per_var[0], per_var[1]) / len(train)
    i, j = np.meshgrid(np.arange(levels), np.arange(levels), indexing="ij")
    p = np.zeros(2 ** (2 * bits))
    p[(i | (j << bits)).ravel()] = joint.ravel()
    return p / p.sum()


def kde_fit(train: np.ndarray, bits: int, seed: int) -> tuple[np.ndarray, float]:
    from stochastiq import from_samples

    n = len(train)
    scott = train.std(axis=0, ddof=1) * n ** (-1 / 6)
    folds = np.array_split(np.random.default_rng(seed).permutation(n), 5)
    scores = []
    for f in FACTORS:
        ll = 0.0
        for k in range(5):
            fit = train[np.concatenate([folds[j] for j in range(5) if j != k])]
            counts = from_samples(train[folds[k]], 2 * bits, RANGES) * len(folds[k])
            ll += float((counts * np.log(kde_cells(fit, bits, f * scott) + 1e-300)).sum())
        scores.append(ll)
    best = FACTORS[int(np.argmax(scores))]
    return kde_cells(train, bits, best * scott), best


def job(task: tuple) -> dict:
    csv, qubits, n, seed, max_iter, starts = task
    from stochastiq import build_ansatz, classical_baselines, from_samples, split_samples, train_qcbm

    data = np.loadtxt(csv, delimiter=",", comments="#", skiprows=4)[:n]
    train, test = split_samples(data, 0.3, seed=seed)
    p_tr, p_te = from_samples(train, qubits, RANGES), from_samples(test, qubits, RANGES)
    ansatz = build_ansatz("data_reuploading", qubits, 4)
    # Plusieurs départs : on garde celui de plus petite KL sur l'entraînement (la partie de test n'est jamais regardée).
    # Le départ k utilise la graine seed + 100·k : le premier est celui d'un entraînement à un seul départ.
    runs = [train_qcbm(ansatz, p_tr, loss="kl", optimizer="adam", max_iter=max_iter, learning_rate=0.1, shots=None, seed=seed + 100 * k)
            for k in range(starts)]
    mask = p_tr > 0
    train_kl = [float((p_tr[mask] * np.log(p_tr[mask] / np.maximum(np.asarray(r["probabilities"])[mask], 1e-300))).sum()) for r in runs]
    res = runs[int(np.argmin(train_kl))]
    models = {"qcbm": np.asarray(res["probabilities"])}
    models.update({k: np.asarray(v["probabilities"]) for k, v in classical_baselines(p_tr, max_parameters=ansatz.num_parameters).items() if k in BUDGET})
    counts = p_tr * len(train)
    models["histogram"] = p_tr
    models["histogram_smoothed"] = (counts + 0.5) / (counts.sum() + 0.5 * len(counts))
    models["kde"], factor = kde_fit(train, qubits // 2, seed)
    test_counts = np.rint(p_te * len(test))
    out = {}
    for k, p in models.items():
        zero = p <= 1e-12
        hits = int(test_counts[zero].sum())
        out[k] = {"fit": float(0.5 * np.abs(p - p_tr).sum()), "test": float(0.5 * np.abs(p - p_te).sum()),
                  "nll": None if hits else float(-(test_counts * np.log(p)).sum() / len(test)), "test_in_zero_cells": hits}
    return {"qubits": qubits, "n": n, "seed": seed, "max_iter": max_iter, "starts": starts, "start_train_kl": train_kl, "n_params": ansatz.num_parameters, "kde_factor": factor,
            "occupied_train_cells": int((p_tr > 0).sum()), "models": out}


def summary(results: list[dict]) -> str:
    lines = ["# Taille d'échantillon et nombre de cases : QCBM contre références classiques", "",
             "Moyenne ± écart-type sur les partages ; TVD sur la partie de test ; NLL : log-vraisemblance négative moyenne par échantillon de test (∞ : un échantillon tombe sur une case à 0).", ""]
    for q in sorted({r["qubits"] for r in results}):
        for n in sorted({r["n"] for r in results if r["qubits"] == q}):
            rs = [r for r in results if r["qubits"] == q and r["n"] == n]
            lines += [f"## {q} qubits ({2**q} cases), {n:,} échantillons, {rs[0]['max_iter']} itérations, {rs[0].get('starts', 1)} départ(s)", "",
                      "| Modèle | TVD test | TVD entraînement | NLL |", "|---|---|---|---|"]
            for m in MODELS:
                test = [100 * r["models"][m]["test"] for r in rs]
                fit = [100 * r["models"][m]["fit"] for r in rs]
                nll = [r["models"][m]["nll"] for r in rs]
                nll_text = "∞" if any(v is None for v in nll) else f"{np.mean(nll):.4f}"
                lines.append(f"| {m} | {np.mean(test):.2f} ± {np.std(test, ddof=1):.2f} % | {np.mean(fit):.2f} % | {nll_text} |")
            best = min(BUDGET, key=lambda m: np.mean([r["models"][m]["test"] for r in rs]))
            wins = sum(r["models"]["qcbm"]["test"] < r["models"][best]["test"] for r in rs)
            finite = [min((r["models"][m]["nll"] for m in MODELS[1:] if r["models"][m]["nll"] is not None)) for r in rs]
            nll_wins = sum(r["models"]["qcbm"]["nll"] is not None and r["models"]["qcbm"]["nll"] < f for r, f in zip(rs, finite))
            lines += ["", f"QCBM devant {best} (meilleur à budget égal) en TVD : {wins} partages sur {len(rs)} ; "
                      f"devant tous les modèles classiques en NLL : {nll_wins} sur {len(rs)}.", ""]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--csv", default=str(ROOT / "examples" / "data" / "two_assets_daily_returns_10000.csv"))
    parser.add_argument("--qubits", type=int, nargs="+", default=[6, 8])
    parser.add_argument("--sizes", type=int, nargs="+", default=[1000, 3000, 10000])
    parser.add_argument("--splits", type=int, default=5)
    parser.add_argument("--max-iter", type=int, default=200)
    parser.add_argument("--starts", type=int, default=1, help="départs aléatoires du QCBM ; on garde le meilleur sur l'entraînement")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--out", default=str(ROOT / "data" / "exploration" / "sample-size"))
    args = parser.parse_args()
    tasks = sorted(((args.csv, q, n, s, args.max_iter, args.starts) for q in args.qubits for n in args.sizes for s in range(args.splits)), key=lambda t: -t[1])
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(job, tasks))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    (out / "summary.md").write_text(summary(results), encoding="utf-8")
    print(f"{len(results)} entraînements -> {out}")


if __name__ == "__main__":
    main()
