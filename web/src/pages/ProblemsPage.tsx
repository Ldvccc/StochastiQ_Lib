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

const ORIGIN_LABELS: Record<ProblemSummary["origin"], string> = { csv: "CSV file", formula: "Formula", reference: "Reference shape" };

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

function ReferenceForm({ projectId, questions, onCreated }: { projectId: number; questions: BusinessQuestion[]; onCreated: (id: number, created: Problem) => void }) {
  const { can, reason } = useProject();
  const catalog = useAsync(() => api.get<DistributionInfo[]>("/distributions"), []);
  const [name, setName] = useState("");
  const [questionId, setQuestionId] = useState<number | null>(null);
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
      const created = await api.post<Problem>(`/projects/${projectId}/problems`, {
        name,
        reference,
        ...(questionId !== null ? { question_id: questionId } : {}),
      });
      setName("");
      setQuestionId(null);
      onCreated(created.id, created);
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
      <QuestionField questions={questions} value={questionId} onChange={setQuestionId} />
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
      <p className="muted" style={{ flexBasis: "100%", margin: 0 }}>
        A ready-made shape with your own settings. Like your files and formulas, it is a business question of your licence: activate it to get the verdict.
      </p>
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

/** Lit des paramètres « nom=valeur » séparés par « ; » ou des retours à la ligne. */
export function parseParameters(text: string): { parameters: Record<string, number> } | { error: string } {
  const parameters: Record<string, number> = {};
  const parts = text
    .split(/[;\n]/)
    .map((p) => p.trim())
    .filter(Boolean);
  for (const part of parts) {
    const match = /^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+)$/.exec(part);
    const value = match ? Number(match[2].trim().replace(",", ".")) : NaN;
    if (!match || !Number.isFinite(value)) return { error: `Invalid parameter: "${part}" (expected name=value).` };
    parameters[match[1]] = value;
  }
  if (Object.keys(parameters).length > 10) return { error: "At most 10 parameters." };
  return { parameters };
}

/** Modèles de départ du formulaire « Formula » (le client les modifie à sa guise). */
export const FORMULA_TEMPLATES: { label: string; kind: "density" | "discrete"; expression: string; ranges: string; parameters: string; qubits: number }[] = [
  { label: "Log-normal returns", kind: "density", expression: "exp(-(log(x) - mu)^2 / (2*sigma^2)) / x", ranges: "0.01:4", parameters: "mu=0; sigma=0.5", qubits: 6 },
  { label: "Mixture of two Gaussians", kind: "density", expression: "w*exp(-(x-a)^2/2) + (1-w)*exp(-(x-b)^2/2)", ranges: "-4:6", parameters: "w=0.6; a=0; b=3", qubits: 5 },
  { label: "Correlated pair (x, y)", kind: "density", expression: "exp(-(x^2 - 2*r*x*y + y^2) / (2*(1-r^2)))", ranges: "-3:3; -3:3", parameters: "r=0.7", qubits: 6 },
  { label: "Number of defaults (binomial)", kind: "discrete", expression: "comb(N, k) * q^k * (1-q)^(N-k)", ranges: "", parameters: "N=15; q=0.1", qubits: 4 },
];

