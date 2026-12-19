"""Analyse de la campagne « problèmes métier » de janvier 2027 (jeu ``applied``).

Entrées :

- ``data/campaign-2027-01/grid.csv`` : 55 problèmes métier × 126 configurations
  × 3 graines (``validate_recommender.py build --suite applied``) ;
- ``data/paper/grid_all.csv`` : la base de décembre 2026 (50 problèmes, 5 graines) ;
- ``data/campaign-2027-01/classical/per_problem.csv`` s'il existe
  (``compare_classical.py --suite applied``).

Trois tests du conseiller V0 (même réglage que la validation de décembre :
5 voisins, ordre « hybrid », ex aequo à 0,001 près), chacun comparé à la règle
fixe (meilleur rang moyen sur la base disponible) :

1. ``december_base`` : chaque problème métier n'a pour voisins que les
   50 problèmes de décembre. Question : la base de décembre suffit-elle
   pour des problèmes d'un genre nouveau ?
2. ``family_out`` : base de décembre + problèmes métier des **autres**
   familles. Question : agrandir la base aide-t-il une famille encore jamais vue ?
3. ``combined_loo`` : base complète moins le seul problème testé (les autres
   tailles de la même famille restent). Question : une fois la famille dans
   la base, la recommandation est-elle bonne ? On garde aussi les 50 problèmes
   de décembre pour vérifier que l'ajout ne les dégrade pas.

Sorties dans ``data/campaign-2027-01/analysis/`` : ``recommender_per_problem.csv``,
``families.csv``, ``summary.json`` et ``report.md`` (tableaux en français).

    .venv\\Scripts\\python -X utf8 scripts\\analyze_campaign.py
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CAMPAIGN = ROOT / "data" / "campaign-2027-01"
TOP_K = (3, 6)

LABELS = {
    "credit_defaults": "Défauts de crédit corrélés",
    "fat_tailed_returns": "Rendements à queues épaisses",
    "regime_returns": "Rendements calme / crise",
    "two_asset_returns": "Rendements joints de deux actifs",
    "insurance_aggregate_loss": "Charge annuelle de sinistres",
    "energy_load": "Charge électrique horaire",
    "demand_counts": "Demande journalière",
    "market_basket": "Paniers d'achat",
    "random_quantum_circuit": "Circuit quantique aléatoire",
    "quantum_ising_ground_state": "Ising quantique critique",
}


def loo(frame: pd.DataFrame, k: int, only: set[str] | None = None) -> pd.DataFrame:
    from stochastiq_api.ml.validation import leave_one_out

    return leave_one_out(frame, top_k=k, only=only)


def run_tests(old: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    out = []
    problems = new.drop_duplicates("problem")[["problem", "problem_family"]].itertuples(index=False)
    problems = list(problems)
    for k in TOP_K:
        combined = loo(pd.concat([old, new], ignore_index=True), k)
        combined["test"] = "combined_loo"
        combined["set"] = ["applied" if p in set(new["problem"]) else "december" for p in combined["problem"]]
        combined["k"] = k
        out.append(combined)
        for name, family in problems:
            target = new[new["problem"] == name]
            for test, extra in (
                ("december_base", new.iloc[0:0]),
                ("family_out", new[new["problem_family"] != family]),
            ):
                rec = loo(pd.concat([old, extra, target], ignore_index=True), k, only={name}).copy()
                rec["test"], rec["set"], rec["k"] = test, "applied", k
                out.append(rec)
        print(f"k = {k} : tests terminés", flush=True)
    return pd.concat(out, ignore_index=True)


def block(part: pd.DataFrame) -> dict:
    def mean(col):
        values = pd.to_numeric(part[col], errors="coerce").dropna()
        return round(float(values.mean()), 4) if len(values) else None

    return {
        "n_problems": int(len(part)),
        "top1": mean("top1_hit"),
        "topk": mean("topk_hit"),
        "regret_tvd": mean("regret_tvd"),
        "regret_tvd_topk": mean("regret_tvd_topk"),
        "rule_top1": mean("rule_top1"),
        "rule_topk": mean("rule_topk_hit"),
        "rule_regret_tvd": mean("rule_regret_tvd"),
        "rule_regret_tvd_topk": mean("rule_regret_tvd_topk"),
        "insufficient": mean("insufficient"),
        "random_top1": mean("random_top1"),
        "random_regret_tvd": mean("random_regret_tvd"),
    }


def pct(x):
    return "–" if x is None else f"{100 * x:.0f} %"


def num(x, digits=3):
    return "–" if x is None else f"{x:.{digits}f}"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--grid", default=str(CAMPAIGN / "grid.csv"))
    parser.add_argument("--base", default=str(ROOT / "data" / "paper" / "grid_all.csv"))
    parser.add_argument("--out", default=str(CAMPAIGN / "analysis"))
    args = parser.parse_args(argv)

    new = pd.read_csv(args.grid)
    old = pd.read_csv(args.base)
    new = new[new["tvd"].notna()]
    counts = new.groupby("problem").size()
    expected = int(counts.max())
    incomplete = counts[counts < expected]
    if len(incomplete):
        print(f"Attention : {len(incomplete)} problème(s) incomplet(s) (moins de {expected} lignes).")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    # 1. Durées et qualité atteinte, par nombre de qubits et par famille.
    by_qubits = new.groupby("n_qubits").agg(trainings=("tvd", "size"), median_seconds=("wall_time_s", "median"), total_hours=("wall_time_s", lambda s: s.sum() / 3600)).reset_index()
    means = new.groupby(["problem", "problem_family", "n_qubits", "ansatz", "layers", "loss", "optimizer"], as_index=False)["tvd"].mean()
    best = means.loc[means.groupby("problem")["tvd"].idxmin()]
    fam = best.groupby("problem_family").agg(problems=("problem", "size"), best_tvd_mean=("tvd", "mean"), best_tvd_8q=("tvd", lambda s: float(s[best.loc[s.index, "n_qubits"] == 8].mean()) if (best.loc[s.index, "n_qubits"] == 8).any() else None)).reset_index()
    fam["winning_ansatz"] = best.groupby("problem_family")["ansatz"].agg(lambda s: s.value_counts().index[0]).values
    fam["winning_setup"] = best.groupby("problem_family").apply(lambda g: g[["loss", "optimizer"]].astype(str).agg("/".join, axis=1).value_counts().index[0], include_groups=False).values

    classical_path = CAMPAIGN / "classical" / "per_problem.csv"
    classical = pd.read_csv(classical_path) if classical_path.exists() else None
    if classical is not None:
        oc = classical.groupby("family")["outcome"].value_counts().unstack(fill_value=0)
        for col in ("qcbm", "equivalent", "classical"):
            fam[f"vs_classical_{col}"] = fam["problem_family"].map(oc[col] if col in oc else {}).fillna(0).astype(int)
        os_ = classical.groupby("family")["outcome_simple"].value_counts().unstack(fill_value=0)
        fam["vs_simple_qcbm"] = fam["problem_family"].map(os_["qcbm"] if "qcbm" in os_ else {}).fillna(0).astype(int)
        winners = classical.groupby("family")["classical"].agg(lambda s: s.value_counts().index[0])
        fam["best_classical"] = fam["problem_family"].map(winners)
    fam.to_csv(out / "families.csv", index=False)

    # 2. Conseiller.
    records = run_tests(old, new)
    records.to_csv(out / "recommender_per_problem.csv", index=False)
    summary = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "grid_rows": int(len(new)),
               "problems": int(new["problem"].nunique()), "seeds": sorted(int(s) for s in new["seed"].unique()),
               "incomplete_problems": int(len(incomplete)), "by_qubits": by_qubits.to_dict(orient="records"), "tests": {}}
    for (test, set_, k), part in records.groupby(["test", "set", "k"]):
        summary["tests"][f"{test}|{set_}|k={k}"] = block(part)
    fam_tests = {}
    for (test, family), part in records[(records["k"] == TOP_K[0]) & (records["set"] == "applied")].groupby(["test", "family"]):
        fam_tests.setdefault(family, {})[test] = block(part)
    summary["by_family"] = fam_tests
    if classical is not None:
        summary["classical"] = {
            "strong": classical["outcome"].value_counts().to_dict(),
            "simple": classical["outcome_simple"].value_counts().to_dict(),
            "by_qubits": {int(n): g["outcome"].value_counts().to_dict() for n, g in classical.groupby("n_qubits")},
        }
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

    # 3. Rapport.
    t = summary["tests"]
    k3, k6 = TOP_K
    lines = ["# Campagne de janvier 2027 : tableaux générés", "",
             f"Généré le {summary['generated_at']} par `scripts/analyze_campaign.py`. Ne pas modifier à la main.", "",
             f"{summary['problems']} problèmes, {summary['grid_rows']} entraînements, graines {summary['seeds']}.", "",
             "## Durées", "", "| Qubits | Entraînements | Durée médiane (s) | Temps de calcul cumulé (h) |", "|---|---|---|---|"]
    for r in summary["by_qubits"]:
        lines.append(f"| {r['n_qubits']} | {r['trainings']} | {r['median_seconds']:.2f} | {r['total_hours']:.1f} |")
    lines += ["", "## Conseiller V0 sur les problèmes métier", "",
              f"Top-1 : la première proposition est la meilleure configuration (à 0,001 près). Top-{k3} / top-{k6} : la meilleure est parmi les {k3} ou {k6} premières. Regret : TVD de la première proposition moins la meilleure TVD.", "",
              f"| Base disponible | Top-1 V0 | Top-1 règle | Top-{k3} V0 | Top-{k6} V0 | Top-{k6} règle | Regret V0 | Regret règle | « Données insuffisantes » |", "|---|---|---|---|---|---|---|---|---|"]
    names = {"december_base": "Base de décembre seule", "family_out": "Décembre + autres familles métier", "combined_loo": "Base complète (famille connue)"}
    for test in ("december_base", "family_out", "combined_loo"):
        a, b = t.get(f"{test}|applied|k={k3}"), t.get(f"{test}|applied|k={k6}")
        if a and b:
            lines.append(f"| {names[test]} | {pct(a['top1'])} | {pct(a['rule_top1'])} | {pct(a['topk'])} | {pct(b['topk'])} | {pct(b['rule_topk'])} | {num(a['regret_tvd'])} | {num(a['rule_regret_tvd'])} | {pct(a['insufficient'])} |")
    a = t.get(f"combined_loo|applied|k={k3}")
    if a:
        lines += ["", f"Choix au hasard : top-1 {pct(a['random_top1'])}, regret moyen {num(a['random_regret_tvd'])}."]
    dec = t.get(f"combined_loo|december|k={k3}"), t.get(f"combined_loo|december|k={k6}")
    if all(dec):
        lines += ["", f"Les 50 problèmes de décembre, avec la base agrandie : top-1 {pct(dec[0]['top1'])} (règle {pct(dec[0]['rule_top1'])}), top-{k6} {pct(dec[1]['topk'])}, regret {num(dec[0]['regret_tvd'])}."]
    lines += ["", f"## Par famille (top-1, k = {k3})", "", "| Famille | Problèmes | Base de décembre | Décembre + autres familles | Famille connue | Meilleur ansatz le plus fréquent | Perte / optimiseur |", "|---|---|---|---|---|---|---|"]
    for _, r in fam.iterrows():
        f = fam_tests.get(r["problem_family"], {})
        cells = [pct(f.get(test, {}).get("top1")) for test in ("december_base", "family_out", "combined_loo")]
        lines.append(f"| {LABELS.get(r['problem_family'], r['problem_family'])} | {r['problems']} | {' | '.join(cells)} | {r['winning_ansatz']} | {r['winning_setup']} |")
    if classical is not None:
        lines += ["", "## QCBM contre modèles classiques à budget de paramètres égal", "",
                  "Règle des 10 % : le QCBM l'emporte si sa meilleure TVD est inférieure à 0,9 × la TVD de la meilleure référence classique d'au plus autant de paramètres.", "",
                  "| Famille | QCBM meilleur | Équivalents | Classique meilleur | QCBM meilleur que les références simples | Référence classique la plus souvent gagnante |", "|---|---|---|---|---|---|"]
        for _, r in fam.iterrows():
            lines.append(f"| {LABELS.get(r['problem_family'], r['problem_family'])} | {r['vs_classical_qcbm']} | {r['vs_classical_equivalent']} | {r['vs_classical_classical']} | {r['vs_simple_qcbm']} | {r['best_classical']} |")
        lines += ["", "| Qubits | QCBM meilleur | Équivalents | Classique meilleur |", "|---|---|---|---|"]
        for n, d in summary["classical"]["by_qubits"].items():
            lines.append(f"| {n} | {d.get('qcbm', 0)} | {d.get('equivalent', 0)} | {d.get('classical', 0)} |")
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Écrit : {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
