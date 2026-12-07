import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { api, ApiError } from "../api/client";
import type { ProblemSummary } from "../api/types";
import { TradeoffScatter } from "../components/charts";
import { ErrorState, Loading } from "../components/common";
import { useProject } from "../components/ProjectContext";
import { formatFr, formatMetric } from "../lib/format";
import { useAsync } from "../lib/useAsync";
import type { HardwareProfileInfo } from "./HardwarePage";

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
  gaussian: "Gaussiennes",
  gaussian_mixture: "Mélanges de gaussiennes",
  lognormal: "Log-normales",
  ising_boltzmann: "Ising",
  independent_bits: "Bits indépendants",
  sparse_random: "Creuses aléatoires",
  bars_and_stripes: "Bars-and-Stripes",
};

function pct(value: number | null | undefined): string {
  return value === null || value === undefined ? "n/a" : `${formatFr(value * 100, 0)} %`;
}

export function validationSentence(v: ValidationSummary): string {
  const o = v.overall;
  return (
    `Validation leave-one-out sur ${o.n_problems} distributions (${Object.keys(v.by_family).length} famille${Object.keys(v.by_family).length > 1 ? "s" : ""}, ${v.grid ? `${Math.min(...v.grid.qubits)} à ${Math.max(...v.grid.qubits)}` : "3 à 6"} qubits) : ` +
    `la configuration recommandée est la meilleure dans ${pct(o.top1_accuracy)} des cas, la meilleure est parmi les ${v.top_k} premières dans ${pct(o.topk_accuracy)} des cas, ` +
    `regret moyen ${formatMetric(o.mean_regret_tvd)} en TVD (règle fixe : ${pct(o.rule_top1_accuracy)} et ${formatMetric(o.rule_mean_regret_tvd)}), ${pct(o.avoided_fraction)} des entraînements évités.`
  );
}

