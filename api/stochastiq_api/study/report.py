"""Rendu de l'étude « Go / No-Go quantique » : synthèse d'une page et rapport complet (HTML pour impression A4).

Utilisé par ``scripts/build_study.py`` (ligne de commande, PDF imprimés par un
navigateur sans interface) et par ``routers/study.py`` (l'application, qui ouvre
les HTML pour l'impression) ; les chiffres viennent de ``analysis.analyse``. Tout le texte des rapports est en
anglais (livrable client). Les graphiques sont des SVG écrits ici, sans
dépendance : le HTML reste autonome.

Couleurs (validées pour les daltonismes courants, sur fond blanc) : émeraude
de la charte pour le modèle quantique, bleu pour le modèle classique livré,
orange foncé pour les machines quantiques ; les autres modèles classiques sont
en gris. Le verdict « NOT YET » est neutre, « GO » est vert.
"""

import html
import math

import numpy as np

from stochastiq import __version__ as LIB_VERSION
from stochastiq.training import mmd_kernel

from .brand import LOGO_PNG_BASE64

MARGIN = 0.10  # règle des 10 % : en deçà, les deux modèles sont équivalents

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
    "independent": ("Independent variables", "treats every binary variable on its own"),
    "chow_liu": ("Chow-Liu tree", "links variables two by two"),
    "autoregressive": ("Autoregressive model", "predicts each variable from the previous ones"),
    "mps": ("Tensor network (MPS)", "the classical twin of a quantum circuit"),
    "rbm": ("Restricted Boltzmann machine", "a small neural network"),
    "exact_table": ("Exact probability table", "stores every probability: exact, but learns nothing"),
    "histogram": ("Empirical histogram", "the frequencies of the training samples, as they are"),
}
METRICS = [
    ("tvd", "Total variation", "share of probability on the wrong outcomes (the error used in this report)"),
    ("kl", "KL divergence", "penalises outcomes that a model misses"),
    ("hellinger", "Hellinger distance", "overall overlap of the two distributions"),
    ("mmd", "MMD", "differences between neighbouring outcomes"),
    ("pair_tvd", "Pairwise correlations", "error on the joint behaviour of every pair of variables"),
]

Q, Q_SOFT, Q_DARK = "#10A37B", "#D1FAE5", "#065F46"
CL, CL_SOFT = "#1D4ED8", "#DBEAFE"
HW, HW_SOFT = "#C2410C", "#FFEDD5"
OTHER, TARGET = "#A8A29E", "#D6D3D1"
INK, INK2, MUTED, RULE = "#1C1917", "#44403C", "#78716C", "#E7E5E4"
DARK, GO = "#0C0A09", "#16A34A"


# ---------------------------------------------------------------- formats


def e(text) -> str:
    return html.escape(str(text))


def ratio(worse: float, better: float) -> float:
    return worse / better if better > 0 else math.inf


def pct(v: float | None) -> str:
    if v is None:
        return "n/a"
    if v <= 0:
        return "0%"
    if v < 1e-4:
        return f"{v * 100:.1g}%"
    return f"{v * 100:.2f}%" if v < 0.01 else f"{v * 100:.1f}%"


SUPERSCRIPT = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


def num(v: float) -> str:
    """Valeur d'une mesure d'erreur : trois chiffres, puissance de dix en exposant sous 10⁻³."""
    if v <= 0:
        return "0"
    if v >= 1e-3:
        return f"{v:.3g}"
    exponent = math.floor(math.log10(v))
    return f"{v / 10**exponent:.1f}×10{str(exponent).translate(SUPERSCRIPT)}"


def lower_first(text: str) -> str:
    """« Restricted Boltzmann machine » → « restricted Boltzmann machine » (noms propres gardés)."""
    return text[:1].lower() + text[1:]


def times(r: float) -> str:
    if not math.isfinite(r):
        return "exact"
    return f"{r:.0f}×" if r >= 10 else f"{r:.1f}×"


def minutes(seconds: float) -> str:
    m = seconds / 60
    if m >= 120:
        return f"{m / 60:,.0f} h"
    return f"{m:,.0f} min" if m >= 1 else f"{seconds:.0f} s"


def model_label(name: str) -> str:
    return MODELS.get(name, (name, ""))[0]


def config_text(config: dict) -> str:
    return f"{config['ansatz'].replace('_', ' ')} circuit, {config['layers']} layer(s), {config['loss'].upper()} loss, {config['optimizer'].capitalize()} optimiser"


def outcome(qcbm: float, classical: float) -> str:
    if qcbm < (1 - MARGIN) * classical:
        return "quantum"
    if qcbm > (1 + MARGIN) * classical:
        return "classical"
    return "equivalent"


# ---------------------------------------------------------------- contrôle par plusieurs métriques


def _metrics(target: np.ndarray, probs: np.ndarray, kernel: np.ndarray, pairs: list) -> dict:
    p = np.clip(np.asarray(probs, dtype=float), 0.0, None)
    t = target
    mask = t > 0
    diff = p - t
    pair = [0.5 * np.abs(np.bincount(i, weights=p, minlength=4) - np.bincount(i, weights=t, minlength=4)).sum() for i in pairs]
    return {
        "tvd": float(0.5 * np.abs(diff).sum()),
        "kl": max(0.0, float((t[mask] * np.log(t[mask] / (p[mask] + 1e-12))).sum())),
        "hellinger": float(np.sqrt(max(0.0, 1.0 - np.sqrt(p * t).sum()))),
        "mmd": float(np.sqrt(max(0.0, diff @ kernel @ diff))),
        "pair_tvd": float(np.mean(pair)) if pair else 0.0,
    }


def metric_check(target: np.ndarray, qcbm_probs: np.ndarray, baselines: dict) -> list[dict]:
    """Le verdict quantique contre classique sous cinq mesures d'erreur (meilleur modèle classique qui apprend, par mesure)."""
    target = np.asarray(target, dtype=float)
    n = int(round(math.log2(target.size)))
    kernel = mmd_kernel(n)
    bits = (np.arange(2**n)[:, None] >> np.arange(n)) & 1
    pairs = [bits[:, i] + 2 * bits[:, j] for i in range(n) for j in range(i + 1, n)]
    q = _metrics(target, qcbm_probs, kernel, pairs)
    learners = {k: _metrics(target, np.array(v["probabilities"]), kernel, pairs) for k, v in baselines.items() if k != "exact_table"}
    rows = []
    for key, label, what in METRICS:
        best = min(learners, key=lambda k: learners[k][key])
        c = learners[best][key]
        rows.append({"key": key, "label": label, "what": what, "qcbm": q[key], "classical": c, "classical_name": best,
                     "outcome": outcome(q[key], c), "ratio": ratio(q[key], c) if q[key] >= c else ratio(c, q[key])})
    return rows


# ---------------------------------------------------------------- graphiques SVG


def _nice_step(span: float, count: int = 4) -> float:
    step = span / count
    magnitude = 10 ** math.floor(math.log10(step))
    return next(m * magnitude for m in (1, 2, 2.5, 5, 10) if m * magnitude >= step)


def edition_suffix(meta: dict, long: bool = False) -> str:
    """Édition trimestrielle du moteur, si l'étude la connaît (études faites dans l'application)."""
    edition = meta.get("edition")
    if not edition:
        return ""
    return f", {'quarterly edition ' if long else 'edition '}{e(edition)}"


def logo(dark: bool = False) -> str:
    """Logo de la charte (image embarquée) ; le même sur fond clair et sombre."""
    return f'<img class="logo" src="data:image/png;base64,{LOGO_PNG_BASE64}" alt="" width="18" height="20">'


