/**
 * Étude « Go / No-Go » : les mêmes documents que scripts/build_study.py.
 * Le front entraîne la configuration conseillée (run « training »), puis le serveur recalcule la recommandation
 * et rend la synthèse d'une page et le rapport complet. Partagé par l'encart d'étude et la veille de l'écran Reports.
 */
import { api } from "../api/client";
import type { Problem, Run } from "../api/types";
import type { AdvisorResult } from "../pages/AdvisorPanel";

/** Réponse de POST /projects/{id}/study : les deux documents (HTML prêts pour l'impression A4), le modèle livré, les sorties brutes. */
export interface StudyResult {
  /** Étude gardée dans l'historique (écran « Reports ») ; null pour un lecteur, rien n'est gardé. */
  id: number | null;
  verdict: [string, string];
  summary_html: string;
  report_html: string;
  model: Record<string, unknown> | null;
  study: { meta: { study_id: string; edition?: string | null } } & Record<string, unknown>;
}

export interface StudyRequest {
  problem_id: number;
  /** Fiches de machines (sans le préfixe « fiche: »). */
  machines: string[];
  preference: number;
  tolerance: number;
  uncertainty_threshold: number;
  client: string | null;
}

export const TRAINING_ITERATIONS = 200;
/** Échantillons avec partie de test : nombre de partages aléatoires (chaque modèle réentraîné sur chacun, erreurs moyennées). */
export const STUDY_SPLITS = 5;

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

export async function runStudy(projectId: number, request: StudyRequest, onStep: (step: string) => void): Promise<StudyResult> {
  const settings = { preference: request.preference, tolerance: request.tolerance, uncertainty_threshold: request.uncertainty_threshold };
  onStep("Recommendation on the ideal simulator…");
  const ideal = await api.post<AdvisorResult>(`/projects/${projectId}/recommend`, { problem_id: request.problem_id, engine: "v0", ...settings });
  const config = ideal.recommendation.config;
  let trainingRunId: number | null = null;
  if (config) {
    const problem = await api.get<Problem>(`/projects/${projectId}/problems/${request.problem_id}`);
    const splits = problem.holdout_probabilities ? STUDY_SPLITS : 1;
    const params = {
      problem_id: request.problem_id,
      ansatz: config.ansatz,
      layers: config.layers,
      ...(config.loss ? { loss: config.loss } : {}),
      ...(config.optimizer ? { optimizer: config.optimizer } : {}),
      max_iter: TRAINING_ITERATIONS,
      seed: 0,
      ...(splits > 1 ? { resplits: splits - 1 } : {}),
    };
    const created = await api.post<Run>(`/projects/${projectId}/runs`, { kind: "training", params });
    onStep(
      splits > 1
        ? `Training ${config.ansatz}, ${config.layers} layer(s), on ${splits} random splits of the samples (run #${created.id}), a few minutes…`
        : `Training ${config.ansatz}, ${config.layers} layer(s), ${TRAINING_ITERATIONS} iterations (run #${created.id}), usually under a minute…`,
    );
    for (;;) {
      const run = await api.get<Run>(`/projects/${projectId}/runs/${created.id}`);
      if (run.status === "done") break;
      if (run.status === "failed") throw new Error(`Training run #${created.id} ${run.status}: ${run.error ?? "no details"}`);
      await sleep(1500);
    }
    trainingRunId = created.id;
  }
  onStep("Writing the summary and the full report…");
  return api.post<StudyResult>(`/projects/${projectId}/study`, {
    problem_id: request.problem_id,
    machines: request.machines,
    ...settings,
    training_run_id: trainingRunId,
    client: request.client,
  });
}
