import { useState } from "react";

import { api } from "../api/client";
import type { Precheck, Problem } from "../api/types";
import { useAsync } from "../lib/useAsync";
import { ErrorState, GuardedButton, Loading } from "./common";
import { useLicence } from "./LicenceContext";
import { useProject } from "./ProjectContext";

/** « 2 of 3 left », « unlimited » : places de questions restantes sous la licence. */
export function questionsLeft(used: number, allowed: number | null | undefined): { left: number | null; label: string } {
  if (allowed == null) return { left: null, label: "unlimited" };
  const left = Math.max(0, allowed - used);
  return { left, label: `${left} of ${allowed} left` };
}

/**
 * Activation de la question métier d'un problème. Avant : profil et pré-diagnostic seulement. Après : recommandation,
 * entraînement et étude sans limite sur ces données, toutes tailles comprises, jusqu'à la fin de la licence.
 */
export function ActivationPanel({ problem, onActivated }: { problem: Problem; onActivated: () => void }) {
  const { project, can, reason } = useProject();
  const { licence, reload } = useLicence();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  if (!licence || !licence.enforced) return null;
  // Distribution d'exemple : toujours ouverte, jamais comptée ; le dire, sinon le compteur à 0 surprend.
  if (problem.example)
    return (
      <p className="activation on" role="status">
        <span className="pill">Example</span> Example delivered with StochastiQ: always open, and never counted by the licence. Everything you create
        yourself (file, formula or reference shape) is a business question, counted once you activate it.
      </p>
    );
  if (problem.question_id == null) return null;
  const name = problem.question_name ?? problem.name;
  const expires = licence.licence?.expires;
  const until = expires ? ` until ${expires}` : "";

  if (problem.active) {
    return (
      <p className="activation on" role="status">
        <span className="pill verdict go">Activated</span> Business question “{name}”: recommendations, trainings and studies on this data are unlimited
        {until}, at every size.
      </p>
    );
  }

  const { left, label } = questionsLeft(licence.questions_used.length, licence.licence?.questions);
  const full = left === 0;

  async function activate() {
    if (!window.confirm(`Activate the business question “${name}”? It uses one of your licence questions (${label})${until}. This cannot be undone.`))
      return;
    setError(null);
    setBusy(true);
    try {
      await api.post(`/projects/${project.id}/questions/${problem.question_id}/activate`, {});
      reload();
      onActivated();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="activation">
      <p>
        <span className="pill verdict">Not activated</span> Business question “{name}”. You can look at this data and its pre-diagnostic for free.
        Activate it to get the recommendation and the verdict, train models on it and build studies, without limit{until}, at every size.
      </p>
      <GuardedButton
        allowed={can("run")}
        reason={reason("run")}
        disabled={busy || full || !licence.can_compute}
        onClick={() => void activate()}
      >
        Activate this question ({label})
      </GuardedButton>
      {full && (
        <p className="muted">
          All the questions of your licence are activated. Import new data as a new size of an activated question, or extend the licence.
        </p>
      )}
      {error && <ErrorState message={error} />}
    </div>
  );
}

const COVERAGE: Record<Precheck["coverage"], string> = {
  close: "Close to problems already measured in the database: the recommendation will rest on similar cases.",
  partial: "Partly covered: the closest measured problems differ somewhat; the recommendation will be less certain.",
  far: "Far from every measured problem: the recommendation will say how uncertain it is, and may ask for more benchmarks.",
  none: "The benchmark database is empty on this installation.",
};

function familyLabel(family: string): string {
  return family === "csv" ? "client data" : family.replace(/_/g, " ");
}

/** Pré-diagnostic gratuit : la question vaut-elle d'être posée ? Cas proches, couverture, taille, quantité de données. Aucun verdict. */
export function PrecheckCard({ problemId }: { problemId: number }) {
  const { project } = useProject();
  const pre = useAsync(() => api.get<Precheck>(`/projects/${project.id}/problems/${problemId}/precheck`), [project.id, problemId]);
  return (
    <section className="card" aria-labelledby="pre-diagnostic">
      <h2 id="pre-diagnostic">Pre-diagnostic</h2>
      <p className="muted">Free, before activation: is this question worth asking? It gives no verdict and no configuration.</p>
      {pre.loading ? (
        <Loading label="Comparing with the database" />
      ) : pre.error || !pre.data ? (
        <ErrorState message={pre.error ?? "No pre-diagnostic."} onRetry={pre.reload} />
      ) : (
        <ul>
          <li>{COVERAGE[pre.data.coverage]}</li>
          {pre.data.families && pre.data.families.length > 0 && (
            <li>
              Closest known cases: {pre.data.families.map((f) => `${familyLabel(f.family)}${f.count > 1 ? ` (${f.count})` : ""}`).join(", ")}
              {pre.data.database ? `, among ${pre.data.database.problems.toLocaleString("en-US")} problems measured.` : "."}
            </li>
          )}
          {pre.data.database && (
            <li>
              {pre.data.n_qubits} qubits ({pre.data.levels.toLocaleString("en-US")} levels):{" "}
              {pre.data.within_database_sizes
                ? `within the sizes measured in the database (${pre.data.database.min_qubits} to ${pre.data.database.max_qubits} qubits).`
                : `outside the sizes measured in the database (${pre.data.database.min_qubits} to ${pre.data.database.max_qubits} qubits): the recommendation extrapolates.`}
            </li>
          )}
          {pre.data.samples && (
            <li>
              {pre.data.samples.training_rows.toLocaleString("en-US")} training samples, {pre.data.samples.per_level} per level
              {pre.data.samples.per_level < 5
                ? ": few samples per level, sampling noise will weigh on every model, quantum or classical. A smaller size may answer better."
                : "."}
            </li>
          )}
        </ul>
      )}
    </section>
  );
}
