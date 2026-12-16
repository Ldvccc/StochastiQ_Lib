import { useState } from "react";

import { api } from "../api/client";
import type { Problem, Run } from "../api/types";
import { ErrorState } from "../components/common";
import { useProject } from "../components/ProjectContext";
import type { AdvisorRequest, AdvisorResult } from "./AdvisorPanel";

/** Réponse de POST /projects/{id}/study : les deux documents (HTML prêts pour l'impression A4), le modèle livré, les sorties brutes. */
interface StudyResult {
  verdict: [string, string];
  summary_html: string;
  report_html: string;
  model: Record<string, unknown> | null;
  study: { meta: { study_id: string } } & Record<string, unknown>;
}

const TRAINING_ITERATIONS = 200;
/** Échantillons avec partie de test : nombre de partages aléatoires (chaque modèle réentraîné sur chacun, erreurs moyennées). */
const STUDY_SPLITS = 5;

function download(filename: string, content: string, type: string): void {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

/** Ouvre un document de l'étude dans un nouvel onglet et lance l'impression (enregistrer en PDF). */
function openForPrint(html: string): boolean {
  const url = URL.createObjectURL(new Blob([html], { type: "text/html" }));
  const tab = window.open(url, "_blank");
  if (!tab) {
    URL.revokeObjectURL(url);
    return false;
  }
  tab.addEventListener("load", () => {
    tab.focus();
    tab.print();
  });
  // L'onglet garde son document : l'adresse peut être libérée une fois chargée.
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
  return true;
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * Étude « Go / No-Go » : les mêmes documents que scripts/build_study.py.
 * Le front entraîne la configuration conseillée (run « training »), puis le serveur recalcule la recommandation
 * et rend la synthèse d'une page et le rapport complet.
 */
export function StudyCard({ request }: { request: AdvisorRequest }) {
  const { project } = useProject();
  const [client, setClient] = useState("");
  const [step, setStep] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [study, setStudy] = useState<StudyResult | null>(null);
  const [blocked, setBlocked] = useState(false);
  const machines = [request.backend, ...request.compare_backends].filter((b) => b.startsWith("fiche:")).map((b) => b.slice(6));
  const settings = { preference: request.preference, tolerance: request.tolerance, uncertainty_threshold: request.uncertainty_threshold };

  async function build() {
    setError(null);
    setStudy(null);
    try {
      setStep("Recommendation on the ideal simulator…");
      const ideal = await api.post<AdvisorResult>(`/projects/${project.id}/recommend`, { problem_id: request.problem_id, engine: "v0", ...settings });
      const config = ideal.recommendation.config;
      let trainingRunId: number | null = null;
      if (config) {
        const problem = await api.get<Problem>(`/projects/${project.id}/problems/${request.problem_id}`);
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
        const created = await api.post<Run>(`/projects/${project.id}/runs`, { kind: "training", params });
        setStep(
          splits > 1
            ? `Training ${config.ansatz}, ${config.layers} layer(s), on ${splits} random splits of the samples (run #${created.id}), a few minutes…`
            : `Training ${config.ansatz}, ${config.layers} layer(s), ${TRAINING_ITERATIONS} iterations (run #${created.id}), usually under a minute…`,
        );
        for (;;) {
          const run = await api.get<Run>(`/projects/${project.id}/runs/${created.id}`);
          if (run.status === "done") break;
          if (run.status === "failed") throw new Error(`Training run #${created.id} ${run.status}: ${run.error ?? "no details"}`);
          await sleep(1500);
        }
        trainingRunId = created.id;
      }
      setStep("Writing the summary and the full report…");
      const result = await api.post<StudyResult>(`/projects/${project.id}/study`, {
        problem_id: request.problem_id,
        machines,
        ...settings,
        training_run_id: trainingRunId,
        client: client.trim() || null,
      });
      setStudy(result);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setStep(null);
    }
  }

  function open(html: string) {
    setBlocked(!openForPrint(html));
  }

  const id = study?.study.meta.study_id ?? "study";
  return (
    <section className="card no-print" aria-labelledby="etude">
      <h2 id="etude">Benchmark study (PDF)</h2>
      <p className="muted">
        The client deliverable: a one-page summary to decide in a minute, and a full report (data, quantum vs classical at equal size, hardware, outlook,
        delivered model, method). The recommended configuration is trained first (exact simulation), so the verdict rests on a real run, not only on the
        prediction.
      </p>
      <div className="row" style={{ alignItems: "flex-end" }}>
        <label style={{ flex: "1 1 220px" }}>
          Prepared for (optional)
          <input type="text" maxLength={80} value={client} onChange={(e) => setClient(e.target.value)} placeholder="Client or team name" />
        </label>
        <button type="button" onClick={() => void build()} disabled={step !== null}>
          {step !== null ? "Building…" : study ? "Build again" : "Build the study"}
        </button>
      </div>
      {step && (
        <p role="status" aria-live="polite">
          {step}
        </p>
      )}
      {error && <ErrorState message={error} />}
      {study && (
        <>
          <p role="status">
            Verdict: <strong>{study.verdict[0]}</strong> ({study.verdict[1]}). Study {id}.
          </p>
          <div className="row">
            <button type="button" onClick={() => open(study.summary_html)}>
              Summary (1 page)
            </button>
            <button type="button" onClick={() => open(study.report_html)}>
              Full report
            </button>
            {study.model && (
              <button type="button" className="secondary" onClick={() => download(`${id}-model.json`, JSON.stringify(study.model, null, 1), "application/json")}>
                Delivered model (JSON)
              </button>
            )}
            <button type="button" className="secondary" onClick={() => download(`${id}-study.json`, JSON.stringify(study.study, null, 1), "application/json")}>
              Raw outputs (study.json)
            </button>
          </div>
          <p className="muted">
            Each document opens in a new tab with the print dialog: choose "Save as PDF", A4, and untick "Headers and footers" (the documents print their own).
          </p>
          {blocked && <ErrorState message="The browser blocked the new tab: allow pop-ups for this site, then click again." />}
        </>
      )}
    </section>
  );
}
