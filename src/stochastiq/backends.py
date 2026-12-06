"""Fiches matériel et simulateur bruité commun pour comparer des machines de fabricants différents.

Une fiche (``HardwareProfile``) décrit une machine : portes natives,
connectivité, temps de cohérence T1 et T2, erreurs des portes à 1 et
2 qubits, erreur de lecture, durées des portes et de la lecture, délai entre
deux tirages et tarif. Les fiches fournies (``PROFILES``) sont **génériques** :
« type IBM Heron », « type IonQ Aria », « type IQM Garnet », « type Rigetti
Ankaa ». Leurs valeurs sont des **ordres de grandeur** tirés de
caractéristiques publiques, **pas des calibrations réelles ni des tarifs
vérifiés** : remplacez-les par vos propres données (``load_profile`` lit
une fiche JSON).

Protocole de comparaison (``compile_for``, ``hardware_probabilities``) :

1. le circuit est compilé vers les portes natives et la connectivité de la
   fiche (Qiskit, niveau d'optimisation 1, ``seed_transpiler``) ; on rapporte
   la profondeur, les portes à 1 et 2 qubits et une durée estimée ;
2. il est simulé par **un même simulateur** (qiskit-aer, matrice densité),
   avec un modèle de bruit construit à partir de la fiche : relaxation
   thermique (T1, T2) pendant chaque porte, puis dépolarisation qui complète
   l'erreur de la porte ; les rotations ``rz`` sont virtuelles (sans erreur ni
   durée) ; erreur de lecture symétrique ;
3. avec ``shots``, les tirages sont échantillonnés avec une graine fixée :
   mêmes tirages et mêmes graines pour toutes les machines.

Limites de comparabilité : la simulation suppose des erreurs indépendantes
et markoviennes, sans diaphonie, fuite hors du sous-espace de calcul, erreur
cohérente ni dérive pendant l'exécution ; les fiches résument une machine
par des moyennes, alors que les qubits d'une vraie puce diffèrent ; les
compilateurs des fabricants peuvent faire mieux ou moins bien que Qiskit.
``COMPARABILITY_WARNING`` résume ces limites pour le rapport.

Coût (``qpu_seconds``, ``monetary_cost``, ``training_circuits``) : temps
machine estimé = circuits × tirages × (durée du circuit + lecture + délai
entre tirages). Le coût en euros suit le tarif de la fiche (par seconde,
par tirage et par tâche).

Dérive (``drift_profile``) : pour simuler des répétitions espacées dans le
temps, les taux d'erreur et les temps de cohérence sont multipliés par un
facteur log-normal d'écart relatif donné. C'est une hypothèse de modélisation,
pas une mesure de la dérive d'une machine réelle.
"""

from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
import json
import math
from pathlib import Path

import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.transpiler import CouplingMap

COMPARABILITY_WARNING = (
    "Comparaison entre fabricants indicative seulement. Les machines sont simulées à partir de fiches "
    "(moyennes de T1, T2 et des erreurs de portes et de lecture) par un même modèle de bruit "
    "(relaxation thermique et dépolarisation indépendantes, sans diaphonie, fuite, erreur cohérente ni dérive "
    "pendant l'exécution). Les fiches fournies sont des ordres de grandeur génériques, pas des calibrations ni "
    "des tarifs vérifiés. Les compilateurs des fabricants peuvent produire des circuits différents de ceux de "
    "Qiskit. Seule une exécution sur chaque machine réelle, avec les mêmes tirages et les mêmes graines, "
    "permettrait une comparaison fiable."
)

CONNECTIVITIES = ("line", "ring", "full", "square")
VIRTUAL_GATES = ("rz",)
MAX_QUBITS = 8


@dataclass(frozen=True)
class HardwareProfile:
    """Fiche d'une machine (durées en nanosecondes ou microsecondes, erreurs en probabilité)."""

    id: str
    vendor: str
    label: str
    technology: str
    basis_gates: tuple[str, ...]
    two_qubit_gate: str
    connectivity: str
    t1_us: float
    t2_us: float
    error_1q: float
    error_2q: float
    readout_error: float
    time_1q_ns: float
    time_2q_ns: float
    readout_ns: float
    shot_overhead_us: float
    price_per_second: float = 0.0
    price_per_shot: float = 0.0
    price_per_task: float = 0.0
    currency: str = "EUR"
    source: str = "ordre de grandeur générique, à remplacer par une calibration réelle"

    def as_dict(self) -> dict:
        data = asdict(self)
        data["basis_gates"] = list(self.basis_gates)
        return data

    def calibration(self) -> dict:
        """Snapshot de calibration (pour la base de benchmarks)."""
        return {
            "t1_us": self.t1_us,
            "t2_us": self.t2_us,
            "error_1q": self.error_1q,
            "error_2q": self.error_2q,
            "readout_error": self.readout_error,
            "time_1q_ns": self.time_1q_ns,
            "time_2q_ns": self.time_2q_ns,
        }


