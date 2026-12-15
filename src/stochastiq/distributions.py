"""Distributions de probabilité cibles (le « problème » d'un client).

Une distribution sur n qubits est un vecteur de 2^n probabilités. Convention
d'ordre des bits : little-endian de Qiskit, comme dans le reste du code.
L'indice i correspond à l'état où le qubit q vaut le bit q de i ; sa chaîne
de bits s'écrit qubit n-1 à gauche et qubit 0 à droite (``format(i, "0nb")``).
Ainsi, ``from_probabilities({"01": 1.0})`` place toute la masse sur l'indice
1, où le qubit 0 vaut 1 et le qubit 1 vaut 0.
"""

from collections.abc import Callable, Mapping, Sequence

import numpy as np

MIN_QUBITS = 2
MAX_QUBITS = 8

# Tolérance sur la somme des probabilités fournies (aucune renormalisation silencieuse).
SUM_TOLERANCE = 1e-6


def _check_qubits(n_qubits: int) -> int:
    if not isinstance(n_qubits, (int, np.integer)) or not MIN_QUBITS <= n_qubits <= MAX_QUBITS:
        raise ValueError(f"The number of qubits must be an integer from {MIN_QUBITS} to {MAX_QUBITS}.")
    return int(n_qubits)


def _normalize(weights: np.ndarray) -> np.ndarray:
    total = weights.sum()
    if not np.isfinite(total) or total <= 0:
        raise ValueError("The distribution is zero or undefined.")
    return weights / total


def _grid(n_qubits: int) -> np.ndarray:
    """Valeurs entières 0..2^n-1 : l'indice lu comme un entier (une seule variable)."""
    return np.arange(2**n_qubits, dtype=float)


def gaussian(n_qubits: int, mean: float | None = None, std: float | None = None) -> np.ndarray:
    """Gaussienne discrétisée sur les entiers 0..2^n-1.

    Par défaut : moyenne au centre, (2^n - 1)/2, et écart-type 2^n/6.
    """
    n_qubits = _check_qubits(n_qubits)
    size = 2**n_qubits
    mean = (size - 1) / 2 if mean is None else mean
    std = size / 6 if std is None else std
    if std <= 0:
        raise ValueError("The standard deviation must be strictly positive.")
    x = _grid(n_qubits)
    return _normalize(np.exp(-((x - mean) ** 2) / (2 * std**2)))


def bimodal(
    n_qubits: int,
    means: Sequence[float] | None = None,
    std: float | None = None,
    weights: Sequence[float] = (0.5, 0.5),
) -> np.ndarray:
    """Mélange de deux gaussiennes discrétisées.

    Par défaut : modes à 2^n/4 et 3·2^n/4, écart-type 2^n/10, poids égaux.
    """
    n_qubits = _check_qubits(n_qubits)
    size = 2**n_qubits
    means = (size / 4, 3 * size / 4) if means is None else tuple(means)
    std = size / 10 if std is None else std
    if len(means) != 2 or len(weights) != 2:
        raise ValueError("A bimodal mixture needs two means and two weights.")
    if std <= 0 or min(weights) < 0 or sum(weights) <= 0:
        raise ValueError("Strictly positive standard deviation and non-negative weights required.")
    x = _grid(n_qubits)
    mixture = sum(w * np.exp(-((x - m) ** 2) / (2 * std**2)) for m, w in zip(means, weights))
    return _normalize(mixture)


