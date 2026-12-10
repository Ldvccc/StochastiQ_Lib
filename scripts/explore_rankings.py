r"""Exploration des ordres de recommandation sur la grille exhaustive de validation (décembre 2026).

Compare, en leave-one-out sur les 50 problèmes de ``data/validation/grid.csv``,
sans aucun nouvel entraînement : la règle fixe (rang moyen global), des règles
par taille (rang, fréquence d'optimalité, regret brut ou normalisé), V0 (5 plus
proches voisins, TVD moyenne), des noyaux sur les descripteurs et des
rétrécissements vers la règle. Les paramètres (largeur de noyau, poids du
nombre de qubits, rétrécissement) sont choisis par leave-one-out imbriqué :
pour chaque problème tenu à l'écart, sur les 49 autres seulement.

Affiche top-1, top-3, top-6, regret moyen, médian et maximal, regret de la
meilleure des 3, la différence de regret appariée avec la règle (bootstrap,
IC 95 %) et le regret par nombre de qubits. Conclusion et chiffres :
docs/VALIDATION.md, section « Ordre des propositions ».

    .venv\Scripts\python -X utf8 scripts\explore_rankings.py
"""
import sys
import numpy as np
import pandas as pd

grid = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else "data/validation/grid.csv")
TIE = 1e-3
CONFIG = ["ansatz", "layers", "loss", "optimizer"]
DESC = ["n_qubits", "problem_entropy", "problem_mean_mi", "problem_max_mi", "problem_support", "problem_max_probability"]
grid["cfg"] = grid[CONFIG].astype(str).agg("|".join, axis=1)
Tdf = grid.pivot_table(index="problem", columns="cfg", values="tvd", aggfunc="mean").dropna(axis=1)
P = list(Tdf.index); C = np.array(Tdf.columns)
T = Tdf.to_numpy(); n_p, n_c = T.shape
Ddf = grid.groupby("problem")[DESC].first().loc[P].astype(float)
Ddf["problem_max_mi"] = Ddf["problem_max_mi"].fillna(Ddf["problem_mean_mi"])
X = Ddf.to_numpy(); NQ = X[:, 0]
best = T.min(1, keepdims=True)
REG = T - best
OPT = (REG <= TIE).astype(float)
NREG = REG / (np.median(T, 1, keepdims=True) - best)
RANK = np.argsort(np.argsort(T, 1), 1).astype(float)  # rang 0 = meilleur
fam = grid.groupby("problem")["problem_family"].first().loc[P].to_numpy()


def weights(train, q, mode, h=None, wq=1.0):
    if mode == "all":
        return np.ones(len(train))
    if mode == "same_n":
        return (NQ[train] == NQ[q]).astype(float)
    Xt = X[train]; s = Xt.std(0); s[s == 0] = 1
    w = np.ones(X.shape[1]); w[0] = wq
    d = np.sqrt((((Xt - X[q]) / s) ** 2 * w).sum(1))
    if mode == "kernel":
        return np.exp(-0.5 * (d / h) ** 2) + 1e-12
    if mode == "knn":
        k = int(h); idx = np.argsort(d)[:k]; out = np.zeros(len(train)); out[idx] = 1 / (d[idx] + 0.05); return out
    raise ValueError(mode)


def ranking(train, q, score, mode, h=None, wq=1.0, shrink=0.0):
    S = {"rank": RANK, "opt": -OPT, "tvd": T, "nreg": NREG, "reg": REG}[score][train]
    w = weights(train, q, mode, h, wq)
    local = (S * w[:, None]).sum(0) / w.sum()
    glob = S.mean(0)
    agg = (1 - shrink) * local + shrink * glob
    tieb = RANK[train].mean(0)
    return np.lexsort((tieb, agg))


def ev(q, order):
    r = REG[q, order]
    return np.array([r[0] <= TIE, r[:3].min() <= TIE, r[:6].min() <= TIE, r[0], r[:3].min()], float)


