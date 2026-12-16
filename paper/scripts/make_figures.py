r"""Figures, tables and numbers of the paper, recomputed from the CSV files of the repository.

Run from the repository root (PowerShell):

    .venv\Scripts\python -X utf8 paper\scripts\make_figures.py

Inputs (all produced by the scripts of the repository, see paper/README.md):

- data/validation/grid.csv            exhaustive grid, seed 0
- data/paper/grid_seeds.csv           same grid, seeds 1-4 (used if present)
- data/paper/classical/               compare_classical.py on the 5-seed grid
- data/results_grid.csv               reference grid with the three noise profiles

Outputs: paper/figures/*.pdf and paper/numbers.tex (one \newcommand per number quoted in the text).
"""

import json
import math
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PAPER = ROOT / "paper"
FIG = PAPER / "figures"

AMBER, BLUE, GREEN, PURPLE, GRAY = "#D97706", "#2563EB", "#059669", "#7C3AED", "#78716C"
INK, INK2, RULE = "#1C1917", "#57534E", "#E7E5E4"

CONFIG = ["ansatz", "layers", "loss", "optimizer"]
ANSATZ_LABEL = {
    "basic_entangler": "basic entangler",
    "strongly_entangling": "strongly entangling",
    "hardware_efficient": "hardware efficient",
    "rotation_only": "rotation only",
    "all_to_all": "all-to-all",
    "brick_wall": "brick wall",
    "data_reuploading": "ring Euler",
}
FAMILY_LABEL = {
    "gaussian": "Gaussian",
    "gaussian_mixture": "Gaussian mixture",
    "lognormal": "log-normal",
    "ising_boltzmann": "Ising (Boltzmann)",
    "independent_bits": "independent bits",
    "sparse_random": "sparse Dirichlet",
    "bars_and_stripes": "Bars-and-Stripes",
}
NAME_LABEL = {
    "gaussienne centrée": "centred Gaussian",
    "gaussienne étroite décentrée": "narrow off-centre Gaussian",
    "gaussienne large": "wide Gaussian",
    "mélange à 2 composantes": "2-component mixture",
    "mélange à 3 composantes": "3-component mixture",
    "mélange asymétrique": "asymmetric mixture",
    "log-normale": "log-normal, $\\sigma=0.5$",
    "log-normale très asymétrique": "log-normal, $\\sigma=1$",
    "Ising faiblement corrélé": "Ising, $\\beta=0.5$",
    "Ising fortement corrélé": "Ising, $\\beta=2$",
    "bits indépendants": "independent bits",
    "distribution creuse aléatoire": "sparse Dirichlet",
    "Bars-and-Stripes": "Bars-and-Stripes",
}
BASELINE_LABEL = {
    "independent": "independent",
    "chow_liu": "Chow-Liu tree",
    "autoregressive": "autoregressive",
    "mps": "MPS",
    "rbm": "RBM",
    "exact_table": "table",
}
TIE = 1e-3
RELATIVE = 0.1


def english(name: str) -> str:
    base, _, rest = name.partition(" (")
    return f"{NAME_LABEL.get(base, base)} ({rest}"


def inline(name: str) -> str:
    """Problem name for running text, without nested parentheses: "3-component mixture on 5 qubits"."""
    base, _, rest = name.partition(" (")
    return f"{NAME_LABEL.get(base, base)} on {rest.rstrip(')')}"


def style():
    import matplotlib as mpl

    mpl.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["DejaVu Sans"],
            "font.size": 7.5,
            "axes.titlesize": 8,
            "axes.labelsize": 7.5,
            "axes.edgecolor": INK2,
            "axes.labelcolor": INK,
            "axes.linewidth": 0.6,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.color": RULE,
            "grid.linewidth": 0.5,
            "xtick.color": INK2,
            "ytick.color": INK2,
            "xtick.labelcolor": INK,
            "ytick.labelcolor": INK,
            "xtick.major.width": 0.6,
            "ytick.major.width": 0.6,
            "legend.frameon": False,
            "legend.fontsize": 7,
            "text.color": INK,
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.02,
            "pdf.fonttype": 42,
            "mathtext.fontset": "dejavusans",
        }
    )


# --------------------------------------------------------------------------- data

def load_grid() -> pd.DataFrame:
    frames = [pd.read_csv(ROOT / "data/validation/grid.csv")]
    extra = ROOT / "data/paper/grid_seeds.csv"
    if extra.exists():
        frames.append(pd.read_csv(extra))
    grid = pd.concat(frames, ignore_index=True)
    grid = grid[grid["tvd"].notna()]
    grid = grid.drop_duplicates(["problem", *CONFIG, "seed"])
    # Keep only seeds that are complete (every problem x configuration), so that means are balanced.
    full = grid.groupby("seed").size()
    keep = full[full == full.max()].index
    return grid[grid["seed"].isin(keep)].copy()


