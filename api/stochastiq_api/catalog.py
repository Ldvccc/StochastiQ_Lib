"""Catalogue des ansatz et des topologies, tel que présenté par l'API."""

from stochastiq import list_ansatz, list_topologies

# nom technique -> (nom d'affichage, description, formule du nombre de paramètres)
ANSATZ_INFO: dict[str, tuple[str, str, str]] = {
    "basic_entangler": (
        "BasicEntangler",
        "RX on each qubit, then a ring of CNOTs (a single CNOT for 2 qubits).",
        "L·n",
    ),
    "strongly_entangling": (
        "StronglyEntangling",
        "RZ, RY, RZ on each qubit, then CNOT(i, i+r) with a range r that varies with the layer.",
        "3·L·n",
    ),
    "hardware_efficient": (
        "HardwareEfficient",
        "RY then RZ on each qubit, then a chain of CNOTs between neighbours.",
        "2·L·n",
    ),
    "rotation_only": ("RotationOnly", "RY on each qubit, with no entanglement at all.", "L·n"),
    "all_to_all": (
        "AllToAll",
        "RX, RY, RZ on each qubit, then a CNOT for each pair of qubits.",
        "3·L·n",
    ),
    "brick_wall": (
        "BrickWall",
        "RY then RZ on each qubit, then CNOTs alternating between even and odd pairs.",
        "2·L·n",
    ),
    "data_reuploading": (
        "DataReuploading",
        "RZ, RY, RZ on each qubit, then a ring of CNOTs.",
        "3·L·n",
    ),
}

TOPOLOGY_LABELS = {
    "line": "Line",
    "ring": "Ring",
    "full": "All-to-all",
    "heavy_hex": "Heavy hexagon (19 qubits)",
}

ANSATZ_NAMES: tuple[str, ...] = tuple(list_ansatz())
TOPOLOGY_NAMES: tuple[str, ...] = tuple(list_topologies())


def ansatz_catalog() -> list[dict[str, str]]:
    return [
        {
            "name": name,
            "label": ANSATZ_INFO[name][0],
            "description": ANSATZ_INFO[name][1],
            "parameters": ANSATZ_INFO[name][2],
        }
        for name in ANSATZ_NAMES
    ]


def topology_catalog() -> list[dict[str, str]]:
    return [{"name": name, "label": TOPOLOGY_LABELS[name]} for name in TOPOLOGY_NAMES]
