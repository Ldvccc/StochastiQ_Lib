import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { api } from "../api/client";
import { Empty, ErrorState, GuardedButton, Loading } from "../components/common";
import { useLicence } from "../components/LicenceContext";
import { useProject } from "../components/ProjectContext";
import { downloadFile } from "../lib/csv";
import { openDocument, PRINT_HINT } from "../lib/documents";
import { formatDateTime } from "../lib/format";
import { runStudy } from "../lib/study";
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
  /** Édition trimestrielle du moteur ; absente pour les études faites avant l'édition 2026-Q4. */
  edition?: string | null;
  question_id?: number | null;
  question_name?: string | null;
  settings?: { preference?: number | null; tolerance?: number | null };
  created_at: string;
}

interface SavedStudyFull extends SavedStudy {
  summary_html: string;
  report_html: string;
  model: Record<string, unknown> | null;
  study: Record<string, unknown>;
}

/** Une question métier (jeu de données) et ses études, toutes tailles confondues. */
export interface QuestionGroup {
  key: string;
  name: string;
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

/** Regroupe les études par question métier (à défaut, par problème) ; les plus récemment étudiées d'abord. */
export function groupByQuestion(studies: SavedStudy[]): QuestionGroup[] {
  const groups = new Map<string, QuestionGroup>();
  for (const study of studies) {
    const key =
      study.question_id != null ? `q${study.question_id}` : study.problem_id !== null ? `p${study.problem_id}` : `n${study.question_name ?? study.problem_name}`;
    const group = groups.get(key) ?? { key, name: study.question_name ?? study.problem_name, studies: [] };
    group.studies.push(study);
    groups.set(key, group);
  }
  const latest = (g: QuestionGroup) => parseDate(g.studies[0].created_at).getTime();
  return [...groups.values()].sort((a, b) => latest(b) - latest(a));
}

/** Dernière étude de chaque problème encore présent : ce que la veille trimestrielle refait. */
export function latestPerProblem(group: QuestionGroup): SavedStudy[] {
  const seen = new Map<number, SavedStudy>();
  for (const study of group.studies) if (study.problem_id !== null && !seen.has(study.problem_id)) seen.set(study.problem_id, study);
  return [...seen.values()];
}

/** La question a-t-elle été étudiée pour la dernière fois avec une édition plus ancienne que celle installée ? */
export function needsRestudy(group: QuestionGroup, edition: string | null): boolean {
  return edition !== null && latestPerProblem(group).some((s) => s.edition !== edition);
}

function VerdictPill({ verdict }: { verdict: string }) {
  return <span className={`pill verdict${verdict === "GO" ? " go" : ""}`}>{verdict}</span>;
}

async function restudy(projectId: number, studies: SavedStudy[], onStep: (step: string) => void): Promise<void> {
  for (const [i, saved] of studies.entries()) {
    const prefix = studies.length > 1 ? `${saved.problem_name} (${i + 1} of ${studies.length}): ` : "";
    await runStudy(
      projectId,
      {
        problem_id: saved.problem_id!,
        machines: saved.machines,
        preference: saved.settings?.preference ?? 0,
        tolerance: saved.settings?.tolerance ?? 0.1,
        uncertainty_threshold: 0.05,
        client: saved.client,
      },
      (step) => onStep(prefix + step),
    );
  }
}

function QuestionCard({
  group,
  edition,
  canCompute,
  busy,
  onRestudy,
  onDeleted,
}: {
  group: QuestionGroup;
  edition: string | null;
  canCompute: boolean;
  busy: boolean;
  onRestudy: (studies: SavedStudy[]) => void;
  onDeleted: () => void;
}) {
  const { project, can, reason } = useProject();
  const [loading, setLoading] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const latest = group.studies[0];
  const headingId = `rapports-${group.key}`;
  const variants = new Set(group.studies.map((s) => s.problem_id ?? s.problem_name)).size;
  const outdated = needsRestudy(group, edition);
  const toRestudy = latestPerProblem(group);

  async function withStudy(study: SavedStudy, action: (full: SavedStudyFull) => Promise<void> | void) {
    setError(null);
    setLoading(study.id);
    try {
      await action(await api.get<SavedStudyFull>(`/projects/${project.id}/studies/${study.id}`));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(null);
    }
  }

  function open(study: SavedStudy, which: "summary_html" | "report_html") {
    void withStudy(study, (full) => openDocument(full[which]));
  }

  function download(study: SavedStudy, which: "study" | "model") {
    void withStudy(study, (full) => {
      if (which === "model" && !full.model) throw new Error(`Study ${study.study_id} has no delivered model: the recommendation did not train one.`);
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
            {group.studies.length} {group.studies.length === 1 ? "study" : "studies"}
            {variants > 1 ? ` · ${variants} sizes` : ` · ${latest.n_qubits} qubits`} · latest {quarterOf(latest.created_at)}
            {latest.edition ? `, edition ${latest.edition}` : ""}
          </p>
        </div>
        <div className="row" style={{ alignItems: "center" }}>
          <span className="muted">Latest verdict</span>
          <VerdictPill verdict={latest.verdict[0]} />
          {outdated && toRestudy.length > 0 && (
            <button type="button" disabled={busy || !canCompute} onClick={() => onRestudy(toRestudy)}>
              Re-study with edition {edition}
            </button>
          )}
          {!outdated && latest.problem_id !== null && (
            <Link className="button secondary" to={`/projects/${project.id}/recommandation?problem=${latest.problem_id}`}>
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
              <th scope="col">Problem</th>
              <th scope="col">Verdict</th>
              <th scope="col">Edition</th>
              <th scope="col">Prepared for</th>
              <th scope="col">Machines</th>
              <th scope="col">Documents</th>
            </tr>
          </thead>
          <tbody>
            {group.studies.map((study) => {
              // Étude précédente du même problème (même taille) : le verdict a-t-il changé ?
              const previous = group.studies.find(
                (s) => parseDate(s.created_at) < parseDate(study.created_at) && (s.problem_id ?? s.problem_name) === (study.problem_id ?? study.problem_name),
              );
              const changed = previous && previous.verdict[0] !== study.verdict[0];
              return (
                <tr key={study.id}>
                  <td>
                    <strong>{quarterOf(study.created_at)}</strong>
                    <div className="muted">{formatDateTime(study.created_at)}</div>
                  </td>
                  <td>
                    {study.problem_name}
                    <div className="muted num">
                      {study.n_qubits} qubits · {study.study_id}
                    </div>
                  </td>
                  <td>
                    <VerdictPill verdict={study.verdict[0]} />
                    {changed && <div className="muted">changed (was {previous.verdict[0]})</div>}
                    <div className="muted">{study.verdict[1]}</div>
                  </td>
                  <td className="num">
                    {study.edition ?? "—"}
                    {study.base_rows !== null && <div className="muted">{study.base_rows.toLocaleString("en-US")} results</div>}
                  </td>
                  <td>{study.client ?? <span className="muted">—</span>}</td>
                  <td>{study.machines.length ? study.machines.join(", ") : <span className="muted">Simulator only</span>}</td>
                  <td>
                    <div className="row" style={{ gap: 6 }}>
                      <button type="button" disabled={loading === study.id} onClick={() => open(study, "summary_html")}>
                        Summary
                      </button>
                      <button type="button" className="secondary" disabled={loading === study.id} onClick={() => open(study, "report_html")}>
                        Full report
                      </button>
                      <button type="button" className="ghost" disabled={loading === study.id} onClick={() => download(study, "study")}>
                        study.json
                      </button>
                      <button type="button" className="ghost" disabled={loading === study.id} onClick={() => download(study, "model")}>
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

/**
 * Archive des études Go / No-Go, rangées par question métier. Veille trimestrielle : quand une nouvelle édition du moteur
 * est installée, les questions étudiées avec une édition plus ancienne sont signalées et peuvent être refaites d'un clic.
 */
export function ReportsPage() {
  const { project } = useProject();
  const { licence, reload: reloadLicence } = useLicence();
  const studies = useAsync(() => api.get<SavedStudy[]>(`/projects/${project.id}/studies`), [project.id]);
  const groups = useMemo(() => groupByQuestion(studies.data ?? []), [studies.data]);
  const edition = licence?.edition?.edition ?? null;
  const canCompute = licence?.can_compute ?? true;
  const outdated = groups.filter((g) => needsRestudy(g, edition));
  const go = groups.filter((g) => g.studies[0].verdict[0] === "GO").length;
  const [step, setStep] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function run(list: SavedStudy[]) {
    setError(null);
    try {
      await restudy(project.id, list, setStep);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setStep(null);
      studies.reload();
      reloadLicence();
    }
  }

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
        Every Go / No-Go study is kept here, by business question, exactly as it was delivered: reopening one does not recompute it. Each quarter, a new
        edition of the engine arrives; the questions studied with an older edition are flagged, and can be studied again in one click. A verdict that
        differs from the previous study is marked.
      </p>
      {outdated.length > 0 && (
        <div className="licence-banner" role="status">
          <span>
            Edition {edition} is installed. {outdated.length} {outdated.length === 1 ? "question was" : "questions were"} last studied with an older
            edition{canCompute ? "." : "; renew the licence to study them again."}
          </span>
          <button type="button" disabled={step !== null || !canCompute} onClick={() => void run(outdated.flatMap(latestPerProblem))}>
            Re-study all ({outdated.flatMap(latestPerProblem).length})
          </button>
        </div>
      )}
      {step && (
        <p role="status" aria-live="polite">
          {step}
        </p>
      )}
      {error && <ErrorState message={error} />}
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
          <p className="muted">
            {groups.length} business {groups.length === 1 ? "question" : "questions"}, {studies.data!.length}{" "}
            {studies.data!.length === 1 ? "study" : "studies"}; latest verdict GO for {go} of them.
          </p>
          {groups.map((group) => (
            <QuestionCard
              key={group.key}
              group={group}
              edition={edition}
              canCompute={canCompute}
              busy={step !== null}
              onRestudy={(list) => void run(list)}
              onDeleted={studies.reload}
            />
          ))}
          <p className="muted">{PRINT_HINT}</p>
        </>
      )}
    </>
  );
}
