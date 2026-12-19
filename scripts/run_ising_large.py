r"""Ising quantique critique à 9 et 10 qubits : l'avantage du QCBM vu à 8 qubits se confirme-t-il ?

Expérience de recherche, hors du périmètre du produit : la bibliothèque limite
les distributions à 8 qubits (``stochastiq.distributions.MAX_QUBITS``). Ce
script relève la limite à 10 **dans ses seuls processus**, pour un entraînement
exact (sans bruit), sans toucher au produit. Il relance ensuite la commande
« build » habituelle, avec le même protocole que la campagne (126
configurations, graines 0, 1 et 2).

    .venv\Scripts\python -X utf8 scripts\run_ising_large.py --measure
    .venv\Scripts\python -X utf8 scripts\run_ising_large.py --yes
"""
import os
import sys
from pathlib import Path

for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "RAYON_NUM_THREADS"):
    os.environ.setdefault(var, "1")

import stochastiq.distributions as distributions  # noqa: E402

# Exécuté aussi dans chaque processus de calcul (Windows relance ce module au démarrage d'un processus).
distributions.MAX_QUBITS = 10

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

if __name__ == "__main__":
    import validate_recommender

    extra = sys.argv[1:]
    sys.argv = [
        "validate_recommender.py", "build", "--suite", "applied", "--family", "quantum_ising_ground_state",
        "--qubits", "9", "10", "--seeds", "0", "1", "2", "--workers", "10",
        "--grid", str(ROOT / "data" / "campaign-2027-01" / "ising-9-10" / "grid.csv"), *extra,
    ]
    sys.exit(validate_recommender.main())
