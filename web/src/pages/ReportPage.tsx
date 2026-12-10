import { Link, useSearchParams } from "react-router-dom";

import { ErrorState, Loading } from "../components/common";
import { useProject } from "../components/ProjectContext";
import { CsvButton } from "../components/science";
import { formatDateTime, formatMetric, formatPercent } from "../lib/format";
import { NOISE_DISCLAIMER, NOISE_TOPOLOGY_LABELS, profileLabel, recommendationSentences, type RecommendationResult } from "../lib/reading";
import { useRunPolling } from "../lib/runs";
import { AdvisorReport, decodeRequest } from "./AdvisorPanel";
import { csvRows, RankingTable } from "./RecommendationPage";

/** Téléchargement d'un objet en JSON (rapport exportable). */
export function downloadJson(filename: string, value: unknown): void {
  const blob = new Blob([JSON.stringify(value, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

/** Rapport imprimable d'une recommandation (feuille de style d'impression dans theme.css). */
export function ReportPage() {
  const [params] = useSearchParams();
  const advice = decodeRequest(params.get("conseil"));
  if (advice) return <AdvisorReport request={advice} />;
  return <RunReport />;
}

function RunReport() {
  const { project } = useProject();
  const [params] = useSearchParams();
  const runId = params.get("run") ? Number(params.get("run")) : null;
  const { run, error } = useRunPolling<RecommendationResult>(project.id, runId);
  if (runId === null) return <ErrorState message="No recommendation selected: open the report from the Recommendation screen." />;
  if (error) return <ErrorState message={error} />;
  if (!run) return <Loading label="Loading report" />;
  if (run.kind !== "recommendation") return <ErrorState message={`Run #${run.id} is not a recommendation.`} />;
  if (run.status !== "done" || !run.result) return <ErrorState message={`Recommendation #${run.id} is not finished.`} />;
  const result = run.result;
  const p = run.params as Record<string, unknown>;
  const exportParams = { ...p, target: undefined, existing: undefined };
  const intervals = result.items.filter((item) => item.source !== "measured");
  const coverage = intervals.map((item) => item.prediction.final_tvd.coverage);
  return (
    <article className="report">
      <div className="no-print row" style={{ marginBottom: 16 }}>
        <Link to={`/projects/${project.id}/recommandation?run=${run.id}`}>Back to the recommendation</Link>
        <button type="button" onClick={() => window.print()}>
          Print
        </button>
        <CsvButton filename={`report-${run.id}.csv`} rows={csvRows(result)} params={exportParams} />
        <button type="button" className="secondary" onClick={() => downloadJson(`report-${run.id}.json`, { run_id: run.id, project: project.name, params: exportParams, result })}>
          Export as JSON
        </button>
      </div>
      <h1>Recommendation report</h1>
      <p className="muted">
        Project "{project.name}", run #{run.id}, finished {run.finished_at ? formatDateTime(run.finished_at) : "n/a"}. StochastiQ, university prototype.
      </p>
      <section className="card" aria-labelledby="rapport-cadre">
        <h2 id="rapport-cadre">Setup</h2>
        <ul>
          <li>
            Problem "{String(p.problem_name)}": {result.n_qubits} qubits.
          </li>
          <li>{result.layers} layer(s) per ansatz; budget of {result.budget} iterations.</li>
          <li>
            {result.noise_profile
              ? `Noise ${profileLabel(result.noise_profile)}, ${NOISE_TOPOLOGY_LABELS[result.topology]} topology. ${NOISE_DISCLAIMER}`
              : "Noiseless: TVD after exact training."}
          </li>
        </ul>
      </section>
      <section className="card" aria-labelledby="rapport-verdict">
        <h2 id="rapport-verdict">Verdict</h2>
        {recommendationSentences(result).map((sentence) => (
          <p key={sentence}>{sentence}</p>
        ))}
      </section>
      <section className="card" aria-labelledby="rapport-classement">
        <h2 id="rapport-classement">Ranking</h2>
        <RankingTable result={result} />
        <p className="muted">
          Best classical baseline: TVD {formatMetric(result.classical.best_tvd)}, fitted on the problem's distribution with at most{" "}
          {result.classical.max_parameters ?? "as many"} parameters, as many as the first-ranked ansatz (independent marginals, Chow-Liu tree,
          autoregressive model, tensor network, restricted Boltzmann machine or exact probability table).
        </p>
      </section>
      <section className="card" aria-labelledby="rapport-methode">
        <h2 id="rapport-methode">Method and limits</h2>
        <p>
          Unmeasured TVDs are predicted by StochastiQ's AI (gradient boosting) from the features of the circuit, the problem and the noise. A training run
          already done in the project, on the same problem and the same number of layers, takes precedence over the prediction.
        </p>
        <p>
          A 10-90% interval is only shown if its coverage measured in validation, for a comparable case, is between 70% and 90%
          {coverage.length > 0 ? ` (coverages of the cases in this report: ${[...new Set(coverage.map(formatPercent))].join(", ")})` : ""}. Without a reliable interval, the
          prediction gets a margin of twice its mean validation error, and the verdict is only "probable".
        </p>
        <p>
          A measured TVD (a single initialisation) has no interval: it is only judged better or worse than the classical baseline if the gap exceeds
          10%; otherwise, it is equivalent.
        </p>
        <p>
          The Expressibility, Entanglement and Gradient variance columns come from a light diagnostic ({String(p.n_samples ?? 200)} samples): they are
          indicative only, expressibility is overestimated below 1000 samples, and they do not enter the prediction, which only relies on the
          circuit structure, the problem and the noise.
        </p>
        <p>
          Budget of {result.budget} iterations, i.e. {result.decision.n_trainings} training run(s) of 200 iterations: only the best-ranked ansätze among those
          still to be separated are suggested for training; an ansatz already trained in the project is never suggested.
        </p>
        <p>A single initialisation per training run; simulation, no real machine. Validation details are in docs/PREDICTION.md.</p>
      </section>
    </article>
  );
}
