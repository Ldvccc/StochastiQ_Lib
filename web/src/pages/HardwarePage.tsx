import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";

import { api } from "../api/client";
import type { ProblemSummary } from "../api/types";
import { ErrorState, GuardedButton, Loading } from "../components/common";
import { useProject } from "../components/ProjectContext";
import { CommentsPanel, CsvButton, NumberField, RunStatusBanner, useAnsatzOptions } from "../components/science";
import { formatFr, formatMetric } from "../lib/format";
import { BASELINE_LABELS, refLabel } from "../lib/reading";
import { boundErrors, launchRun, useRunPolling } from "../lib/runs";
import { useAsync } from "../lib/useAsync";

export interface HardwareProfileInfo {
  id: string;
  vendor: string;
  label: string;
  technology: string;
  basis_gates: string[];
  connectivity: string;
  source: string;
}

interface Metrics {
  tvd: number;
  kl: number;
  hellinger: number;
  fidelity: number;
}

export interface MachineResult {
  id: string;
  label: string;
  vendor: string;
  technology: string;
  connectivity: string;
  basis_gates: string[];
  compile: { n1q: number; n2q: number; depth: number; duration_us: number };
  repetitions: { index: number; metrics: Metrics; calibration: Record<string, number | string> }[];
  summary: { n_repetitions: number; tvd_mean: number; tvd_std: number; fidelity_mean: number; fidelity_std: number; unstable: boolean };
  cost: {
    shots: number;
    currency: string;
    evaluation_qpu_s: number;
    evaluation_cost: number;
    training_circuits: number;
    training_qpu_s: number;
    training_cost: number;
  };
}

export interface HardwareCompareResult {
  ideal: { metrics: Metrics; n_iterations: number };
  baselines: Record<string, { metrics: { tvd: number } }>;
  machines: MachineResult[];
  protocol: { eval_shots: number | null; repetitions: number; drift: number; instability_threshold: number; seed: number };
  warning: string;
}

export const CONNECTIVITY_LABELS: Record<string, string> = {
  line: "ligne",
  ring: "anneau",
  full: "complète",
  square: "grille carrée",
};

interface HardwareForm {
  problem: number | null;
  ansatz: string;
  layers: number;
  max_iter: number;
  profiles: string[];
  exact: boolean;
  shots: number;
  repetitions: number;
  driftPercent: number;
  threshold: number;
  seed: number;
}

export function hardwareErrors(form: HardwareForm): Record<string, string> {
  const errors = boundErrors({ layers: form.layers, seed: form.seed });
  if (form.problem === null) errors.problem = "Choisissez un problème (écran Problèmes).";
  if (form.profiles.length < 1 || form.profiles.length > 4) errors.profiles = "Choisissez de 1 à 4 machines.";
  if (!Number.isInteger(form.max_iter) || form.max_iter < 10 || form.max_iter > 1000) errors.max_iter = "Itérations : entier de 10 à 1000.";
  if (!form.exact && (!Number.isInteger(form.shots) || form.shots < 100 || form.shots > 100_000)) errors.shots = "Tirages : entier de 100 à 100 000.";
  if (!Number.isInteger(form.repetitions) || form.repetitions < 1 || form.repetitions > 10) errors.repetitions = "Répétitions : entier de 1 à 10.";
  if (!(form.driftPercent >= 0 && form.driftPercent <= 50)) errors.drift = "Dérive : de 0 à 50 %.";
  if (!(form.threshold > 0 && form.threshold <= 1)) errors.threshold = "Seuil : nombre de 0 (exclu) à 1.";
  return errors;
}

const money = (value: number, currency: string) => `${formatFr(value, value < 10 ? 2 : 0)} ${currency === "EUR" ? "€" : currency}`;
const seconds = (value: number) => (value < 60 ? `${formatFr(value, value < 1 ? 3 : 1)} s` : `${formatFr(value / 60, 1)} min`);

