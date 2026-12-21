import { useState } from "react";
import { Link } from "react-router-dom";

import { api } from "../api/client";
import type { BusinessQuestion, LicenceStatus } from "../api/types";
import { ErrorState, Loading } from "../components/common";
import { LICENCE_MESSAGES, questionsLabel, useLicence } from "../components/LicenceContext";
import { useProject } from "../components/ProjectContext";
import { formatDateTime } from "../lib/format";
import { useAsync } from "../lib/useAsync";

const STATE_LABELS: Record<LicenceStatus["state"], string> = {
  active: "Active",
  none: "No licence",
  expired: "Ended",
  edition_too_new: "Edition newer than the licence",
  not_required: "Developer mode",
};

function LicenceCard({ licence }: { licence: LicenceStatus }) {
  const l = licence.licence;
  return (
    <section className="card" aria-labelledby="licence-etat">
      <div className="page-head" style={{ marginBottom: 12 }}>
        <h2 id="licence-etat" style={{ margin: 0 }}>
          Licence
        </h2>
        <span className={`pill verdict${licence.can_compute && licence.state === "active" ? " go" : ""}`}>{STATE_LABELS[licence.state]}</span>
      </div>
      {l ? (
        <dl className="facts">
          <dt>Licensed to</dt>
          <dd>{l.customer}</dd>
          <dt>Type</dt>
          <dd>{l.kind === "trial" ? "Trial" : "Annual licence"}</dd>
          <dt>Valid</dt>
          <dd className="num">
            {l.issued} to {l.expires}
            {l.days_left >= 0 ? ` (${l.days_left} day${l.days_left === 1 ? "" : "s"} left)` : ""}
          </dd>
          <dt>Business questions</dt>
          <dd>{l.questions === null ? "Unlimited" : l.questions}</dd>
          <dt>Licence number</dt>
          <dd className="num">{l.licence_id}</dd>
        </dl>
      ) : (
        <p className="muted">
          {licence.state === "not_required"
            ? "This installation runs in developer mode: no licence is needed and nothing is counted."
            : "No licence file is installed yet. Load the file StochastiQ sent you below."}
        </p>
      )}
      {l && !licence.enforced && (
        <p className="muted">Developer mode: the licence is installed but not enforced here, so no question is counted and nothing needs activating.</p>
      )}
      {!licence.can_compute && <p role="alert">{LICENCE_MESSAGES[licence.state]}</p>}
    </section>
  );
}

function QuestionsCard({ licence }: { licence: LicenceStatus }) {
  const { project } = useProject();
  const questions = useAsync(() => api.get<BusinessQuestion[]>(`/projects/${project.id}/questions`), [project.id]);
  const used = licence.questions_used.length;
  const allowed = licence.licence?.questions ?? null;
  const notCounted = (questions.data ?? []).filter((q) => !q.active && !q.examples_only);
  return (
    <section className="card" aria-labelledby="licence-questions">
      <h2 id="licence-questions">Business questions</h2>
      <p className="muted">
        A business question is one data set and what you want to model from it, all sizes in qubits included, whatever its source: a CSV file, a formula
        or a reference shape. Import and pre-diagnose as much as you like; when a question is worth answering, activate it on the Problems screen. An
        activated question opens the recommendation, trainings and studies on its data without limit, at every size and with refreshed data, until the
        licence is renewed. Only the examples delivered with StochastiQ are always open.
      </p>
      {licence.licence && (
        <>
          <p>
            <strong>{questionsLabel(licence)}</strong> activated under this licence.
          </p>
          {allowed !== null && (
            <div className="meter" role="img" aria-label={`${used} of ${allowed} questions activated`}>
              <span style={{ width: `${Math.min(100, (100 * used) / allowed)}%` }} />
            </div>
          )}
        </>
      )}
      {licence.questions_used.length > 0 && (
        <div className="table-wrap" style={{ marginTop: 12 }}>
          <table>
            <caption className="visually-hidden">Questions activated under the licence</caption>
            <thead>
              <tr>
                <th scope="col">Activated question</th>
                <th scope="col">Activated on</th>
              </tr>
            </thead>
            <tbody>
              {licence.questions_used.map((q) => (
                <tr key={`${q.question_id}-${q.name}`}>
                  <td>{q.name}</td>
                  <td className="num">{formatDateTime(q.activated_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {questions.error && <ErrorState message={questions.error} onRetry={questions.reload} />}
      {licence.licence && used === 0 && notCounted.length === 0 && (
        <p className="muted">
          No question activated yet. The examples delivered with StochastiQ never count; create your own problem on the Problems screen (file, formula or
          reference shape), then activate its question when the pre-diagnostic says it is worth answering.
        </p>
      )}
      {notCounted.length > 0 && (
        <p className="muted">
          Not activated in this project: {notCounted.map((q) => q.name).join(", ")}. Each can be pre-diagnosed for free, and activated from its problem. To
          study a data set at another size, or with refreshed data, attach the new import to the existing question: it shares its activation.
        </p>
      )}
    </section>
  );
}

function EditionCard({ licence, base }: { licence: LicenceStatus; base: string }) {
  const edition = licence.edition;
  return (
    <section className="card" aria-labelledby="licence-edition">
      <h2 id="licence-edition">Quarterly edition</h2>
      {edition ? (
        <>
          <p>
            Installed: <strong>edition {edition.edition}</strong>, released {edition.released}.
          </p>
          {edition.notes.length > 0 && (
            <ul>
              {edition.notes.map((note) => (
                <li key={note}>{note}</li>
              ))}
            </ul>
          )}
        </>
      ) : (
        <p className="muted">The edition of this installation is unknown.</p>
      )}
      <p className="muted">
        Every quarter, StochastiQ sends a new edition: the engine retrained on a larger database, new machines and prices. Install it over this one (your
        data is kept), then open <Link to={`${base}/rapports`}>Reports</Link>: the questions studied with an older edition are listed, and can be studied
        again in one click.
      </p>
    </section>
  );
}

function InstallCard() {
  const { reload } = useLicence();
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function install(file: File | undefined) {
    setError(null);
    setDone(null);
    if (!file) return;
    setBusy(true);
    try {
      const status = await api.post<LicenceStatus>("/licence", { content: await file.text() });
      setDone(`Licence ${status.licence?.licence_id} installed for ${status.licence?.customer}, valid until ${status.licence?.expires}.`);
      reload();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card" aria-labelledby="licence-installer">
      <h2 id="licence-installer">Install a licence file</h2>
      <p className="muted">
        The licence is a small signed file (<code>.sqlic</code>) sent by StochastiQ. It is checked on this computer, without Internet. A renewal is a new
        file: load it here.
      </p>
      <label>
        Licence file
        <input type="file" accept=".sqlic,.json" disabled={busy} onChange={(e) => void install(e.target.files?.[0])} />
      </label>
      {done && <p role="status">{done}</p>}
      {error && <ErrorState message={error} />}
    </section>
  );
}

/** Licence de l'installation : état, questions métier comptées, édition trimestrielle, installation d'un fichier. */
export function LicencePage() {
  const { project } = useProject();
  const { licence } = useLicence();
  const base = `/projects/${project.id}`;
  return (
    <>
      <div className="page-head">
        <div>
          <p className="eyebrow">Installation</p>
          <h1 style={{ margin: 0 }}>Licence</h1>
        </div>
      </div>
      {!licence ? (
        <Loading label="Loading the licence" />
      ) : (
        <>
          <LicenceCard licence={licence} />
          <QuestionsCard licence={licence} />
          <EditionCard licence={licence} base={base} />
          <InstallCard />
        </>
      )}
    </>
  );
}