# Ordres de grandeur génériques (SUPPOSITIONS, non vérifiées) : à remplacer par des calibrations réelles.
PROFILES: dict[str, HardwareProfile] = {
    "ibm_heron_like": HardwareProfile(
        id="ibm_heron_like", vendor="IBM", label="Type IBM Heron", technology="supraconducteur",
        basis_gates=("cz", "rz", "sx", "x"), two_qubit_gate="cz", connectivity="line",
        t1_us=250.0, t2_us=150.0, error_1q=2.5e-4, error_2q=3e-3, readout_error=1.5e-2,
        time_1q_ns=32.0, time_2q_ns=70.0, readout_ns=1500.0, shot_overhead_us=250.0,
        price_per_second=1.6,
    ),
    "ionq_aria_like": HardwareProfile(
        id="ionq_aria_like", vendor="IonQ", label="Type IonQ Aria", technology="ions piégés",
        basis_gates=("rxx", "rx", "ry", "rz"), two_qubit_gate="rxx", connectivity="full",
        t1_us=1e7, t2_us=1e6, error_1q=6e-4, error_2q=6e-3, readout_error=4e-3,
        time_1q_ns=135_000.0, time_2q_ns=600_000.0, readout_ns=300_000.0, shot_overhead_us=1000.0,
        price_per_shot=0.03, price_per_task=0.3,
    ),
    "iqm_garnet_like": HardwareProfile(
        id="iqm_garnet_like", vendor="IQM", label="Type IQM Garnet", technology="supraconducteur",
        basis_gates=("cz", "r"), two_qubit_gate="cz", connectivity="square",
        t1_us=40.0, t2_us=20.0, error_1q=1e-3, error_2q=1e-2, readout_error=2.5e-2,
        time_1q_ns=32.0, time_2q_ns=40.0, readout_ns=1000.0, shot_overhead_us=100.0,
        price_per_second=0.3,
    ),
    "rigetti_ankaa_like": HardwareProfile(
        id="rigetti_ankaa_like", vendor="Rigetti", label="Type Rigetti Ankaa", technology="supraconducteur",
        basis_gates=("cz", "rx", "rz"), two_qubit_gate="cz", connectivity="square",
        t1_us=20.0, t2_us=12.0, error_1q=2e-3, error_2q=2e-2, readout_error=5e-2,
        time_1q_ns=40.0, time_2q_ns=70.0, readout_ns=1000.0, shot_overhead_us=100.0,
        price_per_shot=0.0009, price_per_task=0.3,
    ),
}


def list_profiles() -> list[str]:
    return list(PROFILES)


def load_profile(source: str | Path | Mapping | HardwareProfile) -> HardwareProfile:
    """Fiche à partir d'un identifiant de ``PROFILES``, d'un dict ou d'un fichier JSON (mêmes champs)."""
    if isinstance(source, HardwareProfile):
        return source
    if isinstance(source, str) and source in PROFILES:
        return PROFILES[source]
    if isinstance(source, (str, Path)):
        path = Path(source)
        if not path.is_file():
            raise ValueError(f"Fiche matériel inconnue : {source!r}. Fiches : {', '.join(PROFILES)} ou fichier JSON.")
        source = json.loads(path.read_text(encoding="utf-8"))
    data = dict(source)
    data["basis_gates"] = tuple(data.get("basis_gates", ()))
    try:
        profile = HardwareProfile(**data)
    except TypeError as error:
        raise ValueError(f"Fiche matériel invalide : {error}") from error
    _check(profile)
    return profile


def _check(profile: HardwareProfile) -> None:
    if profile.connectivity not in CONNECTIVITIES:
        raise ValueError(f"Connectivité inconnue : {profile.connectivity!r} ({', '.join(CONNECTIVITIES)}).")
    if profile.two_qubit_gate not in profile.basis_gates:
        raise ValueError("La porte à 2 qubits doit faire partie des portes natives.")
    for name in ("error_1q", "error_2q", "readout_error"):
        if not 0 <= getattr(profile, name) <= 0.5:
            raise ValueError(f"{name} doit être compris entre 0 et 0,5.")
    for name in ("t1_us", "t2_us", "time_1q_ns", "time_2q_ns", "readout_ns"):
        if getattr(profile, name) <= 0:
            raise ValueError(f"{name} doit être strictement positif.")
    if profile.t2_us > 2 * profile.t1_us:
        raise ValueError("T2 ne peut pas dépasser 2 × T1.")


