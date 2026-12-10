r"""Le modèle V1 (prédiction de TVD, KL/Adam) comme recommandeur, face à la règle fixe (décembre 2026).

Sous-espace KL/Adam de la grille de validation (7 ansatz × 1 à 3 couches) :
V1 classe les 21 configurations par TVD prédite, la règle par rang moyen sur
les autres problèmes. Les familles gaussienne, log-normale, Ising et
Bars-and-Stripes sont aussi dans la grille d'entraînement de V1 : le résultat
n'est sans biais que sur les 20 problèmes des familles jamais vues (mélanges,
bits indépendants, creuses aléatoires). Demande un modèle entraîné.

    .venv\Scripts\python -X utf8 scripts\evaluate_v1_recommender.py data\validation\grid.csv api\models
"""
import sys
import numpy as np, pandas as pd
from stochastiq_api.ml.predictor import load_bundle
from stochastiq_api.ml.service import prediction

grid = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else "data/validation/grid.csv")
bundle = load_bundle(sys.argv[2] if len(sys.argv) > 2 else "api/models")
TIE = 1e-3
sub = grid[(grid.loss == "kl") & (grid.optimizer == "adam")].copy()
sub["cfg"] = sub.ansatz + "|" + sub.layers.astype(str)
T = sub.pivot_table(index="problem", columns="cfg", values="tvd")
info = sub.groupby("problem").first()
SEEN = {"gaussian", "lognormal", "ising_boltzmann", "bars_and_stripes"}
best = T.min(1); REG = T.sub(best, axis=0); RANK = T.rank(1)
rows = []
for q in T.index:
    r = info.loc[q]; fam = r.problem_family
    feats = {"n_qubits": int(r.n_qubits), "entropy": r.problem_entropy, "support_fraction": r.problem_support,
             "max_probability": r.problem_max_probability, "mean_mutual_information": r.problem_mean_mi}
    pred = {}
    for c in T.columns:
        a, l = c.split("|")
        pred[c] = prediction(bundle, a, int(r.n_qubits), int(l), feats, fam if fam in SEEN else "csv")["final_tvd"]["value"]
    v1 = sorted(pred, key=pred.get)
    rule = RANK.drop(q).mean().sort_values().index.tolist()
    reg = REG.loc[q]
    rows.append({"problem": q, "seen": fam in SEEN, "n": int(r.n_qubits),
                 "v1_top1": reg[v1[0]] <= TIE, "rule_top1": reg[rule[0]] <= TIE,
                 "v1_top3": reg[v1[:3]].min() <= TIE, "rule_top3": reg[rule[:3]].min() <= TIE,
                 "v1_reg": reg[v1[0]], "rule_reg": reg[rule[0]],
                 "v1_pred_err": abs(pred[v1[0]] - T.loc[q, v1[0]])})
df = pd.DataFrame(rows)
for name, part in [("familles jamais vues (20)", df[~df.seen]), ("familles vues, biaisé (30)", df[df.seen]), ("tout (50)", df)]:
    print(f"{name:28s} V1 top1 {part.v1_top1.mean():.0%} top3 {part.v1_top3.mean():.0%} regret {part.v1_reg.mean():.4f} | "
          f"règle top1 {part.rule_top1.mean():.0%} top3 {part.rule_top3.mean():.0%} regret {part.rule_reg.mean():.4f} | erreur de prédiction V1 {part.v1_pred_err.mean():.4f}")