def gaussian_mixture(
    n_qubits: int,
    k: int = 2,
    means: Sequence[float] | None = None,
    stds: Sequence[float] | float | None = None,
    weights: Sequence[float] | None = None,
) -> np.ndarray:
    """Mélange de ``k`` gaussiennes discrétisées sur les entiers 0..2^n-1.

    Par défaut : modes régulièrement espacés, (i + 1/2)·2^n/k pour i = 0..k-1,
    écart-type 2^n/(5k), poids égaux. ``stds`` accepte une valeur commune.
    Hors des distributions de référence de la grille (``list_distributions``),
    pour ne pas changer les données du modèle de prédiction.
    """
    n_qubits = _check_qubits(n_qubits)
    if k < 1:
        raise ValueError("A mixture needs at least one component.")
    size = 2**n_qubits
    means = tuple((i + 0.5) * size / k for i in range(k)) if means is None else tuple(means)
    if stds is None:
        stds = size / (5 * k)
    stds = tuple(stds) if isinstance(stds, Sequence) else (float(stds),) * k
    weights = (1.0,) * k if weights is None else tuple(weights)
    if not len(means) == len(stds) == len(weights) == k:
        raise ValueError(f"A {k}-component mixture needs {k} means, standard deviations and weights.")
    if min(stds) <= 0 or min(weights) < 0 or sum(weights) <= 0:
        raise ValueError("Strictly positive standard deviations and non-negative weights required.")
    x = _grid(n_qubits)
    mixture = sum(w * np.exp(-((x - m) ** 2) / (2 * sd**2)) for m, sd, w in zip(means, stds, weights))
    return _normalize(mixture)


def lognormal(n_qubits: int, mu: float = 0.0, sigma: float = 0.5) -> np.ndarray:
    """Log-normale (cas finance : prix d'un actif) discrétisée.

    L'intervalle ]0, exp(mu + 3 sigma)] est découpé en 2^n classes ; la
    densité est évaluée au centre de chaque classe, puis normalisée.
    """
    n_qubits = _check_qubits(n_qubits)
    if sigma <= 0:
        raise ValueError("sigma must be strictly positive.")
    size = 2**n_qubits
    upper = np.exp(mu + 3 * sigma)
    centers = (np.arange(size) + 0.5) * upper / size
    density = np.exp(-((np.log(centers) - mu) ** 2) / (2 * sigma**2)) / centers
    return _normalize(density)


def uniform(n_qubits: int) -> np.ndarray:
    """Distribution uniforme sur les 2^n états."""
    n_qubits = _check_qubits(n_qubits)
    return np.full(2**n_qubits, 1 / 2**n_qubits)


BAS_GRIDS = {4: (2, 2), 6: (2, 3)}


def bars_and_stripes(n_qubits: int) -> np.ndarray:
    """Bars-and-Stripes : uniforme sur les images à lignes constantes ou à colonnes constantes.

    n = 4 : grille 2×2 (6 images) ; n = 6 : grille 2×3 (10 images). Le pixel
    (ligne r, colonne c) est porté par le qubit r × colonnes + c.
    """
    n_qubits = _check_qubits(n_qubits)
    if n_qubits not in BAS_GRIDS:
        raise ValueError("Bars-and-Stripes is only defined for 4 qubits (2×2 grid) or 6 qubits (2×3 grid).")
    rows, cols = BAS_GRIDS[n_qubits]
    patterns = set()
    for row_bits in range(2**rows):  # barres : chaque ligne est constante
        patterns.add(sum(((row_bits >> r) & 1) << (r * cols + c) for r in range(rows) for c in range(cols)))
    for col_bits in range(2**cols):  # rayures : chaque colonne est constante
        patterns.add(sum(((col_bits >> c) & 1) << (r * cols + c) for r in range(rows) for c in range(cols)))
    probs = np.zeros(2**n_qubits)
    probs[sorted(patterns)] = 1 / len(patterns)
    return probs


def ising_boltzmann(n_qubits: int, beta: float = 1.0, seed: int | None = None) -> np.ndarray:
    """Distribution de Boltzmann d'un modèle d'Ising à couplages aléatoires.

    Spins s_q = 1 - 2·bit_q ; énergie E(s) = -Σ_{i<j} J_ij s_i s_j, avec des
    couplages J_ij tirés selon N(0, 1) (``default_rng(seed)``) ; p(s) ∝ exp(-β E(s)).
    """
    n_qubits = _check_qubits(n_qubits)
    if beta < 0:
        raise ValueError("beta must be non-negative.")
    rng = np.random.default_rng(seed)
    couplings = np.triu(rng.normal(size=(n_qubits, n_qubits)), k=1)
    indices = np.arange(2**n_qubits)
    spins = 1 - 2 * ((indices[:, None] >> np.arange(n_qubits)) & 1)
    energy = -np.einsum("si,ij,sj->s", spins, couplings, spins)
    weights = np.exp(-beta * (energy - energy.min()))
    return _normalize(weights)


