"""Références classiques, à comparer à une QCBM sur la même cible.

Tous les modèles sont ajustés au maximum de vraisemblance (minimum de
KL(cible ‖ modèle)) sur le vecteur cible lui-même, et non sur des
échantillons. Références simples :

- ``independent_baseline`` : produit des marginales de chaque bit
  (n paramètres) ;
- ``chow_liu_baseline`` : arbre de Chow-Liu, qui capture les dépendances par
  paires (arbre couvrant de poids maximal pour l'information mutuelle entre
  bits, construit par l'algorithme de Prim depuis le qubit 0 ;
  1 + 2(n - 1) paramètres).

Références fortes (décembre 2026), les modèles génératifs classiques qu'un
client utiliserait à la place d'une QCBM :

- ``autoregressive_baseline`` : chaque bit est une régression logistique des
  bits précédents (réseau de croyance sigmoïde entièrement visible ;
  n(n + 1)/2 paramètres ; problème convexe) ;
- ``mps_baseline`` : réseau de tenseurs (MPS) en machine de Born,
  p(x) = ψ(x)² / Z, de dimension de liaison ``bond_dim`` : le pendant classique
  exact d'une QCBM, exact dès que ``bond_dim`` atteint 2^⌊n/2⌋ ;
- ``rbm_baseline`` : machine de Boltzmann restreinte à ``n_hidden`` unités
  cachées (n·h + n + h paramètres), vraisemblance exacte par énumération ;
- ``exact_table_baseline`` : la table des 2^n probabilités (2^n - 1
  paramètres), qui reproduit toute cible exactement.

**Budget de paramètres.** La table exacte reproduit n'importe quelle cible :
comparer une QCBM à des références sans limite de taille n'a pas de sens.
``classical_baselines(target, max_parameters=m)`` ne garde que les références
fortes d'au plus ``m`` paramètres (MPS et RBM sont dimensionnées pour tenir
dans le budget, la table n'est donnée que si 2^n - 1 ≤ m). Les deux
références simples sont toujours données. Sans budget, MPS (liaison 2) et RBM
(n unités cachées) gardent une taille fixe et la table est omise.

Les MPS et RBM (non convexes) sont ajustées par L-BFGS depuis plusieurs
initialisations tirées avec ``seed`` : le résultat est déterministe.

Les indices suivent la convention little-endian de Qiskit (``distributions``).
"""

import math

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

from .distributions import check_probabilities
from .training import distribution_metrics


def _bits(n_qubits: int) -> np.ndarray:
    states = np.arange(2**n_qubits)
    return (states[:, None] >> np.arange(n_qubits)) & 1  # (2^n, n) : bit q de chaque état


def _result(name: str, target: np.ndarray, probs: np.ndarray, n_parameters: int) -> dict:
    return {
        "name": name,
        "probabilities": probs.tolist(),
        "metrics": distribution_metrics(target, probs),
        "n_parameters": n_parameters,
    }


def independent_baseline(target) -> dict:
    """Modèle à marginales indépendantes : p(x) = Π_q p_q(x_q)."""
    target = check_probabilities(target)
    n_qubits = int(np.log2(target.size))
    bits = _bits(n_qubits)
    ones = target @ bits  # P(bit q = 1)
    probs = np.prod(np.where(bits == 1, ones, 1 - ones), axis=1)
    return _result("independent", target, probs, n_qubits)


def _pair_joint(target: np.ndarray, bits: np.ndarray, a: int, b: int) -> np.ndarray:
    """Loi jointe (2, 2) des bits a et b : joint[x_a, x_b]."""
    joint = np.zeros((2, 2))
    np.add.at(joint, (bits[:, a], bits[:, b]), target)
    return joint


def _mutual_information(joint: np.ndarray) -> float:
    pa, pb = joint.sum(axis=1), joint.sum(axis=0)
    outer = np.outer(pa, pb)
    mask = joint > 0
    return float((joint[mask] * np.log(joint[mask] / outer[mask])).sum())


