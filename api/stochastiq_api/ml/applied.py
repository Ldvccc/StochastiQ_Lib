"""Problèmes « métier » de la campagne de janvier 2027 (jeu ``applied``).

Onze distributions par nombre de qubits, de 4 à 8 qubits, choisies pour être
racontées en entretien : chacune correspond à une question qu'un métier se
pose (risque de crédit, rendements, assurance, énergie, logistique,
commerce, physique quantique). Ce sont des **modèles de référence du
métier avec des paramètres plausibles, pas des données de clients ni de
marché** : tout est calculé de façon déterministe (graines fixées, pas de
tirage Monte-Carlo), donc relancer redonne exactement les mêmes cibles.

Codage : comme ailleurs (``stochastiq.distributions``), l'indice i de 0 à
2^n - 1 est la valeur d'une variable discrétisée en 2^n classes ; pour les
données binaires (défauts, paniers), le qubit q est l'individu q ; pour la
loi jointe de deux actifs, l'actif A occupe les qubits de poids fort.

Familles (champ ``family`` des lignes de résultat) :

- ``credit_defaults`` : défauts corrélés de n emprunteurs, modèle de Vasicek
  à un facteur (celui de Bâle II), corrélation d'actifs 0,15 et 0,50 ;
- ``fat_tailed_returns`` : rendement journalier d'une action, loi de Student
  à 3 degrés de liberté (queues épaisses) ;
- ``regime_returns`` : rendement avec deux régimes, calme (85 %) et crise
  (15 %, moyenne négative, volatilité 2,5 fois plus forte) ;
- ``two_asset_returns`` : loi jointe des rendements de deux actifs
  (Student bivariée, 4 degrés de liberté, corrélation 0,6) ;
- ``insurance_aggregate_loss`` : charge annuelle de sinistres, Poisson
  (3 sinistres par an en moyenne) composée de coûts log-normaux, tronquée à
  25 unités (au-delà : dernière classe) ;
- ``energy_load`` : charge électrique horaire sur un an, pointe d'hiver,
  deux pointes quotidiennes (8 h et 19 h), bruit gaussien ;
- ``demand_counts`` : demande journalière d'un article, binomiale négative
  (surdispersée), moyenne au quart de la plage ;
- ``market_basket`` : achats de n produits, trois segments de clients
  (modèle à classes latentes) ;
- ``random_quantum_circuit`` : mesures d'un circuit quantique aléatoire en
  briques (3 couches de portes à 2 qubits tirées selon la loi de Haar) ; il
  n'appartient à aucun des 7 ansatz du catalogue, pour n'en avantager aucun ;
- ``quantum_ising_ground_state`` : mesures (base Z) de l'état fondamental
  d'une chaîne d'Ising quantique en champ transverse au point critique
  (J = g = 1, chaîne ouverte), calculé par diagonalisation exacte.
"""

from collections.abc import Iterable

import numpy as np
from scipy import stats

APPLIED_QUBITS = (4, 5, 6, 7, 8)


def _bins(edges: np.ndarray, cdf) -> np.ndarray:
    """Probabilités des classes ; les queues hors plage vont dans les classes extrêmes."""
    probs = np.diff(cdf(edges))
    probs[0] += cdf(edges[0])
    probs[-1] += 1 - cdf(edges[-1])
    return probs / probs.sum()


def _binary(index_bits: np.ndarray, p: np.ndarray) -> np.ndarray:
    """Probabilité de chaque chaîne de bits sous des bits indépendants de probabilités p (n,) ou (m, n)."""
    p = np.atleast_2d(p)
    out = np.ones((p.shape[0], index_bits.shape[0]))
    for q in range(index_bits.shape[1]):
        bit = index_bits[:, q][None, :]
        out *= np.where(bit == 1, p[:, q][:, None], 1 - p[:, q][:, None])
    return out


def _bits(n: int) -> np.ndarray:
    idx = np.arange(2**n)
    return np.stack([(idx >> q) & 1 for q in range(n)], axis=1)


