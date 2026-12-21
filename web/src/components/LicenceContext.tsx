import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";

import { api } from "../api/client";
import type { LicenceStatus } from "../api/types";

interface LicenceContextValue {
  licence: LicenceStatus | null;
  reload: () => void;
}

const LicenceContext = createContext<LicenceContextValue>({ licence: null, reload: () => {} });

/** État de la licence de l'installation, relu à la demande (après installation d'un fichier, après une étude). */
export function LicenceProvider({ children }: { children: ReactNode }) {
  const [licence, setLicence] = useState<LicenceStatus | null>(null);
  const [version, setVersion] = useState(0);
  const reload = useCallback(() => setVersion((v) => v + 1), []);
  useEffect(() => {
    let alive = true;
    api
      .get<LicenceStatus>("/licence")
      .then((value) => alive && setLicence(value))
      .catch(() => alive && setLicence(null));
    return () => {
      alive = false;
    };
  }, [version]);
  return <LicenceContext.Provider value={{ licence, reload }}>{children}</LicenceContext.Provider>;
}

export function useLicence(): LicenceContextValue {
  return useContext(LicenceContext);
}

/** Questions : « 2 of 5 », « 2 (unlimited) ». */
export function questionsLabel(licence: LicenceStatus): string {
  const used = licence.questions_used.length;
  const allowed = licence.licence?.questions;
  return allowed == null ? `${used} question${used === 1 ? "" : "s"} (unlimited)` : `${used} of ${allowed} question${allowed === 1 ? "" : "s"}`;
}

export const LICENCE_MESSAGES: Record<string, string> = {
  none: "No licence is installed: calculations are disabled. Your problems and reports stay available.",
  expired: "Your licence has ended: calculations are disabled. Your problems and reports stay available.",
  edition_too_new: "This quarterly edition was released after your licence ended: renew the licence to run calculations.",
};

/** Bandeau en tête de chaque écran : calculs désactivés, ou licence qui se termine bientôt. */
export function LicenceBanner({ base }: { base: string | null }) {
  const { licence } = useLicence();
  if (!licence || !licence.enforced) return null;
  const link = base ? (
    <Link to={`${base}/licence`} className="button secondary">
      Open Licence
    </Link>
  ) : null;
  if (!licence.can_compute) {
    return (
      <div className="licence-banner bad" role="alert">
        <span>{LICENCE_MESSAGES[licence.state] ?? "Calculations are disabled."}</span>
        {link}
      </div>
    );
  }
  const left = licence.licence?.days_left ?? 999;
  if (left <= 30) {
    return (
      <div className="licence-banner" role="status">
        <span>
          Your {licence.licence?.kind === "trial" ? "trial" : "licence"} ends in {left} day{left === 1 ? "" : "s"} ({licence.licence?.expires}). Reports
          stay available afterwards; calculations stop.
        </span>
        {link}
      </div>
    );
  }
  return null;
}