# Nom -> (fonction, aléatoire ?). Les distributions aléatoires acceptent ``seed``.
REFERENCE_DISTRIBUTIONS: dict[str, tuple[Callable[..., np.ndarray], bool]] = {
    "gaussian": (gaussian, False),
    "bimodal": (bimodal, False),
    "lognormal": (lognormal, False),
    "uniform": (uniform, False),
    "bars_and_stripes": (bars_and_stripes, False),
    "ising_boltzmann": (ising_boltzmann, True),
}


def list_distributions() -> list[str]:
    """Noms des distributions de référence."""
    return list(REFERENCE_DISTRIBUTIONS)


def reference_distribution(name: str, n_qubits: int, seed: int | None = None) -> np.ndarray:
    """Distribution de référence ``name`` avec ses paramètres par défaut.

    ``seed`` n'est transmis qu'aux distributions aléatoires.
    """
    if name not in REFERENCE_DISTRIBUTIONS:
        raise ValueError(f"Unknown distribution: {name!r}. Valid names: {', '.join(list_distributions())}.")
    function, random = REFERENCE_DISTRIBUTIONS[name]
    return function(n_qubits, seed=seed) if random else function(n_qubits)


def _gray(value: np.ndarray) -> np.ndarray:
    return value ^ (value >> 1)


def from_samples(
    samples: Sequence[float] | Sequence[Sequence[float]] | np.ndarray,
    n_qubits: int,
    ranges: Sequence[tuple[float, float]],
    encoding: str = "binary",
) -> np.ndarray:
    """Distribution empirique d'échantillons continus d'une ou plusieurs variables.

    Chaque variable reçoit n/d qubits (d = nombre de variables) : son intervalle
    [min, max] est découpé en 2^(n/d) classes de même largeur (la borne max
    tombe dans la dernière classe). La variable v occupe les qubits
    v·k à (v+1)·k - 1, avec k = n/d. Encodage de la classe : ``"binary"``
    (rang de la classe) ou ``"gray"`` (code de Gray, deux classes voisines ne
    diffèrent que d'un bit).

    Lève ``ValueError`` si n n'est pas divisible par d, si un intervalle est
    vide, ou si un échantillon sort de son intervalle (pas d'écrêtage silencieux).
    """
    n_qubits = _check_qubits(n_qubits)
    data = np.asarray(samples, dtype=float)
    if data.ndim == 1:
        data = data[:, None]
    if data.ndim != 2 or data.shape[0] == 0:
        raise ValueError("The samples must form a non-empty array (one column per variable).")
    n_vars = data.shape[1]
    if len(ranges) != n_vars:
        raise ValueError(f"{n_vars} variable(s) but {len(ranges)} interval(s) provided.")
    if n_qubits % n_vars != 0:
        raise ValueError(f"{n_qubits} qubits cannot be split evenly between {n_vars} variables.")
    if encoding not in ("binary", "gray"):
        raise ValueError("Unknown encoding: 'binary' or 'gray' expected.")
    if not np.all(np.isfinite(data)):
        raise ValueError("The samples contain non-numeric or infinite values.")

    bits = n_qubits // n_vars
    levels = 2**bits
    index = np.zeros(data.shape[0], dtype=np.int64)
    for v, (low, high) in enumerate(ranges):
        if not high > low:
            raise ValueError(f"Empty interval for variable {v + 1}: [{low}, {high}].")
        column = data[:, v]
        if column.min() < low or column.max() > high:
            raise ValueError(f"Some samples of variable {v + 1} fall outside the interval [{low}, {high}].")
        classes = np.minimum(((column - low) / (high - low) * levels).astype(np.int64), levels - 1)
        if encoding == "gray":
            classes = _gray(classes)
        index |= classes << (v * bits)
    counts = np.bincount(index, minlength=2**n_qubits).astype(float)
    return counts / counts.sum()


