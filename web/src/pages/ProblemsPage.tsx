import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";

import { api } from "../api/client";
import type { BusinessQuestion, DistributionInfo, Problem, ProblemSummary } from "../api/types";
import { DistributionChart, bitstring } from "../components/charts";
import { Empty, ErrorState, GuardedButton, Loading } from "../components/common";
import { useProject } from "../components/ProjectContext";
import { ActivationPanel, PrecheckCard } from "../components/QuestionActivation";
import { CsvButton, NumberField } from "../components/science";
import { formatDateTime, formatNumber, formatPercent } from "../lib/format";
import { useAsync } from "../lib/useAsync";

export const MAX_CSV_BYTES = 1_000_000;

/**
 * Lit des intervalles « min:max » séparés par « ; » (une variable par intervalle).
 * Retourne une erreur en français si la saisie est invalide.
 */
export function parseRanges(text: string): { ranges: [number, number][] } | { error: string } {
  const parts = text
    .split(";")
    .map((p) => p.trim())
    .filter(Boolean);
  if (parts.length === 0) return { error: 'Enter at least one "min:max" range.' };
  const ranges: [number, number][] = [];
  for (const part of parts) {
    const bounds = part.split(":").map((b) => Number(b.trim().replace(",", ".")));
    if (bounds.length !== 2 || bounds.some((b) => !Number.isFinite(b))) return { error: `Invalid range: "${part}".` };
    if (!(bounds[1] > bounds[0])) return { error: `Empty range: "${part}" (max must exceed min).` };
    ranges.push([bounds[0], bounds[1]]);
  }
  return { ranges };
}

function ReferenceForm({ projectId, onCreated }: { projectId: number; onCreated: (id: number) => void }) {
  const { can, reason } = useProject();
  const catalog = useAsync(() => api.get<DistributionInfo[]>("/distributions"), []);
  const [name, setName] = useState("");
  const [distribution, setDistribution] = useState("gaussian");
  const [nQubits, setNQubits] = useState(4);
  const [seed, setSeed] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const info = catalog.data?.find((d) => d.name === distribution);
  const qubitsOk = info ? info.qubits.includes(nQubits) : true;

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      const reference = {
        distribution,
        n_qubits: nQubits,
        ...(info?.random ? { seed } : {}),
      };
      const created = await api.post<Problem>(`/projects/${projectId}/problems`, { name, reference });
      setName("");
      onCreated(created.id);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <form className="row" onSubmit={submit} aria-label="Problem from a reference">
      {catalog.error && <ErrorState message={catalog.error} onRetry={catalog.reload} />}
      <label style={{ flex: "1 1 200px" }}>
        Name
        <input required maxLength={100} value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <label>
        Distribution
        <select value={distribution} onChange={(e) => setDistribution(e.target.value)}>
          {(catalog.data ?? []).map((d) => (
            <option key={d.name} value={d.name}>
              {d.label}
            </option>
          ))}
        </select>
      </label>
      <NumberField
        label="Qubits"
        value={nQubits}
        min={2}
        max={8}
        onChange={setNQubits}
        error={qubitsOk ? undefined : `Possible qubits: ${info?.qubits.join(", ")}.`}
      />
      {info?.random && <NumberField label="Seed" value={seed} min={0} max={1_000_000} onChange={setSeed} />}
      <GuardedButton type="submit" allowed={can("problems")} reason={reason("problems")} disabled={!name.trim() || !qubitsOk}>
        Create the problem
      </GuardedButton>
      {error && <ErrorState message={error} />}
    </form>
  );
}

/**
 * Question métier du nouveau problème : une nouvelle question (à son nom), ou une question existante quand on importe
 * le même jeu de données à une autre taille. La licence compte les questions, pas les problèmes.
 */
function QuestionField({ questions, value, onChange }: { questions: BusinessQuestion[]; value: number | null; onChange: (id: number | null) => void }) {
  const choices = questions.filter((q) => !q.examples_only);
  return (
    <label style={{ flex: "1 1 240px" }}>
      Business question
      <select value={value ?? ""} onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)}>
        <option value="">New question (a new data set)</option>
        {choices.map((q) => (
          <option key={q.id} value={q.id}>
            Same data as: {q.name}
            {q.active ? " (activated)" : ""}
          </option>
        ))}
      </select>
    </label>
  );
}