export function ValidationSection({ summary }: { summary: ValidationSummary | null }) {
  if (!summary) {
    return (
      <section className="card" aria-labelledby="validation">
        <h2 id="validation">Validation</h2>
        <p className="muted">Validation non calculée : lancez scripts/validate_recommender.py (build puis evaluate) pour mesurer la fiabilité du recommandeur.</p>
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
              <th scope="col">Indicateur</th>
              <th scope="col">Recommandeur V0</th>
              <th scope="col">Règle fixe</th>
              <th scope="col">Hasard</th>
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
              <th scope="row">Regret moyen en TVD</th>
              <td className="num">{formatMetric(o.mean_regret_tvd)}</td>
              <td className="num">{formatMetric(o.rule_mean_regret_tvd)}</td>
              <td className="num">{formatMetric(o.random_mean_regret_tvd)}</td>
            </tr>
            <tr>
              <th scope="row">Regret moyen, meilleure des {k}</th>
              <td className="num">{formatMetric(o.mean_regret_tvd_topk)}</td>
              <td />
              <td />
            </tr>
            <tr>
              <th scope="row">Entraînements évités</th>
              <td className="num">{pct(o.avoided_fraction)}</td>
              <td />
              <td />
            </tr>
          </tbody>
        </table>
      </div>
      <div className="table-wrap">
        <table>
          <caption className="muted">Par nombre de qubits et par famille</caption>
          <thead>
            <tr>
              <th scope="col">Groupe</th>
              <th scope="col">Problèmes</th>
              <th scope="col">Top-1</th>
              <th scope="col">Top-{k}</th>
              <th scope="col">Regret moyen</th>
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
        Vérité terrain : recherche exhaustive{summary.grid ? ` (${summary.grid.configs_per_problem} configurations par problème, ${summary.grid.rows} entraînements)` : ""}. Pour
        chaque distribution, le recommandeur ne voit que les autres. Règle fixe : la configuration de meilleur rang moyen sur les autres distributions. Recommandations
        jugées fiables : {pct(summary.confident.share)} des cas, avec un top-1 de {pct(summary.confident.top1_accuracy)}. Détail et figures : docs/VALIDATION.md.
      </p>
    </section>
  );
}

export const IDEAL = "simulateur_ideal";

export const CHOICE_LABELS: Record<AdvisorDecision["choice"], string> = {
  classical: "Méthode classique",
  simulator: "QCBM sur simulateur",
  quantum_hardware: "QCBM sur machine quantique",
};

export const COST_LABELS: Record<string, string> = {
  money: "Coût estimé d'un entraînement (€)",
  qpu_s: "Temps machine d'un entraînement (s)",
  shots: "Tirages d'un entraînement",
  evaluations: "Évaluations de circuits d'un entraînement",
};

export function backendLabel(backend: string, profiles: HardwareProfileInfo[] = []): string {
  if (backend === IDEAL) return "simulateur idéal";
  if (backend.startsWith("fiche:")) return profiles.find((p) => p.id === backend.slice(6))?.label ?? backend.slice(6);
  if (backend.startsWith("aer:")) {
    const [, profile, topology] = backend.split(":");
    return `bruit ${profile} (${topology})`;
  }
  return backend;
}

export function preferenceLabel(preference: number): string {
  if (preference <= 0.2) return "priorité à la performance";
  if (preference >= 0.8) return "priorité à l'économie";
  return "compromis";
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
  if (!tradeoff.chosen) return <p className="muted">Aucun point à comparer : la base ne contient pas de configuration pour ces matériels.</p>;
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
        <p className="muted">Le simulateur idéal, qui ne coûte pas de temps machine, sert de référence pour la tolérance et n'apparaît pas dans le front.</p>
      )}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">Configuration</th>
              <th scope="col">Matériel</th>
              <th scope="col">TVD prédite</th>
              <th scope="col">Incertitude</th>
              <th scope="col">Temps machine</th>
              <th scope="col">Coût</th>
              <th scope="col">Évaluations</th>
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
                <td className="num">{p.cost.qpu_s === null ? "inconnu" : `${formatFr(p.cost.qpu_s, 1)} s`}</td>
                <td className="num">{p.cost.money === null ? "inconnu" : `${formatFr(p.cost.money, 2)} ${p.cost.currency === "EUR" ? "€" : (p.cost.currency ?? "")}`}</td>
                <td className="num">{p.cost.evaluations ?? "n/a"}</td>
                <td>{p.on_front ? "oui" : "dominé"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {tradeoff.warning && (
        <div className="alert" role="note">
          <strong>Limites de comparabilité.</strong> {tradeoff.warning}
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

export function VerdictCard({ result }: { result: AdvisorResult }) {
  const { recommendation, tradeoff } = result;
  const decision = tradeoff.decision;
  return (
    <section className="card" aria-labelledby="verdict-conseil">
      <h2 id="verdict-conseil">{decision ? CHOICE_LABELS[decision.choice] : "Pas de verdict"}</h2>
      {decision && <p style={{ fontSize: "1.1rem" }}>{decision.explanation}</p>}
      {recommendation.status === "insufficient_data" ? (
        <div className="alert" role="note">
          <strong>{recommendation.message}</strong>
        </div>
      ) : (
        recommendation.config && (
          <p>
            Configuration conseillée ({recommendation.engine === "v0" ? "plus proches voisins" : "modèle de prédiction"}) : <strong>{recommendation.config.ansatz}</strong>,{" "}
            {recommendation.config.layers} couche(s), perte {recommendation.config.loss?.toUpperCase()}, optimiseur {recommendation.config.optimizer}, TVD prédite{" "}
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
      <h2 id="prochains-runs">Prochaines configurations à exécuter</h2>
      <p className="muted">Apprentissage actif : les configurations où la base est la plus incertaine par unité de coût, pour enrichir la recommandation à moindre frais.</p>
      <ol>
        {result.proposals.map((p) => (
          <li key={`${p.config.backend}-${p.config.ansatz}-${p.config.layers}-${p.config.loss}-${p.config.optimizer}`}>
            {p.config.ansatz}, {p.config.layers} couche(s), {p.config.loss?.toUpperCase()}/{p.config.optimizer} : {p.reason}.
          </li>
        ))}
      </ol>
    </section>
  );
}

/** Panneau « Le quantique vaut-il le coup ? » : moteur de recommandation v0.4, compromis et tolérance. */
export function AdvisorPanel() {
  const { project } = useProject();
  const problems = useAsync(() => api.get<ProblemSummary[]>(`/projects/${project.id}/problems`), [project.id]);
  const validation = useAsync(() => loadValidation(project.id), [project.id]);
  const profiles = useAsync(() => api.get<HardwareProfileInfo[]>("/hardware-profiles"), []);
  const [problem, setProblem] = useState<number | null>(null);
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

  const toleranceInvalid = !(tolerancePercent >= 0 && tolerancePercent <= 100);
  const thresholdInvalid = !(threshold > 0 && threshold <= 1);

  return (
    <>
      <form className="card" onSubmit={submit} aria-label="Le quantique vaut-il le coup ?">
        <h2>Le quantique vaut-il le coup ?</h2>
        <p className="muted">
          Réponse immédiate à partir de la base de benchmarks : configuration conseillée, matériel, compromis performance / coût et comparaison avec la meilleure
          méthode classique.
        </p>
        {(problems.loading || profiles.loading) && <Loading />}
        {problems.error && <ErrorState message={problems.error} onRetry={problems.reload} />}
        <div className="row">
          <label style={{ flex: "1 1 220px" }}>
            Problème
            <select value={problem ?? ""} onChange={(e) => setProblem(e.target.value ? Number(e.target.value) : null)}>
              <option value="">Choisir…</option>
              {(problems.data ?? []).map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.n_qubits} qubits)
                </option>
              ))}
            </select>
          </label>
          <label>
            Moteur
            <select value={engine} onChange={(e) => setEngine(e.target.value as "v0" | "v1")}>
              <option value="v0">V0 : plus proches voisins de la base</option>
              <option value="v1">V1 : modèle de prédiction</option>
            </select>
          </label>
        </div>
        <fieldset style={{ marginTop: 12, border: 0, padding: 0 }}>
          <legend className="muted">Machines visées (aucune : simulateur seulement)</legend>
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
            Préférence : {preferenceLabel(preference)}
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={preference}
              onChange={(e) => setPreference(Number(e.target.value))}
              aria-valuetext={`${formatFr(preference, 2)}, ${preferenceLabel(preference)}`}
            />
            <span className="muted" style={{ display: "flex", justifyContent: "space-between" }}>
              <span>Performance</span>
              <span>Économie</span>
            </span>
          </label>
          <label style={{ minWidth: 140 }}>
            Tolérance (%)
            <input type="number" min={0} max={100} step={1} value={tolerancePercent} onChange={(e) => setTolerancePercent(Number(e.target.value))} aria-invalid={toleranceInvalid} />
            {toleranceInvalid && <span className="field-error">Tolérance : de 0 à 100 %.</span>}
          </label>
          <label style={{ minWidth: 140 }}>
            Seuil d'incertitude (TVD)
            <input type="number" min={0.001} max={1} step={0.01} value={threshold} onChange={(e) => setThreshold(Number(e.target.value))} aria-invalid={thresholdInvalid} />
            {thresholdInvalid && <span className="field-error">Seuil : de 0 (exclu) à 1.</span>}
          </label>
        </div>
        <p className="muted">
          Tolérance : gain relatif minimal exigé du quantique sur la meilleure méthode classique, puis d'une machine sur le simulateur ; en dessous, la recommandation
          est le classique ou le simulateur.
        </p>
        <div className="row" style={{ marginTop: 8 }}>
          <button type="submit" disabled={problem === null || busy || toleranceInvalid || thresholdInvalid}>
            {busy ? "Calcul…" : "Recommander"}
          </button>
          {result && lastRequest && (
            <Link to={`/projects/${project.id}/rapport?conseil=${encodeRequest(lastRequest)}`}>Rapport imprimable</Link>
          )}
        </div>
        {error && <ErrorState message={error} />}
      </form>
      {result && (
        <>
          <VerdictCard result={result} />
          {result.recommendation.engine === "v0" && validation.data && <p className="muted">{validationSentence(validation.data)}</p>}
          <section className="card" aria-labelledby="compromis">
            <h2 id="compromis">Compromis performance / coût</h2>
            <TradeoffSection result={result} />
          </section>
          <ProposalsTable result={result} />
        </>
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
  if (response.loading) return <Loading label="Chargement du rapport" />;
  if (response.error || !response.data) return <ErrorState message={response.error ?? "Rapport indisponible."} onRetry={response.reload} />;
  const result = response.data;
  const machines = [request.backend, ...request.compare_backends].filter((b) => b !== IDEAL);
  return (
    <article className="report">
      <div className="no-print row" style={{ marginBottom: 16 }}>
        <Link to={`/projects/${project.id}/recommandation`}>Retour à la recommandation</Link>
        <button type="button" onClick={() => window.print()}>
          Imprimer
        </button>
      </div>
      <h1>Le quantique vaut-il le coup ?</h1>
      <p className="muted">
        Projet « {project.name} », problème « {result.problem.name} » ({result.problem.n_qubits} qubits). StochastiQ, prototype universitaire.
      </p>
      <section className="card" aria-labelledby="conseil-cadre">
        <h2 id="conseil-cadre">Cadre</h2>
        <ul>
          <li>Moteur : {result.recommendation.engine === "v0" ? "V0, plus proches voisins dans la base de benchmarks" : "V1, modèle de prédiction avec incertitude"}.</li>
          <li>Base : {result.base_rows ?? "n/a"} benchmark(s) exploitables.</li>
          <li>Matériels visés : {machines.length ? machines.map((m) => backendLabel(m)).join(", ") : "simulateur idéal seulement"}.</li>
          <li>
            Préférence {formatFr(request.preference, 2)} ({preferenceLabel(request.preference)}), tolérance {formatFr(request.tolerance * 100, 0)} %, seuil
            d'incertitude {formatMetric(request.uncertainty_threshold)}.
          </li>
        </ul>
      </section>
      <VerdictCard result={result} />
      <section className="card" aria-labelledby="conseil-compromis">
        <h2 id="conseil-compromis">Compromis performance / coût</h2>
        <TradeoffSection result={result} chartWidth={680} />
      </section>
      <ProposalsTable result={result} />
      {result.recommendation.engine === "v0" && !validation.loading && !validation.error && <ValidationSection summary={validation.data} />}
      <section className="card" aria-labelledby="conseil-methode">
        <h2 id="conseil-methode">Méthode et limites</h2>
        <p>
          Front de Pareto : une configuration est écartée si une autre est au moins aussi bonne en TVD, fidélité et coût, et strictement meilleure sur l'un d'eux. Le
          curseur retient le point du front qui minimise (1 − p) × TVD normalisée + p × coût normalisé (somme pondérée, choix de modélisation).
        </p>
        <p>
          Tolérance : si le QCBM simulé ne fait pas mieux que la meilleure méthode classique d'au moins la tolérance (gain relatif en TVD), le conseil est le classique ;
          si une machine ne fait pas mieux que le simulateur d'au moins la tolérance, le conseil est le simulateur.
        </p>
        <p>
          Coûts estimés pour un entraînement de 200 itérations à partir des fiches matériel (temps par tirage, tarifs génériques) : ordres de grandeur, pas des devis.
          Le détail est décrit dans docs/RECOMMANDATION.md.
        </p>
      </section>
    </article>
  );
}
