"""Résolution des ansatz personnalisés dans les paramètres d'un run.

Un run accepte ``ansatz = "nom du catalogue"`` ou ``{"custom_id": n}``. Avant
l'enregistrement, chaque identifiant est remplacé par l'ansatz complet
(``{"custom": {id, name, format, content, n_qubits}}``) : le run reste
reproductible tel quel, même si l'ansatz est ensuite modifié ou supprimé.
"""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .models import CustomAnsatz, Problem
from .routers.custom_ansatz import build_circuit


def _resolve_one(db: Session, project_id: int, ref):
    if isinstance(ref, str):
        return ref
    ansatz = db.get(CustomAnsatz, ref["custom_id"])
    if ansatz is None or ansatz.project_id != project_id:
        raise HTTPException(422, f"Custom ansatz #{ref['custom_id']} not found in this project.")
    return {
        "custom": {
            "id": ansatz.id,
            "name": ansatz.name,
            "format": ansatz.format,
            "content": ansatz.content,
            "n_qubits": ansatz.n_qubits,
        }
    }


def _check_buildable(custom: dict, n_qubits: int, layers: int) -> None:
    try:
        build_circuit(custom["format"], custom["content"], n_qubits, layers)
    except ValueError as error:
        raise HTTPException(422, f"\"{custom['name']}\": {error}") from error


def resolve_problem(db: Session, project_id: int, params: dict) -> dict:
    """Copie la distribution cible du problème dans les paramètres (run reproductible tel quel)."""
    problem = db.get(Problem, params["problem_id"])
    if problem is None or problem.project_id != project_id:
        raise HTTPException(422, f"Problem #{params['problem_id']} not found in this project.")
    # Famille : distribution de référence, ou « csv » (sert à la validation de l'IA par famille laissée de côté).
    family = problem.source_params.get("distribution") if problem.origin == "reference" else "csv"
    resolved = {
        **params,
        "n_qubits": problem.n_qubits,
        "problem_name": problem.name,
        "problem_family": family,
        "target": problem.probabilities,
    }
    if params.get("resplits"):
        if not problem.holdout_probabilities:
            raise HTTPException(422, "Extra splits need a problem imported from samples with a part held out for testing.")
        info = problem.source_params["holdout"]
        resolved["holdout"] = {"test": problem.holdout_probabilities, "train_rows": info["train_rows"], "test_rows": info["test_rows"]}
    return resolved


def resolve_params(db: Session, project_id: int, kind: str, params: dict) -> dict:
    """Remplace les identifiants (problème, ansatz personnalisés) et vérifie que les ansatz sont constructibles."""
    params = dict(params)
    if kind in ("training", "recommendation", "hardware_compare"):
        params = resolve_problem(db, project_id, params)
    single = not isinstance(params.get("ansatz"), list)
    refs = [params["ansatz"]] if single else params["ansatz"]
    resolved = [_resolve_one(db, project_id, ref) for ref in refs]
    for ref in resolved:
        if isinstance(ref, str):
            continue
        custom = ref["custom"]
        fixed = custom["n_qubits"]
        if kind == "scaling":
            if fixed is not None:
                raise HTTPException(
                    422,
                    f"\"{custom['name']}\" fixes {fixed} qubits: a scaling study needs an ansatz "
                    "that takes any number of qubits (spec without the \"custom\" pattern).",
                )
            for n_qubits in range(params["qubit_min"], params["qubit_max"] + 1):
                layers = params["layers"] if params["layers_mode"] == "fixed" else n_qubits
                _check_buildable(custom, n_qubits, layers)
        else:
            if fixed is not None and params["n_qubits"] != fixed:
                raise HTTPException(
                    422, f"\"{custom['name']}\" fixes {fixed} qubits, but the run asks for {params['n_qubits']}."
                )
            _check_buildable(custom, params["n_qubits"], params["layers"])
    params["ansatz"] = resolved[0] if single else resolved
    if kind == "recommendation":
        from .ml.recommendation import existing_trainings

        # Entraînements déjà faits, recopiés : ils priment sur la prédiction et le run reste reproductible.
        params["existing"] = existing_trainings(db, project_id, params)
    return params