def parameter_counts(grid: pd.DataFrame) -> pd.Series:
    from stochastiq_api.runner import make_circuit

    sizes = {}
    for a, n, l in grid[["ansatz", "n_qubits", "layers"]].drop_duplicates().itertuples(index=False):
        sizes[(a, int(n), int(l))] = make_circuit(a, int(n), int(l)).num_parameters
    return pd.Series([sizes[(a, int(n), int(l))] for a, n, l in grid[["ansatz", "n_qubits", "layers"]].itertuples(index=False)], index=grid.index)


def truth(grid: pd.DataFrame) -> pd.DataFrame:
    """Seed-averaged TVD of every (problem, configuration)."""
    t = (
        grid.groupby(["problem", "problem_family", "n_qubits", *CONFIG], as_index=False)
        .agg(tvd=("tvd", "mean"), tvd_sd=("tvd", "std"), n_params=("n_params", "first"), n_seeds=("tvd", "size"))
    )
    t["rank"] = t.groupby("problem")["tvd"].rank(method="min")
    t["nrank"] = (t["rank"] - 1) / (t.groupby("problem")["tvd"].transform("size") - 1)
    return t


# --------------------------------------------------------------------------- analyses

def factor_effects(t: pd.DataFrame) -> dict:
    """Mean normalised rank per level of each design factor, with a bootstrap CI over problems."""
    rng = np.random.default_rng(0)
    problems = t["problem"].unique()
    out = {}
    for factor in CONFIG:
        per_problem = t.groupby(["problem", factor])["nrank"].mean().unstack(factor)
        levels = per_problem.mean().sort_values().index.tolist()
        boot = np.array([per_problem.loc[rng.choice(problems, len(problems))].mean().values for _ in range(2000)])
        lo = pd.Series(np.percentile(boot, 2.5, axis=0), index=per_problem.columns)
        hi = pd.Series(np.percentile(boot, 97.5, axis=0), index=per_problem.columns)
        out[factor] = [(lvl, per_problem[lvl].mean(), lo[lvl], hi[lvl]) for lvl in levels]
    return out


def best_share(t: pd.DataFrame, factor: str) -> pd.Series:
    """Share of problems whose best configuration (seed mean) has each level of ``factor``."""
    best = t.loc[t.groupby("problem")["tvd"].idxmin()]
    return best[factor].value_counts(normalize=True)


def seed_analysis(grid: pd.DataFrame, t: pd.DataFrame) -> dict:
    from scipy.stats import spearmanr

    seeds = sorted(grid["seed"].unique())
    res = {"seeds": seeds}
    if len(seeds) < 2:
        return res
    wide = grid.pivot_table(index=["problem", *CONFIG], columns="seed", values="tvd")
    rhos, same_best = [], []
    for problem, part in wide.groupby(level="problem"):
        for a, b in combinations(seeds, 2):
            rhos.append({"problem": problem, "rho": spearmanr(part[a], part[b]).statistic})
        mean = part.mean(axis=1)
        best_tvd = mean.min()
        for s in seeds:
            pick = part[s].idxmin()
            same_best.append({"problem": problem, "seed": s, "regret": mean.loc[pick] - best_tvd, "hit": mean.loc[pick] <= best_tvd + TIE})
    res["rho"] = pd.DataFrame(rhos)
    res["single_seed"] = pd.DataFrame(same_best)
    sd = t.copy()
    sd["cv"] = sd["tvd_sd"] / sd["tvd"].clip(lower=1e-12)
    res["cv"] = sd
    return res


def random_topk(n_configs: int, n_optimal: int, k: int) -> float:
    return 1 - math.comb(n_configs - n_optimal, k) / math.comb(n_configs, k)


def recommender(grid: pd.DataFrame, ks=range(1, 11)) -> dict:
    from stochastiq_api.ml.validation import leave_one_out

    sizes = grid.drop_duplicates(["ansatz", "n_qubits", "layers"]).set_index(["ansatz", "n_qubits", "layers"])["n_params"]

    def circuits_of(config: tuple, n_qubits: int) -> int:
        ansatz, layers, _, optimizer = config
        return training_circuits(optimizer, int(sizes.loc[(ansatz, n_qubits, int(layers))]))

    frame = grid.drop(columns=["n_params"]).copy()
    curve, by_size, records = [], [], None
    for k in ks:
        rec = leave_one_out(frame, top_k=k, circuits_of=circuits_of)
        rnd = np.mean([random_topk(int(r.n_configs), int(r.n_optimal), k) for r in rec.itertuples()])
        curve.append({"k": k, "engine": rec["topk_hit"].mean(), "rule": rec["rule_topk_hit"].mean(), "random": rnd,
                      "engine_regret": rec["regret_tvd_topk"].mean(), "rule_regret": rec["rule_regret_tvd_topk"].mean(),
                      "circuits_avoided": rec["circuits_avoided_fraction"].mean(), "trainings_avoided": rec["avoided_fraction"].mean()})
        for n, part in rec.groupby("n_qubits"):
            by_size.append({"k": k, "n_qubits": n, "engine": part["topk_hit"].mean()})
        if k == 1:
            records = rec
    return {"curve": pd.DataFrame(curve), "by_size": pd.DataFrame(by_size), "records": records}


def training_circuits(optimizer: str, n_params: int, iterations: int = 200) -> int:
    per = {"adam": 2 * n_params + 1, "spsa": 3, "cobyla": 1}[optimizer]
    return per * iterations