/** Machine de TVD moyenne la plus basse, et phrase de lecture (prudente : comparaison indicative). */
export function hardwareSentence(result: HardwareCompareResult): string {
  if (result.machines.length === 0) return "";
  const sorted = [...result.machines].sort((a, b) => a.summary.tvd_mean - b.summary.tvd_mean);
  const best = sorted[0];
  const unstable = result.machines.filter((m) => m.summary.unstable).map((m) => m.label);
  const parts = [
    `${best.label} donne la TVD moyenne la plus basse (${formatMetric(best.summary.tvd_mean)}, contre ${formatMetric(result.ideal.metrics.tvd)} en simulation idéale)`,
  ];
  if (sorted.length > 1) {
    const second = sorted[1];
    const gap = second.summary.tvd_mean - best.summary.tvd_mean;
    const spread = Math.max(best.summary.tvd_std, second.summary.tvd_std);
    parts.push(
      gap <= 2 * spread
        ? `l'écart avec ${second.label} (${formatMetric(gap)}) est du même ordre que la variabilité entre répétitions : les deux machines ne sont pas départagées`
        : `devant ${second.label} (écart ${formatMetric(gap)})`,
    );
  }
  let sentence = parts.join(", ") + ".";
  if (unstable.length > 0) sentence += ` Instable${unstable.length > 1 ? "s" : ""} (écart-type de la TVD au-dessus du seuil) : ${unstable.join(", ")}.`;
  return sentence;
}

