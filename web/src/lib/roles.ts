import type { Permission, Role } from "../api/types";

export const ROLES: Role[] = ["viewer", "editor", "key_manager", "owner"];

export const ROLE_LABELS: Record<Role, string> = {
  viewer: "Viewer",
  editor: "Editor",
  key_manager: "Machine manager",
  owner: "Owner",
};

// Copie de la matrice de l'API (GET /roles), utilisée tant qu'elle n'est pas chargée.
export const DEFAULT_PERMISSIONS: Permission[] = [
  { action: "read", label: "Read the project, runs, reports and members", min_role: "viewer" },
  { action: "comment", label: "Comment on runs", min_role: "viewer" },
  { action: "run", label: "Launch runs", min_role: "editor" },
  { action: "pin", label: "Pin and unpin circuits", min_role: "editor" },
  { action: "problems", label: "Create, rename and delete problems", min_role: "editor" },
  { action: "custom_ansatz", label: "Create, rename and delete custom ansätze", min_role: "editor" },
  { action: "machines", label: "Manage machines (provider and label, no key)", min_role: "key_manager" },
  { action: "edit_project", label: "Edit the project name and description, share its results with the AI", min_role: "owner" },
  { action: "invite", label: "Invite members and revoke invitations", min_role: "owner" },
  { action: "manage_members", label: "Change roles and titles, remove members", min_role: "owner" },
  { action: "delete_project", label: "Delete the project", min_role: "owner" },
];

export function hasRole(role: Role, minRole: Role): boolean {
  return ROLES.indexOf(role) >= ROLES.indexOf(minRole);
}

export function minRoleFor(action: string, permissions: Permission[] = DEFAULT_PERMISSIONS): Role {
  const permission = permissions.find((p) => p.action === action);
  if (!permission) throw new Error(`Unknown action: ${action}`);
  return permission.min_role;
}

export function can(role: Role, action: string, permissions: Permission[] = DEFAULT_PERMISSIONS): boolean {
  return hasRole(role, minRoleFor(action, permissions));
}

/** Infobulle expliquant pourquoi une action est désactivée. */
export function deniedReason(action: string, permissions: Permission[] = DEFAULT_PERMISSIONS): string {
  return `Reserved for the "${ROLE_LABELS[minRoleFor(action, permissions)]}" role or higher.`;
}