# --------------------------------------------------------------------------- figures

def fig_factors(effects: dict, path: Path):
    import matplotlib.pyplot as plt

    titles = {"ansatz": "Ansatz", "layers": "Layers", "loss": "Loss", "optimizer": "Optimiser"}
    fmt = {"ansatz": lambda v: ANSATZ_LABEL[v], "layers": lambda v: f"{v} layer{'s' if int(v) > 1 else ''}",
           "loss": lambda v: {"kl": "KL", "mmd": "MMD"}[v], "optimizer": lambda v: {"adam": "Adam", "spsa": "SPSA", "cobyla": "COBYLA"}[v]}
    fig, axes = plt.subplots(1, 4, figsize=(6.6, 1.9), gridspec_kw={"width_ratios": [1.5, 1, 1, 1], "wspace": 0.9})
    for ax, factor in zip(axes, CONFIG):
        rows = effects[factor]
        y = np.arange(len(rows))[::-1]
        for yi, (lvl, m, lo, hi) in zip(y, rows):
            ax.plot([lo, hi], [yi, yi], color=AMBER, lw=1.6, solid_capstyle="round", alpha=0.45)
            ax.plot(m, yi, "o", color=AMBER, ms=4.5, mec="white", mew=0.8)
        ax.set_yticks(y, [fmt[factor](r[0]) for r in rows])
        ax.set_xlim(0, 1)
        ax.set_xticks([0, 0.5, 1])
        ax.axvline(0.5, color=GRAY, lw=0.6, ls=(0, (2, 2)))
        ax.set_title(titles[factor], loc="left", fontweight="bold")
        ax.grid(axis="y", visible=False)
        ax.set_ylim(-0.6, len(rows) - 0.4)
    axes[0].set_xlabel("mean normalised rank (0 = best)")
    fig.savefig(path)
    plt.close(fig)


def fig_seeds(seed: dict, path: Path):
    import matplotlib.pyplot as plt

    fig, (a, b) = plt.subplots(1, 2, figsize=(6.6, 2.2), gridspec_kw={"wspace": 0.35})
    cv = seed["cv"]
    colors = {"adam": AMBER, "cobyla": BLUE, "spsa": GREEN}
    names = {"adam": "Adam", "cobyla": "COBYLA", "spsa": "SPSA"}
    for opt in ("adam", "cobyla", "spsa"):
        part = cv[cv["optimizer"] == opt]
        a.scatter(part["tvd"].clip(lower=1e-7), part["tvd_sd"].clip(lower=1e-8), s=3, color=colors[opt], alpha=0.35, lw=0, label=names[opt], rasterized=True)
    a.set_xscale("log")
    a.set_yscale("log")
    lims = [1e-7, 1.2]
    a.plot(lims, lims, color=GRAY, lw=0.6, ls=(0, (2, 2)))
    a.text(2e-6, 4e-6, "sd = mean", color=INK2, fontsize=6.5, rotation=33)
    a.set_xlim(*lims)
    a.set_ylim(1e-8, 1.2)
    a.set_xlabel("mean TVD over seeds")
    a.set_ylabel("standard deviation over seeds")
    a.set_title("(a) Seed-to-seed spread per configuration", loc="left", fontweight="bold")
    leg = a.legend(loc="upper left", markerscale=3, handletextpad=0.2)
    for h in leg.legend_handles:
        h.set_alpha(1)

    rho = seed["rho"].copy()
    rho["n"] = rho["problem"].str.extract(r"\((\d) qubits\)").astype(int)
    per = rho.groupby(["problem", "n"], as_index=False)["rho"].mean()
    rng = np.random.default_rng(1)
    for n in sorted(per["n"].unique()):
        vals = per.loc[per["n"] == n, "rho"].values
        b.scatter(n + rng.uniform(-0.12, 0.12, len(vals)), vals, s=10, color=AMBER, lw=0.5, ec="white", zorder=3)
        b.plot([n - 0.25, n + 0.25], [np.median(vals)] * 2, color=INK, lw=1.2, zorder=4)
    b.set_xticks(sorted(per["n"].unique()))
    b.set_xlabel("qubits")
    b.set_ylabel("Spearman $\\rho$ between seeds")
    b.set_ylim(min(0.5, per["rho"].min() - 0.05), 1.0)
    b.set_title("(b) Agreement of the 126-configuration ranking", loc="left", fontweight="bold")
    b.grid(axis="x", visible=False)
    fig.savefig(path)
    plt.close(fig)