function CsvForm({ projectId, questions, onCreated }: { projectId: number; questions: BusinessQuestion[]; onCreated: (id: number, created: Problem) => void }) {
  const { can, reason } = useProject();
  const [name, setName] = useState("");
  const [questionId, setQuestionId] = useState<number | null>(null);
  const [format, setFormat] = useState<"probabilities" | "samples">("probabilities");
  const [content, setContent] = useState<string | null>(null);
  const [fileLabel, setFileLabel] = useState("");
  const [nQubits, setNQubits] = useState(4);
  const [rangesText, setRangesText] = useState("0:1");
  const [encoding, setEncoding] = useState<"binary" | "gray">("binary");
  // Part des échantillons mise de côté pour le test (0 : aucune) ; les modèles n'apprennent que sur le reste.
  const [holdoutPercent, setHoldoutPercent] = useState(30);
  const [error, setError] = useState<string | null>(null);
  const parsed = parseRanges(rangesText);

  async function readFile(file: File | undefined) {
    setError(null);
    setContent(null);
    if (!file) return;
    if (file.size > MAX_CSV_BYTES) {
      setError("The file exceeds 1 MB.");
      return;
    }
    setContent(await file.text());
    setFileLabel(`${file.name} (${formatNumber(file.size / 1024, 1)} KB)`);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!content) return;
    setError(null);
    try {
      const question = questionId !== null ? { question_id: questionId } : {};
      const body =
        format === "probabilities"
          ? { name, format, content, ...question }
          : {
              name,
              ...question,
              format,
              content,
              n_qubits: nQubits,
              ranges: "ranges" in parsed ? parsed.ranges : [],
              encoding,
              holdout: holdoutPercent > 0 ? holdoutPercent / 100 : null,
            };
      const created = await api.post<Problem>(`/projects/${projectId}/problems/csv`, body);
      setName("");
      setQuestionId(null);
      onCreated(created.id, created);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  const holdoutInvalid = format === "samples" && holdoutPercent !== 0 && !(holdoutPercent >= 10 && holdoutPercent <= 50);
  const samplesInvalid = format === "samples" && ("error" in parsed || holdoutInvalid);
  return (
    <form onSubmit={submit} aria-label="Problem from a CSV file">
      <div className="row">
        <label style={{ flex: "1 1 200px" }}>
          Name
          <input required maxLength={100} value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <QuestionField questions={questions} value={questionId} onChange={setQuestionId} />
        <label>
          Format
          <select value={format} onChange={(e) => setFormat(e.target.value as "probabilities" | "samples")}>
            <option value="probabilities">Probabilities (bitstring,probability)</option>
            <option value="samples">Raw samples (one column per variable)</option>
          </select>
        </label>
        <label>
          CSV file (at most 1 MB and 100,000 rows)
          <input type="file" accept=".csv,text/csv" onChange={(e) => readFile(e.target.files?.[0])} />
        </label>
      </div>
      {format === "samples" && (
        <div className="row" style={{ marginTop: 12 }}>
          <NumberField label="Qubits" value={nQubits} min={2} max={8} onChange={setNQubits} />
          <label style={{ flex: "1 1 220px" }}>
            min:max ranges, separated by ";"
            <input value={rangesText} onChange={(e) => setRangesText(e.target.value)} aria-invalid={"error" in parsed} />
            {"error" in parsed && <span className="field-error">{parsed.error}</span>}
          </label>
          <label>
            Encoding
            <select value={encoding} onChange={(e) => setEncoding(e.target.value as "binary" | "gray")}>
              <option value="binary">Binary</option>
              <option value="gray">Gray code</option>
            </select>
          </label>
          <label style={{ minWidth: 170 }}>
            Held out for testing (%)
            <input
              type="number"
              min={0}
              max={50}
              step={5}
              value={holdoutPercent}
              onChange={(e) => setHoldoutPercent(Number(e.target.value))}
              aria-invalid={holdoutInvalid}
            />
            {holdoutInvalid && <span className="field-error">0 (none), or from 10 to 50%.</span>}
          </label>
        </div>
      )}
      <p className="muted">
        {format === "probabilities"
          ? "One row per state: bit string (qubit n-1 on the left), probability with a decimal point. The sum must equal 1 within 1e-6."
          : "Each variable gets n/d qubits; the number of qubits must be divisible by the number of variables. A sample outside its range is rejected. " +
            "The held-out samples (drawn at random, always the same for the same file) are never used for training: the benchmark study measures every model on them."}
        {fileLabel && ` File: ${fileLabel}.`}
      </p>
      <GuardedButton type="submit" allowed={can("problems")} reason={reason("problems")} disabled={!name.trim() || !content || samplesInvalid}>
        Import the CSV
      </GuardedButton>
      {error && <ErrorState message={error} />}
    </form>
  );
}

function ProblemDetail({
  projectId,
  problemId,
  questions,
  onDeleted,
  onChanged,
}: {
  projectId: number;
  problemId: number;
  questions: BusinessQuestion[];
  onDeleted: () => void;
  onChanged: () => void;
}) {
  const { can, reason } = useProject();
  const problem = useAsync(() => api.get<Problem>(`/projects/${projectId}/problems/${problemId}`), [projectId, problemId]);
  const [error, setError] = useState<string | null>(null);
  if (problem.loading) return <Loading label="Loading problem" />;
  if (problem.error || !problem.data) return <ErrorState message={problem.error ?? "Problem not found."} onRetry={problem.reload} />;
  const p = problem.data;
  const f = p.features;

  async function remove() {
    try {
      await api.delete(`/projects/${projectId}/problems/${problemId}`);
      onDeleted();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  async function attach(questionId: number) {
    setError(null);
    try {
      await api.patch(`/projects/${projectId}/problems/${problemId}`, {
        question_id: questionId,
      });
      problem.reload();
      onChanged();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  // Échantillons avec une partie de test : la distribution affichée est celle de la partie d'entraînement.
  const holdout = p.source_params?.holdout as { train_rows: number; test_rows: number } | undefined;
  return (
    <>
      <section className="card" aria-labelledby="detail-probleme">
        <h2 id="detail-probleme">{p.name}</h2>
        <ActivationPanel
          problem={p}
          onActivated={() => {
            problem.reload();
            onChanged();
          }}
        />
        <DistributionChart probabilities={p.probabilities} />
        <div className="table-wrap">
          <table>
            <tbody>
              <tr>
                <th scope="row">Business question</th>
                <td>
                  {p.origin === "reference" ? (
                    "Example distribution (always open, never counted by the licence)"
                  ) : (
                    <select
                      aria-label="Business question of this problem"
                      value={p.question_id ?? ""}
                      disabled={!can("problems")}
                      onChange={(e) => e.target.value && void attach(Number(e.target.value))}
                    >
                      {questions
                        .filter((q) => !q.examples_only || q.id === p.question_id)
                        .map((q) => (
                          <option key={q.id} value={q.id}>
                            {q.name}
                            {q.active ? " (activated)" : ""}
                          </option>
                        ))}
                    </select>
                  )}
                </td>
              </tr>
              <tr>
                <th scope="row">Qubits</th>
                <td className="num">{f.n_qubits}</td>
              </tr>
              <tr>
                <th scope="row">Normalised entropy</th>
                <td className="num">{formatNumber(f.entropy, 4)}</td>
              </tr>
              <tr>
                <th scope="row">Non-zero support share</th>
                <td className="num">{formatPercent(f.support_fraction)}</td>
              </tr>
              <tr>
                <th scope="row">Maximum probability</th>
                <td className="num">{formatNumber(f.max_probability, 4)}</td>
              </tr>
              <tr>
                <th scope="row">Mean mutual information between bits</th>
                <td className="num">{formatNumber(f.mean_mutual_information, 4)} bit</td>
              </tr>
              {holdout && (
                <tr>
                  <th scope="row">Samples (training / held out for testing)</th>
                  <td className="num">
                    {formatNumber(holdout.train_rows, 0)} / {formatNumber(holdout.test_rows, 0)}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <div className="row" style={{ marginTop: 16 }}>
          <CsvButton
            filename={`problem-${p.id}.csv`}
            rows={p.probabilities.map((probability, i) => ({
              bitstring: bitstring(i, p.n_qubits),
              probability,
            }))}
            params={{ problem: p.name, qubits: p.n_qubits, origin: p.origin }}
          />
          <GuardedButton className="secondary" allowed={can("problems")} reason={reason("problems")} onClick={remove}>
            Delete
          </GuardedButton>
        </div>
        {error && <ErrorState message={error} />}
      </section>
      {p.origin !== "reference" && <PrecheckCard problemId={p.id} />}
    </>
  );
}

export function ProblemsPage() {
  const { project } = useProject();
  const problems = useAsync(() => api.get<ProblemSummary[]>(`/projects/${project.id}/problems`), [project.id]);
  const questions = useAsync(() => api.get<BusinessQuestion[]>(`/projects/${project.id}/questions`), [project.id]);
  const [params, setParams] = useSearchParams();
  const [tab, setTab] = useState<"reference" | "csv">("reference");
  const selected = params.get("problem") ? Number(params.get("problem")) : null;

  // Mêmes données qu'un problème rangé sous une autre question : proposer de le rattacher à cette question.
  const [twin, setTwin] = useState<{
    problem: Problem;
    question_id: number;
    question_name: string;
  } | null>(null);
  const [twinError, setTwinError] = useState<string | null>(null);
  const select = (id: number | null) => setParams(id === null ? {} : { problem: String(id) });
  const created = (id: number, problem?: Problem) => {
    problems.reload();
    questions.reload();
    select(id);
    const same = problem?.same_data_as?.find((d) => d.question_id !== null);
    setTwinError(null);
    setTwin(
      problem && same
        ? {
            problem,
            question_id: same.question_id!,
            question_name: same.question_name ?? same.name,
          }
        : null,
    );
  };

  async function attachTwin() {
    if (!twin) return;
    try {
      await api.patch(`/projects/${project.id}/problems/${twin.problem.id}`, {
        question_id: twin.question_id,
      });
      setTwin(null);
      problems.reload();
      questions.reload();
      select(null);
      select(twin.problem.id);
    } catch (err) {
      setTwinError((err as Error).message);
    }
  }

  return (
    <>
      <h1>Problems</h1>
      <p className="muted">
        A problem is the probability distribution the client wants to learn, on 2 to 8 qubits. Problems made from the same data set (at different sizes) belong
        to one business question: the licence counts questions, not problems.
      </p>
      <section className="card" aria-labelledby="nouveau-probleme">
        <h2 id="nouveau-probleme">New problem</h2>
        <div className="tabs" role="tablist" aria-label="Problem origin">
          <button type="button" role="tab" aria-selected={tab === "reference"} onClick={() => setTab("reference")}>
            Reference distribution
          </button>
          <button type="button" role="tab" aria-selected={tab === "csv"} onClick={() => setTab("csv")}>
            CSV file
          </button>
        </div>
        <div role="tabpanel">
          {tab === "reference" ? (
            <ReferenceForm projectId={project.id} onCreated={created} />
          ) : (
            <CsvForm projectId={project.id} questions={questions.data ?? []} onCreated={created} />
          )}
        </div>
      </section>
      {twin && (
        <div className="licence-banner" role="status">
          <span>
            “{twin.problem.name}” comes from the same file as the business question “{twin.question_name}”. Attach it to that question: it then shares its
            activation, and does not use a new licence question.
          </span>
          <span className="row" style={{ gap: 8 }}>
            <button type="button" onClick={() => void attachTwin()}>
              Attach to “{twin.question_name}”
            </button>
            <button type="button" className="ghost" onClick={() => setTwin(null)}>
              Keep separate
            </button>
          </span>
        </div>
      )}
      {twinError && <ErrorState message={twinError} />}
      <section className="card" aria-labelledby="liste-problemes">
        <h2 id="liste-problemes">Project problems</h2>
        {problems.loading ? (
          <Loading />
        ) : problems.error ? (
          <ErrorState message={problems.error} onRetry={problems.reload} />
        ) : problems.data!.length === 0 ? (
          <Empty>No problems. Create one from a reference distribution or a CSV file.</Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Name</th>
                  <th scope="col">Business question</th>
                  <th scope="col">Status</th>
                  <th scope="col">Qubits</th>
                  <th scope="col">Origin</th>
                  <th scope="col">Entropy</th>
                  <th scope="col">Created</th>
                </tr>
              </thead>
              <tbody>
                {problems.data!.map((p) => (
                  <tr key={p.id} aria-selected={p.id === selected}>
                    <td>
                      <button type="button" className={p.id === selected ? "" : "secondary"} onClick={() => select(p.id)}>
                        {p.name}
                      </button>
                    </td>
                    <td>{p.origin === "reference" ? <span className="muted">Example</span> : (p.question_name ?? "—")}</td>
                    <td>{p.origin === "reference" ? <span className="muted">Always open</span> : p.active === false ? "Not activated" : "Open"}</td>
                    <td className="num">{p.n_qubits}</td>
                    <td>{p.origin === "csv" ? "CSV file" : "Reference"}</td>
                    <td className="num">{formatNumber(p.features.entropy, 4)}</td>
                    <td className="num">{formatDateTime(p.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {selected !== null && (
        <ProblemDetail
          projectId={project.id}
          problemId={selected}
          questions={questions.data ?? []}
          onDeleted={() => {
            select(null);
            problems.reload();
          }}
          onChanged={() => {
            problems.reload();
            questions.reload();
          }}
        />
      )}
    </>
  );
}
