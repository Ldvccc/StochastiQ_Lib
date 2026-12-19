import { useId, type ButtonHTMLAttributes, type ReactNode } from "react";
import { Link } from "react-router-dom";

import type { RunStatus } from "../api/types";

/** Adresse du site vitrine (bouton « Back to site »), réglable par VITE_SITE_URL ; application de bureau (VITE_DESKTOP) : pas de bouton. */
export const SITE_URL = import.meta.env.VITE_DESKTOP ? "" : (import.meta.env.VITE_SITE_URL ?? "http://localhost:5176/");

/** Logo de la marque (docs/brand/README.md), servi depuis web/public. */
export function Logo({ to = "/projects" }: { to?: string }) {
  return (
    <Link to={to} className="logo" aria-label="StochastiQ, home">
      <img src="/logo-mark.png" alt="" width={26} height={29} />
      StochastiQ
    </Link>
  );
}

/** Retour au site vitrine, en haut de la barre latérale. */
export function BackToSite() {
  if (!SITE_URL) return null;
  return (
    <a className="back-site" href={SITE_URL}>
      <span aria-hidden="true">←</span> Back to site
    </a>
  );
}

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <div className="state" role="status" aria-live="polite">
      {label}…
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="alert" role="alert">
      <p style={{ margin: "0 0 8px" }}>{message}</p>
      {onRetry && (
        <button type="button" className="secondary" onClick={onRetry}>
          Retry
        </button>
      )}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="state">{children}</div>;
}

const STATUS_LABELS: Record<RunStatus, string> = {
  pending: "Pending",
  running: "Running",
  done: "Done",
  failed: "Failed",
};

export function StatusPill({ status }: { status: RunStatus }) {
  return <span className={`pill ${status}`}>{STATUS_LABELS[status]}</span>;
}

interface GuardedButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  allowed: boolean;
  reason: string;
}

/**
 * Bouton désactivé (jamais masqué) quand le rôle ne permet pas l'action,
 * avec la raison en infobulle et pour les lecteurs d'écran.
 */
export function GuardedButton({ allowed, reason, disabled, children, ...props }: GuardedButtonProps) {
  const id = useId();
  if (allowed) {
    return (
      <button type="button" disabled={disabled} {...props}>
        {children}
      </button>
    );
  }
  return (
    <span title={reason} style={{ display: "inline-flex" }}>
      <button type="button" {...props} disabled aria-describedby={id}>
        {children}
      </button>
      <span id={id} hidden>
        {reason}
      </span>
    </span>
  );
}
