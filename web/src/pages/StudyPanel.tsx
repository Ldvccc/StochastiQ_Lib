import { useState } from "react";
import { Link } from "react-router-dom";

import { ErrorState } from "../components/common";
import { useLicence } from "../components/LicenceContext";
import { useProject } from "../components/ProjectContext";
import { downloadFile } from "../lib/csv";
import { openDocument, PRINT_HINT } from "../lib/documents";
import { runStudy, type StudyResult } from "../lib/study";
import type { AdvisorRequest } from "./AdvisorPanel";

/**
 * Étape 2 de l'écran Analysis, l'étude « Go / No-Go » : les mêmes documents que scripts/build_study.py.
 * Le front entraîne la configuration conseillée (run « training »), puis le serveur recalcule la recommandation
 * et rend la synthèse d'une page et le rapport complet.
 */
export function StudyCard({ request }: { request: AdvisorRequest }) {
  const { project } = useProject();
  const { reload: reloadLicence } = useLicence();
  const [client, setClient] = useState("");
  const [step, setStep] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [study, setStudy] = useState<StudyResult | null>(null);
  const machines = [request.backend, ...request.compare_backends].filter((b) => b.startsWith("fiche:")).map((b) => b.slice(6));
  const settings = { preference: request.preference, tolerance: request.tolerance, uncertainty_threshold: request.uncertainty_threshold };

  async function build() {
    setError(null);
    setStudy(null);
    try {
      setStudy(await runStudy(project.id, { problem_id: request.problem_id, machines, ...settings, client: client.trim() || null }, setStep));
      reloadLicence();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setStep(null);
    }
  }

  function open(html: string) {
    setError(null);
    openDocument(html).catch((err: Error) => setError(err.message));
  }

  const id = study?.study.meta.study_id ?? "study";
  return (
    <section className="card no-print" aria-labelledby="etude">
      <h2 id="etude">
        <span className="step" aria-hidden="true">
          2
        </span>{" "}
        Verify on my data and write the report
      </h2>
      <p className="muted">
        A few minutes. The recommended configuration is trained on your data (exact simulation, on several splits) and compared with strong classical
        models trained on the same data: the verdict becomes <strong>measured</strong>, not predicted. Then the documents are written: a one-page summary
        to decide in a minute, and a full report (data, quantum vs classical at equal size, hardware, outlook, delivered model, method). Each study is kept
        in Reports.
      </p>
      <div className="row" style={{ alignItems: "flex-end" }}>
        <label style={{ flex: "1 1 220px" }}>
          Prepared for (optional)
          <input type="text" maxLength={80} value={client} onChange={(e) => setClient(e.target.value)} placeholder="Client or team name" />
        </label>
        <button type="button" onClick={() => void build()} disabled={step !== null}>
          {step !== null ? "Verifying…" : study ? "Verify again" : "Verify and write the report"}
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
            Measured verdict on your data: <strong>{study.verdict[0]}</strong> ({study.verdict[1]}). Study {id}.
            {study.id !== null && (
              <>
                {" "}
                Saved to <Link to={`/projects/${project.id}/rapports`}>Reports</Link>, with the earlier studies of this problem.
              </>
            )}
          </p>
          <div className="row">
            <button type="button" onClick={() => open(study.summary_html)}>
              Summary (1 page)
            </button>
            <button type="button" onClick={() => open(study.report_html)}>
              Full report
            </button>
            {study.model && (
              <button type="button" className="secondary" onClick={() => downloadFile(`${id}-model.json`, JSON.stringify(study.model, null, 1), "application/json")}>
                Delivered model (JSON)
              </button>
            )}
            <button type="button" className="secondary" onClick={() => downloadFile(`${id}-study.json`, JSON.stringify(study.study, null, 1), "application/json")}>
              Raw outputs (study.json)
            </button>
          </div>
          <p className="muted">{PRINT_HINT}</p>
        </>
      )}
    </section>
  );
}