def loo(fn, subset=None):
    subset = list(range(n_p)) if subset is None else subset
    out = []
    for q in subset:
        tr = [p for p in subset if p != q]
        out.append(ev(q, fn(tr, q)))
    return np.array(out)


def tuned(make, params):
    chosen = []
    def fn(tr, q):
        scores = []
        for p in params:
            m = loo(make(p), tr)
            scores.append(m[:, 3].mean() - 0.01 * m[:, 0].mean())
        p = params[int(np.argmin(scores))]
        chosen.append(p)
        return make(p)(tr, q)
    fn.chosen = chosen
    return fn


S = {}
for score in ("rank", "opt", "nreg", "reg"):
    S[f"règle globale ({score})"] = lambda tr, q, s=score: ranking(tr, q, s, "all")
    S[f"règle par taille ({score})"] = lambda tr, q, s=score: ranking(tr, q, s, "same_n")
S["V0 (knn5, tvd)"] = lambda tr, q: ranking(tr, q, "tvd", "knn", 5)
HS = [0.3, 0.5, 1.0, 2.0, 1e6]
S["noyau rang (h imbriqué)"] = tuned(lambda h: (lambda tr, q: ranking(tr, q, "rank", "kernel", h)), HS)
S["noyau rang, poids qubits (h,wq imbr.)"] = tuned(lambda p: (lambda tr, q: ranking(tr, q, "rank", "kernel", p[0], p[1])),
                                                    [(h, w) for h in HS for w in (1.0, 4.0, 16.0)])
S["taille + rétrécissement (λ imbr.)"] = tuned(lambda l: (lambda tr, q: ranking(tr, q, "rank", "same_n", shrink=l)),
                                               [0.0, 0.25, 0.5, 0.75, 1.0])
S["taille nreg + rétréc. (λ imbr.)"] = tuned(lambda l: (lambda tr, q: ranking(tr, q, "nreg", "same_n", shrink=l)),
                                            [0.0, 0.25, 0.5, 0.75, 1.0])
S["noyau nreg, poids qubits (h,wq imbr.)"] = tuned(lambda p: (lambda tr, q: ranking(tr, q, "nreg", "kernel", p[0], p[1])),
                                                    [(h, w) for h in HS for w in (1.0, 4.0, 16.0)])
S["taille + rétréc. opt (λ imbr.)"] = tuned(lambda l: (lambda tr, q: ranking(tr, q, "opt", "same_n", shrink=l)),
                                            [0.0, 0.25, 0.5, 0.75, 1.0])

res = {}
for name, fn in S.items():
    m = loo(fn); res[name] = m
    ch = ""
    if hasattr(fn, "chosen"):
        ch = "  choix " + str(pd.Series([str(c) for c in fn.chosen]).value_counts().to_dict())
    print(f"{name:40s} top1 {m[:,0].mean():.0%} top3 {m[:,1].mean():.0%} top6 {m[:,2].mean():.0%} "
          f"regret {m[:,3].mean():.4f} med {np.median(m[:,3]):.4f} max {m[:,3].max():.4f} regret3 {m[:,4].mean():.4f}{ch}", flush=True)

# comparaison appariée avec la règle globale (rang)
base = res["règle globale (rank)"]
rng = np.random.default_rng(0)
print("\nComparaison appariée au regret de la règle globale (bootstrap 10 000, IC 95 %) :")
for name, m in res.items():
    d = m[:, 3] - base[:, 3]
    boots = [d[rng.integers(0, n_p, n_p)].mean() for _ in range(10000)]
    lo, hi = np.percentile(boots, [2.5, 97.5])
    print(f"  {name:40s} Δregret {d.mean():+.4f}  IC [{lo:+.4f}, {hi:+.4f}]  gagne {np.sum(d < -TIE)} / perd {np.sum(d > TIE)}")

# par taille
print("\nRegret moyen par nombre de qubits :")
for name in res:
    m = res[name]
    print(f"  {name:40s} " + "  ".join(f"{int(n)}q {m[NQ == n, 3].mean():.4f}" for n in sorted(set(NQ))))
