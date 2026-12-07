import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";

import { api } from "../api/client";
import type { CustomAnsatz } from "../api/types";
import { CircuitSvg, type Structure } from "../components/CircuitSvg";
import { Empty, ErrorState, GuardedButton, Loading } from "../components/common";
import { useProject } from "../components/ProjectContext";
import { NumberField } from "../components/science";
import { formatDateTime } from "../lib/format";
import { useAsync } from "../lib/useAsync";

export const ENTANGLER_LABELS: Record<string, string> = {
  ring: "Ring i → i+1",
  basic_ring: "Ring (a single CNOT for 2 qubits)",
  strongly: "Range varying with the layer (StronglyEntangling)",
  linear: "Chain i → i+1",
  all_pairs: "All pairs i < j",
  brick: "Bricks (even pairs then odd pairs)",
  none: "No entanglement",
  custom: "Chosen CNOTs (fixed number of qubits)",
};

const QASM_EXAMPLE = `OPENQASM 3.0;
include "stdgates.inc";
input float[64] a;
input float[64] b;
qubit[2] q;
ry(a) q[0];
ry(b) q[1];
cx q[0], q[1];
`;

/** Lit des CNOT « contrôle-cible » séparés par « ; » (par exemple « 0-1; 1-2 »). */
export function parsePairs(text: string): { pairs: [number, number][] } | { error: string } {
  const parts = text.split(";").map((p) => p.trim()).filter(Boolean);
  if (parts.length === 0) return { error: "Enter at least one \"control-target\" CNOT." };
  const pairs: [number, number][] = [];
  for (const part of parts) {
    const match = /^(\d+)\s*-\s*(\d+)$/.exec(part);
    if (!match) return { error: `Invalid CNOT: "${part}" (expected form "0-1").` };
    const [control, target] = [Number(match[1]), Number(match[2])];
    if (control === target) return { error: `Invalid CNOT: "${part}" (control and target must differ).` };
    pairs.push([control, target]);
  }
  return { pairs };
}