def split_samples(
    samples: Sequence[float] | Sequence[Sequence[float]] | np.ndarray,
    test_fraction: float = 0.3,
    seed: int = 0,
) -> tuple[np.ndarray, np.ndarray]:
    """Partage aléatoire et reproductible des échantillons : (entraînement, test).

    Les modèles apprennent sur la première partie ; la seconde, jamais vue,
    mesure leur généralisation. ``test_fraction`` est la part mise de côté
    (strictement entre 0 et 1, arrondie à l'échantillon près) ; chaque partie
    garde au moins un échantillon. Même ``seed``, même partage.
    """
    data = np.asarray(samples, dtype=float)
    if data.ndim == 1:
        data = data[:, None]
    if not 0 < test_fraction < 1:
        raise ValueError("The test fraction must be strictly between 0 and 1.")
    n = data.shape[0]
    n_test = int(round(n * test_fraction))
    if n < 2 or not 0 < n_test < n:
        raise ValueError(f"Too few samples ({n}) to set {test_fraction:.0%} aside for testing.")
    order = np.random.default_rng(seed).permutation(n)
    return data[order[n_test:]], data[order[:n_test]]


def resplit_binned(
    train: Sequence[float] | np.ndarray,
    test: Sequence[float] | np.ndarray,
    n_train: int,
    n_test: int,
    seed: int = 0,
) -> tuple[np.ndarray, np.ndarray]:
    """Nouveau partage aléatoire d'échantillons déjà regroupés en cases : (entraînement, test).

    ``train`` et ``test`` sont les distributions empiriques d'un premier partage
    (``n_train`` et ``n_test`` échantillons). Les comptes réunis sont repartagés
    au hasard, sans remise, avec les mêmes tailles : pour un modèle qui ne voit
    que les cases, c'est exactement un nouveau ``split_samples`` des échantillons
    bruts, sans avoir à les garder. Même ``seed``, même partage.
    """
    p_train, p_test = np.asarray(train, dtype=float), np.asarray(test, dtype=float)
    if p_train.shape != p_test.shape:
        raise ValueError("The two parts must have the same number of outcomes.")
    if n_train < 1 or n_test < 1:
        raise ValueError("Each part needs at least one sample.")
    counts = np.rint(p_train * n_train) + np.rint(p_test * n_test)
    if counts.sum() != n_train + n_test:
        raise ValueError("The distributions do not match the given sample counts.")
    test_counts = np.random.default_rng(seed).multivariate_hypergeometric(counts.astype(np.int64), n_test)
    return (counts - test_counts) / n_train, test_counts / n_test


def from_probabilities(mapping: Mapping[str, float]) -> np.ndarray:
    """Vecteur de probabilités à partir de chaînes de bits (qubit n-1 à gauche).

    Les états absents ont une probabilité nulle. Lève ``ValueError`` si les
    chaînes n'ont pas toutes la même longueur (2 à 8), si une probabilité est
    négative ou si la somme s'écarte de 1 de plus de 1e-6 (pas de
    renormalisation silencieuse).
    """
    if not mapping:
        raise ValueError("No probability provided.")
    lengths = {len(key) for key in mapping}
    if len(lengths) != 1:
        raise ValueError("All bitstrings must have the same length.")
    n_qubits = _check_qubits(lengths.pop())
    probs = np.zeros(2**n_qubits)
    for bitstring, value in mapping.items():
        if set(bitstring) - {"0", "1"}:
            raise ValueError(f"Invalid bitstring: {bitstring!r}.")
        value = float(value)
        if not np.isfinite(value) or value < 0:
            raise ValueError(f"Negative or undefined probability for {bitstring!r}.")
        probs[int(bitstring, 2)] = value
    total = probs.sum()
    if abs(total - 1) > SUM_TOLERANCE:
        raise ValueError(f"The probabilities sum to {total:.8g}, not 1 (tolerance 1e-6).")
    return probs


