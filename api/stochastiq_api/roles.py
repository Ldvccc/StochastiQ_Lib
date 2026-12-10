"""Rôles d'un membre de projet et matrice de droits.

Les rôles sont ordonnés : chaque rôle a tous les droits des rôles
inférieurs. Le titre d'un membre (CEO, CTO...) est une étiquette libre, sans
effet sur les droits.
"""

from typing import Literal

Role = Literal["viewer", "editor", "key_manager", "owner"]

ROLES: tuple[str, ...] = ("viewer", "editor", "key_manager", "owner")

ROLE_LABELS = {
    "viewer": "Viewer",
    "editor": "Editor",
    "key_manager": "Machine manager",
    "owner": "Owner",
}

_RANK = {role: rank for rank, role in enumerate(ROLES)}

# Action -> rôle minimal. Source unique de la matrice, servie au front par GET /roles.
PERMISSIONS: list[dict[str, str]] = [
    {"action": "read", "label": "Read the project, runs, reports and members", "min_role": "viewer"},
    {"action": "comment", "label": "Comment on runs", "min_role": "viewer"},
    {"action": "run", "label": "Launch runs", "min_role": "editor"},
    {"action": "pin", "label": "Pin and unpin circuits", "min_role": "editor"},
    {"action": "problems", "label": "Create, rename and delete problems", "min_role": "editor"},
    {"action": "custom_ansatz", "label": "Create, rename and delete custom ansätze", "min_role": "editor"},
    {
        "action": "machines",
        "label": "Manage machines (provider and label, no key)",
        "min_role": "key_manager",
    },
    {
        "action": "edit_project",
        "label": "Edit the project name and description, share its results with the AI",
        "min_role": "owner",
    },
    {"action": "invite", "label": "Invite members and revoke invitations", "min_role": "owner"},
    {
        "action": "manage_members",
        "label": "Change roles and titles, remove members",
        "min_role": "owner",
    },
    {"action": "delete_project", "label": "Delete the project", "min_role": "owner"},
]

MIN_ROLE = {permission["action"]: permission["min_role"] for permission in PERMISSIONS}


def has_role(role: str, min_role: str) -> bool:
    """True si ``role`` vaut au moins ``min_role`` dans l'ordre des rôles."""
    return _RANK[role] >= _RANK[min_role]
