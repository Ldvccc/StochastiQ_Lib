import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { api } from "../api/client";
import { Empty, ErrorState, GuardedButton, Loading } from "../components/common";
import { useProject } from "../components/ProjectContext";
import { downloadFile } from "../lib/csv";
import { openDocument, PRINT_HINT } from "../lib/documents";
import { formatDateTime } from "../lib/format";
import { useAsync } from "../lib/useAsync";

/** Étude gardée (GET /projects/{id}/studies) : sans les documents, chargés à la demande. */
export interface SavedStudy {
  id: number;
  study_id: string;
  problem_id: number | null;
  problem_name: string;
  n_qubits: number;
  verdict: [string, string];
  client: string | null;
  machines: string[];
  base_rows: number | null;
  created_at: string;
}

interface SavedStudyFull extends SavedStudy {
  summary_html: string;
  report_html: string;
  model: Record<string, unknown> | null;
  study: Record<string, unknown>;
}

interface ProblemGroup {
  key: string;
  problemId: number | null;
  name: string;
  nQubits: number;
  /** Les plus récentes d'abord. */
  studies: SavedStudy[];
}

function parseDate(iso: string): Date {
  return new Date(/[zZ]|[+-]\d\d:\d\d$/.test(iso) ? iso : `${iso}Z`);
}

/** Trimestre civil de l'étude, par exemple « Q4 2026 ». */
export function quarterOf(iso: string): string {
  const date = parseDate(iso);
  return `Q${Math.floor(date.getMonth() / 3) + 1} ${date.getFullYear()}`;
}

/** Regroupe les études par problème ; les problèmes au plus récent d'abord. Un problème supprimé garde son nom. */
export function groupByProblem(studies: SavedStudy[]): ProblemGroup[] {
  const groups = new Map<string, ProblemGroup>();
  for (const study of studies) {
    const key = study.problem_id !== null ? `p${study.problem_id}` : `n${study.problem_name}`;
    const group = groups.get(key) ?? { key, problemId: study.problem_id, name: study.problem_name, nQubits: study.n_qubits, studies: [] };
    group.studies.push(study);
    groups.set(key, group);
  }
  const latest = (g: ProblemGroup) => parseDate(g.studies[0].created_at).getTime();
  return [...groups.values()].sort((a, b) => latest(b) - latest(a));
}

function VerdictPill({ verdict }: { verdict: string }) {
  return <span className={`pill verdict${verdict === "GO" ? " go" : ""}`}>{verdict}</span>;
}

