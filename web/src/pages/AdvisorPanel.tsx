import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { api, ApiError } from "../api/client";
import type { ProblemSummary } from "../api/types";
import { TradeoffScatter } from "../components/charts";
import { ErrorState, Loading } from "../components/common";
import { useProject } from "../components/ProjectContext";
import { APP_VERSION } from "../lib/csv";
import { formatNumber, formatMetric } from "../lib/format";
import { useAsync } from "../lib/useAsync";
import type { HardwareProfileInfo } from "./HardwarePage";
import { StudyCard } from "./StudyPanel";

// ---- Types de la réponse de POST /projects/{id}/recommend ----

export interface AdvisorConfig {
  ansatz: string;
  layers: number;
  loss: string | null;
  optimizer: string | null;
  backend: string;
}

export interface AdvisorCost {
  qpu_s: number | null;
  money: number | null;
  shots: number | null;
  evaluations: number | null;
  currency: string | null;
  known: boolean;
}

export interface AdvisorPoint {
  config: AdvisorConfig;
  label: string;
  backend_label?: string;
  tvd: number;
  fidelity: number | null;
  uncertainty: number | null;
  cost: AdvisorCost;
  on_front?: boolean;
  score?: number;
  cost_key?: string;
}

export interface AdvisorDecision {
  choice: "classical" | "simulator" | "quantum_hardware";
  gain_vs_classical: number;
  gain_vs_simulator: number | null;
  tolerance: number;
  classical: { name: string; tvd: number };
  simulator_tvd: number;
  explanation: string;
}

export interface AdvisorResult {
  problem: { id: number; name: string; n_qubits: number; family: string };
  recommendation: {
    engine: "v0" | "v1";
    status: "ok" | "insufficient_data";
    config: AdvisorConfig | null;
    predicted: { tvd?: number; fidelity?: number | null };
    uncertainty: number | null;
    justification: string[];
    message: string | null;
  };
  proposals: (AdvisorPoint & { reason: string; score: number })[];
  tradeoff: {
    points: AdvisorPoint[];
    front: AdvisorPoint[];
    chosen: AdvisorPoint | null;
    decision: AdvisorDecision | null;
    summary?: string;
    notes: string[];
    preference: number;
    tolerance: number;
    simulator_reference?: boolean;
    warning?: string | null;
  };
  base_rows: number | null;
}

export interface AdvisorRequest {
  problem_id: number;
  engine: "v0" | "v1";
  backend: string;
  compare_backends: string[];
  preference: number;
  tolerance: number;
  uncertainty_threshold: number;
}

export interface ValidationBlock {
  n_problems: number;
  top1_accuracy: number | null;
  topk_accuracy: number | null;
  near_optimal_rate: number | null;
  mean_regret_tvd: number | null;
  median_regret_tvd: number | null;
  max_regret_tvd: number | null;
  mean_regret_tvd_topk: number | null;
  mean_regret_fidelity: number | null;
  avoided_fraction: number | null;
  circuits_avoided_fraction: number | null;
  rule_top1_accuracy: number | null;
  rule_mean_regret_tvd: number | null;
  random_top1_accuracy: number | null;
  random_mean_regret_tvd: number | null;
}

export interface ValidationSummary {
  top_k: number;
  near: number;
  overall: ValidationBlock;
  confident: ValidationBlock & { share: number | null };
  by_qubits: Record<string, ValidationBlock>;
  by_family: Record<string, ValidationBlock>;
  generated_at?: string;
  grid?: { rows: number; problems: number; configs_per_problem: number; seeds: number[]; qubits: number[] };
}

/** Synthèse de la validation, ou null si elle n'a pas été calculée (404). */
export function loadValidation(projectId: number): Promise<ValidationSummary | null> {
  return api.get<ValidationSummary>(`/projects/${projectId}/recommend/validation`).catch((err: unknown) => {
    if (err instanceof ApiError && err.status === 404) return null;
    throw err;
  });
}

const FAMILY_LABELS: Record<string, string> = {
  gaussian: "Gaussians",
  gaussian_mixture: "Gaussian mixtures",
  lognormal: "Log-normals",
  ising_boltzmann: "Ising",
  independent_bits: "Independent bits",
  sparse_random: "Random sparse",
  bars_and_stripes: "Bars-and-Stripes",
};

function pct(value: number | null | undefined): string {
  return value === null || value === undefined ? "n/a" : `${formatNumber(value * 100, 0)}%`;
}