def fig_classical(per_problem: pd.DataFrame, t: pd.DataFrame, budgets: pd.DataFrame, example: str, path: Path):
    import matplotlib.pyplot as plt

    fig, (a, b) = plt.subplots(1, 2, figsize=(6.6, 2.5), gridspec_kw={"wspace": 0.32, "width_ratios": [1, 1.15]})
    # (a) best QCBM vs best classical model at the same parameter budget, one point per problem.
    floor, zero_x = 1e-7, 1.5e-8
    below = per_problem["qcbm_parameters"] < per_problem["table_parameters"]
    for mask, color, label in ((~below, GRAY, "QCBM budget $\\geq 2^n-1$"), (below, AMBER, "QCBM budget $< 2^n-1$")):
        part = per_problem[mask]
        x = part["classical_tvd"].where(part["classical_tvd"] > 1e-9, zero_x).clip(lower=zero_x)
        jitter = np.exp(np.random.default_rng(2).uniform(-0.25, 0.25, len(part))) * (x == zero_x) + (x != zero_x)
        a.scatter(x * jitter, part["qcbm_tvd"].clip(lower=floor), s=14, color=color, ec="white", lw=0.5, label=label, zorder=3)
    lims = [4e-8, 1]
    a.plot(lims, lims, color=INK2, lw=0.6)
    a.set_xscale("log")
    a.set_yscale("log")
    a.set_xlim(8e-9, 1)
    a.set_ylim(1e-7, 1)
    a.axvspan(4e-8, 6e-8, color="white", zorder=2)
    a.set_xticks([zero_x, 1e-6, 1e-4, 1e-2, 1], ["0", "$10^{-6}$", "$10^{-4}$", "$10^{-2}$", "$1$"])
    a.minorticks_off()
    a.set_xlabel("best classical model, same budget (TVD)")
    a.set_ylabel("best QCBM of 126 (TVD)")
    a.text(2e-7, 0.25, "above the diagonal:\nclassical better", color=INK2, fontsize=6.3, va="top")
    a.text(zero_x * 1.6, 1.3e-7, "exact table", color=INK2, fontsize=6, ha="left", va="bottom")
    a.legend(loc="lower right", handletextpad=0.1, borderaxespad=0.1, fontsize=6.5)
    a.set_title("(a) One point per problem", loc="left", fontweight="bold")

    # (b) one problem: TVD against number of parameters.
    q = t[t["problem"] == example]
    b.scatter(q["n_params"], q["tvd"].clip(lower=floor), s=7, color=AMBER, alpha=0.55, lw=0, label="QCBM configurations (seed mean)")
    bud = budgets[budgets["problem"] == example]
    best = bud.groupby("budget")["tvd"].min().clip(lower=floor)
    b.step(best.index, best.values, where="post", color=BLUE, lw=1.4, label="best classical model within budget")
    simple = bud[bud["baseline"].isin(["independent", "chow_liu"])].groupby("budget")["tvd"].min()
    b.step(simple.index, simple.values, where="post", color=GRAY, lw=1.0, ls=(0, (3, 2)), label="independent / Chow-Liu only")
    n = int(q["n_qubits"].iloc[0])
    b.axvline(2**n - 1, color=INK2, lw=0.6, ls=(0, (1, 2)))
    b.text(2**n - 1, 1.5, " $2^n-1$", color=INK2, fontsize=6.5, va="top")
    b.set_yscale("log")
    b.set_ylim(min(q["tvd"].min(), best.min()) / 4, 2)
    b.set_xlabel("number of trainable parameters")
    b.set_ylabel("TVD")
    b.legend(loc="lower left", fontsize=6.3, handlelength=1.6, borderaxespad=0.1)
    b.set_title(f"(b) {english(example).replace('$', '').replace('\\sigma', 'σ').replace('\\beta', 'β')}", loc="left", fontweight="bold")
    fig.savefig(path)
    plt.close(fig)


def fig_noise(noise: pd.DataFrame, path: Path):
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(3.3, 2.3))
    profiles = [(5e-4, GREEN, "low ($p_2=5\\cdot10^{-4}$)"), (5e-3, BLUE, "medium ($p_2=5\\cdot10^{-3}$)"), (2e-2, AMBER, "high ($p_2=2\\cdot10^{-2}$)")]
    edges = np.array([1, 2, 4, 8, 16, 32, 64, 128, 512])
    rng = np.random.default_rng(0)
    for p2, color, label in profiles:
        part = noise[np.isclose(noise["noise_p2"], p2) & (noise["q_n2"] > 0)]
        ax.scatter(part["q_n2"] * np.exp(rng.uniform(-0.08, 0.08, len(part))), part["q_degradation"].clip(lower=1e-6), s=2.5, color=color, alpha=0.22, lw=0, rasterized=True)
        bins = pd.cut(part["q_n2"], edges, right=False)
        g = part.groupby(bins, observed=True)["q_degradation"]
        centers = [math.sqrt(iv.left * iv.right) for iv in g.median().index]
        ax.plot(centers, g.median().clip(lower=1e-6).values, "-o", color=color, ms=3, lw=1.6, mec="white", mew=0.6, label=label)
    ax.set_yscale("log")
    ax.set_xscale("log")
    ax.set_xlabel("CNOT count after routing on a line")
    ax.set_ylabel("TVD(noisy) $-$ TVD(exact)")
    ax.set_ylim(1e-6, 1)
    ax.legend(loc="lower right", fontsize=6.3, title="noise profile (binned median)", title_fontsize=6.5)
    fig.savefig(path)
    plt.close(fig)


