"""Distribution définie par une formule : densité continue f(x, y, z) ou loi discrète p(k).

Le client écrit une expression (``exp(-(x-mu)^2/(2*sigma^2))``) ; elle est lue par un évaluateur
restreint (arbre syntaxique Python filtré : nombres, variables, paramètres nommés, opérations
arithmétiques, comparaisons et une liste fermée de fonctions mathématiques), jamais par ``eval``.

- Densité : chaque variable a son intervalle [min, max] et n/d qubits (même découpage et même
  encodage que l'import d'échantillons, ``stochastiq.from_samples``). La probabilité d'une case est
  proportionnelle à l'intégrale de f sur la case, approchée par la moyenne de f en 4 points par
  variable (milieux de sous-intervalles).
- Loi discrète : une variable ``k`` = 0 … 2^n − 1 (rang du niveau), probabilité proportionnelle à f(k).

Le résultat est normalisé ; f doit être finie et positive ou nulle partout, et non nulle quelque part.
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
from typing import Any, Callable

import numpy as np
from scipy import special

MAX_LENGTH = 500
MAX_NODES = 300
MAX_PARAMETERS = 10
SUBPOINTS = 4

CONSTANTS = {"pi": np.pi, "e": np.e}

FUNCTIONS: dict[str, Callable[..., Any]] = {
    "exp": np.exp,
    "log": np.log,
    "ln": np.log,
    "log10": np.log10,
    "log2": np.log2,
    "sqrt": np.sqrt,
    "abs": np.abs,
    "sin": np.sin,
    "cos": np.cos,
    "tan": np.tan,
    "arcsin": np.arcsin,
    "arccos": np.arccos,
    "arctan": np.arctan,
    "sinh": np.sinh,
    "cosh": np.cosh,
    "tanh": np.tanh,
    "floor": np.floor,
    "ceil": np.ceil,
    "min": np.minimum,
    "max": np.maximum,
    "where": np.where,
    "erf": special.erf,
    "erfc": special.erfc,
    "gamma": special.gamma,
    "lgamma": special.gammaln,
    "beta": special.beta,
    "comb": special.comb,
    "factorial": special.factorial,
}

DENSITY_VARIABLES = ("x", "y", "z")
DISCRETE_VARIABLE = "k"

_BINARY = {
    ast.Add: np.add,
    ast.Sub: np.subtract,
    ast.Mult: np.multiply,
    ast.Div: np.divide,
    ast.Pow: np.power,
    ast.Mod: np.mod,
}
_COMPARE = {ast.Lt: np.less, ast.LtE: np.less_equal, ast.Gt: np.greater, ast.GtE: np.greater_equal}
_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,19}$")


def _normalise(expression: str) -> str:
    # « ^ » est la puissance pour la plupart des gens : on le lit comme « ** ».
    return expression.strip().replace("^", "**")


def parse(expression: str, names: set[str]) -> ast.Expression:
    """Arbre syntaxique vérifié ; lève ``ValueError`` (message pour le client) sinon."""
    text = _normalise(expression)
    if not text:
        raise ValueError("The formula is empty.")
    if len(text) > MAX_LENGTH:
        raise ValueError(f"The formula is too long (at most {MAX_LENGTH} characters).")
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as error:
        raise ValueError(f"The formula cannot be read: {error.msg} (character {error.offset}).") from None
    nodes = list(ast.walk(tree))
    if len(nodes) > MAX_NODES:
        raise ValueError("The formula is too complex.")
    for node in nodes:
        if isinstance(node, (ast.Expression, ast.Load)) or type(node) in _BINARY or type(node) in _COMPARE:
            continue
        if isinstance(node, (ast.USub, ast.UAdd, ast.UnaryOp)):
            if isinstance(node, ast.UnaryOp) and not isinstance(node.op, (ast.USub, ast.UAdd)):
                raise ValueError("Only the signs + and - can precede a value.")
            continue
        if isinstance(node, ast.BinOp):
            if type(node.op) not in _BINARY:
                raise ValueError("Allowed operations: + - * / ^ (or **) and %.")
            continue
        if isinstance(node, ast.Compare):
            if len(node.ops) != 1 or type(node.ops[0]) not in _COMPARE:
                raise ValueError("Comparisons: one of <, <=, >, >= at a time (for example where(x > 0, f, 0)).")
            continue
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise ValueError("Only numbers can appear as constants in the formula.")
            continue
        if isinstance(node, ast.Name):
            if node.id not in names and node.id not in CONSTANTS and node.id not in FUNCTIONS:
                raise ValueError(f"Unknown name in the formula: {node.id}.")
            continue
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in FUNCTIONS:
                raise ValueError(f"Unknown function in the formula. Allowed: {', '.join(sorted(FUNCTIONS))}.")
            if node.keywords or not 1 <= len(node.args) <= 3:
                raise ValueError(f"{node.func.id}() takes 1 to 3 values, without names.")
            continue
        raise ValueError("The formula contains something other than numbers, variables, operations and functions.")
    return tree


def _evaluate(node: ast.AST, scope: dict[str, Any]) -> Any:
    if isinstance(node, ast.Expression):
        return _evaluate(node.body, scope)
    if isinstance(node, ast.Constant):
        # Toujours en flottant : 9**9**9 donne l'infini (refusé ensuite) au lieu d'un calcul d'entier sans fin.
        return np.float64(node.value)
    if isinstance(node, ast.Name):
        if node.id in scope:
            return scope[node.id]
        if node.id in CONSTANTS:
            return np.float64(CONSTANTS[node.id])
        raise ValueError(f"{node.id} is a function: write {node.id}(…).")
    if isinstance(node, ast.UnaryOp):
        value = _evaluate(node.operand, scope)
        return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.BinOp):
        return _BINARY[type(node.op)](_evaluate(node.left, scope), _evaluate(node.right, scope))
    if isinstance(node, ast.Compare):
        result = _COMPARE[type(node.ops[0])](_evaluate(node.left, scope), _evaluate(node.comparators[0], scope))
        return result.astype(float) if isinstance(result, np.ndarray) else np.float64(result)
    if isinstance(node, ast.Call):
        args = [_evaluate(a, scope) for a in node.args]
        return FUNCTIONS[node.func.id](*args)
    raise ValueError("Unexpected element in the formula.")


def _check_parameters(parameters: dict[str, float], variables: tuple[str, ...]) -> dict[str, np.float64]:
    if len(parameters) > MAX_PARAMETERS:
        raise ValueError(f"At most {MAX_PARAMETERS} parameters.")
    out = {}
    for name, value in parameters.items():
        if not _IDENTIFIER.match(name):
            raise ValueError(f"Invalid parameter name: {name!r} (letters, digits and _, starting with a letter).")
        if name in variables or name in CONSTANTS or name in FUNCTIONS or name in DENSITY_VARIABLES or name == DISCRETE_VARIABLE:
            raise ValueError(f"The parameter name {name!r} is already used by a variable, a constant or a function.")
        if not np.isfinite(value):
            raise ValueError(f"The parameter {name} must be a finite number.")
        out[name] = np.float64(value)
    return out


def _gray(values: np.ndarray) -> np.ndarray:
    return values ^ (values >> 1)


def _finish(weights: np.ndarray) -> np.ndarray:
    weights = np.asarray(weights, dtype=float)
    if not np.all(np.isfinite(weights)):
        raise ValueError("The formula gives an infinite or undefined value somewhere on the domain (division by zero, log of 0…).")
    if weights.min() < -1e-12 * max(1.0, float(np.abs(weights).max())):
        raise ValueError("The formula gives negative values somewhere on the domain: a probability density must be positive or zero.")
    weights = np.clip(weights, 0.0, None)
    total = weights.sum()
    if not total > 0:
        raise ValueError("The formula is zero everywhere on the domain.")
    return weights / total


def density(expression: str, n_qubits: int, ranges: list[tuple[float, float]], parameters: dict[str, float] | None = None,
            encoding: str = "binary") -> np.ndarray:
    """Densité continue de 1 à 3 variables (x, y, z), discrétisée comme ``from_samples``."""
    n_vars = len(ranges)
    if not 1 <= n_vars <= len(DENSITY_VARIABLES):
        raise ValueError("A density has 1 to 3 variables (x, y, z), each with its interval.")
    if n_qubits % n_vars:
        raise ValueError(f"{n_qubits} qubits cannot be split evenly between {n_vars} variables.")
    if encoding not in ("binary", "gray"):
        raise ValueError("Unknown encoding: 'binary' or 'gray' expected.")
    variables = DENSITY_VARIABLES[:n_vars]
    scope_params = _check_parameters(parameters or {}, variables)
    tree = parse(expression, set(variables) | set(scope_params))
    bits = n_qubits // n_vars
    levels = 2**bits
    axes = []
    for v, (low, high) in enumerate(ranges):
        if not (np.isfinite(low) and np.isfinite(high) and high > low):
            raise ValueError(f"Empty or invalid interval for {variables[v]}: [{low}, {high}].")
        width = (high - low) / levels
        offsets = (np.arange(SUBPOINTS) + 0.5) / SUBPOINTS
        axes.append(low + (np.arange(levels)[:, None] + offsets[None, :]) * width)  # (classe, sous-point)
    # Grille complète : une dimension par variable et par sous-point, moyenne de f sur les sous-points de chaque case.
    shape = []
    scope: dict[str, Any] = dict(scope_params)
    for v in range(n_vars):
        grid_shape = [1] * (2 * n_vars)
        grid_shape[2 * v] = levels
        grid_shape[2 * v + 1] = SUBPOINTS
        scope[variables[v]] = axes[v].reshape(grid_shape)
        shape += [levels, SUBPOINTS]
    with np.errstate(all="ignore"):
        values = np.broadcast_to(np.asarray(_evaluate(tree, scope), dtype=float), shape)
    cells = values.mean(axis=tuple(2 * v + 1 for v in range(n_vars)))  # (levels,) * n_vars
    probs = np.zeros(2**n_qubits)
    classes = np.indices((levels,) * n_vars).reshape(n_vars, -1)
    index = np.zeros(classes.shape[1], dtype=np.int64)
    for v in range(n_vars):
        c = classes[v].astype(np.int64)
        index |= (_gray(c) if encoding == "gray" else c) << (v * bits)
    weights = cells.reshape(-1)
    if not np.all(np.isfinite(weights)):
        _finish(weights)
    probs[index] = weights
    return _finish(probs)


def discrete(expression: str, n_qubits: int, parameters: dict[str, float] | None = None) -> np.ndarray:
    """Loi discrète p(k), k = 0 … 2^n − 1."""
    scope_params = _check_parameters(parameters or {}, (DISCRETE_VARIABLE,))
    tree = parse(expression, {DISCRETE_VARIABLE} | set(scope_params))
    k = np.arange(2**n_qubits, dtype=float)
    with np.errstate(all="ignore"):
        values = np.broadcast_to(np.asarray(_evaluate(tree, {**scope_params, DISCRETE_VARIABLE: k}), dtype=float), k.shape)
    return _finish(values)


def fingerprint(definition: dict[str, Any]) -> str:
    """Empreinte d'une définition (formule sans espaces, domaine, paramètres) : la même loi tapée deux fois est reconnue."""
    canonical = dict(definition)
    canonical["expression"] = re.sub(r"\s+", "", _normalise(str(canonical.get("expression", ""))))
    text = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(("formula:" + text).encode("utf-8")).hexdigest()