def credit_defaults(n: int, rho: float, seed: int) -> np.ndarray:
    """Vasicek à un facteur : défaut de l'emprunteur q si sqrt(rho) Z + sqrt(1 - rho) e_q < Phi^-1(PD_q)."""
    pd_ = np.random.default_rng(seed).uniform(0.03, 0.15, n)
    threshold = stats.norm.ppf(pd_)
    z, w = np.polynomial.hermite_e.hermegauss(120)
    w = w / w.sum()
    p = stats.norm.cdf((threshold[None, :] - np.sqrt(rho) * z[:, None]) / np.sqrt(1 - rho))
    probs = (w[:, None] * _binary(_bits(n), p)).sum(axis=0)
    return probs / probs.sum()


def fat_tailed_returns(n: int) -> np.ndarray:
    return _bins(np.linspace(-6, 6, 2**n + 1), lambda x: stats.t.cdf(x, df=3))


def regime_returns(n: int) -> np.ndarray:
    def cdf(x):
        return 0.85 * stats.norm.cdf(x, 0.05, 1.0) + 0.15 * stats.norm.cdf(x, -0.4, 2.5)

    return _bins(np.linspace(-8, 8, 2**n + 1), cdf)


def two_asset_returns(n: int, rho: float = 0.6, df: float = 4.0, sub: int = 24) -> np.ndarray:
    """Student bivariée intégrée numériquement (sub × sub points par classe) sur [-5, 5]², renormalisée."""
    na, nb = n - n // 2, n // 2
    def axis(bits):
        edges = np.linspace(-5, 5, 2**bits + 1)
        width = edges[1] - edges[0]
        pts = edges[:-1, None] + (np.arange(sub)[None, :] + 0.5) * width / sub
        return pts
    xa, xb = axis(na), axis(nb)
    x = xa[:, None, :, None]
    y = xb[None, :, None, :]
    q = (x**2 - 2 * rho * x * y + y**2) / (1 - rho**2)
    density = (1 + q / df) ** (-(df + 2) / 2)
    mass = density.sum(axis=(2, 3))  # (2^na, 2^nb)
    probs = mass.reshape(-1)  # indice = a * 2^nb + b : actif A sur les qubits de poids fort
    return probs / probs.sum()


def insurance_aggregate_loss(n: int, lam: float = 3.0, mu: float = 0.0, sigma: float = 1.0, cap: float = 25.0) -> np.ndarray:
    """Récursion de Panjer sur une grille fine (pas cap / 4096), puis regroupement en 2^n classes."""
    fine = 4096
    h = cap / fine
    edges = (np.arange(fine + 1) + 0.5) * h
    sev = np.empty(fine + 1)
    cdf = stats.lognorm.cdf(edges, s=sigma, scale=np.exp(mu))
    sev[0] = cdf[0]
    sev[1:] = np.diff(cdf)
    agg = np.zeros(fine + 1)
    agg[0] = np.exp(-lam * (1 - sev[0]))
    j = np.arange(1, fine + 1)
    for k in range(1, fine + 1):
        agg[k] = lam / k * np.dot(j[:k] * sev[1 : k + 1], agg[k - 1 :: -1][:k])
    tail = max(0.0, 1 - agg.sum())
    groups = agg[:fine].reshape(2**n, -1).sum(axis=1)
    groups[-1] += agg[fine] + tail
    return groups / groups.sum()


def energy_load(n: int, noise: float = 3.0) -> np.ndarray:
    """Mélange exact de 8 760 gaussiennes (une par heure de l'année), classes sur [20, 95]."""
    hours = np.arange(8760)
    day, hour = hours // 24, hours % 24
    seasonal = 12 * np.cos(2 * np.pi * (day - 15) / 365)
    daily = 10 * (0.6 * np.exp(-((hour - 8) ** 2) / 4) + np.exp(-((hour - 19) ** 2) / 6)) - 4 * np.exp(-((hour - 3) ** 2) / 8)
    mean = 55 + seasonal + daily
    edges = np.linspace(20, 95, 2**n + 1)
    cdf = stats.norm.cdf((edges[None, :] - mean[:, None]) / noise).mean(axis=0)
    probs = np.diff(cdf)
    probs[0] += cdf[0]
    probs[-1] += 1 - cdf[-1]
    return probs / probs.sum()


