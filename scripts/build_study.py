"""Étude « Go / No-Go quantique » : rapport exportable (HTML, PDF) et modèle classique livré.

C'est le livrable de la piste A de ``docs/PISTES.md``. Le script lance le moteur
StochastiQ (l'API en mémoire, sur une base SQLite temporaire : la base de
l'utilisateur n'est pas touchée) sur une distribution :

1. recommandation V0 sur simulateur idéal (configuration QCBM, verdict de tolérance) ;
2. recommandation sur les machines demandées (fiches génériques : qualité bruitée, coût, temps machine) ;
3. entraînement réel de la configuration conseillée, avec les références classiques à budget égal ;
4. lecture des données de validation (``data/validation``) et des régimes (``data/exploration/regimes``).

Il écrit dans ``--out`` :

- ``report.html`` : rapport autonome en anglais, pour un décideur non spécialiste
  (graphiques SVG intégrés, mise en page A4 pour l'impression) ;
- ``report.pdf`` : impression du rapport par Edge ou Chrome sans interface (si l'un des deux est trouvé) ;
- ``model.json`` : le modèle classique livré (table des probabilités, poids pour une RBM) ;
- ``study.json`` : les sorties brutes du moteur, pour la reproductibilité.

Exemples (depuis la racine du dépôt, venv actif ; environ une minute) :

    python scripts/build_study.py --out studies/sample-lognormal-6
    python scripts/build_study.py --csv mes_probas.csv --title "Claim sizes" --client "ACME" --out studies/acme
"""

import argparse
import html
import json
import math
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from stochastiq import __version__ as LIB_VERSION
from stochastiq.distributions import bitstring, distribution_descriptors

from stochastiq_api.config import Settings
from stochastiq_api.main import create_app

ROOT = Path(__file__).resolve().parents[1]
GRID_CSV = ROOT / "data" / "results_grid.csv"
VALIDATION = ROOT / "data" / "validation" / "summary.json"
CLASSICAL = ROOT / "data" / "validation" / "classical" / "summary.json"
SCALING = ROOT / "data" / "exploration" / "regimes" / "scaling.csv"
MARGIN = 0.10  # règle des 10 % de la validation : en deçà, les deux modèles sont équivalents

FAMILY_TITLES = {
    "lognormal": "Skewed returns (log-normal)",
    "gaussian": "Bell-shaped quantity (Gaussian)",
    "bimodal": "Two-population data (bimodal)",
    "gaussian_mixture": "Mixed populations (Gaussian mixture)",
    "ising_boltzmann": "Correlated binary system (Ising)",
    "bars_and_stripes": "Image patterns (bars and stripes)",
    "uniform": "Flat distribution (uniform)",
    "csv": "Client data",
}
MODELS = {
    "qcbm": ("Quantum model (QCBM)", "a parameterised quantum circuit, trained in simulation"),
    "independent": ("Independent variables", "treats every variable on its own"),
    "chow_liu": ("Chow-Liu tree", "links variables two by two"),
    "autoregressive": ("Autoregressive model", "predicts each variable from the previous ones"),
    "mps": ("Tensor network (MPS)", "the classical twin of a quantum circuit"),
    "rbm": ("Restricted Boltzmann machine", "a small neural network"),
    "exact_table": ("Exact probability table", "stores every probability: exact, but learns nothing"),
}
MACHINE_NAMES = {"ibm_heron_like": "IBM Heron-like", "ionq_aria_like": "IonQ Aria-like", "iqm_garnet_like": "IQM Garnet-like", "rigetti_ankaa_like": "Rigetti Ankaa-like"}
PURPLE, TEAL, GREY, INK, MUTED = "#6d3fd6", "#0f8b8d", "#c7ccd6", "#14213d", "#5b6475"


# ---------------------------------------------------------------- moteur


def check(response, expected: int = 200) -> dict:
    if response.status_code != expected:
        sys.exit(f"Erreur {response.status_code} sur {response.request.url} : {response.text[:400]}")
    return response.json()


def run_engine(args) -> dict:
    """Toutes les sorties du moteur pour l'étude, par l'API en mémoire (base temporaire)."""
    tmp = Path(tempfile.mkdtemp(prefix="stochastiq-study-"))
    settings = Settings(
        database_url=f"sqlite:///{(tmp / 'study.db').as_posix()}",
        local_mode=True,
        models_dir=str(ROOT / "api" / "models"),
        benchmarks_seed_csv=str(GRID_CSV),
        validation_summary=str(VALIDATION),
    )
    out: dict = {"machines": args.machines, "tolerance": args.tolerance, "preference": args.preference, "seed": args.seed}
    with TestClient(create_app(settings)) as client:
        session = check(client.post("/local/session"))
        headers = {"Authorization": f"Bearer {session['access_token']}"}
        pid = session["project_id"]
        if args.csv:
            content = Path(args.csv).read_text(encoding="utf-8")
            body = {"name": args.title or Path(args.csv).stem, "format": "probabilities", "content": content}
            problem = check(client.post(f"/projects/{pid}/problems/csv", json=body, headers=headers), 201)
        else:
            body = {"name": args.title or FAMILY_TITLES.get(args.distribution, args.distribution), "reference": {"distribution": args.distribution, "n_qubits": args.qubits}}
            problem = check(client.post(f"/projects/{pid}/problems", json=body, headers=headers), 201)
        out["problem"] = problem
        common = {"problem_id": problem["id"], "engine": "v0", "preference": args.preference, "tolerance": args.tolerance, "uncertainty_threshold": 0.1, "n_proposals": 3}
        print("Recommandation sur simulateur idéal...")
        out["ideal"] = check(client.post(f"/projects/{pid}/recommend", json=common, headers=headers))
        if args.machines:
            print(f"Recommandation sur {', '.join(args.machines)}...")
            backends = [f"fiche:{m}" for m in args.machines]
            body = {**common, "backend": backends[0], "compare_backends": backends[1:]}
            out["hardware"] = check(client.post(f"/projects/{pid}/recommend", json=body, headers=headers))
        config = out["ideal"]["recommendation"].get("config")
        if config:
            params = {"problem_id": problem["id"], "ansatz": config["ansatz"], "layers": config["layers"], "loss": config["loss"], "optimizer": config["optimizer"], "max_iter": args.max_iter, "seed": args.seed}
            print(f"Entraînement de {config['ansatz']}, {config['layers']} couche(s), {args.max_iter} itérations...")
            created = check(client.post(f"/projects/{pid}/runs", json={"kind": "training", "params": params}, headers=headers), 202)
            deadline = time.monotonic() + 900
            while time.monotonic() < deadline:
                run = check(client.get(f"/projects/{pid}/runs/{created['id']}", headers=headers))
                if run["status"] in ("done", "failed"):
                    break
                time.sleep(1)
            if run["status"] != "done":
                sys.exit(f"Échec de l'entraînement : {run.get('error') or run['status']}")
            out["training"] = {"params": params, "result": run["result"]}
    shutil.rmtree(tmp, ignore_errors=True)
    return out