def coupling_map(connectivity: str, n_qubits: int) -> CouplingMap | None:
    """Carte de couplage pour n qubits (``None`` : connectivité complète)."""
    if connectivity == "full" or n_qubits < 2:
        return None
    if connectivity == "line":
        return CouplingMap.from_line(n_qubits)
    if connectivity == "ring":
        return CouplingMap.from_ring(n_qubits) if n_qubits > 2 else CouplingMap.from_line(n_qubits)
    if connectivity == "square":
        rows = 2 if n_qubits > 3 else 1
        cols = math.ceil(n_qubits / rows)
        edges = []
        for index in range(n_qubits):
            r, c = divmod(index, cols)
            if c + 1 < cols and index + 1 < n_qubits:
                edges.append([index, index + 1])
            if r + 1 < rows and index + cols < n_qubits:
                edges.append([index, index + cols])
        return CouplingMap(edges + [[b, a] for a, b in edges])
    raise ValueError(f"Connectivité inconnue : {connectivity!r}.")


def compile_for(ansatz: QuantumCircuit, profile: HardwareProfile | str, seed: int | None = 0) -> tuple[QuantumCircuit, dict]:
    """Circuit compilé vers les portes natives de la fiche, et ses statistiques.

    Statistiques : ``n1q`` (portes à 1 qubit non virtuelles), ``n2q``,
    ``depth``, ``duration_us`` (chemin critique, portes virtuelles de durée
    nulle, lecture comprise) et ``gate_counts``.
    """
    profile = load_profile(profile)
    if ansatz.num_qubits > MAX_QUBITS:
        raise ValueError(f"Au plus {MAX_QUBITS} qubits pour la simulation en matrice densité.")
    compiled = transpile(
        ansatz,
        basis_gates=list(profile.basis_gates),
        coupling_map=coupling_map(profile.connectivity, ansatz.num_qubits),
        optimization_level=1,
        seed_transpiler=seed,
    )
    counts = {name: int(n) for name, n in compiled.count_ops().items()}
    n2q = sum(n for name, n in counts.items() if name == profile.two_qubit_gate)
    n1q = sum(n for name, n in counts.items() if name not in (profile.two_qubit_gate, *VIRTUAL_GATES, "barrier", "measure"))
    ready = [0.0] * compiled.num_qubits
    for instruction in compiled.data:
        name = instruction.operation.name
        if name in VIRTUAL_GATES or name == "barrier":
            continue
        qubits = [compiled.find_bit(q).index for q in instruction.qubits]
        duration = profile.time_2q_ns if len(qubits) == 2 else profile.time_1q_ns
        start = max(ready[q] for q in qubits)
        for q in qubits:
            ready[q] = start + duration
    duration_us = (max(ready, default=0.0) + profile.readout_ns) / 1000
    return compiled, {"n1q": n1q, "n2q": n2q, "depth": compiled.depth(), "duration_us": duration_us, "gate_counts": counts}


def noise_model_for(profile: HardwareProfile | str):
    """Modèle de bruit Aer de la fiche : relaxation thermique puis dépolarisation complémentaire."""
    from qiskit_aer.noise import NoiseModel, depolarizing_error, thermal_relaxation_error

    profile = load_profile(profile)
    model = NoiseModel(basis_gates=list(profile.basis_gates))
    t1, t2 = profile.t1_us * 1000, profile.t2_us * 1000  # en ns, comme les durées

    def combined(time_ns: float, error: float, n_qubits: int):
        relax = thermal_relaxation_error(t1, t2, time_ns)
        if n_qubits == 2:
            relax = relax.expand(thermal_relaxation_error(t1, t2, time_ns))
        # Infidélité moyenne due à la relaxation, puis dépolarisation qui complète l'erreur de la fiche.
        dim = 2**n_qubits
        relax_infidelity = _average_infidelity(relax, dim)
        remaining = max(0.0, error - relax_infidelity)
        # Erreur moyenne d'un canal dépolarisant de paramètre λ : λ (dim - 1) / dim.
        lam = min(1.0, remaining * dim / (dim - 1))
        return relax.compose(depolarizing_error(lam, n_qubits)) if lam > 0 else relax

    one_qubit = [g for g in profile.basis_gates if g != profile.two_qubit_gate and g not in VIRTUAL_GATES]
    if one_qubit:
        model.add_all_qubit_quantum_error(combined(profile.time_1q_ns, profile.error_1q, 1), one_qubit)
    model.add_all_qubit_quantum_error(combined(profile.time_2q_ns, profile.error_2q, 2), [profile.two_qubit_gate])
    return model


