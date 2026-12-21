import type { ActivityEvent, Role } from "../api/types";
import { ROLE_LABELS } from "./roles";

const KIND_LABELS: Record<string, string> = {
  diagnostic: "diagnostic",
  compare: "comparison",
  scaling: "barren plateau study",
  hardware: "hardware cost",
  training: "training",
  noise: "noise",
  recommendation: "recommendation",
};

function role(value: unknown): string {
  return ROLE_LABELS[value as Role] ?? String(value);
}

/** Phrase française décrivant un événement du fil d'activité. */
export function describeEvent(event: ActivityEvent): string {
  const who = event.user?.name ?? "A former member";
  const p = event.payload;
  const kind = KIND_LABELS[String(p.kind)] ?? String(p.kind);
  switch (event.type) {
    case "run_launched":
      return `${who} launched a ${kind} run (#${p.run_id}).`;
    case "run_done":
      return `The ${kind} run #${p.run_id} is done.`;
    case "run_failed":
      return `The ${kind} run #${p.run_id} failed.`;
    case "comment_added":
      return `${who} commented on run #${p.run_id}: "${p.excerpt}"`;
    case "circuit_pinned":
      return `${who} pinned ${p.ansatz} (${p.n_qubits} qubits, ${p.layers} layers).`;
    case "member_invited":
      return `${who} invited ${p.email} as ${role(p.role).toLowerCase()}.`;
    case "member_joined":
      return `${p.name} joined the project as ${role(p.role).toLowerCase()}.`;
    case "role_changed":
      return `${who} changed the role of ${p.name}: ${role(p.old_role).toLowerCase()} to ${role(p.new_role).toLowerCase()}.`;
    case "problem_added":
      return `${who} added the problem "${p.name}" (${p.n_qubits} qubits, ${p.origin === "csv" ? "CSV file" : p.origin === "formula" ? "formula" : "reference"}).`;
    case "examples_installed":
      return "The example distributions delivered with StochastiQ were added (always open, never counted by the licence).";
    case "study_built":
      return `${who} built the study ${p.study_id} for "${p.problem_name}" (verdict ${p.verdict}).`;
    case "machine_added":
      return `${who} added the ${p.provider} machine "${p.label}".`;
    default:
      return `${who}: ${event.type}.`;
  }
}