def chow_liu_tree(target) -> list[tuple[int, int]]:
    """Arêtes (parent, enfant) de l'arbre de Chow-Liu, enraciné au qubit 0."""
    target = check_probabilities(target)
    n_qubits = int(np.log2(target.size))
    bits = _bits(n_qubits)
    weights = np.zeros((n_qubits, n_qubits))
    for a in range(n_qubits):
        for b in range(a + 1, n_qubits):
            weights[a, b] = weights[b, a] = _mutual_information(_pair_joint(target, bits, a, b))
    in_tree = {0}
    edges: list[tuple[int, int]] = []
    while len(in_tree) < n_qubits:
        # Arête de poids maximal entre l'arbre et le reste (égalités : plus petits indices).
        parent, child = max(
            ((p, c) for p in sorted(in_tree) for c in range(n_qubits) if c not in in_tree),
            key=lambda e: (weights[e[0], e[1]], -e[0], -e[1]),
        )
        edges.append((parent, child))
        in_tree.add(child)
    return edges


def chow_liu_baseline(target) -> dict:
    """Arbre de Chow-Liu : p(x) = p(x_0) Π p(x_enfant | x_parent)."""
    target = check_probabilities(target)
    n_qubits = int(np.log2(target.size))
    bits = _bits(n_qubits)
    root_one = target @ bits[:, 0]
    probs = np.where(bits[:, 0] == 1, root_one, 1 - root_one)
    for parent, child in chow_liu_tree(target):
        joint = _pair_joint(target, bits, parent, child)
        parent_marginal = joint.sum(axis=1)
        # p(enfant | parent) ; un parent de probabilité nulle ne contribue pas.
        conditional = np.divide(joint, parent_marginal[:, None], out=np.full((2, 2), 0.5), where=parent_marginal[:, None] > 0)
        probs = probs * conditional[bits[:, parent], bits[:, child]]
    return _result("chow_liu", target, probs, 1 + 2 * (n_qubits - 1))


def exact_table_baseline(target) -> dict:
    """Table des probabilités : reproduit la cible exactement (2^n - 1 paramètres)."""
    target = check_probabilities(target)
    return _result("exact_table", target, target.copy(), target.size - 1)


# ---- Modèle autorégressif (régressions logistiques) ----

MAX_ITER = 1000
OPTIONS = {"maxiter": MAX_ITER, "ftol": 1e-11, "gtol": 1e-8}  # tolérances serrées : un MPS assez grand doit devenir exact
RESTARTS = 3
L2 = 1e-6  # légère régularisation : une loi conditionnelle déterministe pousserait sinon les poids vers l'infini


def autoregressive_parameters(n_qubits: int) -> int:
    return n_qubits * (n_qubits + 1) // 2


def _log_sigmoid(z: np.ndarray) -> np.ndarray:
    return -np.logaddexp(0.0, -z)


def autoregressive_baseline(target) -> dict:
    """p(x) = Π_q p(x_q | x_0..x_{q-1}), chaque facteur étant une régression logistique des bits précédents."""
    target = check_probabilities(target)
    n_qubits = int(np.log2(target.size))
    bits = _bits(n_qubits).astype(float)
    log_probs = np.zeros(target.size)
    for q in range(n_qubits):
        design = np.hstack([np.ones((target.size, 1)), bits[:, :q]])
        y = bits[:, q]

        def loss(w):
            z = design @ w
            nll = -(target * (y * _log_sigmoid(z) + (1 - y) * _log_sigmoid(-z))).sum() + L2 * (w @ w)
            grad = design.T @ (target * (expit(z) - y)) + 2 * L2 * w
            return nll, grad

        w = minimize(loss, np.zeros(q + 1), jac=True, method="L-BFGS-B", options=OPTIONS).x
        z = design @ w
        log_probs += np.where(y == 1, _log_sigmoid(z), _log_sigmoid(-z))
    probs = np.exp(log_probs)
    return _result("autoregressive", target, probs / probs.sum(), autoregressive_parameters(n_qubits))


# ---- Réseau de tenseurs (MPS) en machine de Born ----

