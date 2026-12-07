import { useState, type FormEvent } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import { api } from "../api/client";
import type { Machine, Page, Run, RunKind, RunStatus, RunSummary } from "../api/types";
import { Empty, ErrorState, GuardedButton, Loading, StatusPill } from "../components/common";
import { useProject } from "../components/ProjectContext";
import { CommentsPanel, CsvButton, NumberField, RunStatusBanner, useAnsatzOptions, useTopologies } from "../components/science";
import { formatDateTime, formatFactor } from "../lib/format";
import { ansatzLabel, NOISE_TOPOLOGY_LABELS, profileLabel, refLabel, type NoiseProfile, type NoiseRates, type NoiseTopology } from "../lib/reading";
import { boundErrors, launchRun, useRunPolling } from "../lib/runs";
import { useAsync } from "../lib/useAsync";
import { KIND_LABELS } from "./ProjectPage";

const STATUSES: { value: RunStatus; label: string }[] = [
  { value: "pending", label: "Pending" },
  { value: "running", label: "Running" },
  { value: "done", label: "Done" },
  { value: "failed", label: "Failed" },
];

function RunsList({ projectId }: { projectId: number }) {
  const [status, setStatus] = useState<RunStatus | "">("");
  const [kind, setKind] = useState<RunKind | "">("");
  const [limit, setLimit] = useState(20);
  const query = new URLSearchParams({ limit: String(limit) });
  if (status) query.set("status", status);
  if (kind) query.set("kind", kind);
  const runs = useAsync(() => api.get<Page<RunSummary>>(`/projects/${projectId}/runs?${query}`), [projectId, status, kind, limit]);
  return (
    <>
      <div className="row" style={{ marginBottom: 16 }}>
        <label>
          Status
          <select value={status} onChange={(e) => setStatus(e.target.value as RunStatus | "")}>
            <option value="">All</option>
            {STATUSES.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Type
          <select value={kind} onChange={(e) => setKind(e.target.value as RunKind | "")}>
            <option value="">All</option>
            {Object.entries(KIND_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <button type="button" className="secondary" onClick={runs.reload}>
          Refresh
        </button>
      </div>
      {runs.loading && !runs.data ? (
        <Loading />
      ) : runs.error ? (
        <ErrorState message={runs.error} onRetry={runs.reload} />
      ) : runs.data!.items.length === 0 ? (
        <Empty>No run matches these filters.</Empty>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">#</th>
                <th scope="col">Type</th>
                <th scope="col">Status</th>
                <th scope="col">Launched</th>
                <th scope="col">Finished</th>
              </tr>
            </thead>
            <tbody>
              {runs.data!.items.map((run) => (
                <tr key={run.id}>
                  <td className="num">
                    <Link to={`/projects/${projectId}/jobs/${run.id}`}>{run.id}</Link>
                  </td>
                  <td>{KIND_LABELS[run.kind]}</td>
                  <td>
                    <StatusPill status={run.status} />
                  </td>
                  <td className="num">{formatDateTime(run.created_at)}</td>
                  <td className="num">{run.finished_at ? formatDateTime(run.finished_at) : "n/a"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {runs.data!.total > runs.data!.items.length && (
            <button type="button" className="secondary" onClick={() => setLimit(limit + 20)}>
              Show more
            </button>
          )}
        </div>
      )}
    </>
  );
}

interface HardwareResult {
  topology: string;
  before: { n_two_qubit_gates: number; depth: number };
  basis_only: { n_two_qubit_gates: number; depth: number };
  after: { n_two_qubit_gates: number; depth: number };
  routing_overhead_two_qubit: number;
}

export function hardwareRows(result: HardwareResult) {
  return [
    { level: "Original circuit", key: "before", ...result.before },
    { level: "After translation", key: "basis_only", ...result.basis_only },
    { level: "After routing", key: "after", ...result.after },
  ];
}

function HardwareTab({ projectId }: { projectId: number }) {
  const { can, reason } = useProject();
  const catalog = useAnsatzOptions(projectId);
  const topologies = useTopologies();
  const [params, setParams] = useSearchParams();
  const runId = params.get("run") ? Number(params.get("run")) : null;
  const { run, error: pollError } = useRunPolling<HardwareResult>(projectId, runId);
  const [form, setForm] = useState({ ansatz: "cat:data_reuploading", n_qubits: 4, layers: 3, topology: "line", seed: 0 });
  const [error, setError] = useState<string | null>(null);
  const errors = boundErrors({ n_qubits: form.n_qubits, layers: form.layers, seed: form.seed });
  const fixed = catalog.data?.find((o) => o.value === form.ansatz)?.fixedQubits ?? null;
  if (!errors.n_qubits && fixed !== null && form.n_qubits !== fixed) errors.n_qubits = `This ansatz fixes ${fixed} qubits.`;
  const invalid = Object.keys(errors).length > 0;
  const topologyLabel = (name: string) => topologies.data?.find((t) => t.name === name)?.label ?? name;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (invalid) return;
    setError(null);
    try {
      const option = catalog.data?.find((o) => o.value === form.ansatz);
      if (!option) return;
      const created = await launchRun(projectId, "hardware", { ...form, ansatz: option.ref });
      setParams({ tab: "materiel", run: String(created.id) });
    } catch (err) {
      setError((err as Error).message);
    }
  }

  const result = run?.status === "done" && run.kind === "hardware" ? run.result : null;
  return (
    <>
      <form onSubmit={submit} aria-label="Hardware cost parameters">
        <div className="row">
          <label>
            Ansatz
            <select value={form.ansatz} onChange={(e) => setForm({ ...form, ansatz: e.target.value })}>
              {(catalog.data ?? []).map((a) => (
                <option key={a.value} value={a.value}>
                  {a.label}
                </option>
              ))}
            </select>
          </label>
          <NumberField label="Qubits" value={form.n_qubits} min={2} max={8} onChange={(v) => setForm({ ...form, n_qubits: v })} error={errors.n_qubits} />
          <NumberField label="Layers" value={form.layers} min={1} max={8} onChange={(v) => setForm({ ...form, layers: v })} error={errors.layers} />
          <label>
            Topology
            <select value={form.topology} onChange={(e) => setForm({ ...form, topology: e.target.value })}>
              {(topologies.data ?? []).map((t) => (
                <option key={t.name} value={t.name}>
                  {t.label}
                </option>
              ))}
            </select>
          </label>
          <NumberField label="Transpiler seed" value={form.seed} min={0} max={1_000_000} onChange={(v) => setForm({ ...form, seed: v })} error={errors.seed} />
          <GuardedButton type="submit" allowed={can("run")} reason={reason("run")} disabled={invalid}>
            Compute the cost
          </GuardedButton>
        </div>
        {error && <ErrorState message={error} />}
      </form>
      <p className="muted">Offline transpilation with Qiskit, to the cx, rz, sx and x gates: no connection to a real machine.</p>
      <RunStatusBanner run={run} error={pollError} />
      {result && (
        <>
          <div className="table-wrap">
            <table>
              <caption style={{ textAlign: "left", fontWeight: 600, padding: "8px 0" }}>Topology: {topologyLabel(result.topology)}</caption>
              <thead>
                <tr>
                  <th scope="col">Level</th>
                  <th scope="col">2-qubit gates</th>
                  <th scope="col">Depth</th>
                </tr>
              </thead>
              <tbody>
                {hardwareRows(result).map((row) => (
                  <tr key={row.key}>
                    <th scope="row">{row.level}</th>
                    <td className="num">{row.n_two_qubit_gates}</td>
                    <td className="num">{row.depth}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>
            Routing overhead: <span className="num">{formatFactor(result.routing_overhead_two_qubit)}</span> (2-qubit gates after routing, relative to
            translation alone).
          </p>
          <CsvButton
            filename={`hardware-cost-${run!.id}.csv`}
            rows={hardwareRows(result).map(({ key, n_two_qubit_gates, depth }) => ({ level: key, n_two_qubit_gates, depth }))}
            params={{ ...run!.params }}
          />
        </>
      )}
    </>
  );
}

function MachinesSection({ projectId }: { projectId: number }) {
  const { can, reason } = useProject();
  const allowed = can("machines");
  const machines = useAsync(() => (allowed ? api.get<Machine[]>(`/projects/${projectId}/machines`) : Promise.resolve([])), [projectId, allowed]);
  const [form, setForm] = useState({ provider: "", label: "" });
  const [error, setError] = useState<string | null>(null);

  async function add(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      await api.post(`/projects/${projectId}/machines`, form);
      setForm({ provider: "", label: "" });
      machines.reload();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  async function remove(id: number) {
    try {
      await api.delete(`/projects/${projectId}/machines/${id}`);
      machines.reload();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <section className="card" aria-labelledby="machines">
      <h2 id="machines">Machines</h2>
      <div className="info">No key is stored in this prototype: an entry only holds a provider and a label, and no computation is sent to a real machine.</div>
      <ul className="activity">
        <li>
          <span>Local simulator (state vector, noiseless)</span>
          <span className="pill done">Available</span>
        </li>
        {allowed && machines.data?.map((m) => (
          <li key={m.id}>
            <span>
              {m.provider} · {m.label}
            </span>
            <button type="button" className="secondary" onClick={() => remove(m.id)}>
              Remove
            </button>
          </li>
        ))}
      </ul>
      {!allowed && <p className="muted">{reason("machines")} The list of declared machines is visible from this role.</p>}
      {machines.error && <ErrorState message={machines.error} onRetry={machines.reload} />}
      <form className="row" onSubmit={add} style={{ marginTop: 12 }}>
        <label>
          Provider
          <input value={form.provider} maxLength={50} disabled={!allowed} onChange={(e) => setForm({ ...form, provider: e.target.value })} />
        </label>
        <label>
          Label
          <input value={form.label} maxLength={100} disabled={!allowed} onChange={(e) => setForm({ ...form, label: e.target.value })} />
        </label>
        <GuardedButton type="submit" allowed={allowed} reason={reason("machines")} disabled={!form.provider.trim() || !form.label.trim()}>
          Add
        </GuardedButton>
      </form>
      {error && <ErrorState message={error} />}
    </section>
  );
}

export function JobsPage() {
  const { project, local } = useProject();
  const [params, setParams] = useSearchParams();
  const tab = params.get("tab") === "materiel" ? "materiel" : "runs";
  return (
    <>
      <h1>{local ? "Run history" : "Jobs and hardware"}</h1>
      <div className="card">
        <div className="tabs" role="tablist" aria-label="Sections">
          <button type="button" role="tab" aria-selected={tab === "runs"} onClick={() => setParams({})}>
            Runs
          </button>
          <button type="button" role="tab" aria-selected={tab === "materiel"} onClick={() => setParams({ tab: "materiel" })}>
            Hardware
          </button>
        </div>
        <div role="tabpanel">{tab === "runs" ? <RunsList projectId={project.id} /> : <HardwareTab projectId={project.id} />}</div>
      </div>
      {tab === "materiel" && !local && <MachinesSection projectId={project.id} />}
    </>
  );
}

const PARAM_LABELS: Record<string, string> = {
  ansatz: "Ansatz",
  n_qubits: "Qubits",
  layers: "Layers",
  n_samples: "Samples",
  n_seeds: "Number of seeds",
  seed: "Seed",
  observable: "Observable",
  topology: "Topology",
  qubit_min: "Min qubits",
  qubit_max: "Max qubits",
  layers_mode: "Layer mode",
  compare_observables: "Compare local and global",
  problem_id: "Problem (#)",
  problem_name: "Problem",
  loss: "Loss",
  optimizer: "Optimizer",
  max_iter: "Iterations",
  learning_rate: "Learning rate",
  shots: "Shots",
  profile: "Noise profile",
  noise_profile: "Noise",
  evaluate_noise: "Evaluation under noise",
  budget: "Iteration budget",
  problem_family: "Problem family",
};

function paramValue(value: unknown): string {
  if (value === null || value === undefined) return "none";
  if (Array.isArray(value)) return value.map(refLabel).join(", ");
  if (typeof value === "object" && "p1" in value) return profileLabel(value as NoiseRates);
  if (typeof value === "object" && "profile" in value) {
    const evaluation = value as { profile: NoiseProfile; topology: NoiseTopology };
    return `${profileLabel(evaluation.profile)}, ${NOISE_TOPOLOGY_LABELS[evaluation.topology]} topology`;
  }
  if (typeof value === "object" && value !== null) return refLabel(value);
  if (typeof value === "boolean") return value ? "yes" : "no";
  if (typeof value === "string") return ansatzLabel(value);
  return String(value);
}

// Le run « noise » (TVD idéal / bruité) n'a pas d'écran dédié : son résultat s'affiche ici, en JSON.
const SCREENS: Partial<Record<RunKind, string>> = {
  diagnostic: "diagnostic",
  compare: "comparateur",
  scaling: "plateau-sterile",
  hardware: "jobs?tab=materiel&",
  training: "entrainement",
  recommendation: "recommandation",
  hardware_compare: "materiels",
};

// Paramètres recopiés pour la reproductibilité, trop longs pour être affichés (vecteur cible).
const HIDDEN_PARAMS = new Set(["target", "existing"]);

export function RunDetailPage() {
  const { project } = useProject();
  const { runId } = useParams();
  const { run, error } = useRunPolling<Record<string, unknown>>(project.id, Number(runId));
  if (error) return <ErrorState message={error} />;
  if (!run) return <Loading label="Loading run" />;
  const screen = SCREENS[run.kind];
  const resultLink = !screen ? null : screen.endsWith("&") ? `/projects/${project.id}/${screen}run=${run.id}` : `/projects/${project.id}/${screen}?run=${run.id}`;
  return (
    <>
      <h1>
        Run #{run.id}: {KIND_LABELS[run.kind]}
      </h1>
      <RunStatusBanner run={run as Run<unknown>} error={null} />
      <section className="card" aria-labelledby="parametres">
        <h2 id="parametres">Parameters</h2>
        <table>
          <tbody>
            {Object.entries(run.params)
              .filter(([key]) => !HIDDEN_PARAMS.has(key))
              .map(([key, value]) => (
              <tr key={key}>
                <th scope="row">{PARAM_LABELS[key] ?? key}</th>
                <td>{paramValue(value)}</td>
              </tr>
            ))}
            <tr>
              <th scope="row">Status</th>
              <td>
                <StatusPill status={run.status} />
              </td>
            </tr>
            <tr>
              <th scope="row">Launched</th>
              <td className="num">{formatDateTime(run.created_at)}</td>
            </tr>
            <tr>
              <th scope="row">Finished</th>
              <td className="num">{run.finished_at ? formatDateTime(run.finished_at) : "n/a"}</td>
            </tr>
          </tbody>
        </table>
        {run.status === "done" && resultLink && (
          <p>
            <Link to={resultLink}>See the result in the {KIND_LABELS[run.kind]} screen</Link>
          </p>
        )}
        {run.status === "failed" && <ErrorState message={run.error ?? "Unknown error."} />}
        {run.result && (
          <details>
            <summary>Raw result (JSON)</summary>
            <pre className="num" style={{ whiteSpace: "pre-wrap", fontSize: "0.8rem" }}>
              {JSON.stringify(run.result, null, 2)}
            </pre>
          </details>
        )}
      </section>
      <CommentsPanel runId={run.id} />
    </>
  );
}