function FormulaForm({ projectId, questions, onCreated }: { projectId: number; questions: BusinessQuestion[]; onCreated: (id: number, created: Problem) => void }) {
  const { can, reason } = useProject();
  const [name, setName] = useState("");
  const [questionId, setQuestionId] = useState<number | null>(null);
  const [kind, setKind] = useState<"density" | "discrete">("density");
  const [expression, setExpression] = useState("");
  const [nQubits, setNQubits] = useState(4);
  const [rangesText, setRangesText] = useState("-3:3");
  const [parametersText, setParametersText] = useState("");
  const [encoding, setEncoding] = useState<"binary" | "gray">("binary");
  const [error, setError] = useState<string | null>(null);
  const ranges = parseRanges(rangesText);
  const parameters = parseParameters(parametersText);
  const rangesError = kind === "density" ? ("error" in ranges ? ranges.error : ranges.ranges.length > 3 ? "At most 3 variables (x, y, z)." : null) : null;
  const variables = kind === "density" && "ranges" in ranges ? ["x", "y", "z"].slice(0, ranges.ranges.length) : ["k"];
  const splitError = kind === "density" && "ranges" in ranges && nQubits % ranges.ranges.length !== 0 ? `${nQubits} qubits cannot be split between ${ranges.ranges.length} variables.` : null;

  function applyTemplate(label: string) {
    const t = FORMULA_TEMPLATES.find((x) => x.label === label);
    if (!t) return;
    setKind(t.kind);
    setExpression(t.expression);
    setRangesText(t.ranges || "-3:3");
    setParametersText(t.parameters);
    setNQubits(t.qubits);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (rangesError || splitError || "error" in parameters) return;
    setError(null);
    try {
      const body = {
        name,
        kind,
        expression,
        n_qubits: nQubits,
        parameters: parameters.parameters,
        ...(kind === "density" && "ranges" in ranges ? { ranges: ranges.ranges, encoding } : {}),
        ...(questionId !== null ? { question_id: questionId } : {}),
      };
      const created = await api.post<Problem>(`/projects/${projectId}/problems/formula`, body);
      setName("");
      setQuestionId(null);
      onCreated(created.id, created);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <form onSubmit={submit} aria-label="Problem from a formula">
      <div className="row">
        <label style={{ flex: "1 1 200px" }}>
          Name
          <input required maxLength={100} value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <QuestionField questions={questions} value={questionId} onChange={setQuestionId} />
        <label>
          Start from
          <select value="" onChange={(e) => applyTemplate(e.target.value)}>
            <option value="">A template…</option>
            {FORMULA_TEMPLATES.map((t) => (
              <option key={t.label} value={t.label}>
                {t.label}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="row" style={{ marginTop: 12 }}>
        <label>
          Type
          <select value={kind} onChange={(e) => setKind(e.target.value as "density" | "discrete")}>
            <option value="density">Continuous density f(x, y, z)</option>
            <option value="discrete">Discrete law p(k), k = 0 … 2^n − 1</option>
          </select>
        </label>
        <label style={{ flex: "3 1 360px" }}>
          Formula, in {variables.join(", ")}
          <input
            required
            maxLength={500}
            value={expression}
            onChange={(e) => setExpression(e.target.value)}
            placeholder={kind === "density" ? "exp(-(x - mu)^2 / (2*sigma^2))" : "comb(N, k) * q^k * (1-q)^(N-k)"}
            spellCheck={false}
            style={{ fontFamily: "var(--font-number)" }}
          />
        </label>
      </div>
      <div className="row" style={{ marginTop: 12 }}>
        <NumberField label="Qubits" value={nQubits} min={2} max={8} onChange={setNQubits} error={splitError ?? undefined} />
        {kind === "density" && (
          <>
            <label style={{ flex: "1 1 200px" }}>
              Interval of each variable (min:max, separated by ";")
              <input value={rangesText} onChange={(e) => setRangesText(e.target.value)} aria-invalid={Boolean(rangesError)} />
              {rangesError && <span className="field-error">{rangesError}</span>}
            </label>
            <label>
              Encoding
              <select value={encoding} onChange={(e) => setEncoding(e.target.value as "binary" | "gray")}>
                <option value="binary">Binary</option>
                <option value="gray">Gray code</option>
              </select>
            </label>
          </>
        )}
        <label style={{ flex: "1 1 200px" }}>
          Parameters (name=value, separated by ";")
          <input value={parametersText} onChange={(e) => setParametersText(e.target.value)} placeholder="mu=0; sigma=1" aria-invalid={"error" in parameters} />
          {"error" in parameters && <span className="field-error">{parameters.error}</span>}
        </label>
      </div>
      <p className="muted">
        {kind === "density"
          ? "Each variable gets n/d qubits; its interval is cut into equal classes, and each class gets the integral of f over it. "
          : "k is the rank of the level, from 0 to 2^n − 1. "}
        f must be positive or zero everywhere, and is normalised for you. Operations: + − * / ^ and %; comparisons inside where(condition, a, b);
        constants pi and e; functions exp, log, sqrt, abs, sin, cos, tan, arctan, sinh, cosh, tanh, erf, erfc, gamma, lgamma, beta, comb, factorial, floor,
        ceil, min, max.
      </p>
      <GuardedButton
        type="submit"
        allowed={can("problems")}
        reason={reason("problems")}
        disabled={!name.trim() || !expression.trim() || Boolean(rangesError) || Boolean(splitError) || "error" in parameters}
      >
        Create from the formula
      </GuardedButton>
      {error && <ErrorState message={error} />}
    </form>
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
                  {p.example ? (
                    "Example delivered with StochastiQ (always open, never counted by the licence)"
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
      {!p.example && <PrecheckCard problemId={p.id} />}
    </>
  );
}

export function ProblemsPage() {
  const { project } = useProject();
  const problems = useAsync(() => api.get<ProblemSummary[]>(`/projects/${project.id}/problems`), [project.id]);
  const questions = useAsync(() => api.get<BusinessQuestion[]>(`/projects/${project.id}/questions`), [project.id]);
  const [params, setParams] = useSearchParams();
  const [tab, setTab] = useState<"csv" | "formula" | "reference">("csv");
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
        A problem is the probability distribution the client wants to learn, on 2 to 8 qubits: from a file, a formula or a ready-made shape. Problems made
        from the same data (at different sizes, or refreshed) belong to one business question: the licence counts questions, not problems. Only the
        examples delivered with StochastiQ are outside the licence.
      </p>
      <section className="card" aria-labelledby="nouveau-probleme">
        <h2 id="nouveau-probleme">New problem</h2>
        <div className="tabs" role="tablist" aria-label="Problem origin">
          <button type="button" role="tab" aria-selected={tab === "csv"} onClick={() => setTab("csv")}>
            CSV file
          </button>
          <button type="button" role="tab" aria-selected={tab === "formula"} onClick={() => setTab("formula")}>
            Formula
          </button>
          <button type="button" role="tab" aria-selected={tab === "reference"} onClick={() => setTab("reference")}>
            Reference shape
          </button>
        </div>
        <div role="tabpanel">
          {tab === "reference" ? (
            <ReferenceForm projectId={project.id} questions={questions.data ?? []} onCreated={created} />
          ) : tab === "formula" ? (
            <FormulaForm projectId={project.id} questions={questions.data ?? []} onCreated={created} />
          ) : (
            <CsvForm projectId={project.id} questions={questions.data ?? []} onCreated={created} />
          )}
        </div>
      </section>
      {twin && (
        <div className="licence-banner" role="status">
          <span>
            “{twin.problem.name}” has the same data as the business question “{twin.question_name}” (same file or same formula). Attach it to that
            question: it then shares its activation, and does not use a new licence question.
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
          <Empty>No problems. Import a CSV file, write a formula, or pick a reference shape.</Empty>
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
                    <td>{p.example ? <span className="muted">Example</span> : (p.question_name ?? "—")}</td>
                    <td>{p.example ? <span className="muted">Always open</span> : p.active === false ? "Not activated" : "Open"}</td>
                    <td className="num">{p.n_qubits}</td>
                    <td>{ORIGIN_LABELS[p.origin]}</td>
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