function SpecForm({ projectId, onCreated }: { projectId: number; onCreated: (id: number) => void }) {
  const { can, reason } = useProject();
  const [name, setName] = useState("");
  const [rotations, setRotations] = useState<string[]>(["ry", "rz", ""]);
  const [entangler, setEntangler] = useState("ring");
  const [pairsText, setPairsText] = useState("0-1; 1-2");
  const [error, setError] = useState<string | null>(null);
  const chosen = rotations.filter(Boolean);
  const parsed = parsePairs(pairsText);
  const invalid = !name.trim() || chosen.length === 0 || (entangler === "custom" && "error" in parsed);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    const spec: Record<string, unknown> = { rotations: chosen, entangler };
    if (entangler === "custom" && "pairs" in parsed) spec.pairs = parsed.pairs;
    try {
      const created = await api.post<CustomAnsatz>(`/projects/${projectId}/custom-ansatz`, { name, format: "spec", spec });
      setName("");
      onCreated(created.id);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <form onSubmit={submit} aria-label="Ansatz from a spec">
      <div className="row">
        <label style={{ flex: "1 1 200px" }}>
          Name
          <input required maxLength={100} value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        {rotations.map((rotation, i) => (
          <label key={i}>
            Rotation {i + 1}
            <select value={rotation} onChange={(e) => setRotations(rotations.map((r, j) => (j === i ? e.target.value : r)))}>
              <option value="">None</option>
              <option value="rx">RX</option>
              <option value="ry">RY</option>
              <option value="rz">RZ</option>
            </select>
          </label>
        ))}
        <label>
          Entanglement
          <select value={entangler} onChange={(e) => setEntangler(e.target.value)}>
            {Object.entries(ENTANGLER_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </div>
      {entangler === "custom" && (
        <label style={{ marginTop: 12 }}>
          "control-target" CNOTs, separated by ";" (the largest index sets the number of qubits)
          <input value={pairsText} onChange={(e) => setPairsText(e.target.value)} aria-invalid={"error" in parsed} />
          {"error" in parsed && <span className="field-error">{parsed.error}</span>}
        </label>
      )}
      <p className="muted">
        Per layer: the chosen rotations on each qubit, then the pattern's CNOTs. The number of qubits and layers is chosen when launching a run.
      </p>
      <GuardedButton type="submit" allowed={can("custom_ansatz")} reason={reason("custom_ansatz")} disabled={invalid}>
        Save the ansatz
      </GuardedButton>
      {error && <ErrorState message={error} />}
    </form>
  );
}

function QasmForm({ projectId, onCreated }: { projectId: number; onCreated: (id: number) => void }) {
  const { can, reason } = useProject();
  const [name, setName] = useState("");
  const [qasm, setQasm] = useState(QASM_EXAMPLE);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      const created = await api.post<CustomAnsatz>(`/projects/${projectId}/custom-ansatz`, { name, format: "qasm", qasm });
      setName("");
      onCreated(created.id);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <form onSubmit={submit} aria-label="Ansatz OpenQASM" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
      <label>
        Name
        <input required maxLength={100} value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <label>
        OpenQASM 3 text (at most 20,000 characters)
        <textarea className="num" rows={10} maxLength={20000} value={qasm} onChange={(e) => setQasm(e.target.value)} />
      </label>
      <p className="muted" style={{ margin: 0 }}>
        Parameters declared with "input float[64] name;" and each used by a single RX, RY or RZ gate. OpenQASM 2 does not allow
        free parameters. The number of qubits is the one in the text.
      </p>
      <div>
        <GuardedButton type="submit" allowed={can("custom_ansatz")} reason={reason("custom_ansatz")} disabled={!name.trim() || !qasm.trim()}>
          Save the ansatz
        </GuardedButton>
      </div>
      {error && <ErrorState message={error} />}
    </form>
  );
}

interface Preview extends Structure {
  stats: { n_parameters: number; depth: number; n_two_qubit_gates: number; gate_counts: Record<string, number> };
}

function AnsatzDetail({ projectId, ansatz, onDeleted }: { projectId: number; ansatz: CustomAnsatz; onDeleted: () => void }) {
  const { can, reason } = useProject();
  const [nQubits, setNQubits] = useState(ansatz.n_qubits ?? 4);
  const [layers, setLayers] = useState(2);
  const [error, setError] = useState<string | null>(null);
  const fixed = ansatz.n_qubits !== null;
  const preview = useAsync(
    () => api.get<Preview>(`/projects/${projectId}/custom-ansatz/${ansatz.id}/structure?n_qubits=${nQubits}&layers=${layers}`),
    [projectId, ansatz.id, nQubits, layers],
  );

  async function remove() {
    try {
      await api.delete(`/projects/${projectId}/custom-ansatz/${ansatz.id}`);
      onDeleted();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <section className="card" aria-labelledby="detail-ansatz">
      <h2 id="detail-ansatz">{ansatz.name}</h2>
      <p className="muted">
        {ansatz.format === "spec" && ansatz.spec
          ? `Spec: rotations ${ansatz.spec.rotations.map((r) => r.toUpperCase()).join(", ")}, entanglement "${ENTANGLER_LABELS[ansatz.spec.entangler]}".`
          : "OpenQASM circuit."}
        {fixed && ` Fixed number of qubits: ${ansatz.n_qubits}.`}
      </p>
      {ansatz.format === "spec" && (
        <div className="row" style={{ marginBottom: 16 }}>
          <NumberField label="Qubits" value={nQubits} min={2} max={8} onChange={setNQubits} disabled={fixed} note={fixed ? "Set by the chosen CNOTs." : undefined} />
          <NumberField label="Layers" value={layers} min={1} max={8} onChange={setLayers} />
        </div>
      )}
      {ansatz.format === "qasm" && (
        <details style={{ marginBottom: 16 }}>
          <summary>OpenQASM text</summary>
          <pre className="num" style={{ whiteSpace: "pre-wrap", fontSize: "0.8rem" }}>{ansatz.content}</pre>
        </details>
      )}
      {preview.loading ? (
        <Loading label="Building the diagram" />
      ) : preview.error ? (
        <ErrorState message={preview.error} onRetry={preview.reload} />
      ) : (
        <>
          <CircuitSvg structure={preview.data!} label={ansatz.name} />
          <div className="table-wrap" style={{ marginTop: 16 }}>
            <table>
              <tbody>
                <tr><th scope="row">Parameters</th><td className="num">{preview.data!.stats.n_parameters}</td></tr>
                <tr><th scope="row">Depth</th><td className="num">{preview.data!.stats.depth}</td></tr>
                <tr><th scope="row">2-qubit gates</th><td className="num">{preview.data!.stats.n_two_qubit_gates}</td></tr>
                {Object.entries(preview.data!.stats.gate_counts).map(([gate, count]) => (
                  <tr key={gate}><th scope="row">{gate.toUpperCase()} gates</th><td className="num">{count}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      <div style={{ marginTop: 16 }}>
        <GuardedButton className="secondary" allowed={can("custom_ansatz")} reason={reason("custom_ansatz")} onClick={remove}>
          Delete
        </GuardedButton>
      </div>
      {error && <ErrorState message={error} />}
    </section>
  );
}

export function CustomAnsatzPage() {
  const { project } = useProject();
  const list = useAsync(() => api.get<CustomAnsatz[]>(`/projects/${project.id}/custom-ansatz`), [project.id]);
  const [params, setParams] = useSearchParams();
  const [tab, setTab] = useState<"spec" | "qasm">("spec");
  const selectedId = params.get("ansatz") ? Number(params.get("ansatz")) : null;
  const selected = list.data?.find((a) => a.id === selectedId) ?? null;
  const select = (id: number | null) => setParams(id === null ? {} : { ansatz: String(id) });

  return (
    <>
      <h1>My ansätze</h1>
      <p className="muted">
        Project-specific ansätze, usable in the Diagnostic, the Comparator, the Barren plateau and the Hardware screens. No code is executed: a spec is validated,
        an OpenQASM text is parsed then checked.
      </p>
      <section className="card" aria-labelledby="nouvel-ansatz">
        <h2 id="nouvel-ansatz">New ansatz</h2>
        <div className="tabs" role="tablist" aria-label="Ansatz format">
          <button type="button" role="tab" aria-selected={tab === "spec"} onClick={() => setTab("spec")}>
            Form (spec)
          </button>
          <button type="button" role="tab" aria-selected={tab === "qasm"} onClick={() => setTab("qasm")}>
            OpenQASM 3
          </button>
        </div>
        <div role="tabpanel">
          {tab === "spec" ? (
            <SpecForm projectId={project.id} onCreated={(id) => { list.reload(); select(id); }} />
          ) : (
            <QasmForm projectId={project.id} onCreated={(id) => { list.reload(); select(id); }} />
          )}
        </div>
      </section>
      <section className="card" aria-labelledby="liste-ansatz">
        <h2 id="liste-ansatz">Project ansätze</h2>
        {list.loading ? (
          <Loading />
        ) : list.error ? (
          <ErrorState message={list.error} onRetry={list.reload} />
        ) : list.data!.length === 0 ? (
          <Empty>No custom ansatz. Create one with the form or by pasting an OpenQASM 3 text.</Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Name</th>
                  <th scope="col">Format</th>
                  <th scope="col">Qubits</th>
                  <th scope="col">Created</th>
                </tr>
              </thead>
              <tbody>
                {list.data!.map((a) => (
                  <tr key={a.id}>
                    <td>
                      <button type="button" className={a.id === selectedId ? "" : "secondary"} onClick={() => select(a.id)}>
                        {a.name}
                      </button>
                    </td>
                    <td>{a.format === "spec" ? "Spec" : "OpenQASM"}</td>
                    <td className="num">{a.n_qubits ?? "any"}</td>
                    <td className="num">{formatDateTime(a.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {selected && (
        <AnsatzDetail
          key={selected.id}
          projectId={project.id}
          ansatz={selected}
          onDeleted={() => {
            select(null);
            list.reload();
          }}
        />
      )}
    </>
  );
}