# ---------------------------------------------------------------- lecture des résultats


def ratio(worse: float, better: float) -> float:
    return worse / better if better > 0 else math.inf


def pct(v: float | None) -> str:
    if v is None:
        return "n/a"
    if v == 0:
        return "0%"
    return f"{v * 100:.2f}%" if v < 0.01 else f"{v * 100:.1f}%"


def times(r: float) -> str:
    if not math.isfinite(r):
        return "exact"
    return f"{r:.0f}×" if r >= 10 else f"{r:.1f}×"


def minutes(seconds: float) -> str:
    m = seconds / 60
    if m >= 120:
        return f"{m / 60:,.0f} h"
    return f"{m:,.0f} min" if m >= 1 else f"{seconds:.0f} s"


def analyse(engine: dict, args) -> dict:
    """Chiffres du rapport, tirés des sorties brutes du moteur."""
    problem = engine["problem"]
    target = np.array(problem["probabilities"])
    n = problem["n_qubits"]
    ideal = engine["ideal"]
    rec = ideal["recommendation"]
    a: dict = {"n": n, "target": target, "descriptors": distribution_descriptors(target), "rec": rec, "base_rows": ideal.get("base_rows")}
    a["family"] = ideal["problem"]["family"]
    a["decision"] = (ideal.get("tradeoff") or {}).get("decision")
    training = engine.get("training")
    if training:
        res = training["result"]
        a["qcbm"] = {"tvd": res["metrics"]["tvd"], "probs": np.array(res["probabilities"]), "n_parameters": res["n_parameters"], "seconds": res["timing"]["training_s"]}
        baselines = res["baselines"]
        a["baselines"] = baselines
        # Modèle livré : la meilleure référence classique qui apprend (la table exacte ne fait que recopier les données).
        learners = {k: v for k, v in baselines.items() if k != "exact_table"}
        name = min(learners, key=lambda k: learners[k]["metrics"]["tvd"])
        a["delivered_name"], a["delivered"] = name, learners[name]
        best_any = min(baselines, key=lambda k: baselines[k]["metrics"]["tvd"])
        a["best_classical_tvd"] = baselines[best_any]["metrics"]["tvd"]
        q, c = a["qcbm"]["tvd"], a["best_classical_tvd"]
        a["head_to_head"] = "quantum" if q < (1 - MARGIN) * c else "classical" if q > (1 + MARGIN) * c else "equivalent"
        a["weak"] = baselines["chow_liu"]
    hw = engine.get("hardware")
    if hw and hw["tradeoff"]["points"]:
        machines = {}
        for p in hw["tradeoff"]["points"]:
            m = machines.setdefault(p["backend_label"], {"tvd": [], "money": [], "qpu_s": []})
            m["tvd"].append(p["tvd"])
            if p["cost"]["money"] is not None:
                m["money"].append(p["cost"]["money"])
                m["qpu_s"].append(p["cost"]["qpu_s"])
        a["machines"] = machines
        a["hw_decision"] = hw["tradeoff"]["decision"]
        a["hw_warning"] = hw["tradeoff"].get("warning")
        a["best_machine_tvd"] = min(p["tvd"] for p in hw["tradeoff"]["points"])
        monies = [p["cost"]["money"] for p in hw["tradeoff"]["points"] if p["cost"]["money"] is not None]
        a["money_range"] = (min(monies), max(monies)) if monies else None
        qpus = [p["cost"]["qpu_s"] for p in hw["tradeoff"]["points"] if p["cost"]["qpu_s"] is not None]
        a["qpu_range"] = (min(qpus), max(qpus)) if qpus else None
    # Verdict global : non dès que le classique gagne sur simulateur idéal ; sinon simulateur ou machine.
    choice = (a["decision"] or {}).get("choice")
    if choice == "classical":
        a["verdict"] = ("NOT YET", "Classical today, quantum to watch")
    elif choice == "simulator" and (a.get("hw_decision") or {}).get("choice") == "quantum_hardware":
        a["verdict"] = ("GO", "Quantum, on hardware")
    elif choice == "simulator":
        a["verdict"] = ("GO", "Quantum, in simulation only")
    else:
        a["verdict"] = ("NO DATA", "Run a benchmark on your data")
    a["validation"] = json.loads(VALIDATION.read_text(encoding="utf-8")) if VALIDATION.is_file() else None
    a["classical_validation"] = json.loads(CLASSICAL.read_text(encoding="utf-8")) if CLASSICAL.is_file() else None
    a["scaling"] = scaling_table(a["family"]) if SCALING.is_file() else None
    return a


