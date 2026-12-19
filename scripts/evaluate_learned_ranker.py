r"""L'IA (modèle appris) bat-elle la règle fixe avec plus de données ? Campagne de janvier 2027.

Même principe que V1 (prédire la qualité d'une configuration à partir des
descripteurs du problème et du circuit, ``HistGradientBoostingRegressor``),
mais entraîné directement sur les grilles complètes : 50 problèmes de décembre
et 55 problèmes métier de janvier, 126 configurations chacun.

Protocole, fixé avant de lire les résultats :

* Vérité terrain : TVD moyenne sur les graines 0, 1 et 2 ; une configuration
  est optimale si sa TVD est à 0,001 ou moins de la meilleure.
* Cible apprise : le regret normalisé dans le problème,
  (TVD - meilleure) / (pire - meilleure), pour comparer des problèmes d'échelles
  différentes.
* Famille laissée de côté : chaque famille est retirée de l'entraînement puis
  testée. L'IA et la règle fixe (ordre par rang moyen) apprennent sur
  exactement les mêmes problèmes.
* Effet des données : sur les familles de janvier, entraînement sur décembre
  seul, puis sur décembre + les autres familles de janvier.
* Modèle principal : gradient boosting ; contrôle : forêt aléatoire. Les deux
  sont publiés.
* Différence en premier choix : test de McNemar exact (paires discordantes).

    .venv\Scripts\python -X utf8 scripts\evaluate_learned_ranker.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import binomtest
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "campaign-2027-01" / "learned_ranker"
TIE = 1e-3
SEEDS = (0, 1, 2)
TOP_K = (1, 3, 6)
PROBLEM = ["n_qubits", "problem_entropy", "problem_mean_mi", "problem_max_mi", "problem_support", "problem_max_probability"]
CONFIG = ["ansatz", "layers", "loss", "optimizer"]
CIRCUIT = ["n1q_transpiled", "n2q_transpiled", "depth_transpiled"]
MODELS = {
    "gradient_boosting": lambda: HistGradientBoostingRegressor(random_state=0, categorical_features=[0, 2, 3]),
    "random_forest": lambda: RandomForestRegressor(n_estimators=300, min_samples_leaf=3, random_state=0, n_jobs=4),
}


def load() -> pd.DataFrame:
    parts = []
    for path, base in ((ROOT / "data" / "paper" / "grid_all.csv", "december"), (ROOT / "data" / "campaign-2027-01" / "grid.csv", "january")):
        g = pd.read_csv(path)
        g = g[g["seed"].isin(SEEDS) & g["tvd"].notna()]
        keys = ["problem", "problem_family", *PROBLEM, *CONFIG]
        agg = g.groupby(keys, as_index=False).agg(tvd=("tvd", "mean"), **{c: (c, "mean") for c in CIRCUIT})
        agg["base"] = base
        parts.append(agg)
    d = pd.concat(parts, ignore_index=True)
    d["config"] = d["ansatz"] + "|" + d["layers"].astype(str) + "|" + d["loss"] + "|" + d["optimizer"]
    span = d.groupby("problem")["tvd"].agg(["min", "max"])
    d = d.join(span, on="problem")
    d["target"] = (d["tvd"] - d["min"]) / (d["max"] - d["min"]).replace(0, np.nan)
    d["target"] = d["target"].fillna(0.0)
    return d


def features(rows: pd.DataFrame, codes: dict) -> np.ndarray:
    cols = [rows["ansatz"].map(codes["ansatz"]), rows["layers"], rows["loss"].map(codes["loss"]), rows["optimizer"].map(codes["optimizer"])]
    cols += [rows[c] for c in PROBLEM + CIRCUIT]
    return np.column_stack(cols).astype(float)


def score(test: pd.DataFrame, order_of) -> pd.DataFrame:
    rows = []
    for problem, p in test.groupby("problem"):
        tvd = p.set_index("config")["tvd"]
        best = tvd.min()
        order = order_of(problem, p)
        rec = {"problem": problem, "family": p["problem_family"].iloc[0], "n_qubits": int(p["n_qubits"].iloc[0])}
        for k in TOP_K:
            rec[f"top{k}"] = float(tvd[order[:k]].min() <= best + TIE)
        rec["regret"] = float(tvd[order[0]] - best)
        rows.append(rec)
    return pd.DataFrame(rows)


def evaluate(train: pd.DataFrame, test: pd.DataFrame, codes: dict) -> dict[str, pd.DataFrame]:
    rule_order = train.assign(rank=train.groupby("problem")["tvd"].rank()).groupby("config")["rank"].mean().sort_values().index.tolist()
    out = {"rule": score(test, lambda q, p: rule_order)}
    x, y = features(train, codes), train["target"].to_numpy()
    for name, make in MODELS.items():
        model = make().fit(x, y)

        def order_of(q, p, model=model):
            pred = model.predict(features(p, codes))
            return p["config"].to_numpy()[np.argsort(pred, kind="stable")].tolist()

        out[name] = score(test, order_of)
    return out


def summary(results: dict[str, pd.DataFrame]) -> dict:
    rule = results["rule"].set_index("problem")
    out = {"n_problems": len(rule)}
    for name, r in results.items():
        r = r.set_index("problem")
        entry = {f"top{k}": float(r[f"top{k}"].mean()) for k in TOP_K}
        entry["regret"] = float(r["regret"].mean())
        if name != "rule":
            wins = int(((r["top1"] == 1) & (rule["top1"] == 0)).sum())
            losses = int(((r["top1"] == 0) & (rule["top1"] == 1)).sum())
            entry["top1_wins_vs_rule"], entry["top1_losses_vs_rule"] = wins, losses
            entry["mcnemar_p"] = float(binomtest(wins, wins + losses, 0.5).pvalue) if wins + losses else 1.0
        out[name] = entry
    return out


def main() -> int:
    d = load()
    codes = {c: {v: i for i, v in enumerate(sorted(d[c].unique()))} for c in ("ansatz", "loss", "optimizer")}
    families = d.drop_duplicates("problem_family").set_index("problem_family")["base"]
    print(f"{d['problem'].nunique()} problèmes, {d['config'].nunique()} configurations, {len(d)} lignes (moyenne des graines {SEEDS}).")

    report = {}
    # 1. Famille laissée de côté, sur toute la base (17 familles).
    res = {}
    for fam in families.index:
        part = evaluate(d[d["problem_family"] != fam], d[d["problem_family"] == fam], codes)
        for name, r in part.items():
            res.setdefault(name, []).append(r.assign(base=families[fam]))
    res = {k: pd.concat(v, ignore_index=True) for k, v in res.items()}
    report["family_out_all"] = summary(res)
    report["family_out_january"] = summary({k: v[v["base"] == "january"] for k, v in res.items()})
    report["family_out_december"] = summary({k: v[v["base"] == "december"] for k, v in res.items()})
    for name, r in res.items():
        OUT.mkdir(parents=True, exist_ok=True)
        r.to_csv(OUT / f"per_problem_{name}.csv", index=False)

    # 2. Effet des données : familles de janvier, entraînées sur décembre seul.
    dec = d[d["base"] == "december"]
    res_small = {}
    for fam in families[families == "january"].index:
        part = evaluate(dec, d[d["problem_family"] == fam], codes)
        for name, r in part.items():
            res_small.setdefault(name, []).append(r)
    report["january_trained_on_december_only"] = summary({k: pd.concat(v, ignore_index=True) for k, v in res_small.items()})

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    labels = {
        "family_out_all": "Toutes familles, famille laissée de côté",
        "family_out_december": "  dont problèmes de décembre",
        "family_out_january": "  dont problèmes de janvier",
        "january_trained_on_december_only": "Janvier, entraîné sur décembre seul",
    }
    lines = ["| Test | Problèmes | Méthode | Top-1 | Top-3 | Top-6 | Regret top-1 | Top-1 gagnés / perdus vs règle | p (McNemar) |", "|---|---|---|---|---|---|---|---|---|"]
    for key, label in labels.items():
        s = report[key]
        for name in ("rule", *MODELS):
            e = s[name]
            duel = f"{e['top1_wins_vs_rule']} / {e['top1_losses_vs_rule']}" if name != "rule" else ""
            p = f"{e['mcnemar_p']:.2f}" if name != "rule" else ""
            lines.append(f"| {label} | {s['n_problems']} | {name} | {e['top1']:.0%} | {e['top3']:.0%} | {e['top6']:.0%} | {e['regret']:.4f} | {duel} | {p} |")
    table = "\n".join(lines)
    (OUT / "table.md").write_text(table + "\n", encoding="utf-8")
    print(table)
    return 0


if __name__ == "__main__":
    sys.exit(main())
