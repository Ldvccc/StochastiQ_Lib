"""Metrics used in the paper, computed from exact probability vectors.

All functions take the target t and the model p as vectors of 2^n
probabilities (Qiskit little-endian order; the order is irrelevant here as
long as both vectors use the same one).

- ``tvd``: total variation distance, 1/2 sum |p - t|;
- ``kl``: KL(t || p) with the same epsilon as the training loss;
- ``hellinger``: sqrt(1 - sum sqrt(p t));
- ``mmd``: square root of the MMD^2 used as a training loss (Gaussian kernel
  on the Hamming distance, bandwidths sigma in {0.25, 1, 4});
- ``pair_tvd``: mean over all pairs of bits (i, j) of the TVD between the
  two-bit marginals of p and t, i.e. how well pairwise correlations are
  reproduced.
"""

from functools import lru_cache
from itertools import combinations

import numpy as np

EPSILON = 1e-12
SIGMAS = (0.25, 1.0, 4.0)
NAMES = ("tvd", "kl", "hellinger", "mmd", "pair_tvd")


@lru_cache(maxsize=None)
def _bits(n: int) -> np.ndarray:
    states = np.arange(2**n)
    return (states[:, None] >> np.arange(n)) & 1


@lru_cache(maxsize=None)
def _kernel(n: int) -> np.ndarray:
    bits = _bits(n)
    distance = (bits[:, None, :] != bits[None, :, :]).sum(axis=2)
    return np.mean([np.exp(-distance / (2 * s)) for s in SIGMAS], axis=0)


@lru_cache(maxsize=None)
def _pair_index(n: int) -> tuple:
    """For each pair (i, j), the index 0..3 of the two-bit value of every state."""
    bits = _bits(n)
    return tuple(bits[:, i] + 2 * bits[:, j] for i, j in combinations(range(n), 2))


def all_metrics(target, probs) -> dict:
    t = np.asarray(target, dtype=float)
    p = np.clip(np.asarray(probs, dtype=float), 0.0, None)
    n = int(round(np.log2(t.size)))
    mask = t > 0
    diff = p - t
    pairs = [
        0.5 * np.abs(np.bincount(idx, weights=p, minlength=4) - np.bincount(idx, weights=t, minlength=4)).sum()
        for idx in _pair_index(n)
    ]
    return {
        "tvd": float(0.5 * np.abs(diff).sum()),
        "kl": float((t[mask] * np.log(t[mask] / (p[mask] + EPSILON))).sum()),
        "hellinger": float(np.sqrt(max(0.0, 1.0 - np.sqrt(p * t).sum()))),
        "mmd": float(np.sqrt(max(0.0, diff @ _kernel(n) @ diff))),
        "pair_tvd": float(np.mean(pairs)) if pairs else 0.0,
    }