def _bonds(n_qubits: int, bond_dim: int) -> list[int]:
    """Dimensions des liaisons, bornées par 2^k à gauche et 2^(n-k) à droite (au-delà, elles seraient inutiles)."""
    return [min(bond_dim, 2**k, 2 ** (n_qubits - k)) for k in range(n_qubits + 1)]


def mps_parameters(n_qubits: int, bond_dim: int) -> int:
    d = _bonds(n_qubits, bond_dim)
    return sum(2 * d[k] * d[k + 1] for k in range(n_qubits))


def _mps_amplitudes(tensors: list[np.ndarray], bits: np.ndarray):
    """ψ(x) de tous les états, et environnements gauche et droit de chaque site."""
    n_states, n_qubits = bits.shape
    left = [np.ones((n_states, 1))]
    for k in range(n_qubits):
        left.append(np.matmul(left[-1][:, None, :], tensors[k][bits[:, k]])[:, 0, :])
    right = [np.ones((n_states, 1))]
    for k in reversed(range(n_qubits)):
        right.append(np.matmul(tensors[k][bits[:, k]], right[-1][:, :, None])[:, :, 0])
    right = right[::-1]
    return left[-1][:, 0], left, right


def mps_baseline(target, bond_dim: int = 2, seed: int = 0, restarts: int = RESTARTS) -> dict:
    """Machine de Born en MPS : p(x) = ψ(x)² / Z, ψ(x) = A_0[x_0] A_1[x_1] … A_{n-1}[x_{n-1}]."""
    target = check_probabilities(target)
    n_qubits = int(np.log2(target.size))
    bits = _bits(n_qubits)
    d = _bonds(n_qubits, bond_dim)
    shapes = [(2, d[k], d[k + 1]) for k in range(n_qubits)]
    sizes = [int(np.prod(sh)) for sh in shapes]
    masks = [(bits[:, k] == 0, bits[:, k] == 1) for k in range(n_qubits)]

    def unpack(theta):
        out, i = [], 0
        for sh, size in zip(shapes, sizes):
            out.append(theta[i : i + size].reshape(sh))
            i += size
        return out

    def loss(theta):
        tensors = unpack(theta)
        psi, left, right = _mps_amplitudes(tensors, bits)
        z = float(psi @ psi)
        sq = psi**2 + 1e-300
        mask = target > 0
        nll = -(target[mask] * np.log(sq[mask])).sum() + math.log(z)
        coef = -2 * target / np.where(np.abs(psi) > 1e-150, psi, 1e-150) + 2 * psi / z  # d perte / d ψ(x)
        grads = []
        for k in range(n_qubits):
            g = np.zeros(shapes[k])
            for s in (0, 1):
                rows = masks[k][s]
                g[s] = left[k][rows].T @ (coef[rows, None] * right[k + 1][rows])
            grads.append(g.ravel())
        return nll, np.concatenate(grads)

    rng = np.random.default_rng(seed)
    best = None
    for _ in range(restarts):
        # Départ proche de l'uniforme : chaque matrice vaut l'identité (tronquée), plus un bruit.
        theta = np.concatenate(
            [(np.stack([np.eye(sh[1], sh[2])] * 2) + 0.3 * rng.standard_normal(sh)).ravel() for sh in shapes]
        )
        res = minimize(loss, theta, jac=True, method="L-BFGS-B", options=OPTIONS)
        if best is None or res.fun < best.fun:
            best = res
    psi, _, _ = _mps_amplitudes(unpack(best.x), bits)
    probs = psi**2 / (psi @ psi)
    result = _result("mps", target, probs, mps_parameters(n_qubits, bond_dim))
    result["bond_dim"] = int(max(d))
    return result


# ---- Machine de Boltzmann restreinte ----

def rbm_parameters(n_qubits: int, n_hidden: int) -> int:
    return n_qubits * n_hidden + n_qubits + n_hidden