def _average_infidelity(channel, dim: int) -> float:
    from qiskit.quantum_info import average_gate_fidelity

    return float(1 - average_gate_fidelity(channel))


def _apply_readout(probs: np.ndarray, n_qubits: int, readout: float) -> np.ndarray:
    tensor = probs.reshape([2] * n_qubits)
    flip = np.array([[1 - readout, readout], [readout, 1 - readout]])
    for axis in range(n_qubits):
        tensor = np.moveaxis(np.tensordot(flip, tensor, axes=([1], [axis])), 0, axis)
    return tensor.reshape(-1)


def hardware_probabilities(
    ansatz: QuantumCircuit,
    params,
    profile: HardwareProfile | str,
    seed: int | None = 0,
    shots: int | None = None,
) -> tuple[np.ndarray, dict]:
    """Distribution mesurée sur la machine simulée de la fiche, et statistiques de compilation.

    ``params`` suit l'ordre de ``ansatz.parameters``. Sans ``shots``, la
    distribution exacte du modèle bruité ; avec ``shots``, une distribution
    empirique échantillonnée avec ``default_rng(seed)``.
    """
    from qiskit_aer import AerSimulator
    import qiskit_aer.library  # noqa: F401  (ajoute QuantumCircuit.save_probabilities)

    profile = load_profile(profile)
    n_qubits = ansatz.num_qubits
    compiled, stats = compile_for(ansatz.assign_parameters(np.asarray(params, dtype=float)), profile, seed)
    physical = compiled.layout.final_index_layout() if compiled.layout is not None else list(range(n_qubits))
    compiled.save_probabilities(physical)
    simulator = AerSimulator(method="density_matrix", noise_model=noise_model_for(profile), seed_simulator=seed)
    probs = np.asarray(simulator.run(compiled).result().data()["probabilities"], dtype=float)
    probs = np.clip(_apply_readout(probs, n_qubits, profile.readout_error), 0, None)
    probs = probs / probs.sum()
    if shots:
        counts = np.random.default_rng(seed).multinomial(int(shots), probs)
        probs = counts / counts.sum()
    return probs, stats


def drift_profile(profile: HardwareProfile | str, relative_std: float, seed: int | None) -> HardwareProfile:
    """Fiche perturbée (dérive simulée) : erreurs et temps de cohérence × facteur log-normal."""
    profile = load_profile(profile)
    if relative_std <= 0:
        return profile
    rng = np.random.default_rng(seed)

    def factor() -> float:
        return float(rng.lognormal(0.0, relative_std))

    t1 = profile.t1_us * factor()
    return replace(
        profile,
        t1_us=t1,
        t2_us=min(profile.t2_us * factor(), 2 * t1),
        error_1q=min(0.5, profile.error_1q * factor()),
        error_2q=min(0.5, profile.error_2q * factor()),
        readout_error=min(0.5, profile.readout_error * factor()),
    )


def training_circuits(optimizer: str, n_parameters: int, n_iterations: int) -> int:
    """Nombre de circuits exécutés pour un entraînement (estimation).

    Adam (gradient par décalage de paramètre) : 2 circuits par paramètre et un
    pour la perte, à chaque itération ; SPSA : 3 par itération ; COBYLA : un
    par évaluation, une évaluation par itération.
    """
    per_iteration = {"adam": 2 * n_parameters + 1, "spsa": 3, "cobyla": 1}.get(optimizer)
    if per_iteration is None:
        raise ValueError(f"Optimiseur inconnu : {optimizer!r}.")
    return per_iteration * max(1, n_iterations)


def qpu_seconds(profile: HardwareProfile | str, duration_us: float, shots: int, n_circuits: int = 1) -> float:
    """Temps machine estimé (s) : circuits × tirages × (durée du circuit + délai entre tirages)."""
    profile = load_profile(profile)
    return n_circuits * shots * (duration_us + profile.shot_overhead_us) / 1e6


def monetary_cost(profile: HardwareProfile | str, seconds: float, shots: int, n_tasks: int = 1) -> float:
    """Coût estimé (devise de la fiche) : tarif par seconde, par tirage et par tâche."""
    profile = load_profile(profile)
    return profile.price_per_second * seconds + profile.price_per_shot * shots + profile.price_per_task * n_tasks
