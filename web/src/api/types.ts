// Types de l'API, écrits à la main d'après l'OpenAPI (/openapi.json).

export type Role = "viewer" | "editor" | "key_manager" | "owner";

export interface User {
  id: number;
  email: string;
  name: string;
  created_at: string;
}

export interface Token {
  access_token: string;
  token_type: string;
  expires_in: number;
}

/** Session du mode local (POST /local/session) : utilisateur et projet uniques. */
export interface LocalSession {
  access_token: string;
  project_id: number;
  user: User;
}

export interface Project {
  id: number;
  name: string;
  slug: string;
  description: string;
  share_results: boolean;
  created_by: number | null;
  created_at: string;
  role: Role;
}

export interface Member {
  user_id: number;
  email: string;
  name: string;
  role: Role;
  title: string;
  created_at: string;
}

export interface Invitation {
  id: number;
  project_id: number;
  email: string;
  role: Role;
  status: string;
  expires_at: string;
  created_at: string;
  link: string;
}

export interface InvitationPublic {
  project_name: string;
  email: string;
  role: Role;
  status: "pending" | "accepted" | "revoked" | "expired";
  expires_at: string;
}

export interface Permission {
  action: string;
  label: string;
  min_role: Role;
}

export interface RolesInfo {
  roles: { name: Role; label: string }[];
  permissions: Permission[];
}

export interface UserRef {
  id: number;
  name: string;
}

export interface ActivityEvent {
  id: number;
  type: string;
  user: UserRef | null;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface Page<T> {
  items: T[];
  total: number;
}

export type RunKind = "diagnostic" | "compare" | "scaling" | "hardware" | "training" | "noise" | "recommendation" | "hardware_compare";
export type RunStatus = "pending" | "running" | "done" | "failed";

export interface RunSummary {
  id: number;
  project_id: number;
  kind: RunKind;
  params: Record<string, unknown>;
  status: RunStatus;
  error: string | null;
  created_by: number | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface Run<R = Record<string, unknown>> extends RunSummary {
  result: R | null;
}

export interface Pin {
  id: number;
  ansatz: string;
  n_qubits: number;
  layers: number;
  pinned_by: number | null;
  created_at: string;
}

export interface Comment {
  id: number;
  run_id: number;
  user: UserRef | null;
  text: string;
  created_at: string;
}

export interface Machine {
  id: number;
  provider: string;
  label: string;
  created_by: number | null;
  created_at: string;
}

export interface AnsatzInfo {
  name: string;
  label: string;
  description: string;
  parameters: string;
}

export interface Topology {
  name: string;
  label: string;
}

export interface ProblemFeatures {
  n_qubits: number;
  entropy: number;
  support_fraction: number;
  max_probability: number;
  mean_mutual_information: number;
}

export interface ProblemSummary {
  id: number;
  name: string;
  n_qubits: number;
  origin: "reference" | "csv" | "formula";
  /** Exemple livré avec l'application : toujours ouvert, jamais compté par la licence. */
  example?: boolean;
  source_params: Record<string, unknown>;
  features: ProblemFeatures;
  /** Question métier (jeu de données) dont le problème est une variante ; c'est l'unité de la licence. */
  question_id?: number | null;
  question_name?: string | null;
  /** Calculs ouverts sur ses données : question activée, exemple livré, ou licence non exigée. */
  active?: boolean;
  created_by: number | null;
  created_at: string;
}

/** Question métier : un jeu de données du client, toutes tailles en qubits comprises (GET /projects/{id}/questions). */
export interface BusinessQuestion {
  id: number;
  name: string;
  created_at: string;
  /** Activée (comptée) sous la licence en cours. */
  counted: boolean;
  /** Calculs ouverts sur ses données (activée, ou licence non exigée). */
  active: boolean;
  /** Seulement des distributions d'exemple : jamais comptée. */
  examples_only: boolean;
  problems: { id: number; name: string; n_qubits: number; origin: "reference" | "csv" | "formula"; example?: boolean }[];
}

/** Édition trimestrielle du moteur (data/edition.json). */
export interface EngineEdition {
  edition: string;
  released: string;
  notes: string[];
}

/** GET /licence : état de la licence de l'installation. */
export interface LicenceStatus {
  state: "active" | "none" | "expired" | "edition_too_new" | "not_required";
  enforced: boolean;
  can_compute: boolean;
  licence: {
    licence_id: string;
    customer: string;
    kind: "licence" | "trial";
    /** null : illimité. */
    questions: number | null;
    issued: string;
    expires: string;
    days_left: number;
  } | null;
  questions_used: { question_id: number | null; name: string; project_id: number | null; activated_at: string }[];
  edition: EngineEdition | null;
}

export interface Problem extends ProblemSummary {
  probabilities: number[];
  /** Échantillons avec une partie de test : distribution de la partie mise de côté (sinon absente ou null). */
  holdout_probabilities?: number[] | null;
  /** À l'import : problèmes tirés du même fichier, rangés sous une autre question métier. */
  same_data_as?: { problem_id: number; name: string; question_id: number | null; question_name: string | null }[];
}

/** GET /projects/{id}/problems/{pid}/precheck : la question vaut-elle d'être posée ? (sans verdict). */
export interface Precheck {
  n_qubits: number;
  levels: number;
  neighbours: { family: string; n_qubits: number; distance: number }[];
  coverage: "close" | "partial" | "far" | "none";
  families?: { family: string; count: number }[];
  database?: { problems: number; min_qubits: number; max_qubits: number };
  within_database_sizes?: boolean;
  samples?: { training_rows: number; per_level: number };
}

export interface DistributionInfo {
  name: string;
  label: string;
  random: boolean;
  qubits: number[];
}

export interface CustomAnsatz {
  id: number;
  name: string;
  format: "spec" | "qasm";
  content: string;
  spec: { rotations: string[]; entangler: string; pairs?: number[][] } | null;
  n_qubits: number | null;
  created_by: number | null;
  created_at: string;
}

/** Référence d'ansatz dans les paramètres d'un run : nom du catalogue ou ansatz personnalisé. */
export type AnsatzRef = string | { custom_id: number };