function ProblemCard({ group, onDeleted }: { group: ProblemGroup; onDeleted: () => void }) {
  const { project, can, reason } = useProject();
  const [busy, setBusy] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const latest = group.studies[0];
  const headingId = `rapports-${group.key}`;

  async function withStudy(study: SavedStudy, action: (full: SavedStudyFull) => Promise<void> | void) {
    setError(null);
    setBusy(study.id);
    try {
      action(await api.get<SavedStudyFull>(`/projects/${project.id}/studies/${study.id}`));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(null);
    }
  }

  function open(study: SavedStudy, which: "summary_html" | "report_html") {
    void withStudy(study, (full) => openDocument(full[which]).catch((err: Error) => setError(err.message)));
  }

  function download(study: SavedStudy, which: "study" | "model") {
    void withStudy(study, (full) => {
      if (which === "model" && !full.model) {
        setError(`Study ${study.study_id} has no delivered model: the recommendation did not train one.`);
        return;
      }
      downloadFile(`${study.study_id}-${which}.json`, JSON.stringify(full[which], null, 1), "application/json");
    });
  }

  async function remove(study: SavedStudy) {
    if (!window.confirm(`Delete study ${study.study_id}? Its documents are not kept anywhere else in the application.`)) return;
    setError(null);
    try {
      await api.delete(`/projects/${project.id}/studies/${study.id}`);
      onDeleted();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <section className="card" aria-labelledby={headingId}>
      <div className="page-head" style={{ marginBottom: 12 }}>
        <div>
          <h2 id={headingId} style={{ margin: 0 }}>
            {group.name}
          </h2>
          <p className="muted" style={{ margin: "4px 0 0" }}>
            {group.nQubits} qubits · {group.studies.length} {group.studies.length === 1 ? "study" : "studies"} · latest {quarterOf(latest.created_at)}
            {group.problemId === null && " · problem deleted, studies kept"}
          </p>
        </div>
        <div className="row" style={{ alignItems: "center" }}>
          <span className="muted">Latest verdict</span>
          <VerdictPill verdict={latest.verdict[0]} />
          {group.problemId !== null && (
            <Link className="button secondary" to={`/projects/${project.id}/recommandation?problem=${group.problemId}`}>
              New study
            </Link>
          )}
        </div>
      </div>
      <div className="table-wrap">
        <table>
          <caption className="visually-hidden">Studies of {group.name}, most recent first</caption>
          <thead>
            <tr>
              <th scope="col">Quarter</th>
              <th scope="col">Study</th>
              <th scope="col">Verdict</th>
              <th scope="col">Prepared for</th>
              <th scope="col">Machines</th>
              <th scope="col">Database</th>
              <th scope="col">Documents</th>
            </tr>
          </thead>
          <tbody>
            {group.studies.map((study, i) => {
              const previous = group.studies[i + 1];
              const changed = previous && previous.verdict[0] !== study.verdict[0];
              return (
                <tr key={study.id}>
                  <td>
                    <strong>{quarterOf(study.created_at)}</strong>
                    <div className="muted">{formatDateTime(study.created_at)}</div>
                  </td>
                  <td className="num">{study.study_id}</td>
                  <td>
                    <VerdictPill verdict={study.verdict[0]} />
                    {changed && <div className="muted">changed (was {previous.verdict[0]})</div>}
                    <div className="muted">{study.verdict[1]}</div>
                  </td>
                  <td>{study.client ?? <span className="muted">—</span>}</td>
                  <td>{study.machines.length ? study.machines.join(", ") : <span className="muted">Simulator only</span>}</td>
                  <td className="num">{study.base_rows !== null ? `${study.base_rows.toLocaleString("en-US")} results` : "—"}</td>
                  <td>
                    <div className="row" style={{ gap: 6 }}>
                      <button type="button" disabled={busy === study.id} onClick={() => open(study, "summary_html")}>
                        Summary
                      </button>
                      <button type="button" className="secondary" disabled={busy === study.id} onClick={() => open(study, "report_html")}>
                        Full report
                      </button>
                      <button type="button" className="ghost" disabled={busy === study.id} onClick={() => download(study, "study")}>
                        study.json
                      </button>
                      <button type="button" className="ghost" disabled={busy === study.id} onClick={() => download(study, "model")}>
                        Model
                      </button>
                      <GuardedButton className="ghost" allowed={can("problems")} reason={reason("problems")} onClick={() => void remove(study)}>
                        Delete
                      </GuardedButton>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {error && <ErrorState message={error} />}
    </section>
  );
}

/** Archive des études Go / No-Go : une par problème et par trimestre, rouvertes telles qu'elles ont été remises. */
export function ReportsPage() {
  const { project } = useProject();
  const studies = useAsync(() => api.get<SavedStudy[]>(`/projects/${project.id}/studies`), [project.id]);
  const groups = useMemo(() => groupByProblem(studies.data ?? []), [studies.data]);
  const go = groups.filter((g) => g.studies[0].verdict[0] === "GO").length;

  return (
    <>
      <div className="page-head">
        <div>
          <p className="eyebrow">Study archive</p>
          <h1 style={{ margin: 0 }}>Reports</h1>
        </div>
        <Link className="button" to={`/projects/${project.id}/recommandation`}>
          Build a study
        </Link>
      </div>
      <p className="muted">
        Every Go / No-Go study is kept here, problem by problem, exactly as it was delivered: reopening one does not recompute it. Build a new study each
        quarter to follow the verdict as the machines and the database improve; a verdict that differs from the previous study is marked.
      </p>
      {studies.loading && !studies.data ? (
        <Loading />
      ) : studies.error ? (
        <ErrorState message={studies.error} onRetry={studies.reload} />
      ) : groups.length === 0 ? (
        <Empty>
          No study yet. Open <Link to={`/projects/${project.id}/recommandation`}>Recommendation</Link>, pick a problem and click "Build the study": the documents
          will be kept here.
        </Empty>
      ) : (
        <>
          <p role="status">
            {groups.length} {groups.length === 1 ? "problem" : "problems"}, {studies.data!.length} {studies.data!.length === 1 ? "study" : "studies"}; latest
            verdict GO for {go} of them.
          </p>
          {groups.map((group) => (
            <ProblemCard key={group.key} group={group} onDeleted={studies.reload} />
          ))}
          <p className="muted">{PRINT_HINT}</p>
        </>
      )}
    </>
  );
}