export function MachinesTable({ result }: { result: HardwareCompareResult }) {
  const best = Math.min(...Object.values(result.baselines).map((b) => b.metrics.tvd));
  const bestName = Object.entries(result.baselines).find(([, b]) => b.metrics.tvd === best)?.[0] ?? "";
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th scope="col">Machine</th>
            <th scope="col">Portes natives</th>
            <th scope="col">Connectivité</th>
            <th scope="col">Profondeur</th>
            <th scope="col">Portes à 2 qubits</th>
            <th scope="col">Durée du circuit</th>
            <th scope="col">TVD (moy. ± σ)</th>
            <th scope="col">Fidélité (moy. ± σ)</th>
            <th scope="col">Stabilité</th>
            <th scope="col">Temps machine (évaluation)</th>
            <th scope="col">Coût (évaluation)</th>
            <th scope="col">Coût (entraînement complet)</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Simulation idéale</th>
            <td colSpan={5} className="muted">sans bruit</td>
            <td className="num">{formatMetric(result.ideal.metrics.tvd)}</td>
            <td className="num">{formatMetric(result.ideal.metrics.fidelity)}</td>
            <td colSpan={4} />
          </tr>
          <tr>
            <th scope="row">Référence classique : {BASELINE_LABELS[bestName] ?? bestName}</th>
            <td colSpan={5} className="muted">sans machine quantique</td>
            <td className="num">{formatMetric(best)}</td>
            <td colSpan={5} />
          </tr>
          {result.machines.map((m) => (
            <tr key={m.id}>
              <th scope="row">
                {m.label}
                <div className="muted">{m.technology}</div>
              </th>
              <td>{m.basis_gates.join(", ")}</td>
              <td>{CONNECTIVITY_LABELS[m.connectivity] ?? m.connectivity}</td>
              <td className="num">{m.compile.depth}</td>
              <td className="num">{m.compile.n2q}</td>
              <td className="num">{formatFr(m.compile.duration_us, m.compile.duration_us < 100 ? 2 : 0)} µs</td>
              <td className="num">
                {formatMetric(m.summary.tvd_mean)} ± {formatMetric(m.summary.tvd_std)}
              </td>
              <td className="num">
                {formatMetric(m.summary.fidelity_mean)} ± {formatMetric(m.summary.fidelity_std)}
              </td>
              <td>{m.summary.n_repetitions < 2 ? "1 seule mesure" : m.summary.unstable ? "Instable" : "Stable"}</td>
              <td className="num">{seconds(m.cost.evaluation_qpu_s)}</td>
              <td className="num">{money(m.cost.evaluation_cost, m.cost.currency)}</td>
              <td className="num">{money(m.cost.training_cost, m.cost.currency)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function machineRows(result: HardwareCompareResult) {
  return result.machines.flatMap((m) =>
    m.repetitions.map((r) => ({
      machine: m.id,
      repetition: r.index,
      tvd: r.metrics.tvd,
      fidelity: r.metrics.fidelity,
      kl: r.metrics.kl,
      depth: m.compile.depth,
      n2q: m.compile.n2q,
      duration_us: m.compile.duration_us,
      evaluation_qpu_s: m.cost.evaluation_qpu_s,
      evaluation_cost: m.cost.evaluation_cost,
      training_cost: m.cost.training_cost,
      unstable: m.summary.unstable,
    })),
  );
}

export function HardwarePage() {
  const { project, can, reason } = useProject();
  const problems = useAsync(() => api.get<ProblemSummary[]>(`/projects/${project.id}/problems`), [project.id]);
  const profiles = useAsync(() => api.get<HardwareProfileInfo[]>("/hardware-profiles"), []);
  const options = useAnsatzOptions(project.id);
  const [params, setParams] = useSearchParams();
  const runId = params.get("run") ? Number(params.get("run")) : null;
  const { run, error: pollError } = useRunPolling<HardwareCompareResult>(project.id, runId);
  const [form, setForm] = useState<HardwareForm>({
    problem: null,
    ansatz: "cat:hardware_efficient",
    layers: 2,
    max_iter: 200,
    profiles: ["ibm_heron_like", "ionq_aria_like"],
    exact: false,
    shots: 1000,
    repetitions: 3,
    driftPercent: 10,
    threshold: 0.02,
    seed: 0,
  });
  const [error, setError] = useState<string | null>(null);
  const option = options.data?.find((o) => o.value === form.ansatz) ?? null;
  const errors = hardwareErrors(form);
  const invalid = Object.keys(errors).length > 0 || !option;
  const set = (key: keyof HardwareForm) => (value: number) => setForm({ ...form, [key]: value });

  function toggleProfile(id: string, checked: boolean) {
    setForm({ ...form, profiles: checked ? [...form.profiles, id] : form.profiles.filter((p) => p !== id) });
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (invalid || !option) return;
    setError(null);
    try {
      const created = await launchRun(project.id, "hardware_compare", {
        problem_id: form.problem,
        ansatz: option.ref,
        layers: form.layers,
        max_iter: form.max_iter,
        seed: form.seed,
        profiles: form.profiles,
        eval_shots: form.exact ? null : form.shots,
        repetitions: form.repetitions,
        drift: form.driftPercent / 100,
        instability_threshold: form.threshold,
      });
      setParams({ run: String(created.id) });
    } catch (err) {
      setError((err as Error).message);
    }
  }

  const result = run?.status === "done" ? run.result : null;
  const runParams = run?.params as Record<string, unknown> | undefined;

  return (
    <>
      <h1>Comparaison de matériels</h1>
      <p className="muted">
        Entraîne l'ansatz une fois en simulation idéale, puis évalue les paramètres appris sur plusieurs machines simulées à partir de leurs fiches : compilation
        vers les portes natives de chaque machine, même simulateur bruité, mêmes tirages et mêmes graines.
      </p>
      <form className="card" onSubmit={submit} aria-label="Paramètres de la comparaison">
        {problems.loading || options.loading || profiles.loading ? <Loading /> : null}
        {problems.error && <ErrorState message={problems.error} onRetry={problems.reload} />}
        {profiles.error && <ErrorState message={profiles.error} onRetry={profiles.reload} />}
        <div className="row">
          <label style={{ flex: "1 1 220px" }}>
            Problème
            <select value={form.problem ?? ""} onChange={(e) => setForm({ ...form, problem: e.target.value ? Number(e.target.value) : null })} aria-invalid={Boolean(errors.problem)}>
              <option value="">Choisir…</option>
              {(problems.data ?? []).map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.n_qubits} qubits)
                </option>
              ))}
            </select>
            {errors.problem && <span className="field-error">{errors.problem}</span>}
          </label>
          <label style={{ flex: "1 1 220px" }}>
            Ansatz
            <select value={form.ansatz} onChange={(e) => setForm({ ...form, ansatz: e.target.value })}>
              {(options.data ?? []).map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
          </label>
          <NumberField label="Couches" value={form.layers} min={1} max={8} onChange={set("layers")} error={errors.layers} />
          <NumberField label="Itérations" value={form.max_iter} min={10} max={1000} onChange={set("max_iter")} error={errors.max_iter} />
        </div>
        <fieldset style={{ marginTop: 12, border: 0, padding: 0 }}>
          <legend className="muted">Machines (fiches génériques, ordres de grandeur)</legend>
          <div className="row">
            {(profiles.data ?? []).map((p) => (
              <label key={p.id} style={{ flexDirection: "row", alignItems: "center", minHeight: 44 }}>
                <input
                  type="checkbox"
                  checked={form.profiles.includes(p.id)}
                  onChange={(e) => toggleProfile(p.id, e.target.checked)}
                  style={{ minHeight: 0, width: 20, height: 20 }}
                />
                {p.label} ({p.technology}, {CONNECTIVITY_LABELS[p.connectivity] ?? p.connectivity})
              </label>
            ))}
          </div>
          {errors.profiles && <span className="field-error">{errors.profiles}</span>}
        </fieldset>
        <div className="row" style={{ marginTop: 12 }}>
          <label style={{ flexDirection: "row", alignItems: "center", minHeight: 44 }}>
            <input type="checkbox" checked={form.exact} onChange={(e) => setForm({ ...form, exact: e.target.checked })} style={{ minHeight: 0, width: 20, height: 20 }} />
            Distribution exacte (sans tirages)
          </label>
          <NumberField label="Tirages par évaluation" value={form.shots} min={100} max={100000} onChange={set("shots")} disabled={form.exact} error={errors.shots} />
          <NumberField label="Répétitions" value={form.repetitions} min={1} max={10} onChange={set("repetitions")} error={errors.repetitions} />
          <NumberField label="Dérive simulée (%)" value={form.driftPercent} min={0} max={50} onChange={set("driftPercent")} error={errors.drift} />
          <label style={{ minWidth: 120 }}>
            Seuil d'instabilité (σ de la TVD)
            <input type="number" step="0.005" min={0.001} max={1} value={form.threshold} onChange={(e) => setForm({ ...form, threshold: Number(e.target.value) })} aria-invalid={Boolean(errors.threshold)} />
            {errors.threshold && <span className="field-error">{errors.threshold}</span>}
          </label>
          <NumberField label="Graine" value={form.seed} min={0} max={1_000_000} onChange={set("seed")} error={errors.seed} />
        </div>
        <div style={{ marginTop: 16 }}>
          <GuardedButton type="submit" allowed={can("run")} reason={reason("run")} disabled={invalid}>
            Lancer la comparaison
          </GuardedButton>
        </div>
        {error && <ErrorState message={error} />}
      </form>
      <RunStatusBanner run={run} error={pollError} />
      {result && runParams && (
        <>
          <div className="alert" role="note" style={{ marginTop: 16 }}>
            <strong>Limites de comparabilité.</strong> {result.warning}
          </div>
          <section className="card" aria-labelledby="comparaison-machines">
            <h2 id="comparaison-machines">Résultats par machine</h2>
            <p className="muted">
              Run n° {run!.id} : {refLabel(runParams.ansatz)}, {String(runParams.layers)} couche(s), problème « {String(runParams.problem_name)} »,{" "}
              {result.protocol.eval_shots ? `${result.protocol.eval_shots} tirages` : "distribution exacte"}, {result.protocol.repetitions} répétition(s), dérive simulée{" "}
              {formatFr(result.protocol.drift * 100, 0)} %, graine {result.protocol.seed}.
            </p>
            <MachinesTable result={result} />
            <p>{hardwareSentence(result)}</p>
            <div className="row no-print">
              <CsvButton filename={`materiels-${run!.id}.csv`} rows={machineRows(result)} params={{ ...runParams, target: undefined }} />
              <button type="button" className="secondary" onClick={() => window.print()}>
                Imprimer (ou enregistrer en PDF)
              </button>
            </div>
          </section>
          <CommentsPanel runId={run!.id} />
        </>
      )}
    </>
  );
}
