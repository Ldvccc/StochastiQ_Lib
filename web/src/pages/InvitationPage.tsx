import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { api } from "../api/client";
import type { InvitationPublic } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { ErrorState, Loading, Logo } from "../components/common";
import { formatDateTime } from "../lib/format";
import { ROLE_LABELS } from "../lib/roles";
import { useAsync } from "../lib/useAsync";

const STATUS_MESSAGES: Record<string, string> = {
  accepted: "This invitation has already been accepted.",
  revoked: "This invitation was revoked by the project owner.",
  expired: "This invitation has expired. Ask the project owner for a new link.",
};

export function InvitationPage() {
  const { token } = useParams();
  const { user, loading: authLoading } = useAuth();
  const navigate = useNavigate();
  const invitation = useAsync(() => api.get<InvitationPublic>(`/invitations/${token}`), [token]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const here = encodeURIComponent(`/invitations/${token}`);

  async function accept() {
    setBusy(true);
    setError(null);
    try {
      const { project_id } = await api.post<{ project_id: number }>(`/invitations/${token}/accept`);
      navigate(`/projects/${project_id}`, { replace: true });
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  let body;
  if (invitation.loading || authLoading) body = <Loading />;
  else if (invitation.error || !invitation.data) body = <ErrorState message={invitation.error ?? "Invitation not found."} />;
  else {
    const data = invitation.data;
    body = (
      <>
        <p>
          You are invited to join the project <strong>{data.project_name}</strong> as{" "}
          <strong>{ROLE_LABELS[data.role].toLowerCase()}</strong>, with the address <strong>{data.email}</strong>.
        </p>
        <p className="muted">Valid until {formatDateTime(data.expires_at)}.</p>
        {error && <ErrorState message={error} />}
        {data.status !== "pending" ? (
          <div className="info">{STATUS_MESSAGES[data.status]}</div>
        ) : !user ? (
          <p>
            <Link className="button" to={`/login?next=${here}`}>
              Sign in
            </Link>{" "}
            <Link className="button secondary" to={`/register?next=${here}`}>
              Create an account
            </Link>
          </p>
        ) : user.email !== data.email ? (
          <div className="alert" role="alert">
            You are signed in as {user.email}. Sign in as {data.email} to accept this invitation.
          </div>
        ) : (
          <button type="button" onClick={accept} disabled={busy}>
            {busy ? "Accepting…" : "Accept the invitation"}
          </button>
        )}
      </>
    );
  }

  return (
    <div className="auth-page">
      <div className="card">
        <Logo />
        <h1>Invitation</h1>
        {body}
      </div>
    </div>
  );
}