export function validationSentence(v: ValidationSummary): string {
  const o = v.overall;
  return (
    `Leave-one-out validation on ${o.n_problems} distributions (${Object.keys(v.by_family).length} famil${Object.keys(v.by_family).length > 1 ? "ies" : "y"}, ${v.grid ? `${Math.min(...v.grid.qubits)} to ${Math.max(...v.grid.qubits)}` : "3 to 6"} qubits): ` +
    `the recommended configuration is the best one in ${pct(o.top1_accuracy)} of cases, the best one is among the first ${v.top_k} in ${pct(o.topk_accuracy)} of cases, ` +
    `mean TVD regret ${formatMetric(o.mean_regret_tvd)} (fixed rule: ${pct(o.rule_top1_accuracy)} and ${formatMetric(o.rule_mean_regret_tvd)}), ${pct(o.avoided_fraction)} of training runs avoided.`
  );
}

export function ValidationSection({ summary }: { summary: ValidationSummary | null }) {
  if (!summary) {
    return (
      <section className="card" aria-labelledby="validation">
        <h2 id="validation">Validation</h2>
        <p className="muted">Validation not computed: run scripts/validate_recommender.py (build then evaluate) to measure the recommender's reliability.</p>
      </section>
    );
  }
  const o = summary.overall;
  const k = summary.top_k;
  return (
    <section className="card" aria-labelledby="validation">
      <h2 id="validation">Validation</h2>
      <p>{validationSentence(summary)}</p>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">Indicator</th>
              <th scope="col">V0 recommender</th>
              <th scope="col">Fixed rule</th>
              <th scope="col">Random</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">Top-1</th>
              <td className="num">{pct(o.top1_accuracy)}</td>
              <td className="num">{pct(o.rule_top1_accuracy)}</td>
              <td className="num">{pct(o.random_top1_accuracy)}</td>
            </tr>
            <tr>
              <th scope="row">Top-{k}</th>
              <td className="num">{pct(o.topk_accuracy)}</td>
              <td />
              <td />
            </tr>
            <tr>
              <th scope="row">Mean TVD regret</th>
              <td className="num">{formatMetric(o.mean_regret_tvd)}</td>
              <td className="num">{formatMetric(o.rule_mean_regret_tvd)}</td>
              <td className="num">{formatMetric(o.random_mean_regret_tvd)}</td>
            </tr>
            <tr>
              <th scope="row">Mean regret, best of {k}</th>
              <td className="num">{formatMetric(o.mean_regret_tvd_topk)}</td>
              <td />
              <td />
            </tr>
            <tr>
              <th scope="row">Training runs avoided</th>
              <td className="num">{pct(o.avoided_fraction)}</td>
              <td />
              <td />
            </tr>
          </tbody>
        </table>
      </div>
      <div className="table-wrap">
        <table>
          <caption className="muted">By number of qubits and by family</caption>
          <thead>
            <tr>
              <th scope="col">Group</th>
              <th scope="col">Problems</th>
              <th scope="col">Top-1</th>
              <th scope="col">Top-{k}</th>
              <th scope="col">Mean regret</th>
            </tr>
          </thead>
          <tbody>
            {[
              ...Object.entries(summary.by_qubits).map(([n, b]) => [`${n} qubits`, b] as const),
              ...Object.entries(summary.by_family).map(([f, b]) => [FAMILY_LABELS[f] ?? f, b] as const),
            ].map(([name, b]) => (
              <tr key={name}>
                <th scope="row">{name}</th>
                <td className="num">{b.n_problems}</td>
                <td className="num">{pct(b.top1_accuracy)}</td>
                <td className="num">{pct(b.topk_accuracy)}</td>
                <td className="num">{formatMetric(b.mean_regret_tvd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">
        Ground truth: exhaustive search{summary.grid ? ` (${summary.grid.configs_per_problem} configurations per problem, ${summary.grid.rows} training runs)` : ""}. For
        each distribution, the recommender only sees the others. Fixed rule: the configuration with the best mean rank on the other distributions. Recommendations
        deemed reliable: {pct(summary.confident.share)} of cases, with a top-1 of {pct(summary.confident.top1_accuracy)}. Details and figures: docs/VALIDATION.md.
      </p>
    </section>
  );
}

export const IDEAL = "simulateur_ideal";

export const CHOICE_LABELS: Record<AdvisorDecision["choice"], string> = {
  classical: "Classical method",
  simulator: "QCBM on a simulator",
  quantum_hardware: "QCBM on quantum hardware",
};

export const COST_LABELS: Record<string, string> = {
  money: "Estimated cost of a training run (€)",
  qpu_s: "Machine time of a training run (s)",
  shots: "Shots per training run",
  evaluations: "Circuit evaluations per training run",
};

export function backendLabel(backend: string, profiles: HardwareProfileInfo[] = []): string {
  if (backend === IDEAL) return "ideal simulator";
  if (backend.startsWith("fiche:")) return profiles.find((p) => p.id === backend.slice(6))?.label ?? backend.slice(6);
  if (backend.startsWith("aer:")) {
    const [, profile, topology] = backend.split(":");
    const level = ({ faible: "low", moyen: "medium", fort: "high" } as Record<string, string>)[profile] ?? profile;
    return `${level} noise (${topology})`;
  }
  return backend;
}

export function preferenceLabel(preference: number): string {
  if (preference <= 0.2) return "performance first";
  if (preference >= 0.8) return "cost first";
  return "balanced";
}

export function costValue(point: AdvisorPoint, key: string): number {
  const value = point.cost[key as keyof AdvisorCost];
  return typeof value === "number" ? value : 0;
}

/** Requête encodée dans l'adresse du rapport imprimable. */
export function encodeRequest(request: AdvisorRequest): string {
  return encodeURIComponent(JSON.stringify(request));
}

export function decodeRequest(value: string | null): AdvisorRequest | null {
  if (!value) return null;
  try {
    const parsed = JSON.parse(decodeURIComponent(value)) as AdvisorRequest;
    return typeof parsed.problem_id === "number" ? parsed : null;
  } catch {
    return null;
  }
}

export function TradeoffSection({ result, chartWidth }: { result: AdvisorResult; chartWidth?: number }) {
  const { tradeoff } = result;
  if (!tradeoff.chosen) return <p className="muted">No point to compare: the database holds no configuration for this hardware.</p>;
  const key = tradeoff.chosen.cost_key ?? "money";
  const points = tradeoff.points.map((p) => ({
    label: p.label,
    backend: p.backend_label ?? backendLabel(p.config.backend),
    tvd: p.tvd,
    cost: costValue(p, key),
    onFront: Boolean(p.on_front),
    chosen: p.label === tradeoff.chosen!.label && p.config.backend === tradeoff.chosen!.config.backend,
  }));
  return (
    <>
      <TradeoffScatter points={points} costLabel={COST_LABELS[key] ?? key} width={chartWidth} />
      {tradeoff.summary && <p>{tradeoff.summary}</p>}
      {tradeoff.simulator_reference && (
        <p className="muted">The ideal simulator, which costs no machine time, serves as the reference for the tolerance and does not appear on the front.</p>
      )}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">Configuration</th>
              <th scope="col">Hardware</th>
              <th scope="col">Predicted TVD</th>
              <th scope="col">Uncertainty</th>
              <th scope="col">Machine time</th>
              <th scope="col">Cost</th>
              <th scope="col">Evaluations</th>
              <th scope="col">Front</th>
            </tr>
          </thead>
          <tbody>
            {tradeoff.points.map((p, i) => (
              <tr key={`${p.config.backend}-${p.label}-${i}`}>
                <th scope="row">{p.label}</th>
                <td>{p.backend_label ?? backendLabel(p.config.backend)}</td>
                <td className="num">{formatMetric(p.tvd)}</td>
                <td className="num">{p.uncertainty === null ? "n/a" : `± ${formatMetric(p.uncertainty)}`}</td>
                <td className="num">{p.cost.qpu_s === null ? "unknown" : `${formatNumber(p.cost.qpu_s, 1)} s`}</td>
                <td className="num">{p.cost.money === null ? "unknown" : `${formatNumber(p.cost.money, 2)} ${p.cost.currency === "EUR" ? "€" : (p.cost.currency ?? "")}`}</td>
                <td className="num">{p.cost.evaluations ?? "n/a"}</td>
                <td>{p.on_front ? "yes" : "dominated"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {tradeoff.warning && (
        <div className="alert" role="note">
          <strong>Comparability limits.</strong> {tradeoff.warning}
        </div>
      )}
      {tradeoff.notes.length > 0 && (
        <ul className="muted">
          {tradeoff.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      )}
    </>
  );
}

/** Verdict de la recommandation. « predicted » : l'écran Analysis le marque comme une prédiction, que l'étude vérifie ensuite. */
export function VerdictCard({ result, predicted = false }: { result: AdvisorResult; predicted?: boolean }) {
  const { recommendation, tradeoff } = result;
  const decision = tradeoff.decision;
  return (
    <section className="card" aria-labelledby="verdict-conseil">
      {predicted && (
        <p className="muted" style={{ margin: "0 0 8px" }}>
          <span className="pill">Predicted verdict</span> From the benchmark database, not yet verified on your data.
        </p>
      )}
      <h2 id="verdict-conseil">{decision ? CHOICE_LABELS[decision.choice] : "No verdict"}</h2>
      {decision && <p style={{ fontSize: "1.1rem" }}>{decision.explanation}</p>}
      {recommendation.status === "insufficient_data" ? (
        <div className="alert" role="note">
          <strong>{recommendation.message}</strong>
        </div>
      ) : (
        recommendation.config && (
          <p>
            Recommended configuration ({recommendation.engine === "v0" ? "benchmark database" : "prediction model"}): <strong>{recommendation.config.ansatz}</strong>,{" "}
            {recommendation.config.layers} layer(s), {recommendation.config.loss?.toUpperCase()} loss, {recommendation.config.optimizer} optimizer, predicted TVD{" "}
            {formatMetric(recommendation.predicted.tvd)} ± {formatMetric(recommendation.uncertainty)}.
          </p>
        )
      )}
      <details>
        <summary>Justification</summary>
        <ul>
          {recommendation.justification.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      </details>
    </section>
  );
}

export function ProposalsTable({ result }: { result: AdvisorResult }) {
  if (result.proposals.length === 0) return null;
  return (
    <section className="card" aria-labelledby="prochains-runs">
      <h2 id="prochains-runs">Next configurations to run</h2>
      <p className="muted">Active learning: the configurations where the database is most uncertain per unit of cost, to improve the recommendation cheaply.</p>
      <ol>
        {result.proposals.map((p) => (
          <li key={`${p.config.backend}-${p.config.ansatz}-${p.config.layers}-${p.config.loss}-${p.config.optimizer}`}>
            {p.config.ansatz}, {p.config.layers} layer(s), {p.config.loss?.toUpperCase()}/{p.config.optimizer}: {p.reason}.
          </li>
        ))}
      </ol>
    </section>
  );
}

/**
 * Écran Analysis : 1. verdict prédit par la base de benchmarks (instantané, rejouable à volonté) ;
 * 2. vérification sur les données du client et rapport (l'étude Go / No-Go, quelques minutes).
 */
export function AdvisorPanel() {
  const { project } = useProject();
  const problems = useAsync(() => api.get<ProblemSummary[]>(`/projects/${project.id}/problems`), [project.id]);
  const validation = useAsync(() => loadValidation(project.id), [project.id]);
  const profiles = useAsync(() => api.get<HardwareProfileInfo[]>("/hardware-profiles"), []);
  // Lien « New study » de l'écran Reports : ?problem=<id> présélectionne le problème.
  const [params] = useSearchParams();
  const [problem, setProblem] = useState<number | null>(params.get("problem") ? Number(params.get("problem")) : null);
  const [engine, setEngine] = useState<"v0" | "v1">("v0");
  const [machines, setMachines] = useState<string[]>([]);
  const [preference, setPreference] = useState(0);
  const [tolerancePercent, setTolerancePercent] = useState(10);
  const [threshold, setThreshold] = useState(0.05);
  const [result, setResult] = useState<AdvisorResult | null>(null);
  const [lastRequest, setLastRequest] = useState<AdvisorRequest | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const firstRender = useRef(true);

  function request(): AdvisorRequest | null {
    if (problem === null) return null;
    const backends = machines.map((m) => `fiche:${m}`);
    return {
      problem_id: problem,
      engine,
      backend: backends[0] ?? IDEAL,
      compare_backends: backends.slice(1),
      preference,
      tolerance: tolerancePercent / 100,
      uncertainty_threshold: threshold,
    };
  }

  async function run() {
    const body = request();
    if (!body) return;
    setBusy(true);
    setError(null);
    try {
      setResult(await api.post<AdvisorResult>(`/projects/${project.id}/recommend`, body));
      setLastRequest(body);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  // Le curseur et la tolérance relancent la recommandation (après une courte pause) une fois un premier résultat obtenu.
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    if (!result) return;
    const timer = setTimeout(() => void run(), 350);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [preference, tolerancePercent]);

  function submit(event: FormEvent) {
    event.preventDefault();
    void run();
  }

  const selected = problems.data?.find((p) => p.id === problem) ?? null;
  const notActivated = selected?.active === false;
  const toleranceInvalid = !(tolerancePercent >= 0 && tolerancePercent <= 100);
  const thresholdInvalid = !(threshold > 0 && threshold <= 1);

  return (
    <>
      <form className="card" onSubmit={submit} aria-label="Predicted verdict">
        <h2>
          <span className="step" aria-hidden="true">
            1
          </span>{" "}
          Predicted verdict
        </h2>
        <p className="muted">
          Instant, from the benchmark database: nothing is computed on your data yet. You get the likely verdict (classical, simulator or hardware), the
          recommended configuration and the performance / cost trade-off per machine. Change the machines, the preference or the tolerance as often as you
          like.
        </p>
        {(problems.loading || profiles.loading) && <Loading />}
        {problems.error && <ErrorState message={problems.error} onRetry={problems.reload} />}
        <div className="row">
          <label style={{ flex: "1 1 220px" }}>
            Problem
            <select value={problem ?? ""} onChange={(e) => setProblem(e.target.value ? Number(e.target.value) : null)}>
              <option value="">Choose…</option>
              {(problems.data ?? []).map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.n_qubits} qubits){p.active === false ? " · not activated" : ""}
                </option>
              ))}
            </select>
          </label>
        </div>
        {notActivated && selected && (
          <p className="activation" role="note">
            <span>
              The business question “{selected.question_name ?? selected.name}” is not activated yet.{" "}
              <Link to={`/projects/${project.id}/problemes?problem=${selected.id}`}>Open the problem</Link> to see its free pre-diagnostic and activate it.
            </span>
          </p>
        )}
        <fieldset style={{ marginTop: 12, border: 0, padding: 0 }}>
          <legend className="muted">Target machines (none: simulator only)</legend>
          <div className="row">
            {(profiles.data ?? []).map((p) => (
              <label key={p.id} style={{ flexDirection: "row", alignItems: "center", minHeight: 44 }}>
                <input
                  type="checkbox"
                  checked={machines.includes(p.id)}
                  onChange={(e) => setMachines(e.target.checked ? [...machines, p.id] : machines.filter((m) => m !== p.id))}
                  style={{ minHeight: 0, width: 20, height: 20 }}
                />
                {p.label}
              </label>
            ))}
          </div>
        </fieldset>
        <div className="row" style={{ marginTop: 12, alignItems: "flex-end" }}>
          <label style={{ flex: "1 1 260px" }}>
            Preference: {preferenceLabel(preference)}
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={preference}
              onChange={(e) => setPreference(Number(e.target.value))}
              aria-valuetext={`${formatNumber(preference, 2)}, ${preferenceLabel(preference)}`}
            />
            <span className="muted" style={{ display: "flex", justifyContent: "space-between" }}>
              <span>Performance</span>
              <span>Cost</span>
            </span>
          </label>
          <label style={{ minWidth: 140 }}>
            Tolerance (%)
            <input type="number" min={0} max={100} step={1} value={tolerancePercent} onChange={(e) => setTolerancePercent(Number(e.target.value))} aria-invalid={toleranceInvalid} />
            {toleranceInvalid && <span className="field-error">Tolerance: from 0 to 100%.</span>}
          </label>
        </div>
        <p className="muted">
          Tolerance: minimum relative gain required from quantum over the best classical method, then from a machine over the simulator; below it, the recommendation
          is classical or the simulator.
        </p>
        <details style={{ marginTop: 8 }}>
          <summary>Advanced settings</summary>
          <div className="row" style={{ marginTop: 8, alignItems: "flex-end" }}>
            <label>
              Engine
              <select value={engine} onChange={(e) => setEngine(e.target.value as "v0" | "v1")}>
                <option value="v0">V0: benchmark database (best average rank, then same size)</option>
                <option value="v1">V1: prediction model</option>
              </select>
            </label>
            <label style={{ minWidth: 140 }}>
              Uncertainty threshold (TVD)
              <input type="number" min={0.001} max={1} step="any" value={threshold} onChange={(e) => setThreshold(Number(e.target.value))} aria-invalid={thresholdInvalid} />
              {thresholdInvalid && <span className="field-error">Threshold: from 0 (excluded) to 1.</span>}
            </label>
          </div>
        </details>
        <div className="row" style={{ marginTop: 8 }}>
          <button type="submit" disabled={problem === null || busy || toleranceInvalid || thresholdInvalid || notActivated}>
            {busy ? "Computing…" : "Predict"}
          </button>
          {result && lastRequest && (
            <Link to={`/projects/${project.id}/rapport?conseil=${encodeRequest(lastRequest)}`}>Printable prediction</Link>
          )}
        </div>
        {error && <ErrorState message={error} />}
      </form>
      {result && (
        <>
          <VerdictCard result={result} predicted />
          {result.recommendation.engine === "v0" && validation.data && <p className="muted">{validationSentence(validation.data)}</p>}
          <section className="card" aria-labelledby="compromis">
            <h2 id="compromis">Performance / cost trade-off</h2>
            <TradeoffSection result={result} />
          </section>
        </>
      )}
      {result && lastRequest ? (
        <StudyCard key={lastRequest.problem_id} request={lastRequest} />
      ) : (
        <section className="card" aria-labelledby="etude">
          <h2 id="etude">
            <span className="step" aria-hidden="true">
              2
            </span>{" "}
            Verify on my data and write the report
          </h2>
          <p className="muted">Available once the predicted verdict is shown: it trains the recommended configuration on your data and writes the report.</p>
        </section>
      )}
    </>
  );
}

/** Rapport imprimable du conseil : la requête est rejouée à l'ouverture (paramètre « conseil » de l'adresse). */
export function AdvisorReport({ request }: { request: AdvisorRequest }) {
  const { project } = useProject();
  const body = JSON.stringify(request);
  const response = useAsync(() => api.post<AdvisorResult>(`/projects/${project.id}/recommend`, JSON.parse(body) as AdvisorRequest), [project.id, body]);
  const validation = useAsync(() => loadValidation(project.id), [project.id]);
  if (response.loading) return <Loading label="Loading report" />;
  if (response.error || !response.data) return <ErrorState message={response.error ?? "Report unavailable."} onRetry={response.reload} />;
  const result = response.data;
  const machines = [request.backend, ...request.compare_backends].filter((b) => b !== IDEAL);
  return (
    <article className="report">
      <div className="no-print row" style={{ marginBottom: 16 }}>
        <Link to={`/projects/${project.id}/analyse?problem=${request.problem_id}`}>Back to the analysis</Link>
        <button type="button" onClick={() => window.print()}>
          Print
        </button>
      </div>
      <h1>Is quantum worth it?</h1>
      <p className="muted">
        Project "{project.name}", problem "{result.problem.name}" ({result.problem.n_qubits} qubits). StochastiQ {APP_VERSION}.
      </p>
      <section className="card" aria-labelledby="conseil-cadre">
        <h2 id="conseil-cadre">Setup</h2>
        <ul>
          <li>Engine: {result.recommendation.engine === "v0" ? "V0, benchmark database: best average rank first, then alternately the best at the same size; predicted TVD from the nearest neighbours" : "V1, prediction model with uncertainty"}.</li>
          <li>Database: {result.base_rows ?? "n/a"} usable benchmark(s).</li>
          <li>Target hardware: {machines.length ? machines.map((m) => backendLabel(m)).join(", ") : "ideal simulator only"}.</li>
          <li>
            Preference {formatNumber(request.preference, 2)} ({preferenceLabel(request.preference)}), tolerance {formatNumber(request.tolerance * 100, 0)}%, uncertainty
            threshold {formatMetric(request.uncertainty_threshold)}.
          </li>
        </ul>
      </section>
      <VerdictCard result={result} predicted />
      <section className="card" aria-labelledby="conseil-compromis">
        <h2 id="conseil-compromis">Performance / cost trade-off</h2>
        <TradeoffSection result={result} chartWidth={680} />
      </section>
      <ProposalsTable result={result} />
      {result.recommendation.engine === "v0" && !validation.loading && !validation.error && <ValidationSection summary={validation.data} />}
      <section className="card" aria-labelledby="conseil-methode">
        <h2 id="conseil-methode">Method and limits</h2>
        <p>
          Pareto front: a configuration is discarded if another one is at least as good in TVD, fidelity and cost, and strictly better on one of them. The
          slider picks the point on the front that minimises (1 − p) × normalised TVD + p × normalised cost (weighted sum, a modelling choice).
        </p>
        <p>
          Tolerance: if the simulated QCBM does not beat the best classical method by at least the tolerance (relative TVD gain), the advice is classical;
          if a machine does not beat the simulator by at least the tolerance, the advice is the simulator.
        </p>
        <p>
          Costs estimated for a 200-iteration training run from the hardware spec sheets (time per shot, generic prices): orders of magnitude, not quotes.
          Details are in docs/RECOMMANDATION.md.
        </p>
      </section>
    </article>
  );
}