def fig_recommender(rec: dict, path: Path):
    import matplotlib.pyplot as plt

    c = rec["curve"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.6, 2.2), gridspec_kw={"wspace": 0.3})
    a.plot(c["k"], c["engine"], "-o", color=AMBER, ms=3.5, lw=1.6, label="shortlist (hybrid ranking)")
    a.plot(c["k"], c["rule"], "-s", color=BLUE, ms=3, lw=1.2, label="fixed rule (mean-rank order)")
    a.plot(c["k"], c["random"], "--", color=GRAY, lw=1.0, label="random (expectation)")
    a.set_ylim(0, 1.02)
    a.set_xticks(c["k"])
    a.set_xlabel("shortlist size $k$ (trainings out of 126)")
    a.set_ylabel("share of problems whose\noptimum is in the shortlist")
    a.legend(loc="center right", fontsize=6.3)
    a.set_title("(a) Leave-one-problem-out, 50 problems", loc="left", fontweight="bold")
    s = rec["by_size"]
    colors = {3: GREEN, 4: BLUE, 5: PURPLE, 6: AMBER}
    for n, part in s.groupby("n_qubits"):
        b.plot(part["k"], part["engine"], "-o", color=colors[int(n)], ms=3, lw=1.3, label=f"{n} qubits")
    b.set_ylim(0, 1.02)
    b.set_xticks(c["k"])
    b.set_xlabel("shortlist size $k$")
    b.legend(loc="lower right", fontsize=6.3, ncol=2)
    b.set_title("(b) Shortlist hit rate by problem size", loc="left", fontweight="bold")
    fig.savefig(path)
    plt.close(fig)


# --------------------------------------------------------------------------- numbers

WORDS = {1: "One", 2: "Two", 3: "Three"}


def level_key(prefix: str, factor: str, lvl) -> str:
    word = WORDS[int(lvl)] if factor == "layers" else str(lvl).replace("_", " ").title().replace(" ", "")
    return "".join(ch for ch in f"{prefix}{factor.capitalize()}{word}" if ch.isalpha())


def macro(name: str, value) -> str:
    return f"\\newcommand{{\\{name}}}{{{value}}}"


def pct(x: float) -> str:
    return f"{100 * x:.0f}\\%"


def sci(x: float, digits: int = 1) -> str:
    if x == 0:
        return "0"
    e = int(math.floor(math.log10(abs(x))))
    m = x / 10**e
    if f"{m:.{digits}f}" == "10." + "0" * digits:
        m, e = 1.0, e + 1
    if abs(m - 1) < 1e-9:
        return f"10^{{{e}}}"
    return f"{m:.{digits}f}\\times10^{{{e}}}"


