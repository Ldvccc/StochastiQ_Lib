r"""Passage sur un vrai processeur quantique IBM : l'estimation de l'IA tient-elle ?

Ce que fait le script, sur un problème donné (par défaut la log-normale à 6 qubits de
l'étude de cas) :

1. demande au moteur StochastiQ (recommandeur V0, API en mémoire, base temporaire) la
   configuration conseillée pour une machine IBM (fiche « IBM Heron-like »), avec
   l'erreur qu'il PRÉDIT sur cette machine (± son incertitude) : c'est l'estimation de l'IA ;
2. entraîne cette configuration en simulation exacte (aucun temps machine) ;
3. calcule deux références locales : l'erreur du circuit entraîné sans bruit, et sur la
   machine simulée d'après la fiche (modèle de bruit générique) ;
4. exécute le circuit entraîné sur la machine IBM réelle la moins chargée (ou ``--backend``),
   ``--shots`` tirages, et mesure l'erreur obtenue ;
5. compare, et écrit tout dans ``data/qpu_runs/<date>_<machine>.json`` (comptes bruts compris).

L'erreur est la distance en variation totale (TVD) entre la distribution mesurée et la
distribution cible. Avec un nombre fini de tirages, même une machine parfaite montre une
petite erreur : le script l'estime (« bruit des tirages ») pour ne pas la confondre avec le
bruit de la machine.

Temps machine : un seul circuit de 6 qubits, 20 000 tirages : quelques secondes de QPU
(le plan gratuit d'IBM donne 10 minutes par mois). Le script demande confirmation avant
d'envoyer le travail, avec la machine et la taille du circuit compilé.

Installation (une fois) :  pip install qiskit-ibm-runtime
Clé : créer une clé API sur https://quantum.cloud.ibm.com (« API key »), la coller dans
IBM_API_KEY ci-dessous (ou dans la variable d'environnement IBM_QUANTUM_TOKEN).

    python scripts\run_on_ibm_qpu.py                     # log-normale, 6 qubits, machine la moins chargée
    python scripts\run_on_ibm_qpu.py --fake               # répétition générale, sans clé ni installation : machine générique bruitée (Qiskit)
    python scripts\run_on_ibm_qpu.py --distribution bimodal --qubits 5 --shots 8000 --backend ibm_fez
    python scripts\run_on_ibm_qpu.py --samples examples\data\two_assets_daily_returns.csv --ranges="-6:6;-3:3" --qubits 6
"""

# ======================================================================
# À REMPLIR : votre clé API IBM Quantum (ne la commitez pas).
IBM_API_KEY = ""
# Facultatif : le CRN de votre instance IBM Cloud ; vide = la première instance disponible.
IBM_INSTANCE = ""
# ======================================================================

import argparse
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from stochastiq import build_ansatz
from stochastiq.backends import hardware_probabilities
from stochastiq_api.config import Settings
from stochastiq_api.main import create_app

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "qpu_runs"
PROFILE = "ibm_heron_like"


def tvd(p, q) -> float:
    return float(0.5 * np.abs(np.asarray(p, dtype=float) - np.asarray(q, dtype=float)).sum())


def check(response, expected: int = 200) -> dict:
    if response.status_code != expected:
        sys.exit(f"Erreur {response.status_code} sur {response.request.url} : {response.text[:400]}")
    return response.json()


def parse_ranges(text: str) -> list[list[float]]:
    return [[float(v) for v in part.split(":")] for part in text.split(";")]


# ---------------------------------------------------------------- 1-2. moteur : estimation de l'IA et entraînement