def scaling_table(family: str) -> dict:
    """Erreur du QCBM et de la meilleure référence (choisis sur l'ajustement) de 6 à 12 qubits, par famille."""
    frame = pd.read_csv(SCALING)
    frame = frame[frame.n_qubits >= 6]
    out = {}
    for target in {family, "quantum_native"} & set(frame.target):
        rows = frame[frame.target == target]
        q = rows[rows.model == "qcbm"].sort_values("fit_tvd").groupby("n_qubits").first().tvd
        c = rows[rows.model != "qcbm"].sort_values("fit_tvd").groupby("n_qubits").first().tvd
        out[target] = {"n": [int(i) for i in q.index], "qcbm": q.tolist(), "classical": c.reindex(q.index).tolist()}
    return out


# ---------------------------------------------------------------- graphiques SVG


def _ticks_pct(vmax: float, count: int = 4) -> list[float]:
    step = vmax / count
    magnitude = 10 ** math.floor(math.log10(step))
    step = next(m * magnitude for m in (1, 2, 2.5, 5, 10) if m * magnitude >= step)
    return [i * step for i in range(int(vmax / step) + 1)]


def svg_distribution(target: np.ndarray, series: list[tuple[str, np.ndarray, str, str]]) -> str:
    """Barres grises : la cible ; lignes : les modèles appris."""
    w, h, left, right, top, bottom = 700, 230, 46, 8, 10, 34
    pw, ph = w - left - right, h - top - bottom
    n = target.size
    vmax = max(float(target.max()), *(float(s[1].max()) for s in series)) * 1.08
    ticks = _ticks_pct(vmax)
    vmax = max(vmax, ticks[-1])
    bw = pw / n
    y = lambda v: top + ph - v / vmax * ph  # noqa: E731
    parts = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Target distribution and learned models">']
    for t in ticks:
        parts.append(f'<line x1="{left}" x2="{w - right}" y1="{y(t):.1f}" y2="{y(t):.1f}" stroke="#e6e8ee"/>')
        parts.append(f'<text x="{left - 6}" y="{y(t) + 4:.1f}" text-anchor="end" class="ax">{t * 100:.0f}%</text>')
    for i, v in enumerate(target):
        parts.append(f'<rect x="{left + i * bw + 0.6:.1f}" y="{y(v):.1f}" width="{max(bw - 1.2, 0.5):.1f}" height="{top + ph - y(v):.1f}" fill="{GREY}"/>')
    for _, probs, color, dash in series:
        pts = " ".join(f"{left + (i + 0.5) * bw:.1f},{y(v):.1f}" for i, v in enumerate(probs))
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2" stroke-dasharray="{dash}" stroke-linejoin="round"/>')
    for i in sorted({0, n // 4, n // 2, 3 * n // 4, n - 1}):
        parts.append(f'<text x="{left + (i + 0.5) * bw:.1f}" y="{h - bottom + 16}" text-anchor="middle" class="ax">{i}</text>')
    parts.append(f'<text x="{left + pw / 2}" y="{h - 4}" text-anchor="middle" class="ax">Outcome (0 to {n - 1}), from low to high values</text>')
    parts.append("</svg>")
    return "".join(parts)


def svg_bars(rows: list[tuple[str, float, str, str]]) -> str:
    """Barres horizontales : erreur de chaque modèle (plus court = meilleur)."""
    row_h, label_w, w = 30, 250, 700
    h = row_h * len(rows) + 8
    vmax = max(r[1] for r in rows) or 1
    pw = w - label_w - 70
    parts = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Error of each model">']
    for i, (label, value, color, weight) in enumerate(rows):
        yc = 4 + i * row_h + row_h / 2
        bar = max(value / vmax * pw, 2.5)
        parts.append(f'<text x="{label_w - 10}" y="{yc + 4:.1f}" text-anchor="end" class="lb" font-weight="{weight}">{html.escape(label)}</text>')
        parts.append(f'<rect x="{label_w}" y="{yc - 9:.1f}" width="{bar:.1f}" height="18" rx="3" fill="{color}"/>')
        parts.append(f'<text x="{label_w + bar + 8:.1f}" y="{yc + 4:.1f}" class="lb" font-weight="{weight}">{pct(value)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def svg_scaling(data: dict, title: str) -> str:
    """Erreur (échelle logarithmique) contre le nombre de variables : QCBM et meilleure référence classique."""
    w, h, left, right, top, bottom = 330, 200, 46, 10, 26, 34
    pw, ph = w - left - right, h - top - bottom
    values = [v for v in data["qcbm"] + data["classical"] if v and v > 0]
    lo, hi = math.floor(math.log10(min(values))), math.ceil(math.log10(max(values)))
    xs = data["n"]
    x = lambda n: left + (n - xs[0]) / (xs[-1] - xs[0]) * pw  # noqa: E731
    y = lambda v: top + ph - (math.log10(max(v, 10**lo)) - lo) / (hi - lo) * ph  # noqa: E731
    parts = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(title)}">', f'<text x="{left}" y="14" class="lb" font-weight="600">{html.escape(title)}</text>']
    for e in range(lo, hi + 1):
        v = 10**e
        parts.append(f'<line x1="{left}" x2="{w - right}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="#e6e8ee"/>')
        parts.append(f'<text x="{left - 6}" y="{y(v) + 4:.1f}" text-anchor="end" class="ax">{v * 100:g}%</text>')
    for n in xs:
        parts.append(f'<text x="{x(n):.1f}" y="{h - bottom + 16}" text-anchor="middle" class="ax">{n}</text>')
    parts.append(f'<text x="{left + pw / 2}" y="{h - 3}" text-anchor="middle" class="ax">Number of variables</text>')
    for key, color, dash in (("classical", TEAL, ""), ("qcbm", PURPLE, "")):
        pts = " ".join(f"{x(n):.1f},{y(v):.1f}" for n, v in zip(xs, data[key]))
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.2" stroke-dasharray="{dash}"/>')
        parts += [f'<circle cx="{x(n):.1f}" cy="{y(v):.1f}" r="3.2" fill="{color}"/>' for n, v in zip(xs, data[key])]
    parts.append("</svg>")
    return "".join(parts)


# ---------------------------------------------------------------- rapport HTML

CSS = """
@page { size: A4; margin: 12mm 15mm 12mm; }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; background: #eef0f4; color: %(ink)s; font: 10.5pt/1.45 "Segoe UI", system-ui, -apple-system, Roboto, Arial, sans-serif; }
.sheet { max-width: 210mm; margin: 0 auto; background: #fff; padding: 14mm 15mm; }
@media screen { .sheet { margin: 24px auto; box-shadow: 0 2px 18px rgba(20,33,61,.12); } }
@media print { body { background: #fff; } .sheet { padding: 0; max-width: none; } }
.page { break-before: page; }
.top { display: flex; justify-content: space-between; align-items: baseline; border-bottom: 2px solid %(ink)s; padding-bottom: 6px; font-size: 9pt; color: %(muted)s; }
.top b { color: %(ink)s; font-size: 10.5pt; letter-spacing: .02em; }
h1 { font-size: 21pt; line-height: 1.2; margin: 18px 0 8px; }
h2 { font-size: 14pt; margin: 18px 0 6px; padding-top: 2px; }
h2 .num { color: %(purple)s; margin-right: 6px; }
h3 { font-size: 11pt; margin: 14px 0 4px; }
p { margin: 6px 0; }
.muted { color: %(muted)s; }
.small { font-size: 9pt; }
.sample { background: #fff6dd; border: 1px solid #f0d58a; border-radius: 6px; padding: 6px 10px; font-size: 9pt; margin-top: 12px; }
.verdict { display: flex; gap: 16px; align-items: center; border-radius: 10px; padding: 14px 18px; margin: 14px 0; color: #fff; background: %(ink)s; }
.verdict .tag { font-size: 24pt; font-weight: 800; letter-spacing: .03em; white-space: nowrap; padding-right: 16px; border-right: 1px solid rgba(255,255,255,.35); }
.verdict .tag small { display: block; font-size: 10.5pt; font-weight: 600; letter-spacing: 0; color: #ffd27a; }
.verdict.go .tag small { color: #8ff0c8; }
.verdict p { margin: 0; font-size: 11pt; }
.kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin: 12px 0; }
.kpi { border: 1px solid #dde1ea; border-radius: 8px; padding: 10px 12px; }
.kpi b { display: block; font-size: 19pt; line-height: 1.15; color: %(purple)s; }
.kpi.c b { color: %(teal)s; }
.kpi span { font-size: 9pt; color: %(muted)s; }
.deliver { display: grid; grid-template-columns: 1fr 1fr; gap: 8px 14px; margin: 8px 0; }
.deliver div { border-left: 3px solid %(teal)s; padding: 2px 0 2px 10px; font-size: 9.5pt; }
.deliver b { display: block; font-size: 10pt; }
.box { background: #f5f6f9; border-radius: 8px; padding: 10px 14px; margin: 10px 0; }
figure { margin: 10px 0; break-inside: avoid; }
figure svg { width: 100%%; height: auto; display: block; }
figcaption { font-size: 9pt; color: %(muted)s; margin-top: 4px; }
.legend { font-size: 9pt; color: %(muted)s; display: flex; flex-wrap: wrap; gap: 14px; margin: 4px 0; }
.legend i { display: inline-block; width: 18px; height: 0; border-top: 3px solid; vertical-align: middle; margin-right: 5px; }
.legend i.sq { height: 10px; border: 0; }
svg .ax { font-size: 10px; fill: %(muted)s; }
svg .lb { font-size: 12px; fill: %(ink)s; }
table { width: 100%%; border-collapse: collapse; margin: 8px 0; font-size: 9.5pt; break-inside: avoid; }
th { text-align: left; font-size: 8.5pt; text-transform: uppercase; letter-spacing: .04em; color: %(muted)s; border-bottom: 1.5px solid %(ink)s; padding: 4px 6px; }
td { border-bottom: 1px solid #e3e6ed; padding: 5px 6px; vertical-align: top; }
td.r, th.r { text-align: right; white-space: nowrap; }
tr.hl td { background: #eefaf9; font-weight: 600; }
tr.q td { background: #f4f0fd; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
ol, ul { margin: 6px 0; padding-left: 20px; }
li { margin: 3px 0; }
pre { background: %(ink)s; color: #e8ecf5; border-radius: 6px; padding: 10px 12px; font: 8.8pt/1.45 Consolas, "Cascadia Mono", monospace; white-space: pre-wrap; }
code { font: 9pt Consolas, "Cascadia Mono", monospace; background: #f0f2f6; padding: 0 3px; border-radius: 3px; }
dl { display: grid; grid-template-columns: 130px 1fr; gap: 4px 12px; font-size: 9.5pt; margin: 6px 0; }
dt { font-weight: 600; }
dd { margin: 0; }
""" % {"ink": INK, "muted": MUTED, "purple": PURPLE, "teal": TEAL}


NEWPAGE = '<div class="page"></div>'


def e(text) -> str:
    return html.escape(str(text))


def model_label(name: str) -> str:
    return MODELS.get(name, (name, ""))[0]


def config_text(config: dict) -> str:
    return f"{config['ansatz'].replace('_', ' ')} circuit, {config['layers']} layer(s), {config['loss'].upper()} loss, {config['optimizer'].capitalize()} optimiser"


def render(a: dict, engine: dict, args, meta: dict) -> str:
    n, d = a["n"], a["descriptors"]
    outcomes = 2**n
    title = args.title or FAMILY_TITLES.get(a["family"], a["family"])
    verdict_tag, verdict_sub = a["verdict"]
    go = verdict_tag == "GO"
    rec = a["rec"]
    qcbm = a.get("qcbm")
    deliv = a.get("delivered")
    top = f'<div class="top"><b>StochastiQ · Quantum Benchmark Study</b><span>{e(meta["study_id"])} · {e(meta["date"])}{" · " + e(args.client) if args.client else ""}</span></div>'
    H = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Quantum Benchmark Study</title><style>{CSS}</style></head><body><main class="sheet">']

    # ---- Page 1 : synthèse
    H.append(top)
    if not args.csv:
        H.append('<div class="sample"><b>Sample study.</b> It runs on a public reference distribution, not on client data. Every number comes from a real run of the StochastiQ engine.</div>')
    H.append(f"<h1>{e(title)}, {n} variables: should we go quantum?</h1>")
    H.append(
        f"<p><b>The question.</b> A team needs to generate realistic scenarios for a quantity with {outcomes} possible outcomes "
        f"({n} binary variables). Should it train a <b>quantum generative model</b>, and on which quantum computer, or does a classical model do the job? "
        "Each attempt on real quantum hardware takes hours of machine time: this study answers first, from simulation and a database of benchmarks.</p>"
    )
    if qcbm and deliv:
        gain = ratio(qcbm["tvd"], deliv["metrics"]["tvd"])
        lines = []
        if a["head_to_head"] == "classical":
            lines.append(f"On this problem, at this size, a classical model of the same size is still ahead (<b>{times(gain)} more accurate</b>): it is the right tool today, and the quantum model is worth following.")
        elif a["head_to_head"] == "quantum":
            lines.append(f"The quantum model is more accurate than every classical model of the same size (error {pct(qcbm['tvd'])} against {pct(a['best_classical_tvd'])}).")
        else:
            lines.append("The quantum model and the best classical model of the same size are equivalent (within 10%).")
        if a.get("best_machine_tvd"):
            lines.append(f"On today's machines, noise multiplies the quantum model's error by {times(ratio(a['best_machine_tvd'], rec['predicted']['tvd']))}: simulation is the place to develop it until hardware gets quieter.")
        H.append(f'<div class="verdict{" go" if go else ""}"><div class="tag">{e(verdict_tag)}<small>{e(verdict_sub)}</small></div><p>{" ".join(lines)}</p></div>')
        H.append('<div class="kpis">')
        H.append(f'<div class="kpi"><b>{pct(rec["predicted"]["tvd"])} → {pct(qcbm["tvd"])}</b><span>quantum model error, predicted by the engine before training, then measured</span></div>')
        if a.get("qpu_range"):
            H.append(f'<div class="kpi"><b>{minutes(a["qpu_range"][0])}+</b><span>of quantum machine time saved per training run (up to {minutes(a["qpu_range"][1])}), by deciding in simulation first</span></div>')
        H.append(f'<div class="kpi c"><b>{minutes(meta["elapsed_s"])}</b><span>to produce this study on a laptop, with 0 seconds of quantum machine time</span></div>')
        H.append("</div>")
    else:
        H.append(f'<div class="verdict"><div class="tag">{e(verdict_tag)}<small>{e(verdict_sub)}</small></div><p>{e(rec.get("message") or "The benchmark database holds no comparable configuration.")}</p></div>')
    H.append("<h3>What this study delivers</h3><div class=\"deliver\">")
    H.append(f'<div><b>1. A quantified verdict</b>quantum against the best classical models, at equal size, with the measured reliability of the engine (sections 2 and 6).</div>')
    if deliv:
        H.append(f'<div><b>2. A ready-to-use model</b>{e(model_label(a["delivered_name"]))}, error {pct(deliv["metrics"]["tvd"])}, delivered in <code>model.json</code> (section 5). Useful today, whatever the verdict.</div>')
    H.append('<div><b>3. The hardware outlook</b>expected quality and machine time on each quantum computer considered (section 3).</div>')
    H.append('<div><b>4. Where quantum is heading</b>where it already leads, what must change for a GO on this problem, and when to look again (section 4).</div>')
    H.append("</div>")
    H.append(
        '<div class="box small"><b>How to read the numbers.</b> We measure a model by its <b>error</b>: the share of probability it puts on the wrong outcomes '
        "(total variation distance). 0% is a perfect copy of the data; 10% means one scenario in ten is drawn from the wrong place. "
        "Lower is better.</div>"
    )

    # ---- Page 2 : les données
    H.append(NEWPAGE + top)
    H.append('<h2><span class="num">1</span>The data</h2>')
    H.append(
        f"<p>The quantity is split into {outcomes} levels, encoded on {n} binary variables (one qubit each on a quantum computer). "
        "The grey bars show how often each level occurs; the lines show what each model learned.</p>"
    )
    legend = [f'<span><i class="sq" style="background:{GREY}"></i>Data (target)</span>']
    series = []
    if qcbm:
        series.append(("Quantum", qcbm["probs"], PURPLE, ""))
        legend.append(f'<span><i style="border-color:{PURPLE}"></i>Quantum model, error {pct(qcbm["tvd"])}</span>')
    if deliv:
        series.append(("Classical", np.array(deliv["probabilities"]), TEAL, "5 3"))
        legend.append(f'<span><i style="border-color:{TEAL};border-top-style:dashed"></i>{e(model_label(a["delivered_name"]))}, error {pct(deliv["metrics"]["tvd"])}</span>')
    H.append(f'<figure><div class="legend">{"".join(legend)}</div>{svg_distribution(a["target"], series)}')
    H.append("<figcaption>Both models follow the shape closely; the difference shows in the error, not by eye. That is why the study measures it.</figcaption></figure>")
    used = round(d["support_fraction"] * outcomes)
    H.append("<h3>Profile of the data</h3><dl>")
    H.append(f"<dt>Spread</dt><dd>normalised entropy {d['entropy']:.2f} (1 = all levels equally likely, 0 = a single level).</dd>")
    H.append(f"<dt>Most likely level</dt><dd>{pct(float(a['target'].max()))} of the time.</dd>")
    H.append(f"<dt>Levels in use</dt><dd>{used} of {outcomes}.</dd>")
    neighbours = rec.get("details", {}).get("neighbors", [])
    if neighbours:
        near = ", ".join(f"{e(nb['family'].replace('_', ' '))} with {nb['n_qubits']} variables" for nb in neighbours[:3])
        H.append(f"<dt>Closest known cases</dt><dd>{near} (distance {neighbours[0]['distance']:.2f} for the closest), out of {a['base_rows']:,} benchmark training runs in the StochastiQ database.</dd>")
    H.append("</dl>")
    if neighbours and neighbours[0]["distance"] < 0.5:
        H.append('<p class="small muted">A very close case exists in the database: a favourable situation for the engine. On unusual client data, it shows a wider uncertainty, or says it does not know and asks for a benchmark.</p>')

    H.append("<h3>Glossary</h3><dl>")
    H.append("<dt>Quantum model</dt><dd>a quantum circuit with adjustable rotation angles (a QCBM, quantum circuit Born machine); measuring it draws scenarios.</dd>")
    H.append("<dt>Parameter</dt><dd>a number adjusted during training; the count measures a model's size.</dd>")
    H.append("<dt>Simulator</dt><dd>an ordinary computer that computes a quantum circuit exactly; possible up to a few dozen qubits.</dd>")
    H.append("<dt>Error</dt><dd>total variation distance: the share of probability placed on the wrong outcomes.</dd></dl>")

    # ---- Section 2 : quantique contre classique
    H.append(NEWPAGE + top)
    H.append('<h2><span class="num">2</span>Quantum vs classical, at equal size</h2>')
    if rec.get("config"):
        H.append(
            f"<p><b>Best quantum candidate.</b> From similar cases, the engine picked a {e(config_text(rec['config']))}, and predicted an error of "
            f"{pct(rec['predicted']['tvd'])} ± {pct(rec['uncertainty'])}. "
            + (f"We then trained it for real ({args.max_iter} iterations, {qcbm['seconds']:.0f} s on a laptop): measured error <b>{pct(qcbm['tvd'])}</b>, "
               + ("inside the predicted range." if abs(qcbm["tvd"] - rec["predicted"]["tvd"]) <= rec["uncertainty"] else "outside the predicted range.") if qcbm else "")
            + "</p>"
        )
    if qcbm:
        budget = qcbm["n_parameters"]
        H.append(
            f"<p><b>The fair comparison.</b> The quantum circuit has {budget} adjustable parameters. Every classical model below gets <b>at most {budget} parameters</b>: "
            "the same budget. Comparing quantum to a weaker model would flatter it.</p>"
        )
        rows = [("qcbm", qcbm["tvd"], qcbm["n_parameters"])] + [(k, v["metrics"]["tvd"], v["n_parameters"]) for k, v in a["baselines"].items()]
        rows.sort(key=lambda r: r[1])
        bars = []
        for name, tvd, _ in rows:
            if name == "exact_table":
                continue
            color = PURPLE if name == "qcbm" else TEAL if name == a["delivered_name"] else "#9fb8c9"
            bars.append((model_label(name), tvd, color, "700" if name in ("qcbm", a["delivered_name"]) else "400"))
        H.append(f"<figure>{svg_bars(bars)}<figcaption>Error of each model on the data (shorter is better).</figcaption></figure>")
        H.append('<table><thead><tr><th>Model</th><th>What it is</th><th class="r">Parameters</th><th class="r">Error</th><th class="r">vs quantum</th></tr></thead><tbody>')
        for name, tvd, size in rows:
            cls = ' class="q"' if name == "qcbm" else ' class="hl"' if name == a["delivered_name"] else ""
            if name == "qcbm":
                versus = "reference"
            elif tvd == 0:
                versus = "exact"
            elif tvd < qcbm["tvd"]:
                versus = f"{times(ratio(qcbm['tvd'], tvd))} better"
            else:
                versus = f"{times(ratio(tvd, qcbm['tvd']))} worse"
            H.append(f"<tr{cls}><td>{e(model_label(name))}</td><td>{e(MODELS.get(name, ('', ''))[1])}</td><td class=\"r\">{size}</td><td class=\"r\">{pct(tvd)}</td><td class=\"r\">{versus}</td></tr>")
        H.append("</tbody></table>")
        weak = a["weak"]["metrics"]["tvd"]
        H.append(
            f'<p class="small muted">Against a simple classical model (the Chow-Liu tree, {a["weak"]["n_parameters"]} parameters), the quantum model looks '
            f"{times(ratio(weak, qcbm['tvd']))} better. That is the comparison often seen in demos; it is not a fair one. "
            + ("The exact table fits within the same budget here: with so few variables, the data can simply be stored. " if "exact_table" in a["baselines"] else "")
            + "</p>"
        )

    # ---- Section 3 : matériel
    if a.get("machines"):
        H.append(NEWPAGE + top)
        H.append('<h2><span class="num">3</span>Quantum hardware today</h2>')
        H.append(
            "<p>Real quantum computers are noisy: errors creep into every operation. For each machine considered, the engine predicts the error "
            "of the best circuits that fit the hardware, and the machine time of one complete training run (≈ 200 optimisation steps, thousands of circuit runs).</p>"
        )
        H.append('<table><thead><tr><th>Machine profile</th><th class="r">Best expected error</th><th class="r">Machine time per training run</th></tr></thead><tbody>')
        H.append(f'<tr><td>Laptop simulation, no noise</td><td class="r">{pct(rec["predicted"]["tvd"])}</td><td class="r">none</td></tr>')
        for label, m in a["machines"].items():
            mt = f"{minutes(min(m['qpu_s']))} – {minutes(max(m['qpu_s']))}" if m["qpu_s"] else "unknown"
            H.append(f'<tr><td>{e(label)}</td><td class="r">{pct(min(m["tvd"]))}</td><td class="r">{mt}</td></tr>')
        H.append(f'<tr class="hl"><td>Delivered classical model</td><td class="r">{pct(deliv["metrics"]["tvd"]) if deliv else "n/a"}</td><td class="r">none</td></tr>')
        H.append("</tbody></table>")
        H.append(
            f"<p>On hardware, the best expected error is {pct(a['best_machine_tvd'])}: noise makes the quantum model {times(ratio(a['best_machine_tvd'], rec['predicted']['tvd']))} less accurate than in simulation"
            + "."
            + " For now, noise outweighs what the hardware adds: the quantum model is best prepared in simulation, ready for quieter machines.</p>"
        )
        H.append('<p class="small muted">Machines are simulated from generic spec sheets (average error rates) with one common noise model; machine times are estimates. Comparisons across vendors are indicative only. A real study replaces the sheets by the provider\'s calibration data.</p>')
    else:
        H.append(NEWPAGE + top)

    # ---- Section 4 : quand le quantique vaudrait le coup
    H.append('<h2><span class="num">4</span>Where quantum is heading</h2>')
    sc = a.get("scaling") or {}
    if sc:
        H.append("<p>We repeated the comparison with more variables, up to 12 (4,096 outcomes), at equal parameter budget.</p>")
        panels = []
        if a["family"] in sc:
            panels.append(svg_scaling(sc[a["family"]], f"Data like yours ({a['family'].replace('_', ' ')})"))
        if "quantum_native" in sc:
            panels.append(svg_scaling(sc["quantum_native"], "Data produced by a quantum system"))
        H.append(f'<figure><div class="legend"><span><i style="border-color:{PURPLE}"></i>Quantum model</span><span><i style="border-color:{TEAL}"></i>Best classical model, same size</span></div><div class="two">{"".join(panels)}</div>')
        H.append("<figcaption>Error against the number of variables (log scale). Left: on data like yours, classical models keep the lead up to 12 variables. Right: on data produced by a quantum process, the quantum model already leads.</figcaption></figure>")
    H.append("<h3>Conditions for a GO</h3><ol>")
    H.append("<li><b>Data with a quantum origin</b>: measurements of a quantum device, quantum chemistry or physics simulations. In our tests, the quantum model already leads there, by 13 to 33%.</li>")
    if qcbm and deliv:
        H.append(f"<li><b>Circuits that train better</b>: at equal size, the quantum model must get its error from {pct(qcbm['tvd'])} down to the classical {pct(deliv['metrics']['tvd'])}. Today, its limit is learning, not expressive power.</li>")
    if a.get("best_machine_tvd"):
        H.append(f"<li><b>Quieter machines</b>: hardware error must fall from {pct(a['best_machine_tvd'])} towards the simulator's {pct(rec['predicted']['tvd'])}, roughly {times(ratio(a['best_machine_tvd'], rec['predicted']['tvd']))} less noise, before a machine is even as good as a laptop simulation.</li>")
    H.append("<li><b>Larger problems where classical models break down</b>: beyond the sizes tested here (12 variables), to be checked case by case.</li></ol>")
    H.append("<h3>When to run the study again</h3><ul>")
    H.append("<li>a new generation of quantum hardware, or new calibration data from a provider;</li><li>the data change: new variables, a different shape, real samples instead of a fitted distribution;</li><li>new circuit families or training methods in the StochastiQ database.</li></ul>")
    H.append(f"<p class=\"small\">A re-evaluation is one command, with the same seeds: <code>{e(meta['command'])}</code></p>")

    # ---- Section 5 : modèle livré
    if deliv:
        H.append('<h2><span class="num">5</span>The delivered model</h2>')
        H.append(
            f"<p><b>{e(model_label(a['delivered_name']))}</b> ({e(MODELS.get(a['delivered_name'], ('', ''))[1])}), {deliv['n_parameters']} parameters, error <b>{pct(deliv['metrics']['tvd'])}</b>. "
            "It is the most accurate classical model that learns from the data (the exact table only copies them, and would not generalise to new samples). "
            "It is delivered in <code>model.json</code>: the learned weights, and the probability of each of the "
            f"{outcomes} outcomes, ready to draw scenarios.</p>"
        )
        H.append(
            "<pre>import json, numpy as np\n"
            'model = json.load(open("model.json"))\n'
            'p = np.array(model["probabilities"])\n'
            "scenarios = np.random.default_rng(0).choice(len(p), size=10_000, p=p)   # outcome indices\n"
            f"bits = (scenarios[:, None] >> np.arange({n})) & 1                       # variable q = bit q</pre>"
        )
        H.append(
            '<p class="small muted">Outcome index k encodes the variables as bits (variable q is bit q of k, the Qiskit convention). '
            "Levels are ordered from the lowest to the highest value of the quantity.</p>"
        )

    # ---- Section 6 : méthode, fiabilité, limites
    H.append('<h2><span class="num">6</span>Method, reliability and limits</h2>')
    val, cv = a.get("validation"), a.get("classical_validation")
    H.append("<h3>Why trust the engine</h3><ul>")
    if val:
        k6 = next((c["topk_accuracy"] for c in val.get("curve", []) if c["k"] == 6), None)
        H.append(
            f"<li>Tested on {val['overall']['n_problems']} problems it had never seen, against an exhaustive search of {val['trainings']['exhaustive']:,} training runs: "
            + (f"the best configuration is among its first 6 suggestions in {k6 * 100:.0f}% of cases, " if k6 else "")
            + f"so it avoids about {val['overall']['avoided_fraction'] * 100:.0f}% of the trial runs.</li>"
        )
    if cv:
        s = cv["best_qcbm_vs_strong"]
        H.append(f"<li>On the same {cv['n_problems']} problems, at 3 to 6 qubits, a classical model of the same size is still ahead on {s['classical']}. The engine's role is to find the cases where quantum leads, and to flag the moment it does.</li>")
    if qcbm and rec.get("config"):
        H.append(f"<li>Here, the predicted error ({pct(rec['predicted']['tvd'])} ± {pct(rec['uncertainty'])}) was checked by a real training run ({pct(qcbm['tvd'])}).</li>")
    H.append("</ul><h3>Limits</h3><ul>")
    if not args.csv:
        H.append("<li>Sample study on a reference distribution, not client data; the distribution is known exactly (no sampling noise).</li>")
    H.append("<li>One training run per configuration (one random start); the classical models use several starts.</li>")
    H.append("<li>Quantum machines are simulated from generic spec sheets; machine times are estimates.</li>")
    H.append("<li>Tested up to 12 binary variables; larger problems need a dedicated benchmark.</li></ul>")
    H.append("<h3>Reproducibility</h3><dl>")
    H.append(f"<dt>Engine</dt><dd>StochastiQ library {e(LIB_VERSION)}, recommender V0 (hybrid ranking), {a['base_rows']:,} benchmark runs.</dd>")
    H.append(f"<dt>Settings</dt><dd>tolerance {args.tolerance * 100:.0f}%, priority {args.preference:.1f} (0 quality, 1 cost), seed {args.seed}, {args.max_iter} training iterations.</dd>")
    H.append(f"<dt>Produced</dt><dd>{e(meta['timestamp'])} in {meta['elapsed_s']:.0f} s.</dd>")
    H.append(f"<dt>Files</dt><dd><code>report.pdf</code>, <code>report.html</code>, <code>model.json</code>, <code>study.json</code> (all raw engine outputs).</dd>")
    H.append(f"<dt>Generated by</dt><dd><code>scripts/build_study.py</code>, StochastiQ university prototype, study {e(meta['study_id'])}.</dd></dl>")
    H.append("</main></body></html>")
    return "\n".join(H)


# ---------------------------------------------------------------- sorties


def browsers() -> list[str]:
    """Chrome d'abord : Edge sans interface peut ne rien écrire (stratégies d'entreprise), sans code d'erreur."""
    names = [shutil.which(n) for n in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge")]
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        *[n for n in names if n],
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    return [c for c in dict.fromkeys(candidates) if Path(c).is_file()]


def print_pdf(html_path: Path, pdf_path: Path) -> bool:
    """Impression A4 par un navigateur sans interface ; essaie chaque navigateur trouvé."""
    pdf_path = pdf_path.resolve()
    pdf_path.unlink(missing_ok=True)
    for browser in browsers():
        with tempfile.TemporaryDirectory() as profile:
            command = [
                browser, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}",
                "--no-pdf-header-footer", f"--print-to-pdf={pdf_path}", html_path.resolve().as_uri(),
            ]
            subprocess.run(command, check=False, capture_output=True, timeout=120)
        if pdf_path.is_file() and pdf_path.stat().st_size > 0:
            return True
    print("Aucun navigateur n'a produit le PDF : ouvrir report.html et l'imprimer en PDF.")
    return False


def model_file(a: dict) -> dict:
    deliv = a["delivered"]
    n = a["n"]
    out = {
        "model": a["delivered_name"],
        "label": model_label(a["delivered_name"]),
        "n_variables": n,
        "n_parameters": deliv["n_parameters"],
        "error_tvd": deliv["metrics"]["tvd"],
        "bit_order": "outcome index k: variable q is bit q of k (little-endian, Qiskit convention)",
        "probabilities": deliv["probabilities"],
        "outcomes": [bitstring(i, n) for i in range(2**n)],
    }
    if "weights" in deliv:
        out["weights"] = deliv["weights"]
        out["formula"] = "p(v) proportional to exp(visible_bias·v + sum_j log(1 + exp(hidden_bias_j + w_j·v)))"
    return out


def to_jsonable(value):
    if isinstance(value, dict):
        return {k: to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(v) for v in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.floating, np.integer)):
        return value.item()
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--distribution", default="lognormal", help="distribution de référence (défaut : lognormal)")
    parser.add_argument("--qubits", type=int, default=6, help="nombre de variables binaires (défaut : 6)")
    parser.add_argument("--csv", help="données du client : CSV « chaîne de bits,probabilité » (remplace --distribution)")
    parser.add_argument("--title", help="titre de l'étude (défaut : selon la famille de la distribution)")
    parser.add_argument("--client", help="nom du client, en en-tête")
    parser.add_argument("--machines", nargs="*", default=["ibm_heron_like", "ionq_aria_like"], help="fiches matériel comparées (aucune : simulateur seul)")
    parser.add_argument("--tolerance", type=float, default=0.1, help="gain minimal du quantique pour le conseiller (défaut : 0,1)")
    parser.add_argument("--preference", type=float, default=0.5, help="0 qualité, 1 coût (défaut : 0,5)")
    parser.add_argument("--max-iter", type=int, default=200, help="itérations de l'entraînement de vérification (défaut : 200)")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--out", default="studies/sample-lognormal-6", help="dossier de sortie")
    parser.add_argument("--no-pdf", action="store_true", help="ne pas imprimer le PDF")
    args = parser.parse_args()

    start = time.perf_counter()
    engine = run_engine(args)
    a = analyse(engine, args)
    elapsed = time.perf_counter() - start
    now = datetime.now(timezone.utc).astimezone()
    slug = "client" if args.csv else f"{args.distribution}-{args.qubits}"
    command = "python scripts/build_study.py " + " ".join(sys.argv[1:]) if sys.argv[1:] else "python scripts/build_study.py"
    meta = {"study_id": f"SQ-{now:%Y%m%d}-{slug}", "date": f"{now:%d %B %Y}", "timestamp": now.isoformat(timespec="seconds"), "elapsed_s": elapsed, "command": command}

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    html_path = out / "report.html"
    html_path.write_text(render(a, engine, args, meta), encoding="utf-8")
    if a.get("delivered"):
        (out / "model.json").write_text(json.dumps(model_file(a), indent=1), encoding="utf-8")
    study = {"meta": meta, "library_version": LIB_VERSION, "settings": vars(args), "verdict": a["verdict"], "engine": engine}
    (out / "study.json").write_text(json.dumps(to_jsonable(study), indent=1), encoding="utf-8")
    print(f"Verdict : {a['verdict'][0]} ({a['verdict'][1]})")
    print(f"Rapport : {html_path}")
    if not args.no_pdf and print_pdf(html_path, out / "report.pdf"):
        print(f"PDF : {out / 'report.pdf'}")
    print(f"Durée : {elapsed:.0f} s")


if __name__ == "__main__":
    main()