def main() -> int:
    style()
    FIG.mkdir(parents=True, exist_ok=True)
    grid = load_grid()
    grid["n_params"] = parameter_counts(grid)
    t = truth(grid)
    seeds = sorted(int(s) for s in grid["seed"].unique())
    n_problems = t["problem"].nunique()
    n_configs = t.groupby("problem").size().median()
    print(f"{len(grid)} rows, seeds {seeds}, {n_problems} problems, {n_configs:.0f} configurations")

    lines = ["% Generated by paper/scripts/make_figures.py: do not edit by hand.", "\\providecommand{\\num}[1]{#1}"]
    m = lambda name, value: lines.append(macro(name, value))
    m("NRows", f"{len(grid):,}".replace(",", "{,}"))
    m("NSeeds", len(seeds))
    m("SeedMax", max(seeds))
    m("NTrainings", f"{len(grid):,}".replace(",", "{,}"))
    m("NProblems", n_problems)
    m("NConfigs", int(n_configs))
    wt = grid["wall_time_s"]
    m("MedianWall", f"{wt.median():.1f}")
    m("NinetyWall", f"{wt.quantile(0.9):.1f}")

    # ---- landscape
    best = t.loc[t.groupby("problem")["tvd"].idxmin()]
    med = t.groupby("problem")["tvd"].median()
    m("BestBelowTie", int((best["tvd"] <= TIE).sum()))
    m("BestBelowPercent", int((best["tvd"] <= 1e-2).sum()))
    m("MedianOfMedians", f"{med.median():.2f}")
    m("NOptimalMedian", f"{t.groupby('problem').apply(lambda p: (p['tvd'] <= p['tvd'].min() + TIE).sum(), include_groups=False).median():.0f}")
    worst_best = best.sort_values("tvd").iloc[-1]
    m("WorstBestTVD", f"{worst_best['tvd']:.3f}")
    m("WorstBestProblem", english(worst_best["problem"]))
    for n in (3, 4, 5, 6):
        part = best[best["n_qubits"] == n]
        m(f"BestMedianQ{'ABCDEFG'[n]}", f"${sci(part['tvd'].median())}$")

    effects = factor_effects(t)
    fig_factors(effects, FIG / "factors.pdf")
    for factor in CONFIG:
        for lvl, mean, lo, hi in effects[factor]:
            m(level_key("Rank", factor, lvl), f"{mean:.2f}")
    for factor in ("optimizer", "loss", "layers", "ansatz"):
        share = best_share(t, factor)
        for lvl, s in share.items():
            m(level_key("Best", factor, lvl), pct(s))
    desc = grid.drop_duplicates("problem").set_index("problem")[["problem_max_probability", "problem_support"]]
    bl = best.set_index("problem").join(desc)
    for loss, part in bl.groupby("loss"):
        m(f"MaxProb{loss.capitalize()}Best", f"{part['problem_max_probability'].mean():.2f}")
        m(f"FullSupport{loss.capitalize()}Best", f"{int((part['problem_support'] >= 1).sum())}")
        m(f"N{loss.capitalize()}Best", len(part))
    m("LibraryVersion", str(grid["library_version"].iloc[0]))
    by_opt = t.groupby("optimizer")["tvd"].median()
    for opt, v in by_opt.items():
        m(f"MedianTVD{opt.capitalize()}", f"{v:.3f}")

    # ---- seeds
    seed = seed_analysis(grid, t)
    if len(seeds) > 1:
        fig_seeds(seed, FIG / "seeds.pdf")
        rho = seed["rho"]
        m("RhoMedian", f"{rho['rho'].median():.2f}")
        m("RhoMin", f"{rho.groupby('problem')['rho'].mean().min():.2f}")
        ss = seed["single_seed"]
        m("SingleSeedHit", pct(ss["hit"].mean()))
        m("SingleSeedRegret", f"${sci(ss['regret'].mean())}$")
        m("SingleSeedRegretMax", f"{ss['regret'].max():.3f}")
        cv = seed["cv"]
        for opt in ("adam", "spsa", "cobyla"):
            part = cv[cv["optimizer"] == opt]
            m(f"SdMedian{opt.capitalize()}", f"${sci(part['tvd_sd'].median())}$")
            m(f"CvMedian{opt.capitalize()}", pct(part["cv"].median()))

    # ---- classical comparison
    cdir = ROOT / "data/paper/classical"
    if not (cdir / "summary.json").exists():
        cdir = ROOT / "data/validation/classical"
        print("warning: data/paper/classical missing, using the seed-0 comparison")
    summary = json.loads((cdir / "summary.json").read_text(encoding="utf-8"))
    per_problem = pd.read_csv(cdir / "per_problem.csv")
    budgets = pd.read_csv(cdir / "per_budget.csv")
    s, f = summary["best_qcbm_vs_simple"], summary["best_qcbm_vs_strong"]
    m("SimpleQ", s["qcbm"]); m("SimpleE", s["equivalent"]); m("SimpleC", s["classical"])
    m("StrongQ", f["qcbm"]); m("StrongE", f["equivalent"]); m("StrongC", f["classical"])
    bt = summary["best_qcbm_vs_strong_below_table"]
    m("BelowN", bt["n_problems"]); m("BelowQ", bt["qcbm"]); m("BelowE", bt["equivalent"]); m("BelowC", bt["classical"])
    m("AtLeastTable", summary["best_qcbm_parameters_at_least_table"])
    allc = summary["all_configurations_vs_strong"]
    m("AllQ", f"{allc['qcbm']:,}".replace(",", "{,}")); m("AllE", f"{allc['equivalent']:,}".replace(",", "{,}")); m("AllC", f"{allc['classical']:,}".replace(",", "{,}"))
    m("AllQPct", f"{100 * allc['qcbm'] / sum(allc.values()):.1f}\\%")
    win = summary["winning_classical"]
    for k, v in win.items():
        m("Win" + "".join(ch for ch in k.title() if ch.isalpha()), v)
    wins = per_problem[per_problem["outcome"] == "qcbm"]
    m("QWinProblems", ", ".join(inline(p) for p in wins["problem"]) or "none")
    ties = per_problem[per_problem["outcome"] == "equivalent"]
    m("TieProblems", ", ".join(inline(p) for p in ties["problem"]) or "none")
    simple_ties = per_problem[per_problem["outcome_simple"] == "equivalent"]
    m("SimpleTieProblems", ", ".join(inline(p) for p in simple_ties["problem"]) or "none")
    losses = per_problem[per_problem["outcome_simple"] == "classical"]
    m("SimpleLossProblems", ", ".join(inline(p) for p in losses["problem"]) or "none")
    below = per_problem[per_problem["qcbm_parameters"] < per_problem["table_parameters"]]
    ratio = (below["qcbm_tvd"] / below["classical_tvd"].clip(lower=1e-12))
    m("BelowRatioMedian", f"{ratio.median():.0f}")
    by_q = summary["by_qubits"]
    for n, v in by_q.items():
        L = "ABCDEFG"[int(n)]
        m(f"ByQN{L}", v["n_problems"]); m(f"ByQQ{L}", v["qcbm"]); m(f"ByQE{L}", v["equivalent"]); m(f"ByQC{L}", v["classical"])
        m(f"ByQSimpleQ{L}", v["simple"]["qcbm"]); m(f"ByQSimpleC{L}", v["simple"]["classical"])
    # Example problem for panel (b): a 6-qubit problem where the best QCBM stays below the table budget.
    cand = per_problem[(per_problem["n_qubits"] == 6) & (per_problem["qcbm_parameters"] < per_problem["table_parameters"])]
    example = "mélange asymétrique (6 qubits)" if "mélange asymétrique (6 qubits)" in set(cand["problem"]) else cand.iloc[0]["problem"]
    m("ExampleProblem", english(example))
    fig_classical(per_problem, t, budgets, example, FIG / "classical.pdf")
    # Table of per-family outcomes.
    fam = per_problem.groupby("family").agg(n=("problem", "size"), q=("outcome", lambda s: (s == "qcbm").sum()),
                                            e=("outcome", lambda s: (s == "equivalent").sum()), c=("outcome", lambda s: (s == "classical").sum()),
                                            qs=("outcome_simple", lambda s: (s == "qcbm").sum()),
                                            qt=("qcbm_tvd", "median"),
                                            win=("classical", lambda s: ", ".join(f"{BASELINE_LABEL[k]} {v}" for k, v in s.value_counts().items())))
    rows = []
    for family, r in fam.iterrows():
        rows.append(f"{FAMILY_LABEL.get(family, family)} & {int(r.n)} & {int(r.qs)} & {int(r.q)} & {int(r.e)} & {int(r.c)} & ${sci(r.qt)}$ & {r.win} \\\\")
    (PAPER / "table_families.tex").write_text("\n".join(rows) + "\n\\bottomrule\n", encoding="utf-8")

    # ---- noise
    noise = pd.read_csv(ROOT / "data/results_grid.csv")
    noisy = noise[noise["noise_p2"].notna()].copy()
    fig_noise(noisy, FIG / "noise.pdf")
    m("NoiseRows", f"{len(noise):,}".replace(",", "{,}"))
    m("NoiseTrainings", f"{noise['noise_p2'].isna().sum():,}".replace(",", "{,}"))
    from scipy.stats import spearmanr
    for p2, name in ((5e-4, "Low"), (5e-3, "Medium"), (2e-2, "High")):
        part = noisy[np.isclose(noisy["noise_p2"], p2)]
        m(f"Deg{name}Median", f"{part['q_degradation'].median():.4f}")
        m(f"Deg{name}NinetyFive", f"{part['q_degradation'].quantile(0.95):.3f}")
        m(f"Deg{name}Rho", f"{spearmanr(part['q_n2'], part['q_degradation']).statistic:.2f}")
        # Does noise change which configuration is best? Per (problem family, qubits): best exact vs best noisy.
        key = ["problem_family", "n_qubits"]
        changed = 0; total = 0; regret = []
        for _, g in part.groupby(key):
            e = g.loc[g["q_tvd_exact"].idxmin()]
            nb = g["q_tvd_noisy"].min()
            total += 1
            changed += int(e["q_tvd_noisy"] > nb + TIE)
            regret.append(e["q_tvd_noisy"] - nb)
        m(f"Deg{name}Changed", changed); m(f"Deg{name}Total", total)
        be = part.loc[part.groupby(key)["q_tvd_exact"].idxmin()]
        bn = part.loc[part.groupby(key)["q_tvd_noisy"].idxmin()]
        m(f"Deg{name}CnotExact", f"{be['q_n2'].mean():.0f}"); m(f"Deg{name}CnotNoisy", f"{bn['q_n2'].mean():.0f}")
        m(f"Deg{name}LocalShare", f"{int(bn['ansatz'].isin(['hardware_efficient', 'brick_wall']).sum())}")
        m(f"Deg{name}Regret", f"{np.mean(regret):.3f}")

    # ---- recommender
    # The leave-one-out loop takes minutes: cached per set of seeds (delete data/paper/cache to recompute).
    cache = ROOT / "data/paper/cache" / f"recommender_seeds{''.join(map(str, seeds))}"
    if (cache / "curve.csv").exists():
        rec = {name: pd.read_csv(cache / f"{name}.csv") for name in ("curve", "by_size", "records")}
    else:
        rec = recommender(grid.copy())
        cache.mkdir(parents=True, exist_ok=True)
        for name, frame in rec.items():
            frame.to_csv(cache / f"{name}.csv", index=False)
    fig_recommender(rec, FIG / "recommender.pdf")
    c = rec["curve"].set_index("k")
    for k in (1, 3, 5, 6, 10):
        L = {1: "One", 3: "Three", 5: "Five", 6: "Six", 10: "Ten"}[k]
        m(f"Top{L}", pct(c.loc[k, "engine"])); m(f"Rule{L}", pct(c.loc[k, "rule"])); m(f"Random{L}", pct(c.loc[k, "random"]))
        m(f"Regret{L}", f"${sci(c.loc[k, 'engine_regret'])}$")
        m(f"RuleRegret{L}", f"${sci(c.loc[k, 'rule_regret'])}$")
    r1 = rec["records"]
    m("RegretOneMedian", f"${sci(r1['regret_tvd'].median())}$")
    m("RegretOneMax", f"{r1['regret_tvd'].max():.3f}")
    m("RandomRegret", f"{r1['random_regret_tvd'].mean():.2f}")
    m("RuleConfig", r1["rule"].mode().iloc[0].replace("data_reuploading", "ring Euler").replace("KL/adam", "KL, Adam").replace("layer(s)", "layers"))
    s6 = rec["by_size"]
    for n in (3, 4, 5, 6):
        L = "ABCDEFG"[n]
        m(f"TopOneQ{L}", pct(s6[(s6.k == 1) & (s6.n_qubits == n)]["engine"].iloc[0]))
        m(f"TopSixQ{L}", pct(s6[(s6.k == 6) & (s6.n_qubits == n)]["engine"].iloc[0]))
    # Circuits saved by a shortlist of 6 rather than the 126 configurations (Adam: 2P+1 circuits per iteration).
    cfg = t.drop_duplicates(["n_qubits", *CONFIG])
    cfg = cfg.assign(circ=[training_circuits(o, p) for o, p in cfg[["optimizer", "n_params"]].itertuples(index=False)])
    ex = cfg.groupby("n_qubits")["circ"].sum()
    m("CircuitsExhaustiveSix", f"{ex.loc[6]:,}".replace(",", "{,}"))
    m("TrainingsAvoidedSix", pct(1 - 6 / n_configs))
    if "circuits_avoided" in c:
        m("CircuitsAvoidedSix", pct(c.loc[6, "circuits_avoided"]))
        m("CircuitsAvoidedOne", pct(c.loc[1, "circuits_avoided"]))

    # ---- illustrative machine time: 6 qubits, 1,000 shots, 250 us per shot (generic superconducting order of magnitude).
    shot_s = 250e-6
    hours_ex = ex.loc[6] * 1000 * shot_s / 3600
    m("QPUHoursExhaustiveSix", f"{hours_ex:,.0f}".replace(",", "{,}"))
    rule = r1["rule"].mode().iloc[0]
    # Problem table.
    probs = t.drop_duplicates("problem")[["problem", "problem_family", "n_qubits"]]
    ct = pd.crosstab(probs["problem_family"], probs["n_qubits"])
    rows = [f"{FAMILY_LABEL.get(fm, fm)} & " + " & ".join(str(int(ct.loc[fm, n])) for n in (3, 4, 5, 6)) + f" & {int(ct.loc[fm].sum())} \\\\" for fm in ct.index]
    (PAPER / "table_problems.tex").write_text("\n".join(rows) + "\n\\bottomrule\n", encoding="utf-8")

    # ---- robustness to the metric (paper/scripts/qcbm_metrics.py, then metric_robustness.py)
    msum = ROOT / "data/paper/metrics/summary.json"
    if msum.exists():
        ms = json.loads(msum.read_text(encoding="utf-8"))
        m("MetricSeeds", ms["n_seeds"])
        labels = {"tvd": ("Tvd", "TVD"), "kl": ("Kl", "KL$(t\\,\\|\\,p)$"), "hellinger": ("Hellinger", "Hellinger"),
                  "mmd": ("Mmd", "MMD"), "pair_tvd": ("Pair", "pairwise-marginal TVD")}
        rows = []
        for metric, (key, label) in labels.items():
            s = ms["metrics"][metric]
            vs, st, al = s["vs_simple"], s["vs_strong"], s["all_configurations_vs_strong"]
            m(f"Met{key}SimpleQ", vs["qcbm"]); m(f"Met{key}StrongQ", st["qcbm"])
            m(f"Met{key}StrongE", st["equivalent"]); m(f"Met{key}StrongC", st["classical"])
            m(f"Met{key}AllQPct", f"{100 * al['qcbm'] / sum(al.values()):.1f}\\%")
            m(f"Met{key}Rho", f"{s['spearman_with_tvd_median']:.2f}")
            m(f"Met{key}Adam", pct(s["best_adam"])); m(f"Met{key}Three", pct(s["best_three_layers"]))
            m(f"Met{key}Kl", pct(s["best_kl"])); m(f"Met{key}Same", pct(s["same_best_as_tvd"]))
            m(f"Met{key}WinProblems", ", ".join(inline(p) for p in s["qcbm_win_problems"]) or "none")
            rho = "---" if metric == "tvd" else f"{s['spearman_with_tvd_median']:.2f}"
            same = "---" if metric == "tvd" else pct(s["same_best_as_tvd"])
            rows.append(f"{label} & {vs['qcbm']} & {vs['equivalent']} & {vs['classical']} & {st['qcbm']} & {st['equivalent']} & {st['classical']} "
                        f"& {rho} & {same} & {pct(s['best_adam'])} & {pct(s['best_three_layers'])} \\\\")
        (PAPER / "table_metrics.tex").write_text("\n".join(rows) + "\n\\bottomrule\n", encoding="utf-8")
        strong = [ms["metrics"][k]["vs_strong"]["qcbm"] for k in labels]
        m("MetricStrongQMax", max(strong)); m("MetricStrongQMin", min(strong))
        others = [k for k in labels if k != "tvd"]
        m("MetricRhoMin", f"{min(ms['metrics'][k]['spearman_with_tvd_median'] for k in others):.2f}")
        m("MetricRhoMax", f"{max(ms['metrics'][k]['spearman_with_tvd_median'] for k in others):.2f}")
    else:
        print("warning: no metric robustness summary, table_metrics.tex not written", file=sys.stderr)

    (PAPER / "numbers.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