def svg_distribution(target: np.ndarray, series: list[tuple[str, np.ndarray, str, str]], h: int = 220) -> str:
    """Barres : la cible ; lignes : les modèles appris."""
    w, left, right, top, bottom = 720, 44, 8, 10, 34
    pw, ph = w - left - right, h - top - bottom
    n = target.size
    vmax = max(float(target.max()), *(float(s[1].max()) for s in series)) * 1.08 if series else float(target.max()) * 1.08
    step = _nice_step(vmax)
    ticks = [i * step for i in range(int(vmax / step) + 1)]
    vmax = max(vmax, ticks[-1])
    bw = pw / n
    y = lambda v: top + ph - v / vmax * ph  # noqa: E731
    parts = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Data and learned models">']
    for t in ticks:
        parts.append(f'<line x1="{left}" x2="{w - right}" y1="{y(t):.1f}" y2="{y(t):.1f}" class="grid"/>')
        parts.append(f'<text x="{left - 6}" y="{y(t) + 3.5:.1f}" text-anchor="end" class="ax">{t * 100:g}%</text>')
    gap = 1.2 if bw > 4 else 0.4
    for i, v in enumerate(target):
        parts.append(f'<rect x="{left + i * bw + gap / 2:.2f}" y="{y(v):.1f}" width="{max(bw - gap, 0.4):.2f}" height="{top + ph - y(v):.1f}" rx="{min(2, bw / 4):.1f}" fill="{TARGET}"/>')
    for _, probs, color, dash in series:
        pts = " ".join(f"{left + (i + 0.5) * bw:.1f},{y(v):.1f}" for i, v in enumerate(probs))
        parts.append(f'<polyline points="{pts}" fill="none" stroke="#fff" stroke-width="4" stroke-linejoin="round"/>')
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2" stroke-dasharray="{dash}" stroke-linejoin="round"/>')
    for i in sorted({0, n // 4, n // 2, 3 * n // 4, n - 1}):
        parts.append(f'<text x="{left + (i + 0.5) * bw:.1f}" y="{h - bottom + 15}" text-anchor="middle" class="ax">{i}</text>')
    parts.append(f'<text x="{left + pw / 2}" y="{h - 4}" text-anchor="middle" class="ax">Outcome (0 to {n - 1}), from low to high values</text>')
    parts.append("</svg>")
    return "".join(parts)


def svg_misses(target: np.ndarray, quantum: np.ndarray, classical: np.ndarray, classical_label: str) -> str:
    """Écart de chaque modèle à la cible, par issue : quantique au-dessus de l'axe, classique en dessous."""
    w, h, left, right, top, bottom = 720, 170, 44, 8, 18, 22
    pw, ph = w - left - right, h - top - bottom
    mid = top + ph / 2
    n = target.size
    dq, dc = np.abs(quantum - target), np.abs(classical - target)
    vmax = max(float(dq.max()), float(dc.max()), 1e-12)
    bw = pw / n
    gap = 1.2 if bw > 4 else 0.4
    s = lambda v: v / vmax * (ph / 2 - 2)  # noqa: E731
    parts = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Error of each model on each outcome">']
    parts.append(f'<text x="{left}" y="11" class="lb" fill="{Q_DARK}">▲ Quantum model: total {pct(0.5 * dq.sum())}</text>')
    parts.append(f'<text x="{w - right}" y="11" text-anchor="end" class="ax">tallest bar: {pct(vmax)} on one outcome</text>')
    for i in range(n):
        x = left + i * bw + gap / 2
        if dq[i] > 0:
            parts.append(f'<rect x="{x:.2f}" y="{mid - s(dq[i]):.2f}" width="{max(bw - gap, 0.4):.2f}" height="{s(dq[i]):.2f}" fill="{Q}"/>')
        if dc[i] > 0:
            parts.append(f'<rect x="{x:.2f}" y="{mid:.2f}" width="{max(bw - gap, 0.4):.2f}" height="{s(dc[i]):.2f}" fill="{CL}"/>')
    parts.append(f'<line x1="{left}" x2="{w - right}" y1="{mid:.1f}" y2="{mid:.1f}" stroke="{INK2}" stroke-width="1"/>')
    parts.append(f'<text x="{left}" y="{h - 6}" class="lb" fill="{CL}">▼ {e(classical_label)}: total {pct(0.5 * dc.sum())}</text>')
    parts.append("</svg>")
    return "".join(parts)


def svg_bars(rows: list[dict], compact: bool = False, floor: float | None = None) -> str:
    """Barres horizontales : erreur de chaque modèle (plus court = meilleur). rows : label, value, color, strong, note.

    ``floor`` : plancher du bruit d'échantillonnage (partie de test), en trait tireté vertical.
    """
    row_h = 23 if compact else 29
    label_w, note_w, w = 205, 118, 720
    top = 16 if floor else 0
    h = top + row_h * len(rows) + 6
    values = sorted((r["value"] for r in rows), reverse=True)
    vmax = values[0] or 1
    # Une erreur bien plus grande que les autres écraserait l'échelle : sa barre est coupée (marque de rupture).
    if len(values) >= 3 and values[1] > 0 and values[0] > 3 * values[1]:
        vmax = values[1] * 1.6
    pw = w - label_w - note_w - 56
    parts = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Error of each model, same size">']
    if floor:
        fx = label_w + min(floor / vmax, 1) * pw
        parts.append(f'<line x1="{fx:.1f}" x2="{fx:.1f}" y1="{top - 2}" y2="{h - 2}" stroke="{MUTED}" stroke-width="1.2" stroke-dasharray="3 3"/>')
        parts.append(f'<text x="{fx:.1f}" y="{top - 5}" text-anchor="middle" class="note">sampling noise {pct(floor)}</text>')
    for i, r in enumerate(rows):
        yc = top + 3 + i * row_h + row_h / 2
        weight = "700" if r["strong"] else "400"
        parts.append(f'<text x="{label_w - 10}" y="{yc + 4:.1f}" text-anchor="end" class="lb" font-weight="{weight}">{e(r["label"])}</text>')
        if r["value"] > 0:
            bar = max(min(r["value"] / vmax, 1.08) * pw, 3)
            parts.append(f'<rect x="{label_w}" y="{yc - 8:.1f}" width="{bar:.1f}" height="16" rx="4" fill="{r["color"]}"/>')
            if r["value"] > vmax * 1.08:
                cut = label_w + bar * 0.82
                parts.append(f'<path d="M{cut - 3:.1f},{yc + 10:.1f} L{cut + 3:.1f},{yc - 10:.1f} M{cut + 3:.1f},{yc + 10:.1f} L{cut + 9:.1f},{yc - 10:.1f}" stroke="#fff" stroke-width="2.5"/>')
            parts.append(f'<text x="{label_w + bar + 7:.1f}" y="{yc + 4:.1f}" class="lb" font-weight="{weight}">{pct(r["value"])}</text>')
        else:
            parts.append(f'<rect x="{label_w}" y="{yc - 8:.1f}" width="2.5" height="16" rx="1" fill="{r["color"]}"/>')
            parts.append(f'<text x="{label_w + 9:.1f}" y="{yc + 4:.1f}" class="lb">0%</text>')
        if r.get("note"):
            parts.append(f'<text x="{w - 2}" y="{yc + 4:.1f}" text-anchor="end" class="note" font-weight="{weight}">{e(r["note"])}</text>')
    parts.append("</svg>")
    return "".join(parts)


def svg_training(history: list[float], loss: str) -> str:
    """Courbe d'apprentissage : perte contre itérations (échelle logarithmique)."""
    w, h, left, right, top, bottom = 340, 170, 46, 10, 12, 32
    pw, ph = w - left - right, h - top - bottom
    values = [max(float(v), 1e-12) for v in history]
    lo, hi = math.floor(math.log10(min(values))), math.ceil(math.log10(max(values)))
    hi = max(hi, lo + 1)
    x = lambda i: left + i / max(len(values) - 1, 1) * pw  # noqa: E731
    y = lambda v: top + ph - (math.log10(v) - lo) / (hi - lo) * ph  # noqa: E731
    parts = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Training curve">']
    every = 1 if hi - lo <= 5 else 2
    for k in range(lo, hi + 1):
        parts.append(f'<line x1="{left}" x2="{w - right}" y1="{y(10**k):.1f}" y2="{y(10**k):.1f}" class="grid"/>')
        if (k - lo) % every == 0:
            parts.append(f'<text x="{left - 6}" y="{y(10**k) + 3.5:.1f}" text-anchor="end" class="ax">10<tspan dy="-4" font-size="7">{k}</tspan></text>')
    for i in sorted({0, len(values) // 2, len(values) - 1}):
        parts.append(f'<text x="{x(i):.1f}" y="{h - bottom + 14}" text-anchor="middle" class="ax">{i}</text>')
    parts.append(f'<text x="{left + pw / 2}" y="{h - 3}" text-anchor="middle" class="ax">Training step</text>')
    pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(values))
    parts.append(f'<polyline points="{pts}" fill="none" stroke="{Q}" stroke-width="2" stroke-linejoin="round"/>')
    parts.append(f'<text x="{w - right}" y="{top + 10}" text-anchor="end" class="ax">{e(loss.upper())} loss, log scale</text>')
    parts.append("</svg>")
    return "".join(parts)


def svg_prediction(predicted: float, uncertainty: float, measured: float | None, classical: float | None) -> str:
    """Erreur prédite (plage) et mesurée du modèle quantique, avec le meilleur modèle classique pour l'échelle.

    Les étiquettes sont dans une légende fixe sous l'axe : elles ne se chevauchent pas quand les valeurs sont proches.
    """
    w, h, left, right = 340, 104, 12, 12
    pw = w - left - right
    vals = [predicted + uncertainty] + [v for v in (measured, classical) if v is not None]
    vmax = max(vals) * 1.15
    step = _nice_step(vmax, 4)
    vmax = math.ceil(vmax / step) * step
    x = lambda v: left + v / vmax * pw  # noqa: E731
    yb = 18
    parts = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Predicted and measured error">']
    parts.append(f'<line x1="{left}" x2="{w - right}" y1="{yb}" y2="{yb}" stroke="{RULE}" stroke-width="6" stroke-linecap="round"/>')
    lo, hi = max(predicted - uncertainty, 0), predicted + uncertainty
    parts.append(f'<rect x="{x(lo):.1f}" y="{yb - 7}" width="{max(x(hi) - x(lo), 4):.1f}" height="14" rx="7" fill="{Q_SOFT}" stroke="{Q}" stroke-width="1"/>')
    if classical is not None:
        parts.append(f'<circle cx="{x(classical):.1f}" cy="{yb}" r="5" fill="{CL}" stroke="#fff" stroke-width="2"/>')
    if measured is not None:
        parts.append(f'<circle cx="{x(measured):.1f}" cy="{yb}" r="6" fill="{Q}" stroke="#fff" stroke-width="2"/>')
    for k in range(int(round(vmax / step)) + 1):
        v = k * step
        parts.append(f'<text x="{x(v):.1f}" y="{yb + 22}" text-anchor="middle" class="ax">{v * 100:g}%</text>')
    legend = [(f'<rect x="{left}" y="{{y}}" width="16" height="9" rx="4.5" fill="{Q_SOFT}" stroke="{Q}"/>', f"predicted {pct(predicted)} ± {pct(uncertainty)}", Q_DARK, "400")]
    if measured is not None:
        legend.append((f'<circle cx="{left + 8}" cy="{{cy}}" r="5" fill="{Q}"/>', f"measured {pct(measured)}", Q_DARK, "700"))
    if classical is not None:
        legend.append((f'<circle cx="{left + 8}" cy="{{cy}}" r="4.5" fill="{CL}"/>', f"best classical {pct(classical)}", CL, "400"))
    for i, (mark, text, color, weight) in enumerate(legend):
        ly = yb + 40 + i * 15
        parts.append(mark.replace("{y}", f"{ly - 4.5:.1f}").replace("{cy}", f"{ly:.1f}"))
        parts.append(f'<text x="{left + 24}" y="{ly + 4:.1f}" class="lb" font-weight="{weight}" fill="{color}">{e(text)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def svg_hw_dots(rows: list[dict]) -> str:
    """Erreur attendue (échelle log), une ligne par machine ; rows : label, values, color, kind."""
    w, row_h, left, right, top = 720, 34, 190, 60, 8
    h = top + row_h * len(rows) + 26
    values = [v for r in rows for v in r["values"] if v > 0]
    lo, hi = math.floor(math.log10(min(values) * 0.8)), math.ceil(math.log10(max(values) * 1.2))
    pw = w - left - right
    x = lambda v: left + (math.log10(max(v, 10**lo)) - lo) / (hi - lo) * pw  # noqa: E731
    parts = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Expected error by machine">']
    for k in range(lo, hi + 1):
        v = 10**k
        parts.append(f'<line x1="{x(v):.1f}" x2="{x(v):.1f}" y1="{top}" y2="{h - 22}" class="grid"/>')
        parts.append(f'<text x="{x(v):.1f}" y="{h - 8}" text-anchor="middle" class="ax">{v * 100:g}%</text>')
    for i, r in enumerate(rows):
        yc = top + i * row_h + row_h / 2
        parts.append(f'<text x="{left - 12}" y="{yc + 4:.1f}" text-anchor="end" class="lb" font-weight="{700 if r.get("strong") else 400}">{e(r["label"])}</text>')
        parts.append(f'<line x1="{left}" x2="{w - right}" y1="{yc:.1f}" y2="{yc:.1f}" stroke="{RULE}"/>')
        best = min(r["values"]) if r["values"] else None
        for v in sorted(r["values"], reverse=True):
            big = v == best
            parts.append(f'<circle cx="{x(v):.1f}" cy="{yc:.1f}" r="{6.5 if big else 4}" fill="{r["color"] if big else "#fff"}" stroke="{r["color"]}" stroke-width="{2 if big else 1.6}"/>')
        if best is not None:
            parts.append(f'<text x="{w - right + 8}" y="{yc + 4:.1f}" class="lb" font-weight="700">{pct(best)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def svg_hw_time(rows: list[tuple[str, float, float]]) -> str:
    """Temps machine d'un entraînement complet, plage par machine (échelle log)."""
    w, row_h, left, right, top = 720, 30, 210, 120, 6
    h = top + row_h * len(rows) + 24
    vals = [v for _, a, b in rows for v in (a, b) if v > 0]
    lo, hi = math.log10(min(vals) * 0.6), math.log10(max(vals) * 1.6)
    pw = w - left - right
    x = lambda v: left + (math.log10(v) - lo) / (hi - lo) * pw  # noqa: E731
    parts = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Machine time per training run">']
    for label, secs in (("1 min", 60), ("10 min", 600), ("1 h", 3600), ("10 h", 36000), ("1 day", 86400), ("1 week", 604800)):
        if 10**lo <= secs <= 10**hi:
            parts.append(f'<line x1="{x(secs):.1f}" x2="{x(secs):.1f}" y1="{top}" y2="{h - 20}" class="grid"/>')
            parts.append(f'<text x="{x(secs):.1f}" y="{h - 6}" text-anchor="middle" class="ax">{label}</text>')
    for i, (label, a, b) in enumerate(rows):
        yc = top + i * row_h + row_h / 2
        parts.append(f'<text x="{left - 12}" y="{yc + 4:.1f}" text-anchor="end" class="lb">{e(label)}</text>')
        x0, x1 = x(a), max(x(b), x(a) + 6)
        parts.append(f'<rect x="{x0:.1f}" y="{yc - 7:.1f}" width="{x1 - x0:.1f}" height="14" rx="7" fill="{HW_SOFT}" stroke="{HW}" stroke-width="1.4"/>')
        parts.append(f'<text x="{x1 + 8:.1f}" y="{yc + 4:.1f}" class="lb">{minutes(a)} – {minutes(b)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def svg_scaling(data: dict, title: str) -> str:
    """Erreur (échelle logarithmique) contre le nombre de variables : quantique et meilleur classique."""
    w, h, left, right, top, bottom = 340, 196, 46, 12, 26, 32
    pw, ph = w - left - right, h - top - bottom
    values = [v for v in data["qcbm"] + data["classical"] if v and v > 0]
    lo, hi = math.floor(math.log10(min(values))), math.ceil(math.log10(max(values)))
    hi = max(hi, lo + 1)
    xs = data["n"]
    x = lambda n: left + (n - xs[0]) / max(xs[-1] - xs[0], 1) * pw  # noqa: E731
    y = lambda v: top + ph - (math.log10(max(v, 10**lo)) - lo) / (hi - lo) * ph  # noqa: E731
    parts = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{e(title)}">', f'<text x="{left}" y="14" class="lb" font-weight="700">{e(title)}</text>']
    for k in range(lo, hi + 1):
        v = 10**k
        parts.append(f'<line x1="{left}" x2="{w - right}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="grid"/>')
        parts.append(f'<text x="{left - 6}" y="{y(v) + 3.5:.1f}" text-anchor="end" class="ax">{v * 100:g}%</text>')
    for n in xs:
        parts.append(f'<text x="{x(n):.1f}" y="{h - bottom + 14}" text-anchor="middle" class="ax">{n}</text>')
    parts.append(f'<text x="{left + pw / 2}" y="{h - 3}" text-anchor="middle" class="ax">Number of variables</text>')
    for key, color in (("classical", CL), ("qcbm", Q)):
        pts = " ".join(f"{x(n):.1f},{y(v):.1f}" for n, v in zip(xs, data[key]) if v)
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.2"/>')
        parts += [f'<circle cx="{x(n):.1f}" cy="{y(v):.1f}" r="3.6" fill="{color}" stroke="#fff" stroke-width="1.5"/>' for n, v in zip(xs, data[key]) if v]
    parts.append("</svg>")
    return "".join(parts)


def svg_cover_art(target: np.ndarray) -> str:
    """Les données elles-mêmes, en motif de couverture."""
    w, h = 720, 210
    n = target.size
    bw = w / n
    vmax = float(target.max()) or 1
    gap = 2 if bw > 6 else 0.6
    bars = "".join(
        f'<rect x="{i * bw + gap / 2:.2f}" y="{h - v / vmax * (h - 4):.1f}" width="{max(bw - gap, 0.5):.2f}" height="{v / vmax * (h - 4):.1f}" rx="{min(3, bw / 4):.1f}" fill="{Q}" opacity="{0.35 + 0.65 * v / vmax:.2f}"/>'
        for i, v in enumerate(target)
    )
    return f'<svg viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true">{bars}</svg>'


def verdict_scale(choice: str) -> str:
    """Les trois issues possibles de l'étude, celle retenue en évidence."""
    steps = [("classical", "Classical"), ("simulator", "Quantum · simulator"), ("quantum_hardware", "Quantum · hardware")]
    cells = "".join(f'<span class="{"on" if key == choice else ""}">{label}</span>' for key, label in steps)
    return f'<div class="scale">{cells}</div>'


# ---------------------------------------------------------------- feuille de style

CSS = """
:root { --q: %(q)s; --q-soft: %(q_soft)s; --q-dark: %(q_dark)s; --c: %(c)s; --c-soft: %(c_soft)s; --hw: %(hw)s; --hw-soft: %(hw_soft)s;
  --ink: %(ink)s; --ink2: %(ink2)s; --muted: %(muted)s; --rule: %(rule)s; --dark: %(dark)s; --go: %(go)s;
  --serif: "Iowan Old Style", "Palatino Linotype", Palatino, "Book Antiqua", Georgia, serif;
  --sans: "Segoe UI", system-ui, -apple-system, Roboto, "Helvetica Neue", Arial, sans-serif;
  --mono: ui-monospace, "Cascadia Mono", Consolas, "SFMono-Regular", Menlo, monospace; }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; background: #E7E5E4; color: var(--ink); font: 10pt/1.48 var(--sans); }
h1, h2, h3 { font-family: var(--serif); font-weight: 700; color: var(--ink); }
p { margin: 5px 0; }
b, strong { font-weight: 650; }
code { font: 8.8pt var(--mono); background: #F5F5F4; padding: 0 3px; border-radius: 3px; }
.mono { font-family: var(--mono); }
.muted { color: var(--muted); }
.small { font-size: 8.6pt; }
img.logo { display: inline-block; width: 16px; height: 18px; vertical-align: -3px; margin-right: 7px; }
svg { display: block; width: 100%%; height: auto; font-family: var(--sans); }
svg .ax { font-size: 9.5px; fill: var(--muted); }
svg .lb { font-size: 11.5px; fill: var(--ink); }
svg .note { font-size: 10.5px; fill: var(--muted); }
svg .grid { stroke: #EEECEA; stroke-width: 1; }
.legend { display: flex; flex-wrap: wrap; gap: 16px; font-size: 8.6pt; color: var(--ink2); margin: 2px 0 6px; }
.legend i { display: inline-block; width: 18px; height: 0; border-top: 2.5px solid; vertical-align: middle; margin-right: 6px; }
.legend i.sq { width: 11px; height: 11px; border: 0; border-radius: 2px; }
.legend i.dash { border-top-style: dashed; }
.kicker { font: 600 8pt var(--mono); letter-spacing: .14em; text-transform: uppercase; color: var(--q-dark); }

/* bandeau verdict */
.hero { display: grid; grid-template-columns: 175px 1fr; gap: 20px; align-items: center; background: var(--dark); color: #F5F5F4; border-radius: 12px; padding: 16px 20px; }
.hero .tag { font: 800 25pt/1 var(--sans); letter-spacing: .02em; color: #fff; border-right: 1px solid rgba(255,255,255,.22); padding-right: 16px; }
.hero .tag small { display: block; margin-top: 8px; font: 600 9pt/1.3 var(--sans); letter-spacing: 0; color: #D6D3D1; }
.hero.go .tag small { color: #4ADE80; }
.hero .big { font: 600 12.5pt/1.38 var(--sans); color: #fff; margin: 0 0 4px; }
.hero .big em { font-style: normal; color: #6EE7B7; }
.hero p { color: #D6D3D1; font-size: 9.6pt; }
.scale { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; margin-top: 10px; }
.scale span { font: 600 7.8pt var(--mono); letter-spacing: .04em; text-transform: uppercase; text-align: center; padding: 5px 4px; border-radius: 4px; background: rgba(255,255,255,.07); color: #78716C; }
.scale span.on { background: #E7E5E4; color: var(--dark); }
.hero.go .scale span.on { background: #4ADE80; }

/* cartes et chiffres clés */
.card { border: 1px solid var(--rule); border-radius: 10px; padding: 11px 14px; background: #fff; break-inside: avoid; }
.cardhead { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; margin-bottom: 4px; }
.cardhead b { font-family: var(--serif); font-size: 11.5pt; }
.cardhead span { font-size: 8.4pt; color: var(--muted); }
.kpis { display: grid; gap: 9px; }
.kpis.k4 { grid-template-columns: repeat(4, 1fr); }
.kpis.k3 { grid-template-columns: repeat(3, 1fr); }
.kpi { border-radius: 10px; padding: 9px 12px 10px; background: #FAFAF9; border: 1px solid var(--rule); border-top: 3px solid var(--muted); }
.kpi .v { display: block; font: 700 17pt/1.15 var(--sans); color: var(--ink); white-space: nowrap; }
.kpi .l { display: block; font: 600 7.6pt var(--mono); letter-spacing: .06em; text-transform: uppercase; color: var(--muted); margin-bottom: 3px; }
.kpi .s { display: block; font-size: 8.3pt; color: var(--ink2); line-height: 1.35; margin-top: 2px; }
.kpi.q { border-top-color: var(--q); } .kpi.q .v { color: var(--q-dark); }
.kpi.c { border-top-color: var(--c); } .kpi.c .v { color: var(--c); }
.kpi.hw { border-top-color: var(--hw); } .kpi.hw .v { color: var(--hw); }
.cols { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.cols3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
.steps { list-style: none; counter-reset: s; padding: 0; margin: 6px 0 0; }
.steps li { counter-increment: s; position: relative; padding: 0 0 7px 30px; font-size: 9.2pt; line-height: 1.4; }
.steps li::before { content: counter(s); position: absolute; left: 0; top: 0; width: 20px; height: 20px; border-radius: 50%%; background: var(--dark); color: #fff; font: 700 9pt/20px var(--sans); text-align: center; }
.steps li b { display: block; }
.check { width: 100%%; border-collapse: collapse; font-size: 8.8pt; margin-top: 4px; }
.check td { padding: 4px 4px; border-bottom: 1px solid #F0EEEC; line-height: 1.25; }
.check .small { font-size: 7.6pt; }
.check td.r { text-align: right; white-space: nowrap; }
.pill { display: inline-block; font: 700 7.4pt var(--mono); letter-spacing: .04em; text-transform: uppercase; padding: 2px 7px; border-radius: 99px; white-space: nowrap; }
.pill.classical { background: var(--c-soft); color: #1E40AF; }
.pill.quantum { background: var(--q-soft); color: var(--q-dark); }
.pill.equivalent { background: #F5F5F4; color: var(--ink2); }
.note-box { background: #FAFAF9; border-left: 3px solid var(--q); border-radius: 0 8px 8px 0; padding: 8px 12px; font-size: 9pt; margin: 8px 0; }
.note-box.c { border-left-color: var(--c); }
.note-box.hw { border-left-color: var(--hw); }

/* ---------------- synthèse d'une page */
.one { width: 210mm; height: 297mm; padding: 9mm 12mm 8mm; margin: 0 auto; background: #fff; display: flex; flex-direction: column; gap: 8px; overflow: hidden; }
.one .hero { padding: 13px 18px; }
.one .hero .big { font-size: 12pt; }
.one .card { padding: 9px 13px; }
.band { display: flex; justify-content: space-between; align-items: center; background: var(--dark); color: #F5F5F4; border-radius: 10px; padding: 9px 14px; font-size: 8.4pt; }
.band b { font: 700 10.5pt var(--sans); letter-spacing: .01em; }
.band .mono { color: #A8A29E; font-size: 7.8pt; letter-spacing: .05em; }
.sample { background: #ECFDF5; border: 1px solid #A7F3D0; color: #064E3B; border-radius: 8px; padding: 5px 11px; font-size: 8.4pt; }
.titleblock h1 { font-size: 21pt; line-height: 1.12; margin: 3px 0 3px; }
.titleblock p { margin: 0; color: var(--ink2); font-size: 9.6pt; }
.one .foot { margin-top: auto; display: flex; justify-content: space-between; gap: 16px; border-top: 1px solid var(--rule); padding-top: 7px; font-size: 7.9pt; color: var(--muted); }
.one .foot b { color: var(--ink2); }

/* ---------------- rapport complet */
@page { size: A4; margin: 17mm 16mm 17mm;
  @top-left { content: "StochastiQ · Quantum Benchmark Study"; font: 600 7.5pt "Segoe UI", sans-serif; color: #78716C; letter-spacing: .04em; }
  @top-right { content: "%(header_right)s"; font: 7.5pt "Segoe UI", sans-serif; color: #A8A29E; }
  @bottom-left { content: "%(footer_left)s"; font: 7.5pt "Segoe UI", sans-serif; color: #A8A29E; }
  @bottom-right { content: counter(page) " / " counter(pages); font: 600 7.5pt "Segoe UI", sans-serif; color: #78716C; } }
@page cover { margin: 0; @top-left { content: none; } @top-right { content: none; } @bottom-left { content: none; } @bottom-right { content: none; } }
@page single { margin: 0; @top-left { content: none; } @top-right { content: none; } @bottom-left { content: none; } @bottom-right { content: none; } }
.one { page: single; }
.report { max-width: 210mm; margin: 0 auto; background: #fff; }
@media screen { .report section.pg { padding: 16mm; border-bottom: 10px solid #E7E5E4; } .one { margin: 20px auto; box-shadow: 0 2px 20px rgba(0,0,0,.12); } }
@media print { body { background: #fff; } .one { margin: 0; } }
section.pg { break-before: page; }
.cover { page: cover; height: 297mm; background: var(--dark); color: #F5F5F4; padding: 18mm 18mm 16mm; display: flex; flex-direction: column; position: relative; overflow: hidden; }
.cover .brand { display: flex; align-items: center; font: 700 12pt var(--sans); }
.cover .brand img.logo { width: 22px; height: 25px; }
.cover .art { position: absolute; left: 0; right: 0; bottom: 42mm; height: 96mm; opacity: .9; }
.cover .art svg { height: 100%%; }
.cover .titles { margin-top: 38mm; }
.cover .kicker { color: var(--q); font-size: 9pt; }
.cover h1 { color: #fff; font-size: 34pt; line-height: 1.08; margin: 10px 0 10px; max-width: 165mm; }
.cover .sub { font: 400 15pt var(--serif); color: #D6D3D1; margin: 0; }
.cover .chip { display: inline-flex; align-items: center; gap: 10px; margin-top: 20px; background: #E7E5E4; color: var(--dark); border-radius: 99px; padding: 7px 16px; font: 800 12pt var(--sans); letter-spacing: .03em; }
.cover .chip.go { background: #4ADE80; }
.cover .chip small { font: 600 9pt var(--sans); letter-spacing: 0; }
.cover .meta { margin-top: auto; display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; border-top: 1px solid rgba(255,255,255,.16); padding-top: 12px; position: relative; }
.cover .meta div span { display: block; font: 600 7.4pt var(--mono); letter-spacing: .1em; text-transform: uppercase; color: #78716C; margin-bottom: 3px; }
.cover .meta div { font-size: 9.4pt; color: #E7E5E4; }
.cover .disclaimer { position: relative; margin-top: 12px; font-size: 8.3pt; color: #A8A29E; }
.sechead { display: flex; align-items: baseline; gap: 12px; margin: 0 0 6px; }
.sechead .n { font: 700 9pt var(--mono); color: #fff; background: var(--dark); border-radius: 6px; padding: 3px 8px; }
.sechead h2 { font-size: 19pt; margin: 0; }
.inshort { background: var(--q-soft); border-radius: 8px; padding: 8px 12px; font-size: 9.6pt; margin: 8px 0 12px; color: #064E3B; }
.inshort b { font: 700 7.8pt var(--mono); letter-spacing: .08em; text-transform: uppercase; margin-right: 8px; color: var(--q-dark); }
.report h3 { font-size: 12pt; margin: 14px 0 4px; }
.report figure { margin: 8px 0 4px; break-inside: avoid; }
.report figcaption { font-size: 8.4pt; color: var(--muted); margin-top: 3px; }
.report table.data { width: 100%%; border-collapse: collapse; font-size: 9pt; margin: 6px 0; break-inside: avoid; }
.report table.data th { text-align: left; font: 600 7.4pt var(--mono); text-transform: uppercase; letter-spacing: .06em; color: var(--muted); border-bottom: 1.5px solid var(--ink); padding: 4px 6px; }
.report table.data td { border-bottom: 1px solid #EEECEA; padding: 5px 6px; vertical-align: top; }
.report table.data td.r, .report table.data th.r { text-align: right; white-space: nowrap; }
.report table.data tr.q td { background: #ECFDF5; }
.report table.data tr.c td { background: #EFF6FF; font-weight: 600; }
.swatch { display: inline-block; width: 9px; height: 9px; border-radius: 2px; margin-right: 6px; vertical-align: 0; }
.cfg { display: grid; grid-template-columns: repeat(5, 1fr); gap: 0; border: 1px solid var(--rule); border-radius: 10px; overflow: hidden; margin: 6px 0; }
.cfg div { padding: 7px 10px; border-right: 1px solid var(--rule); font-size: 9.4pt; }
.cfg div:last-child { border-right: 0; }
.cfg span { display: block; font: 600 7.2pt var(--mono); letter-spacing: .08em; text-transform: uppercase; color: var(--muted); }
.find { border-radius: 10px; padding: 10px 12px; background: #FAFAF9; border: 1px solid var(--rule); font-size: 9pt; }
.find .v { display: block; font: 700 15pt var(--sans); margin-bottom: 2px; }
.find.q .v { color: var(--q-dark); } .find.c .v { color: var(--c); } .find.hw .v { color: var(--hw); }
.reco { border-radius: 10px; padding: 10px 12px; border: 1px solid var(--rule); font-size: 9pt; }
.reco span { display: block; font: 700 7.6pt var(--mono); letter-spacing: .1em; text-transform: uppercase; margin-bottom: 3px; }
.reco.now span { color: var(--c); } .reco.next span { color: var(--q-dark); } .reco.watch span { color: var(--hw); }
.toc { columns: 2; column-gap: 20px; font-size: 9.4pt; padding: 0; list-style: none; margin: 4px 0; }
.toc li { padding: 4px 0; border-bottom: 1px dotted #D6D3D1; break-inside: avoid; }
.toc li b { font-family: var(--mono); color: var(--q-dark); margin-right: 8px; }
.cond { display: grid; grid-template-columns: 1fr 1fr; gap: 9px; }
.cond div { border: 1px solid var(--rule); border-radius: 10px; padding: 9px 12px; font-size: 9pt; }
.cond div b { display: block; font-family: var(--serif); font-size: 10.5pt; margin-bottom: 2px; }
.cond .gap { display: block; margin-top: 5px; font: 600 8pt var(--mono); color: var(--q-dark); }
pre { background: var(--dark); color: #E7E5E4; border-radius: 8px; padding: 10px 12px; font: 8.4pt/1.5 var(--mono); white-space: pre-wrap; margin: 6px 0; }
dl.kv { display: grid; grid-template-columns: 120px 1fr; gap: 4px 12px; font-size: 9pt; margin: 6px 0; }
dl.kv dt { font-weight: 650; } dl.kv dd { margin: 0; }
ul.plain { margin: 4px 0; padding-left: 18px; font-size: 9.4pt; } ul.plain li { margin: 3px 0; }
"""


def css(header_right: str, footer_left: str) -> str:
    quote = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')  # noqa: E731
    return CSS % {"q": Q, "q_soft": Q_SOFT, "q_dark": Q_DARK, "c": CL, "c_soft": CL_SOFT, "hw": HW, "hw_soft": HW_SOFT, "ink": INK, "ink2": INK2,
                  "muted": MUTED, "rule": RULE, "dark": DARK, "go": GO, "header_right": quote(header_right), "footer_left": quote(footer_left)}


# ---------------------------------------------------------------- contenu commun


def _texts(a: dict, args) -> dict:
    """Phrases et chiffres partagés par la synthèse et le rapport."""
    n = a["n"]
    rec = a["rec"]
    qcbm, deliv = a.get("qcbm"), a.get("delivered")
    t = {"title": args.title or FAMILY_TITLES.get(a["family"], a["family"]), "n": n, "outcomes": 2**n}
    # Échantillons : le titre compte les variables du client ; sinon les variables binaires.
    t["heading"] = t["title"] if a.get("n_vars") else f"{t['title']}, {n} variables"
    t["lead"] = (f"{a['holdout']['rows'] if a.get('holdout') else a['rows']:,} samples of {a['n_vars']} variables, {2 ** (n // a['n_vars'])} levels each: {2**n} possible outcomes."
                 if a.get("n_vars") else f"{2**n} possible outcomes.")
    tag, sub = a["verdict"]
    t["tag"], t["sub"] = tag, sub
    t["cls"] = "go" if tag == "GO" else ""
    decision = (a.get("decision") or {}).get("choice")
    hw_choice = (a.get("hw_decision") or {}).get("choice")
    t["choice"] = "quantum_hardware" if decision == "simulator" and hw_choice == "quantum_hardware" else decision or ""
    t["delivered_label"] = model_label(a["delivered_name"]) if deliv else None
    held = a.get("holdout")
    if qcbm and deliv and held:
        _holdout_texts(a, t, held)
    elif qcbm and deliv:
        q, c = qcbm["tvd"], deliv["metrics"]["tvd"]
        # Face au meilleur modèle classique qui apprend (le modèle livré) ; la table exacte est traitée à part.
        t["vs_learner"] = outcome(q, c)
        t["gain"] = ratio(q, c) if q >= c else ratio(c, q)
        t["table_fits"] = "exact_table" in a["baselines"]
        stored = (f"at this size the data fit in an exact table of {t['outcomes'] - 1} numbers, within the same budget: storing them is simpler than training any model."
                  if t["table_fits"] else "")
        if t["vs_learner"] == "classical":
            t["headline"] = f"Today, a classical model of the same size is <em>{times(t['gain'])} more accurate</em> than the best quantum model."
        elif t["vs_learner"] == "quantum" and t["choice"] == "classical" and t["table_fits"]:
            t["headline"] = f"The quantum model edges out every classical model that learns (<em>{pct(q)}</em> against {pct(c)}), but {stored}"
        elif t["vs_learner"] == "quantum":
            t["headline"] = f"The quantum model beats every classical model of the same size: error <em>{pct(q)}</em> against {pct(c)}."
        else:
            t["headline"] = "The quantum model and the best classical model of the same size are <em>equivalent</em> (within 10%)" + (f"; {stored}" if t["table_fits"] and t["choice"] == "classical" else ".")
        if t["vs_learner"] == "classical":
            t["key_classical"] = f"a classical model of the same size, {times(t['gain'])} more accurate than the quantum model."
        elif t["vs_learner"] == "quantum":
            t["key_classical"] = f"a classical model of the same size; the quantum model is {times(t['gain'])} more accurate."
        else:
            t["key_classical"] = "a classical model of the same size, as accurate as the quantum model (within 10%)."
        if t["vs_learner"] == "classical":
            t["short2"] = "At that size, a classical model is ahead."
        elif t["vs_learner"] == "quantum":
            t["short2"] = "Among models that learn, the quantum model is ahead" + ("; but the data also fit in an exact table within the same budget." if t["table_fits"] else ".")
        else:
            t["short2"] = "At that size, the quantum and the best classical model are equivalent."
    else:
        t["headline"] = e(rec.get("message") or "The benchmark database holds no comparable configuration: run a benchmark on your data.")
    if a.get("best_machine_tvd") and rec.get("predicted"):
        t["noise"] = ratio(a["best_machine_tvd"], rec["predicted"]["tvd"])
        # Les deux chiffres sont des prédictions du moteur (sans bruit, puis avec) : pas l'erreur mesurée à l'entraînement.
        t["hw_line"] = (f"On today's quantum computers, the engine expects noise to raise the quantum model's {'training ' if a.get('holdout') else ''}error "
                        f"from {pct(rec['predicted']['tvd'])} (its noiseless prediction) to {pct(a['best_machine_tvd'])} ({times(t['noise'])}): simulation is the place to develop it.")
    return t


def _holdout_texts(a: dict, t: dict, held: dict) -> None:
    """Phrases du mode échantillons : tout est mesuré sur la partie de test."""
    q, c = a["qcbm"]["tvd"], a["delivered"]["metrics"]["tvd"]
    t["vs_learner"] = outcome(q, c)
    t["gain"] = ratio(q, c) if q >= c else ratio(c, q)
    t["table_fits"] = False
    clear = held["confidence"] >= 0.9
    t["clear"] = clear
    unseen = "On data the models never saw"
    # « Proche du plancher » seulement si c'est vrai : un modèle appris sur peu d'échantillons reste souvent bien au-dessus.
    near = max(q, c) <= 1.25 * held["floor"]
    unresolved = (f": the lead changes from one random split of the samples to the next." if held["splits"] > 1
                  else f": a gap too small to resolve on {held['test_rows']:,} test samples.")
    noise = (f", both close to the {pct(held['floor'])} that sampling noise alone gives on {held['test_rows']:,} test samples." if near
             else unresolved if not clear else " (within 10%).")
    if t["vs_learner"] == "classical" and clear:
        t["headline"] = f"{unseen}, a classical model of the same size is <em>{times(t['gain'])} more accurate</em> than the best quantum model."
        t["key_classical"] = f"a classical model of the same size, {times(t['gain'])} more accurate than the quantum model on the test samples."
        t["short2"] = "On the test samples, a classical model is ahead."
    elif t["vs_learner"] == "quantum" and clear:
        t["headline"] = f"{unseen}, the quantum model beats every classical model of the same size: error <em>{pct(q)}</em> against {pct(c)}."
        t["key_classical"] = f"a classical model of the same size; on the test samples the quantum model is {times(t['gain'])} more accurate."
        t["short2"] = "On the test samples, the quantum model is ahead."
    else:
        t["headline"] = f"{unseen}, the quantum model and the best classical model are <em>equivalent</em>: {pct(q)} against {pct(c)}{noise}"
        t["key_classical"] = "a classical model of the same size, as accurate as the quantum model on the test samples."
        t["short2"] = "On the test samples, the quantum and the best classical model cannot be told apart."


def _data_note(args, a: dict) -> str:
    """Bandeau d'en-tête : nature des données (référence, exemple, client) et partie de test."""
    held = a.get("holdout")
    test = ("" if not held else
            f"<b>Tested on unseen data, {held['splits']} times.</b> {held['test_rows']:,} of the {held['rows']:,} samples were set aside at random before training, "
            f"with {held['splits']} different random splits; every error below is the average over the {held['splits']} splits." if held["splits"] > 1 else
            f"<b>Tested on unseen data.</b> {held['test_rows']:,} of the {held['rows']:,} samples were set aside at random before training; every error below is measured on them.")
    if not args.csv:
        return '<b>Sample study</b> on a public reference distribution, not client data. Every number comes from a real run of the StochastiQ engine.'
    if getattr(args, "example_data", False):
        return "<b>Illustrative data</b>, generated for this example, not client data. " + (test or "Every number comes from a real run of the StochastiQ engine.")
    return test


def _model_rows(a: dict) -> list[dict]:
    """Lignes du graphique « erreur de chaque modèle », triées, avec le rapport au modèle quantique."""
    qcbm = a["qcbm"]
    rows = [("qcbm", qcbm["tvd"])] + [(k, v["metrics"]["tvd"]) for k, v in a["baselines"].items()]
    rows.sort(key=lambda r: r[1])
    out = []
    for name, tvd in rows:
        if name == "qcbm":
            color, note = Q, "reference"
        elif name == a["delivered_name"]:
            color, note = CL, None
        else:
            color, note = OTHER, None
        if name == "exact_table":
            note = "copies the data"
        elif note is None and qcbm["tvd"] > 0 and abs(tvd / qcbm["tvd"] - 1) < 0.05:
            note = "about the same"
        elif note is None:
            note = f"{times(ratio(qcbm['tvd'], tvd))} better" if tvd < qcbm["tvd"] else f"{times(ratio(tvd, qcbm['tvd']))} worse"
        out.append({"name": name, "label": model_label(name), "value": tvd, "color": color, "strong": name in ("qcbm", a["delivered_name"]), "note": note})
    return out


def pill(r: dict) -> str:
    """Qui est devant sous une mesure, et de combien."""
    gap = f" · {times(r['ratio'])}" if r["outcome"] != "equivalent" else ""
    return f'<span class="pill {r["outcome"]}">{r["outcome"]}{gap}</span>'


def _robustness(held: dict) -> str:
    """Le verdict tient-il si la partie de test change ? (autres partages, sinon rééchantillonnage)"""
    side = "quantum" if held["ahead"] == "quantum" else "classical"
    if held["splits"] > 1:
        k = held["splits"]
        q = sum(qs < cs for qs, cs in held["per_split"])
        tail = "the same model wins every time." if q in (0, k) else "too close to call."
        return f"Over {k} random splits of the samples, the quantum model is ahead in {q} and the classical model in {k - q}: {tail}"
    share = held["confidence"] * 100
    if held["confidence"] < 0.5:
        return f"On {held['draws']:,} resamples of the test samples, the lead changes hands: the {side} model, ahead here, stays ahead in only {share:.0f}%."
    tail = "a clear gap." if held["confidence"] >= 0.9 else "too close to call with this many test samples."
    return f"On {held['draws']:,} resamples of the test samples, the {side} model stays ahead in {share:.0f}%: {tail}"


def _metric_summary(rows: list[dict]) -> str:
    outcomes = {r["outcome"] for r in rows}
    if len(outcomes) == 1:
        word = {"classical": "the classical model is ahead", "quantum": "the quantum model is ahead", "equivalent": "both are equivalent"}[outcomes.pop()]
        return f"Same verdict under all {len(rows)} error measures: {word}."
    counts = {k: sum(r["outcome"] == k for r in rows) for k in ("quantum", "classical", "equivalent")}
    parts = [f"{k} under {v}" if k == "equivalent" else f"{k} ahead under {v}" for k, v in counts.items() if v]
    return f"Mixed verdict: {', '.join(parts)} of the {len(rows)} measures. Both models are close."


def _steps(a: dict, t: dict, meta: dict) -> list[tuple[str, str]]:
    """Que faire, selon le verdict."""
    deliv = a.get("delivered")
    steps = []
    if t["choice"] == "classical":
        if deliv:
            steps.append((f"Use the {lower_first(t['delivered_label'])} now", f"error {pct(deliv['metrics']['tvd'])}, delivered ready to use in <code>model.json</code>."))
        qpu = a.get("qpu_range")
        steps.append(("Keep quantum in simulation", "no quantum hardware run is worth its machine time today" + (f" ({minutes(qpu[0])} or more per training run)." if qpu else ".")))
        again = ("more samples, new hardware generation, or new circuits" if a.get("holdout") else "new hardware generation, new data, or new circuits")
        steps.append(("Run the study again when things change", f"{again}: one command, {minutes(meta['elapsed_s'])} on a laptop."))
    elif t["choice"] in ("simulator", "quantum_hardware"):
        steps.append(("Train the recommended quantum circuit", config_text(a["rec"]["config"]) + "."))
        steps.append(("Keep the classical model as a fallback", f"the {lower_first(t['delivered_label'])} is delivered in <code>model.json</code>." if deliv else "a classical baseline should always be kept."))
        steps.append(("Confirm on fresh data", "re-run the study on new samples before any production use.") if a.get("holdout")
                     else ("Confirm on real data", "re-run the study on samples of your data before any production use."))
    else:
        steps.append(("Run a benchmark on your data", "the engine has no comparable case and does not guess."))
    return steps


# ---------------------------------------------------------------- synthèse d'une page


def render_summary(a: dict, args, meta: dict) -> str:
    t = _texts(a, args)
    rec, qcbm, deliv = a["rec"], a.get("qcbm"), a.get("delivered")
    client = f" · {e(args.client)}" if args.client else ""
    H = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Quantum Benchmark Study — summary</title><style>{css("", "")}</style></head><body><section class="one">']
    H.append(f'<div class="band"><span>{logo(dark=True)}<b>StochastiQ</b>&nbsp;&nbsp;<span class="mono">QUANTUM BENCHMARK STUDY · SUMMARY</span></span><span class="mono">{e(meta["study_id"])} · {e(meta["date"])}{client}</span></div>')
    note = _data_note(args, a)
    if note:
        H.append(f'<div class="sample">{note}</div>')
    H.append(f'<div class="titleblock"><div class="kicker">Should we go quantum?</div><h1>{e(t["heading"])}</h1>'
             f'<p>{t["lead"]} Should the team train a quantum generative model to produce realistic scenarios, or does a classical model do the job?</p></div>')
    H.append(f'<div class="hero {t["cls"]}"><div class="tag">{e(t["tag"])}<small>{e(t["sub"])}</small></div><div><p class="big">{t["headline"]}</p>'
             + (f'<p>{t["hw_line"]}</p>' if t.get("hw_line") else "") + verdict_scale(t["choice"]) + "</div></div>")
    if qcbm and deliv:
        rows = _model_rows(a)
        held = a.get("holdout")
        title = "Error on the test samples, at equal size" if held else "Error of each model, at equal size"
        H.append(f'<div class="card"><div class="cardhead"><b>{title}</b><span>every model gets at most {qcbm["n_parameters"]} parameters · shorter bar = better</span></div>'
                 f'{svg_bars(rows, compact=True, floor=held["floor"] if held else None)}</div>')
        H.append('<div class="kpis k4">')
        if held:
            if held["splits"] > 1:
                H.append(f'<div class="kpi q"><span class="l">Quantum model</span><span class="v">{pct(qcbm["tvd"])}</span><span class="s">mean test error over {held["splits"]} splits (± {pct(qcbm["tvd_sd"])}); {pct(qcbm["fit_tvd"])} on training</span></div>')
                H.append(f'<div class="kpi c"><span class="l">Best classical</span><span class="v">{pct(deliv["metrics"]["tvd"])}</span><span class="s">{e(t["delivered_label"])} (± {pct(deliv["metrics"]["tvd_sd"])}), delivered with this study</span></div>')
            else:
                H.append(f'<div class="kpi q"><span class="l">Quantum model</span><span class="v">{pct(qcbm["tvd"])}</span><span class="s">error on the test samples ({pct(qcbm["fit_tvd"])} on the training samples)</span></div>')
                H.append(f'<div class="kpi c"><span class="l">Best classical</span><span class="v">{pct(deliv["metrics"]["tvd"])}</span><span class="s">{e(t["delivered_label"])}, delivered with this study</span></div>')
            H.append(f'<div class="kpi"><span class="l">Sampling noise</span><span class="v">{pct(held["floor"])}</span><span class="s">error even a perfect model would show on {held["test_rows"]:,} test samples</span></div>')
        else:
            H.append(f'<div class="kpi q"><span class="l">Quantum model</span><span class="v">{pct(qcbm["tvd"])}</span><span class="s">error measured in simulation (predicted {pct(rec["predicted"]["tvd"])} before training)</span></div>')
            H.append(f'<div class="kpi c"><span class="l">Best classical</span><span class="v">{pct(deliv["metrics"]["tvd"])}</span><span class="s">{e(t["delivered_label"])}, delivered with this study</span></div>')
        if a.get("best_machine_tvd") and not held:
            H.append(f'<div class="kpi hw"><span class="l">On real hardware</span><span class="v">{pct(a["best_machine_tvd"])}</span><span class="s">best expected error on today\'s machines (noise {times(t["noise"])})</span></div>')
        if a.get("qpu_range"):
            H.append(f'<div class="kpi"><span class="l">Machine time avoided</span><span class="v">{minutes(a["qpu_range"][0])}+</span><span class="s">per training run on hardware (up to {minutes(a["qpu_range"][1])}), by deciding in simulation</span></div>')
        else:
            H.append(f'<div class="kpi"><span class="l">Produced in</span><span class="v">{minutes(meta["elapsed_s"])}</span><span class="s">in simulation, with no quantum machine time</span></div>')
        H.append("</div>")
    steps = "".join(f"<li><b>{s}</b>{d}</li>" for s, d in _steps(a, t, meta))
    right = ""
    if a.get("metric_check"):
        mc = a["metric_check"]
        trs = "".join(f'<tr><td>{e(r["label"])}</td><td class="r">{pill(r)}</td></tr>' for r in mc)
        right = (f'<div class="card"><div class="cardhead"><b>How solid is this?</b><span>5 ways to measure error</span></div>'
                 f'<table class="check">{trs}</table>'
                 f'<p class="small" style="margin-top:6px">{_metric_summary(mc)} '
                 + (_robustness(a["holdout"]) if a.get("holdout") else f'The engine was validated on {a["validation"]["overall"]["n_problems"]} problems.' if a.get("validation") else "") + "</p></div>")
    H.append(f'<div class="cols"><div class="card"><div class="cardhead"><b>What to do</b></div><ol class="steps">{steps}</ol></div>{right}</div>')
    held = a.get("holdout")
    measured = ("" if not held else f" Measured on {held['test_rows']:,} samples that no model saw during training"
                + (f", averaged over {held['splits']} random splits." if held["splits"] > 1 else "."))
    H.append(f'<div class="foot"><span><b>How to read the numbers.</b> A model\'s <b>error</b> is the share of probability it puts on the wrong outcomes: 0% is a perfect copy of the data, 10% means one scenario in ten is drawn from the wrong place.{measured}</span>'
             f'<span style="white-space:nowrap;text-align:right">Full report: <b>report.pdf</b><br>Produced in {minutes(meta["elapsed_s"])}, 0 s of quantum machine time</span></div>')
    H.append("</section></body></html>")
    return "\n".join(H)


# ---------------------------------------------------------------- rapport complet


def scaling_summary(sc: dict, family: str) -> str:
    """Ce que disent les courbes de 6 à 12 variables, sans phrase toute faite."""
    def lead(data: dict) -> str:
        pairs = [(q, c) for q, c in zip(data["qcbm"], data["classical"]) if q and c]
        if pairs and all(c < q for q, c in pairs):
            return "classical"
        if pairs and all(q < c for q, c in pairs):
            return "quantum"
        return "mixed"
    parts = []
    if family in sc:
        parts.append({"classical": "On data like these, classical models keep the lead from 6 to 12 variables.",
                      "quantum": "On data like these, the quantum model leads from 6 to 12 variables.",
                      "mixed": "On data like these, the lead changes with the number of variables."}[lead(sc[family])])
    if "quantum_native" in sc:
        parts.append({"classical": "Even on data produced by a quantum process, classical models lead at these sizes.",
                      "quantum": "On data produced by a quantum process, the quantum model already leads.",
                      "mixed": "On data produced by a quantum process, the two are close."}[lead(sc["quantum_native"])])
    return " ".join(parts) or "No scaling data are available for this kind of data."


def _generalisation_note(a: dict, held: dict) -> str:
    """Ajuster n'est pas généraliser : erreurs d'entraînement contre erreurs de test."""
    models = {"qcbm": a["qcbm"], **{k: {"tvd": v["metrics"]["tvd"], "fit_tvd": v["metrics"]["fit_tvd"]} for k, v in a["baselines"].items()}}
    best_fit = min(models, key=lambda k: models[k]["fit_tvd"])
    serious = [m["tvd"] for m in models.values() if m["tvd"] < 3 * held["floor"]]
    text = (f"<b>Fitting is not generalising.</b> On the training samples, the {lower_first(model_label(best_fit))} scores {pct(models[best_fit]['fit_tvd'])}; "
            f"on the test samples, {pct(models[best_fit]['tvd'])}. ")
    if len(serious) > 1:
        near = "close to" if max(serious) <= 1.25 * held["floor"] else "above"
        text += (f"On the test samples, {len(serious)} models land between {pct(min(serious))} and {pct(max(serious))}, {near} the {pct(held['floor'])} that sampling noise alone gives. ")
    text += _robustness(held)
    return f'<div class="note-box c">{text}</div>'


def _split_table(a: dict, held: dict) -> str:
    """Erreur de test du modèle quantique et du meilleur classique, partage par partage."""
    if held["splits"] < 2:
        return ""
    pairs = held["per_split"]
    head = "".join(f'<th class="r">{i}</th>' for i in range(1, len(pairs) + 1))
    quantum = "".join(f'<td class="r">{pct(q)}</td>' for q, _ in pairs)
    classical = "".join(f'<td class="r">{pct(c)}</td>' for _, c in pairs)
    ahead = "".join(f'<td class="r">{"quantum" if q < c else "classical"}</td>' for q, c in pairs)
    deliv = a["delivered"]["metrics"]
    return (f'<table class="data"><thead><tr><th>Test error, split by split</th>{head}<th class="r">Mean</th></tr></thead><tbody>'
            f'<tr class="q"><td><span class="swatch" style="background:{Q}"></span>Quantum model</td>{quantum}<td class="r"><b>{pct(a["qcbm"]["tvd"])}</b> ± {pct(a["qcbm"]["tvd_sd"])}</td></tr>'
            f'<tr class="c"><td><span class="swatch" style="background:{CL}"></span>{e(model_label(a["delivered_name"]))}</td>{classical}<td class="r"><b>{pct(deliv["tvd"])}</b> ± {pct(deliv["tvd_sd"])}</td></tr>'
            f'<tr><td class="muted">Ahead</td>{ahead}<td class="r muted">quantum {sum(q < c for q, c in pairs)} · classical {sum(q >= c for q, c in pairs)}</td></tr></tbody></table>')


def _section(number: int, title: str, short: str) -> str:
    return f'<div class="sechead"><span class="n">{number:02d}</span><h2>{e(title)}</h2></div><div class="inshort"><b>In short</b>{short}</div>'


def render_report(a: dict, args, meta: dict) -> str:
    t = _texts(a, args)
    n, d = a["n"], a["descriptors"]
    rec, qcbm, deliv = a["rec"], a.get("qcbm"), a.get("delivered")
    held = a.get("holdout")
    client = args.client or "—"
    head = f"{meta['study_id']} · {meta['date']}"
    H = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Quantum Benchmark Study — full report</title><style>{css(head, t["heading"])}</style></head><body><main class="report">']

    # ---- couverture
    H.append('<section class="cover">')
    H.append(f'<div class="brand">{logo(dark=True)}StochastiQ</div>')
    H.append(f'<div class="art">{svg_cover_art(a["target"])}</div>')
    H.append(f'<div class="titles"><div class="kicker">Quantum benchmark study · full report</div><h1>{e(t["heading"])}</h1><p class="sub">Should we go quantum?</p>'
             f'<span class="chip {t["cls"]}">{e(t["tag"])} <small>· {e(t["sub"])}</small></span></div>')
    H.append(f'<div class="meta"><div><span>Client</span>{e(client)}</div><div><span>Study</span>{e(meta["study_id"])}</div><div><span>Date</span>{e(meta["date"])}</div><div><span>Engine</span>StochastiQ {e(LIB_VERSION)}{edition_suffix(meta)}</div></div>')
    if not args.csv:
        H.append('<p class="disclaimer">Sample study on a public reference distribution, not client data. Every number comes from a real run of the StochastiQ engine.</p>')
    elif getattr(args, "example_data", False):
        H.append('<p class="disclaimer">Illustrative data generated for this example, not client data. Every number comes from a real run of the StochastiQ engine.</p>')
    H.append("</section>")

    # ---- synthèse
    H.append('<section class="pg">')
    H.append('<div class="sechead"><span class="n">00</span><h2>Executive summary</h2></div>')
    H.append(f'<p style="font-size:10.4pt;margin:8px 0 10px">A team needs to generate realistic scenarios for a quantity with {t["outcomes"]} possible outcomes ({n} binary variables). '
             "Should it train a <b>quantum generative model</b>, and on which quantum computer, or does a classical model do the job? Each attempt on real quantum hardware "
             "costs hours of machine time: this study answers first, from simulation and a database of benchmarks.</p>")
    H.append(f'<div class="hero {t["cls"]}"><div class="tag">{e(t["tag"])}<small>{e(t["sub"])}</small></div><div><p class="big">{t["headline"]}</p>'
             + (f'<p>{t["hw_line"]}</p>' if t.get("hw_line") else "") + verdict_scale(t["choice"]) + "</div></div>")
    if qcbm and deliv:
        H.append('<h3>Key findings</h3><div class="cols3">')
        if held:
            H.append(f'<div class="find q"><span class="v">{pct(qcbm["tvd"])}</span>error of the best quantum model on the {held["test_rows"]:,} test samples{f", averaged over {held['splits']} random splits" if held["splits"] > 1 else ""}; {pct(qcbm["fit_tvd"])} on the training samples, where the engine predicted {pct(rec["predicted"]["tvd"])} ± {pct(rec["uncertainty"])}.</div>')
        else:
            H.append(f'<div class="find q"><span class="v">{pct(qcbm["tvd"])}</span>error of the best quantum model, trained in simulation: the engine predicted {pct(rec["predicted"]["tvd"])} ± {pct(rec["uncertainty"])} before training.</div>')
        H.append(f'<div class="find c"><span class="v">{pct(deliv["metrics"]["tvd"])}</span>error of the {e(lower_first(t["delivered_label"]))}, {t["key_classical"]} It is delivered with this study.</div>')
        if held:
            H.append(f'<div class="find"><span class="v">{pct(held["floor"])}</span>error that sampling noise alone gives on {held["test_rows"]:,} test samples: no model can be judged more finely than that.</div>')
        elif a.get("best_machine_tvd"):
            H.append(f'<div class="find hw"><span class="v">{pct(a["best_machine_tvd"])}</span>best error expected on today\'s quantum computers: noise multiplies the quantum model\'s error by {times(t["noise"])}.</div>')
        H.append("</div>")
    H.append('<h3>Recommendations</h3><div class="cols3">')
    labels = (("now", "Now"), ("next", "Next"), ("watch", "Watch"))
    for (cls, label), (s, dsc) in zip(labels, _steps(a, t, meta)):
        H.append(f'<div class="reco {cls}"><span>{label}</span><b>{s}</b><br>{dsc}</div>')
    H.append("</div>")
    if a.get("metric_check"):
        H.append(f'<div class="note-box c"><b>Checked five ways.</b> {_metric_summary(a["metric_check"])} {"The verdict does not hinge on how error is measured" if len({r["outcome"] for r in a["metric_check"]}) == 1 else "The measures disagree"} (section 2).'
                 + (f" {_robustness(held)}" if held else "") + "</div>")
    H.append('<h3>Contents</h3><ol class="toc">')
    toc = ["The data", "Quantum vs classical, at equal size", "Quantum hardware today", "Where quantum is heading", "The delivered model", "Method, reliability and limits"]
    H += [f"<li><b>{i:02d}</b>{e(s)}</li>" for i, s in enumerate(toc, 1)]
    H.append("</ol></section>")

    # ---- 1 les données
    H.append('<section class="pg">')
    if held:
        H.append(_section(1, "The data", f"{held['rows']:,} samples, binned into {t['outcomes']} outcomes encoded on {n} binary variables. {held['train_rows']:,} samples trained the models; "
                          f"{held['test_rows']:,} others, set aside at random beforehand, test them."))
    else:
        H.append(_section(1, "The data", f"{t['outcomes']} outcomes encoded on {n} binary variables, one qubit each on a quantum computer. Both models follow the overall shape; the difference is in the detail, which is why the study measures it."))
    shown = a.get("eval_target", a["target"])
    legend = [f'<span><i class="sq" style="background:{TARGET}"></i>{"Test samples" if held else "Data (target)"}</span>']
    series = []
    if qcbm:
        series.append(("Quantum", qcbm["probs"], Q, ""))
        legend.append(f'<span><i style="border-color:{Q}"></i>Quantum model · error {pct(qcbm["tvd"])}</span>')
    if deliv:
        series.append(("Classical", np.array(deliv["probabilities"]), CL, "5 3"))
        legend.append(f'<span><i class="dash" style="border-color:{CL}"></i>{e(t["delivered_label"])} · error {pct(deliv["metrics"]["tvd"])}</span>')
    caption = ("How often each outcome occurs in the test samples (bars) and what each model learned from the training samples (lines)." if held
               else "How often each outcome occurs (bars) and what each model learned (lines).")
    H.append(f'<figure><div class="legend">{"".join(legend)}</div>{svg_distribution(shown, series)}<figcaption>{caption}</figcaption></figure>')
    if qcbm and deliv:
        H.append(f'<figure>{svg_misses(shown, qcbm["probs"], np.array(deliv["probabilities"]), t["delivered_label"])}'
                 "<figcaption>Where each model misses: the gap between model and data on each outcome. "
                 + ("The quantum model's misses are the larger ones." if qcbm["tvd"] > deliv["metrics"]["tvd"] else "The classical model's misses are the larger ones.")
                 + "</figcaption></figure>")
    used = round(d["support_fraction"] * t["outcomes"])
    H.append('<h3>Profile of the data</h3><div class="kpis k4">')
    H.append(f'<div class="kpi"><span class="l">Outcomes</span><span class="v">{t["outcomes"]}</span><span class="s">{n} binary variables</span></div>')
    H.append(f'<div class="kpi"><span class="l">In use</span><span class="v">{used}</span><span class="s">outcomes with a non-zero probability</span></div>')
    H.append(f'<div class="kpi"><span class="l">Spread</span><span class="v">{d["entropy"]:.2f}</span><span class="s">normalised entropy (1 = all equally likely)</span></div>')
    H.append(f'<div class="kpi"><span class="l">Most likely</span><span class="v">{pct(float(a["target"].max()))}</span><span class="s">probability of the most frequent outcome</span></div></div>')
    if held:
        H.append('<div class="kpis k4" style="margin-top:9px">')
        H.append(f'<div class="kpi"><span class="l">Samples</span><span class="v">{held["rows"]:,}</span><span class="s">one row per observation</span></div>')
        H.append(f'<div class="kpi"><span class="l">Training</span><span class="v">{held["train_rows"]:,}</span><span class="s">samples the models learn from</span></div>')
        H.append(f'<div class="kpi"><span class="l">Test</span><span class="v">{held["test_rows"]:,}</span><span class="s">set aside at random ({held["fraction"] * 100:.0f}%{f", {held['splits']} different splits" if held["splits"] > 1 else f", seed {held['seed']}"}), never seen in training</span></div>')
        H.append(f'<div class="kpi"><span class="l">Sampling noise</span><span class="v">{pct(held["floor"])}</span><span class="s">error a perfect model would still show on the test samples</span></div></div>')
        H.append('<p class="small muted">The profile above describes the training samples, the ones the engine and the models see.</p>')
    neighbours = rec.get("details", {}).get("neighbors", [])
    if neighbours:
        near = ", ".join(f"{e(nb['family'].replace('_', ' '))} with {nb['n_qubits']} variables" for nb in neighbours[:3])
        H.append(f'<div class="note-box hw"><b>Closest known cases.</b> {near} (distance {neighbours[0]["distance"]:.2f} for the closest), out of {a["base_rows"]:,} benchmark training runs in the StochastiQ database.'
                 + (" A very close case exists: a favourable situation for the engine. On unusual data, it shows a wider uncertainty, or says it does not know and asks for a benchmark." if neighbours[0]["distance"] < 0.5 else "")
                 + "</div>")
    H.append("</section>")

    # ---- 2 quantique contre classique
    if qcbm and deliv:
        H.append('<section class="pg">')
        H.append(_section(2, "Quantum vs classical, at equal size", f"Every classical model gets at most as many parameters as the quantum circuit ({qcbm['n_parameters']}). "
                          + t["short2"]))
        cfg = rec["config"]
        H.append('<h3>The quantum candidate</h3>')
        H.append(f'<div class="cfg"><div><span>Circuit</span>{e(cfg["ansatz"].replace("_", " "))}</div><div><span>Layers</span>{cfg["layers"]}</div><div><span>Loss</span>{e(cfg["loss"].upper())}</div>'
                 f'<div><span>Optimiser</span>{e(cfg["optimizer"].capitalize())}</div><div><span>Parameters</span>{qcbm["n_parameters"]}</div></div>')
        q_fit = qcbm.get("fit_tvd", qcbm["tvd"])
        inside = abs(q_fit - rec["predicted"]["tvd"]) <= rec["uncertainty"]
        H.append('<div class="cols">')
        H.append(f'<figure>{svg_prediction(rec["predicted"]["tvd"], rec["uncertainty"], q_fit, deliv["metrics"].get("fit_tvd", deliv["metrics"]["tvd"]))}'
                 f'<figcaption>The engine chose this circuit from similar cases and predicted its error; a real training run ({args.max_iter} steps, {qcbm["seconds"]:.0f} s on a laptop) landed '
                 + ("inside" if inside else "outside") + " the predicted range" + (" (errors on the training samples, which is what the engine predicts)." if held else ".") + "</figcaption></figure>")
        hist = a.get("history")
        if hist:
            tail = hist[int(0.8 * len(hist))]
            shape = ("the loss falls quickly, then flattens: more steps would bring little." if hist[-1] >= 0.7 * tail
                     else "the loss is still falling at the end: more steps could improve the quantum model a little.")
            H.append(f'<figure>{svg_training(hist, cfg["loss"])}<figcaption>Training curve: {shape}</figcaption></figure>')
        H.append("</div>")
        H.append('<h3>The fair comparison</h3>')
        H.append(f'<figure>{svg_bars(_model_rows(a), floor=held["floor"] if held else None)}<figcaption>Error of each model{" on the test samples" if held else ""}, at most {qcbm["n_parameters"]} parameters each (shorter bar = better). Green: quantum; blue: the delivered classical model.'
                 + (" Dashed line: the error sampling noise alone gives." if held else "") + "</figcaption></figure>")
        if held:
            H.append(_generalisation_note(a, held))
            H.append(_split_table(a, held))
        weak = a["weak"]["metrics"]["tvd"]
        H.append(f'<div class="note-box"><b>The demo trap.</b> Against a simple classical model (the Chow-Liu tree, {a["weak"]["n_parameters"]} parameters), the quantum model looks '
                 f"{times(ratio(weak, qcbm['tvd']))} better. That is the comparison often seen in demos; it is not a fair one."
                 + (" The exact table also fits within the same budget here: with so few variables, the data can simply be stored." if "exact_table" in a["baselines"] else "") + "</div>")
        H.append('<h3 style="break-before: page">The models compared</h3>')
        error_cols = '<th class="r">Training</th><th class="r">Test</th>' if held else '<th class="r">Error</th>'
        H.append(f'<table class="data"><thead><tr><th>Model</th><th>What it is</th><th class="r">Parameters</th>{error_cols}</tr></thead><tbody>')
        rows = [("qcbm", qcbm["tvd"], qcbm["n_parameters"], qcbm.get("fit_tvd"))] + [(k, v["metrics"]["tvd"], v["n_parameters"], v["metrics"].get("fit_tvd")) for k, v in a["baselines"].items()]
        for name, tvd, size, fit in sorted(rows, key=lambda r: r[1]):
            cls = ' class="q"' if name == "qcbm" else ' class="c"' if name == a["delivered_name"] else ""
            color = Q if name == "qcbm" else CL if name == a["delivered_name"] else OTHER
            errors = f'<td class="r muted">{pct(fit)}</td><td class="r">{pct(tvd)}</td>' if held else f'<td class="r">{pct(tvd)}</td>'
            H.append(f'<tr{cls}><td><span class="swatch" style="background:{color}"></span>{e(model_label(name))}</td><td>{e(MODELS.get(name, ("", ""))[1])}</td><td class="r">{size}</td>{errors}</tr>')
        H.append("</tbody></table>")
        if a.get("metric_check"):
            H.append('<h3>Does the verdict depend on how error is measured?</h3>')
            if held:
                H.append(f'<p>The report uses one error measure. To make sure the verdict does not hinge on it, the quantum model is compared on the test samples with the best classical model (the histogram included) under {len(a["metric_check"])} standard measures.</p>')
            else:
                H.append(f'<p>The report uses one error measure. To make sure the verdict does not hinge on it, the quantum model is compared with the best classical model that learns (the exact table excluded) under {len(a["metric_check"])} standard measures.</p>')
            H.append('<table class="data"><thead><tr><th>Measure</th><th>What it captures</th><th class="r">Quantum</th><th class="r">Best classical</th><th class="r">Ahead</th></tr></thead><tbody>')
            for r in a["metric_check"]:
                H.append(f'<tr><td><b>{e(r["label"])}</b></td><td class="small">{e(r["what"])}</td><td class="r">{num(r["qcbm"])}</td>'
                         f'<td class="r">{num(r["classical"])}<br><span class="muted small">{e(model_label(r["classical_name"]).split(" (")[0])}</span></td><td class="r">{pill(r)}</td></tr>')
            H.append(f'</tbody></table><p class="small muted">{_metric_summary(a["metric_check"])} Lower is better for every measure; same 10% rule as above.</p>')
        H.append("</section>")

    # ---- 3 matériel
    if a.get("machines"):
        H.append('<section class="pg">')
        deliv_fit = deliv["metrics"].get("fit_tvd", deliv["metrics"]["tvd"]) if deliv else None
        H.append(_section(3, "Quantum hardware today", f"Real quantum computers are noisy. On the machines considered, the best expected error is {pct(a['best_machine_tvd'])}, "
                          f"against {pct(rec['predicted']['tvd'])} in simulation" + (f" and {pct(deliv_fit)} for the delivered classical model." if deliv else ".")
                          + (" These are errors on the training samples, the ones the engine predicts." if held else "")))
        H.append("<p>For each machine, the engine predicts the error of the best circuits that fit the hardware, and the machine time of one complete training run (about 200 optimisation steps, thousands of circuit runs).</p>")
        dots = [{"label": "Laptop simulation, no noise", "values": [rec["predicted"]["tvd"]], "color": Q, "strong": True}]
        dots += [{"label": label, "values": m["tvd"], "color": HW} for label, m in a["machines"].items()]
        if deliv:
            dots.append({"label": "Delivered classical model", "values": [deliv_fit], "color": CL, "strong": True})
        H.append(f'<figure>{svg_hw_dots(dots)}<figcaption>Expected error on each machine (log scale). Each circle is one candidate circuit; the filled one is the best. Simulation and the delivered classical model are shown for reference.</figcaption></figure>')
        times_rows = [(label, min(m["qpu_s"]), max(m["qpu_s"])) for label, m in a["machines"].items() if m["qpu_s"]]
        if times_rows:
            H.append('<h3>Machine time per training run</h3>')
            H.append(f'<figure>{svg_hw_time(times_rows)}<figcaption>Range over the candidate circuits (log scale). Simulation and the classical model need no quantum machine time.</figcaption></figure>')
        on_hw = t["choice"] == "quantum_hardware"
        H.append(f'<div class="note-box hw"><b>Reading.</b> Noise makes the quantum model {times(t["noise"])} less accurate than in simulation. '
                 + ("Even so, a machine run is worth it here, within the tolerance set for the study.</div>" if on_hw
                    else "For now, noise outweighs what the hardware adds: the quantum model is best prepared in simulation, ready for quieter machines.</div>"))
        H.append('<p class="small muted">Machines are simulated from generic spec sheets (average error rates) with one common noise model; machine times are estimates. Comparisons across vendors are indicative only. A real study replaces the sheets by the provider\'s calibration data.</p>')
        H.append("</section>")

    # ---- 4 perspectives
    H.append('<section class="pg">')
    sc = a.get("scaling") or {}
    H.append(_section(4, "Where quantum is heading", scaling_summary(sc, a["family"]) + " A GO needs at least one of the conditions below."))
    if sc:
        panels = []
        if a["family"] in sc:
            panels.append(svg_scaling(sc[a["family"]], f"Data like yours ({a['family'].replace('_', ' ')})"))
        if "quantum_native" in sc:
            panels.append(svg_scaling(sc["quantum_native"], "Data produced by a quantum system"))
        H.append(f'<figure><div class="legend"><span><i style="border-color:{Q}"></i>Quantum model</span><span><i style="border-color:{CL}"></i>Best classical model, same size</span></div><div class="cols">{"".join(panels)}</div>'
                 "<figcaption>Error against the number of variables, up to 12 (4,096 outcomes), at equal parameter budget (log scale).</figcaption></figure>")
    H.append('<h3>Conditions for a GO</h3><div class="cond">')
    native = sc.get("quantum_native")
    gains = [1 - q / c for q, c in zip(native["qcbm"], native["classical"]) if q and c and q < c] if native else []
    evidence = (f"in our tests: quantum ahead by {min(gains) * 100:.0f} to {max(gains) * 100:.0f}%" if len(gains) > 1
                else f"in our tests: quantum ahead by {gains[0] * 100:.0f}%" if gains else "to be tested on such data")
    H.append(f'<div><b>Data with a quantum origin</b>measurements of a quantum device, quantum chemistry or physics simulations.<span class="gap">{evidence}</span></div>')
    if qcbm and deliv and t["vs_learner"] == "classical":
        H.append(f'<div><b>Circuits that train better</b>at equal size, the quantum model\'s limit today is learning, not expressive power.<span class="gap">gap to close: {pct(qcbm["tvd"])} → {pct(deliv["metrics"]["tvd"])}</span></div>')
    if a.get("best_machine_tvd"):
        H.append(f'<div><b>Quieter machines</b>hardware error must fall towards the simulator\'s before a machine is even as good as a laptop.<span class="gap">gap to close: {pct(a["best_machine_tvd"])} → {pct(rec["predicted"]["tvd"])} ({times(t["noise"])} less noise)</span></div>')
    H.append('<div><b>Larger problems</b>sizes where classical models break down, beyond the 12 variables tested here.<span class="gap">to be checked case by case</span></div>')
    H.append("</div>")
    H.append('<h3>When to run the study again</h3><ul class="plain"><li>a new generation of quantum hardware, or calibration data from a provider;</li>'
             + ("<li>the data change: more samples (they sharpen the comparison), new variables, a different shape;</li>" if held
                else "<li>the data change: new variables, a different shape, real samples instead of a fitted distribution;</li>")
             + "<li>new circuit families or training methods in the StochastiQ database.</li></ul>")
    H.append(f'<p class="small">A re-evaluation is one command, with the same seeds: <code>{e(meta["command"])}</code></p>')
    H.append("</section>")

    # ---- 5 modèle livré, 6 méthode
    H.append('<section class="pg">')
    if deliv:
        H.append(_section(5, "The delivered model", f"{e(t['delivered_label'])}, {deliv['n_parameters']} parameters, error {pct(deliv['metrics']['tvd'])}: useful today, whatever the verdict."))
        if held:
            H.append(f"<p>The classical model with the smallest error on the <b>test samples</b>, trained on the training samples only. <code>model.json</code> holds "
                     f"the probability of each of the {t['outcomes']} outcomes, ready to draw scenarios.</p>")
        else:
            H.append(f"<p>It is the most accurate classical model that <b>learns</b> from the data (the exact table only copies them and would not generalise to new samples). It is delivered in <code>model.json</code>: "
                     f"the learned weights, and the probability of each of the {t['outcomes']} outcomes, ready to draw scenarios.</p>")
        H.append("<pre>import json, numpy as np\n"
                 'model = json.load(open("model.json"))\n'
                 'p = np.array(model["probabilities"])\n'
                 "scenarios = np.random.default_rng(0).choice(len(p), size=10_000, p=p)   # outcome indices\n"
                 f"bits = (scenarios[:, None] >> np.arange({n})) & 1                       # variable q = bit q</pre>")
        if a.get("n_vars"):
            k = n // a["n_vars"]
            H.append(f'<p class="small muted">Each variable takes {k} consecutive bits of the outcome index (bit q of k, Qiskit convention; the first variable the lowest bits), '
                     f'a {a.get("encoding", "binary")}-coded level from the low to the high end of its range.</p>')
        else:
            H.append('<p class="small muted">Outcome index k encodes the variables as bits (variable q is bit q of k, the Qiskit convention). Levels are ordered from the lowest to the highest value of the quantity.</p>')
    val, cv = a.get("validation"), a.get("classical_validation")
    H.append('<div style="height:10px"></div>')
    H.append(_section(6, "Method, reliability and limits", "The engine recommends from a database of benchmarks, then the recommendation is checked by a real training run and compared with classical models of the same size."))
    if val:
        k6 = next((c["topk_accuracy"] for c in val.get("curve", []) if c["k"] == 6), None)
        H.append('<div class="kpis k3">')
        H.append(f'<div class="kpi"><span class="l">Validation</span><span class="v">{val["overall"]["n_problems"]} problems</span><span class="s">never seen by the engine, against an exhaustive search of {val["trainings"]["exhaustive"]:,} training runs</span></div>')
        if k6:
            H.append(f'<div class="kpi q"><span class="l">Hit rate</span><span class="v">{k6 * 100:.0f}%</span><span class="s">the best configuration is among the engine\'s first 6 suggestions</span></div>')
        H.append(f'<div class="kpi hw"><span class="l">Trial runs avoided</span><span class="v">{val["overall"]["avoided_fraction"] * 100:.0f}%</span><span class="s">compared with trying every configuration</span></div>')
        H.append("</div>")
    H.append('<h3>Why trust the verdict</h3><ul class="plain">')
    if cv:
        s = cv["best_qcbm_vs_strong"]
        H.append(f"<li>On the same {cv['n_problems']} problems, at 3 to 6 qubits, a classical model of the same size is ahead on {s['classical']}. The engine's role is to find the cases where quantum leads, and to flag the moment it does.</li>")
    if qcbm and rec.get("config"):
        H.append(f"<li>Here, the predicted error ({pct(rec['predicted']['tvd'])} ± {pct(rec['uncertainty'])}) was checked by a real training run ({pct(qcbm.get('fit_tvd', qcbm['tvd']))}"
                 + (f" on the training samples); every model was then judged on {held['test_rows']:,} samples it never saw.</li>" if held else ").</li>"))
    if a.get("metric_check") and not held:  # avec une partie de test, la robustesse est déjà détaillée en section 2
        H.append(f"<li>{_metric_summary(a['metric_check'])}</li>")
    H.append('</ul><h3>Limits</h3><ul class="plain">')
    if not args.csv:
        H.append("<li>Sample study on a reference distribution, not client data; the distribution is known exactly (no sampling noise).</li>")
    elif getattr(args, "example_data", False) and not held:
        H.append("<li>Illustrative data generated for this example, not client data.</li>")
    if held:
        example = "Illustrative data, not client data. " if getattr(args, "example_data", False) else ""
        if held["splits"] > 1:
            H.append(f"<li>{example}Errors are averaged over {held['splits']} random splits of {held['test_rows']:,} test samples; on any one split, gaps under about {pct(held['floor'])} are within sampling noise.</li>")
        else:
            H.append(f"<li>{example}Errors are measured on one random split of {held['test_rows']:,} test samples: gaps under about {pct(held['floor'])} are within sampling noise.</li>")
    if held and held["splits"] > 1:
        stuck = [r for r in held.get("restarts", []) if r["fit_after"] < r["fit_before"]]
        retried = (f" {len(stuck)} split(s) got stuck (training error over twice the median) and were retrained from up to 2 new random starts, keeping the best on the training samples."
                   if stuck else " None got stuck (no training error over twice the median).")
        H.append(f"<li>{held['splits']} training runs of the quantum model, one per split;{retried} The classical models use several starts.</li>")
    else:
        H.append("<li>One training run of the quantum model (one random start); the classical models use several starts.</li>")
    H.append("<li>Quantum machines are simulated from generic spec sheets; machine times are estimates.</li>")
    H.append("<li>Tested up to 12 binary variables; larger problems need a dedicated benchmark.</li></ul>")
    H.append("<h3>Glossary and reproducibility</h3><dl class=\"kv\">")
    H.append("<dt>Quantum model</dt><dd>a quantum circuit with adjustable rotation angles (QCBM, quantum circuit Born machine); measuring it draws scenarios.</dd>")
    H.append("<dt>Parameter</dt><dd>a number adjusted during training; the count measures a model's size.</dd>")
    H.append("<dt>Error</dt><dd>" + ("total variation distance: the share of probability on the wrong outcomes (on the test samples, unless stated)." if held
                                     else "total variation distance: the share of probability placed on the wrong outcomes.") + "</dd>")
    H.append(f"<dt>Engine</dt><dd>StochastiQ library {e(LIB_VERSION)}{edition_suffix(meta, long=True)}, recommender V0 (hybrid ranking), {a['base_rows']:,} benchmark runs.</dd>")
    split = (f", {held['fraction'] * 100:.0f}% held out" + (f", {held['splits']} random splits" if held["splits"] > 1 else "")) if held else ""
    H.append(f"<dt>Settings</dt><dd>tolerance {args.tolerance * 100:.0f}%, priority {args.preference:.1f} (0 quality, 1 cost), seed {args.seed}, {args.max_iter} training steps{split}.</dd>")
    H.append(f"<dt>Produced</dt><dd>{e(meta['timestamp'])} in {meta['elapsed_s']:.0f} s · <code>summary.pdf</code>, <code>report.pdf</code>, <code>model.json</code>, <code>study.json</code>.</dd></dl>")
    H.append("</section></main></body></html>")
    return "\n".join(H)