def engine(args) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="stochastiq-qpu-"))
    settings = Settings(database_url=f"sqlite:///{(tmp / 'qpu.db').as_posix()}", local_mode=True,
                        models_dir=str(ROOT / "api" / "models"), benchmarks_seed_csv=str(ROOT / "data" / "results_grid.csv"),
                        validation_summary=str(ROOT / "data" / "validation" / "summary.json"))
    out: dict = {}
    with TestClient(create_app(settings)) as client:
        session = check(client.post("/local/session"))
        headers = {"Authorization": f"Bearer {session['access_token']}"}
        pid = session["project_id"]
        if args.samples:
            body = {"name": Path(args.samples).stem, "format": "samples", "content": Path(args.samples).read_text(encoding="utf-8"),
                    "n_qubits": args.qubits, "ranges": parse_ranges(args.ranges), "encoding": "binary"}
            problem = check(client.post(f"/projects/{pid}/problems/csv", json=body, headers=headers), 201)
        else:
            body = {"name": args.distribution, "reference": {"distribution": args.distribution, "n_qubits": args.qubits}}
            problem = check(client.post(f"/projects/{pid}/problems", json=body, headers=headers), 201)
        out["problem"] = {k: problem[k] for k in ("name", "n_qubits", "probabilities")}
        print("Recommandation de l'IA pour une machine IBM (fiche « IBM Heron-like »)...")
        body = {"problem_id": problem["id"], "engine": "v0", "backend": f"fiche:{PROFILE}", "uncertainty_threshold": 0.1, "n_proposals": 3}
        rec = check(client.post(f"/projects/{pid}/recommend", json=body, headers=headers))["recommendation"]
        if not rec.get("config"):
            sys.exit(f"Pas de configuration recommandée : {rec.get('status')}")
        out["ai"] = {"config": rec["config"], "predicted_tvd": rec["predicted"]["tvd"], "uncertainty": rec["uncertainty"],
                     "justification": rec.get("justification", [])}
        cfg = rec["config"]
        params = {"problem_id": problem["id"], "ansatz": cfg["ansatz"], "layers": cfg["layers"], "loss": cfg["loss"],
                  "optimizer": cfg["optimizer"], "max_iter": args.max_iter, "seed": args.seed}
        print(f"Entraînement en simulation exacte : {cfg['ansatz']}, {cfg['layers']} couche(s), {args.max_iter} itérations...")
        created = check(client.post(f"/projects/{pid}/runs", json={"kind": "training", "params": params}, headers=headers), 202)
        while True:
            run = check(client.get(f"/projects/{pid}/runs/{created['id']}", headers=headers))
            if run["status"] in ("done", "failed"):
                break
            time.sleep(1)
        if run["status"] != "done":
            sys.exit(f"Échec de l'entraînement : {run.get('error')}")
        out["training"] = {"params": params, "learned": run["result"]["params"], "ideal_probabilities": run["result"]["probabilities"]}
    shutil.rmtree(tmp, ignore_errors=True)
    return out


# ---------------------------------------------------------------- 4. machine IBM


def ibm_backend(args):
    """Machine réelle (clé API) ou, avec --fake, une machine générique bruitée de Qiskit (sans clé ni installation)."""
    if args.fake:
        from qiskit.providers.fake_provider import GenericBackendV2

        return GenericBackendV2(num_qubits=max(args.qubits, 8), basis_gates=["cz", "rz", "sx", "x"], seed=args.seed, noise_info=True)
    try:
        from qiskit_ibm_runtime import QiskitRuntimeService
    except ImportError:
        sys.exit("Installez d'abord le client IBM : pip install qiskit-ibm-runtime")

    token = IBM_API_KEY or os.environ.get("IBM_QUANTUM_TOKEN", "")
    if not token:
        sys.exit("Clé API manquante : remplissez IBM_API_KEY en haut du script (ou IBM_QUANTUM_TOKEN), ou essayez --fake.")
    service = QiskitRuntimeService(channel="ibm_quantum_platform", token=token, instance=IBM_INSTANCE or None)
    if args.backend:
        return service.backend(args.backend)
    return service.least_busy(operational=True, simulator=False, min_num_qubits=args.qubits)


def run_on_backend(circuit, backend, args) -> tuple[dict, dict]:
    from qiskit.transpiler import generate_preset_pass_manager

    measured = circuit.measure_all(inplace=False)
    isa = generate_preset_pass_manager(optimization_level=3, backend=backend, seed_transpiler=args.seed).run(measured)
    ops = isa.count_ops()
    stats = {"backend": backend.name, "depth": isa.depth(), "two_qubit_gates": int(sum(v for k, v in ops.items() if k in ("cz", "ecr", "cx"))),
             "operations": {k: int(v) for k, v in ops.items()}, "physical_qubits": list(isa.layout.final_index_layout()) if isa.layout else None}
    print(f"\nMachine : {backend.name}{' (simulée, --fake)' if args.fake else ''}")
    print(f"Circuit compilé : profondeur {stats['depth']}, {stats['two_qubit_gates']} portes à 2 qubits, qubits physiques {stats['physical_qubits']}")
    print(f"Tirages : {args.shots}")
    if not args.fake and not args.yes:
        if input("Envoyer le travail sur la machine réelle ? [o/N] ").strip().lower() not in ("o", "oui", "y", "yes"):
            sys.exit("Annulé : rien n'a été envoyé.")
    if args.fake:
        from qiskit.primitives import BackendSamplerV2

        sampler = BackendSamplerV2(backend=backend, options={"seed_simulator": args.seed})
    else:
        from qiskit_ibm_runtime import SamplerV2

        sampler = SamplerV2(mode=backend)
    job = sampler.run([isa], shots=args.shots)
    print(f"Travail envoyé (id {job.job_id()}) ; attente du résultat (la file d'attente peut prendre plusieurs minutes)...")
    result = job.result()
    counts = result[0].data.meas.get_counts()
    stats["job_id"] = job.job_id()
    try:
        stats["usage_s"] = job.usage()
    except Exception:  # temps machine indisponible (machine simulée, ancienne version)
        stats["usage_s"] = None
    return counts, stats


# ---------------------------------------------------------------- 5. comparaison