def demand_counts(n: int, dispersion: float = 2.0) -> np.ndarray:
    size = 2**n
    mean = size / 4
    p = dispersion / (dispersion + mean)
    probs = stats.nbinom.pmf(np.arange(size), dispersion, p)
    probs[-1] += stats.nbinom.sf(size - 1, dispersion, p)
    return probs / probs.sum()


def market_basket(n: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    weights = np.array([0.5, 0.3, 0.2])
    p = rng.uniform(0.05, 0.25, (3, n))
    for c in range(3):  # chaque segment a deux ou trois produits de prédilection
        favourite = rng.choice(n, size=min(n, 2 + c % 2), replace=False)
        p[c, favourite] = rng.uniform(0.6, 0.9, favourite.size)
    probs = (weights[:, None] * _binary(_bits(n), p)).sum(axis=0)
    return probs / probs.sum()


def random_quantum_circuit(n: int, seed: int, depth: int = 3) -> np.ndarray:
    """Circuit en briques : ``depth`` couches de portes à 2 qubits aléatoires (loi de Haar sur U(4)), voisins alternés."""
    from qiskit import QuantumCircuit
    from qiskit.quantum_info import Statevector, random_unitary

    rng = np.random.default_rng(seed)
    qc = QuantumCircuit(n)
    for layer in range(depth):
        for q in range(layer % 2, n - 1, 2):
            qc.unitary(random_unitary(4, seed=int(rng.integers(2**31))), [q, q + 1])
    probs = Statevector(qc).probabilities()
    return probs / probs.sum()


def quantum_ising_ground_state(n: int, j: float = 1.0, g: float = 1.0) -> np.ndarray:
    """H = -J sum Z_i Z_(i+1) - g sum X_i, chaîne ouverte ; probabilités de mesure de l'état fondamental en base Z."""
    bits = _bits(n)
    spins = 1 - 2 * bits
    diag = -j * (spins[:, :-1] * spins[:, 1:]).sum(axis=1)
    size = 2**n
    h = np.diag(diag.astype(float))
    idx = np.arange(size)
    for q in range(n):
        h[idx, idx ^ (1 << q)] -= g
    _, vecs = np.linalg.eigh(h)
    probs = vecs[:, 0] ** 2
    return probs / probs.sum()


def applied_specs(n: int) -> list[tuple[str, str, np.ndarray]]:
    """(nom, famille, distribution) des onze problèmes à n qubits."""
    return [
        ("défauts de crédit, corrélation faible", "credit_defaults", credit_defaults(n, 0.15, seed=100 + n)),
        ("défauts de crédit, corrélation forte", "credit_defaults", credit_defaults(n, 0.50, seed=200 + n)),
        ("rendements à queues épaisses", "fat_tailed_returns", fat_tailed_returns(n)),
        ("rendements calme / crise", "regime_returns", regime_returns(n)),
        ("rendements joints de deux actifs", "two_asset_returns", two_asset_returns(n)),
        ("charge annuelle de sinistres", "insurance_aggregate_loss", insurance_aggregate_loss(n)),
        ("charge électrique horaire", "energy_load", energy_load(n)),
        ("demande journalière", "demand_counts", demand_counts(n)),
        ("paniers d'achat", "market_basket", market_basket(n, seed=300 + n)),
        ("circuit quantique aléatoire", "random_quantum_circuit", random_quantum_circuit(n, seed=400 + n)),
        ("Ising quantique critique", "quantum_ising_ground_state", quantum_ising_ground_state(n)),
    ]


def applied_problems(qubits: Iterable[int] = APPLIED_QUBITS) -> list[dict]:
    return [
        {"name": f"{label} ({n} qubits)", "family": family, "n_qubits": n, "target": probs.tolist()}
        for n in qubits
        for label, family, probs in applied_specs(n)
    ]