def check_probabilities(probs: Sequence[float] | np.ndarray) -> np.ndarray:
    """Valide un vecteur de 2^n probabilités (n de 2 à 8), positif, de somme 1 à 1e-6 près."""
    vector = np.asarray(probs, dtype=float)
    if vector.ndim != 1:
        raise ValueError("A probability vector is expected.")
    n_qubits = int(np.log2(vector.size)) if vector.size > 0 else 0
    if 2**n_qubits != vector.size:
        raise ValueError("The vector length must be a power of 2.")
    _check_qubits(n_qubits)
    if not np.all(np.isfinite(vector)) or vector.min() < 0:
        raise ValueError("Probabilities must be non-negative.")
    if abs(vector.sum() - 1) > SUM_TOLERANCE:
        raise ValueError(f"The probabilities sum to {vector.sum():.8g}, not 1 (tolerance 1e-6).")
    return vector


def _bit_marginals(probs: np.ndarray, n_qubits: int) -> np.ndarray:
    """Tableau de forme (2,)*n, l'axe n - 1 - q portant le qubit q."""
    return probs.reshape([2] * n_qubits)


def problem_features(probs: Sequence[float] | np.ndarray) -> dict:
    """Caractéristiques d'une distribution, utilisées par la prédiction.

    Retourne ``n_qubits``, ``entropy`` (entropie de Shannon normalisée par n,
    entre 0 et 1), ``support_fraction`` (part des états de probabilité non
    nulle), ``max_probability`` et ``mean_mutual_information`` (information
    mutuelle moyenne entre paires de bits, en bits).
    """
    vector = check_probabilities(probs)
    n_qubits = int(np.log2(vector.size))
    nonzero = vector[vector > 0]
    entropy = float(-(nonzero * np.log2(nonzero)).sum() / n_qubits)
    informations = _pair_informations(vector, n_qubits)
    return {
        "n_qubits": n_qubits,
        "entropy": entropy,
        "support_fraction": float(nonzero.size / vector.size),
        "max_probability": float(vector.max()),
        "mean_mutual_information": float(np.mean(informations)) if informations else 0.0,
    }


def distribution_descriptors(probs: Sequence[float] | np.ndarray) -> dict:
    """Descripteurs d'une distribution pour la base de benchmarks et la recommandation.

    Ceux de ``problem_features``, plus ``max_mutual_information`` : information
    mutuelle maximale entre deux bits (en bits), mesure de la corrélation la
    plus forte, quand la moyenne peut masquer une seule paire très corrélée.
    """
    vector = check_probabilities(probs)
    n_qubits = int(np.log2(vector.size))
    informations = _pair_informations(vector, n_qubits)
    return {**problem_features(vector), "max_mutual_information": float(max(informations)) if informations else 0.0}


def _pair_informations(vector: np.ndarray, n_qubits: int) -> list[float]:
    """Information mutuelle (en bits) de chaque paire de bits (a, b), a < b."""
    tensor = _bit_marginals(vector, n_qubits)
    informations = []
    for a in range(n_qubits):
        for b in range(a + 1, n_qubits):
            keep = (n_qubits - 1 - a, n_qubits - 1 - b)
            joint = tensor.sum(axis=tuple(i for i in range(n_qubits) if i not in keep))
            # ``joint`` est indexé dans l'ordre croissant des axes : (axe de b, axe de a).
            pa, pb = joint.sum(axis=0), joint.sum(axis=1)
            outer = np.outer(pb, pa)
            mask = joint > 0
            informations.append(float((joint[mask] * np.log2(joint[mask] / outer[mask])).sum()))
    return informations


def bitstring(index: int, n_qubits: int) -> str:
    """Chaîne de bits de l'indice ``index`` (qubit n-1 à gauche, convention Qiskit)."""
    return format(index, f"0{n_qubits}b")