def shot_noise(probs: np.ndarray, shots: int, draws: int = 2000) -> float:
    """Erreur moyenne due aux seuls tirages : distribution empirique de ``shots`` tirages contre la vraie."""
    rng = np.random.default_rng(0)
    return float(np.mean(0.5 * np.abs(rng.multinomial(shots, probs, size=draws) / shots - probs).sum(axis=1)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--distribution", default="lognormal", help="distribution de référence (si pas --samples)")
    parser.add_argument("--qubits", type=int, default=6)
    parser.add_argument("--samples", help="CSV d'échantillons bruts (une colonne par variable), au lieu d'une distribution de référence")
    parser.add_argument("--ranges", help="avec --samples : un intervalle min:max par variable, par exemple \"-6:6;-3:3\"")
    parser.add_argument("--shots", type=int, default=20000, help="tirages ; moins de tirages = plus de bruit de mesure (environ 4 %% à 4 000, 2 %% à 20 000 sur 64 issues)")
    parser.add_argument("--backend", help="nom d'une machine IBM (par défaut : la moins chargée)")
    parser.add_argument("--max-iter", type=int, default=200)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--fake", action="store_true", help="répétition générale sans clé : machine générique bruitée de Qiskit")
    parser.add_argument("--yes", action="store_true", help="ne pas demander confirmation avant d'envoyer le travail")
    args = parser.parse_args()
    if args.samples and not args.ranges:
        parser.error("--samples demande --ranges.")

    eng = engine(args)
    target = np.array(eng["problem"]["probabilities"])
    cfg = eng["ai"]["config"]
    circuit = build_ansatz(cfg["ansatz"], args.qubits, cfg["layers"]).assign_parameters(np.asarray(eng["training"]["learned"], dtype=float))
    ideal = np.array(eng["training"]["ideal_probabilities"])
    print("Machine simulée d'après la fiche (bruit générique)...")
    spec, _ = hardware_probabilities(build_ansatz(cfg["ansatz"], args.qubits, cfg["layers"]), eng["training"]["learned"], PROFILE, seed=args.seed)

    backend = ibm_backend(args)
    counts, stats = run_on_backend(circuit, backend, args)
    measured = np.zeros(2**args.qubits)
    for bits, c in counts.items():
        measured[int(bits, 2)] += c  # bit q de l'indice = qubit q (convention Qiskit, comme la cible)
    measured /= measured.sum()

    pred, unc = eng["ai"]["predicted_tvd"], eng["ai"]["uncertainty"]
    floor = shot_noise(spec, args.shots)
    real = tvd(measured, target)
    rows = {
        "ideal": tvd(ideal, target),
        "spec_sheet": tvd(spec, target),
        "qpu": real,
        "qpu_vs_ideal_circuit": tvd(measured, ideal),
        "qpu_vs_spec_sheet": tvd(measured, spec),
        "shot_noise": floor,
    }
    inside = pred - unc <= real <= pred + unc
    inside_with_shots = pred - unc - floor <= real <= pred + unc + floor
    print("\n================ RÉSULTAT ================")
    print(f"Problème : {eng['problem']['name']}, {args.qubits} qubits ; circuit {cfg['ansatz']}, {cfg['layers']} couche(s)")
    print(f"Estimation de l'IA (machine IBM) : {pred:.1%} ± {unc:.1%}")
    print(f"Simulation sans bruit            : {rows['ideal']:.1%}")
    print(f"Machine simulée (fiche générique): {rows['spec_sheet']:.1%}")
    print(f"Machine réelle {stats['backend']:<17}: {real:.1%}")
    print(f"  (avec {args.shots} tirages, même une machine parfaite s'écarterait d'environ {floor:.1%} de sa propre distribution)")
    print(f"Écart machine réelle / circuit sans bruit : {rows['qpu_vs_ideal_circuit']:.1%}")
    verdict = ("DANS la fourchette prédite" if inside else "dans la fourchette, compte tenu du bruit des tirages" if inside_with_shots
               else "HORS de la fourchette prédite")
    print(f"Verdict : la mesure est {verdict}.")
    if stats.get("usage_s") is not None:
        print(f"Temps machine facturé : {stats['usage_s']} s")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    path = OUT_DIR / f"{stamp}_{stats['backend']}{'_fake' if args.fake else ''}.json"
    record = {"timestamp": stamp, "fake": args.fake, "shots": args.shots, "seed": args.seed, "problem": eng["problem"]["name"], "n_qubits": args.qubits,
              "ai": eng["ai"], "errors_tvd": rows, "inside_predicted_range": inside, "inside_with_shot_noise": inside_with_shots,
              "machine": stats, "counts": counts, "target": target.tolist(), "ideal": ideal.tolist(), "spec_sheet": spec.tolist(),
              "learned_params": eng["training"]["learned"], "training_params": eng["training"]["params"]}
    path.write_text(json.dumps(record, indent=1), encoding="utf-8")
    print(f"\nTout est enregistré dans {path}")


if __name__ == "__main__":
    main()