def rbm_baseline(target, n_hidden: int | None = None, seed: int = 0, restarts: int = RESTARTS) -> dict:
    """RBM binaire : p(v) ∝ exp(a·v + Σ_j log(1 + exp(c_j + W_j·v))), vraisemblance exacte par énumération des 2^n états."""
    target = check_probabilities(target)
    n_qubits = int(np.log2(target.size))
    h = n_qubits if n_hidden is None else int(n_hidden)
    v = _bits(n_qubits).astype(float)

    def unpack(theta):
        return theta[:n_qubits], theta[n_qubits : n_qubits + h], theta[n_qubits + h :].reshape(h, n_qubits)

    def log_unnormalized(theta):
        a, c, w = unpack(theta)
        act = v @ w.T + c
        return v @ a + np.logaddexp(0.0, act).sum(axis=1), act

    def loss(theta):
        logu, act = log_unnormalized(theta)
        log_z = np.logaddexp.reduce(logu)
        model = np.exp(logu - log_z)
        nll = -(target @ logu) + log_z
        diff = model - target  # gradient : E_modèle[∂ log u] - E_cible[∂ log u]
        sig = expit(act)
        grad_a = diff @ v
        grad_c = diff @ sig
        grad_w = (sig * diff[:, None]).T @ v
        return nll, np.concatenate([grad_a, grad_c, grad_w.ravel()])

    rng = np.random.default_rng(seed)
    best = None
    size = rbm_parameters(n_qubits, h)
    for _ in range(restarts):
        res = minimize(loss, 0.1 * rng.standard_normal(size), jac=True, method="L-BFGS-B", options=OPTIONS)
        if best is None or res.fun < best.fun:
            best = res
    logu, _ = log_unnormalized(best.x)
    probs = np.exp(logu - np.logaddexp.reduce(logu))
    result = _result("rbm", target, probs, size)
    result["n_hidden"] = h
    # Poids appris, pour livrer le modèle (rapport d'étude, scripts/build_study.py).
    a, c, w = unpack(best.x)
    result["weights"] = {"visible_bias": a.tolist(), "hidden_bias": c.tolist(), "w": w.tolist()}
    return result


# ---- Ensemble des références ----

SIMPLE = ("independent", "chow_liu")
STRONG = ("autoregressive", "mps", "rbm", "exact_table")
DEFAULT_BOND_DIM = 2


def classical_baselines(target, max_parameters: int | None = None, strong: bool = True, seed: int = 0) -> dict:
    """Références classiques par nom : ``independent`` et ``chow_liu`` toujours, puis les références fortes.

    ``max_parameters`` : budget de paramètres (en pratique, celui de la QCBM comparée). Les références
    fortes qui ne tiennent pas dans le budget sont omises ; MPS et RBM prennent la plus grande taille
    qui y tient. Sans budget, MPS de liaison 2, RBM à n unités cachées, et pas de table exacte.
    """
    target = check_probabilities(target)
    n_qubits = int(np.log2(target.size))
    out = {"independent": independent_baseline(target), "chow_liu": chow_liu_baseline(target)}
    if not strong:
        return out
    budget = math.inf if max_parameters is None else int(max_parameters)
    if autoregressive_parameters(n_qubits) <= budget:
        out["autoregressive"] = autoregressive_baseline(target)
    exact_bond = 2 ** (n_qubits // 2)
    if max_parameters is None:
        bond = min(DEFAULT_BOND_DIM, exact_bond)
    else:
        fitting = [b for b in range(2, exact_bond + 1) if mps_parameters(n_qubits, b) <= budget]
        bond = max(fitting) if fitting else None
    if bond is not None and bond >= 2:
        out["mps"] = mps_baseline(target, bond, seed=seed)
    if max_parameters is None:
        hidden = n_qubits
    else:
        hidden = max((h for h in range(1, 2**n_qubits + 1) if rbm_parameters(n_qubits, h) <= budget), default=None)
    if hidden is not None:
        out["rbm"] = rbm_baseline(target, hidden, seed=seed)
    if max_parameters is not None and target.size - 1 <= budget:
        out["exact_table"] = exact_table_baseline(target)
    return out


def best_baseline(baselines: dict) -> tuple[str, dict]:
    """Nom et résultat de la référence de TVD la plus basse."""
    name = min(baselines, key=lambda b: (baselines[b]["metrics"]["tvd"], b))
    return name, baselines[name]
