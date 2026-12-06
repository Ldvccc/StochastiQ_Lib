import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Project } from "../api/types";
import { ProjectContextProvider } from "../components/ProjectContext";
import { can, DEFAULT_PERMISSIONS, deniedReason } from "../lib/roles";
import {
  backendLabel,
  decodeRequest,
  encodeRequest,
  preferenceLabel,
  TradeoffSection,
  VerdictCard,
  type AdvisorPoint,
  type AdvisorRequest,
  type AdvisorResult,
} from "../pages/AdvisorPanel";
import { ReportPage } from "../pages/ReportPage";

function point(label: string, backend: string, tvd: number, money: number, onFront: boolean): AdvisorPoint {
  return {
    config: { ansatz: "hardware_efficient", layers: 1, loss: "kl", optimizer: "adam", backend },
    label,
    backend_label: backend === "fiche:a" ? "Type A" : "Type B",
    tvd,
    fidelity: null,
    uncertainty: 0.01,
    cost: { qpu_s: 12.5, money, shots: 100000, evaluations: 100, currency: "EUR", known: true },
    on_front: onFront,
  };
}

function advice(choice: "classical" | "simulator" | "quantum_hardware" = "simulator"): AdvisorResult {
  const points = [point("HEA 1c", "fiche:a", 0.05, 40, true), point("HEA 2c", "fiche:b", 0.08, 90, false)];
  return {
    problem: { id: 3, name: "Gauss", n_qubits: 4, family: "gaussian" },
    recommendation: {
      engine: "v0",
      status: "ok",
      config: points[0].config,
      predicted: { tvd: 0.05 },
      uncertainty: 0.01,
      justification: ["Voisin le plus proche : gaussienne à 4 qubits."],
      message: null,
    },
    proposals: [{ ...points[1], reason: "incertitude 0,0300 pour 90 €", score: 0.1 }],
    tradeoff: {
      points,
      front: [points[0]],
      chosen: { ...points[0], score: 0, cost_key: "money" },
      decision: {
        choice,
        gain_vs_classical: 0.4,
        gain_vs_simulator: -0.2,
        tolerance: 0.1,
        classical: { name: "arbre de Chow-Liu", tvd: 0.1 },
        simulator_tvd: 0.04,
        explanation: "Recommandation : le QCBM sur simulateur. Explication de test.",
      },
      summary: "Préférence 0,00 : point retenu HEA 1c.",
      notes: [],
      preference: 0,
      tolerance: 0.1,
      simulator_reference: true,
      warning: "Comparaison entre fabricants indicative seulement.",
    },
    base_rows: 120,
  };
}

const REQUEST: AdvisorRequest = {
  problem_id: 3,
  engine: "v0",
  backend: "fiche:a",
  compare_backends: ["fiche:b"],
  preference: 0.25,
  tolerance: 0.1,
  uncertainty_threshold: 0.05,
};

describe("conseil : le quantique vaut-il le coup ?", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("libellés et requête encodée dans l'adresse", () => {
    expect(preferenceLabel(0)).toBe("priorité à la performance");
    expect(preferenceLabel(0.5)).toBe("compromis");
    expect(preferenceLabel(1)).toBe("priorité à l'économie");
    expect(backendLabel("simulateur_ideal")).toBe("simulateur idéal");
    expect(backendLabel("aer:moyen:line")).toBe("bruit moyen (line)");
    expect(decodeRequest(encodeRequest(REQUEST))).toEqual(REQUEST);
    expect(decodeRequest("pas du json")).toBeNull();
    expect(decodeRequest(null)).toBeNull();
  });

  it("verdict : décision explicite et configuration conseillée", () => {
    render(<VerdictCard result={advice()} />);
    expect(screen.getByRole("heading", { name: "QCBM sur simulateur" })).toBeInTheDocument();
    expect(screen.getByText(/Explication de test/)).toBeInTheDocument();
    expect(screen.getByText(/TVD prédite/)).toBeInTheDocument();
  });

  it("verdict : données insuffisantes", () => {
    const r = advice("classical");
    r.recommendation = { ...r.recommendation, status: "insufficient_data", config: null, message: "Données insuffisantes, lancez un benchmark sur vos données." };
    render(<VerdictCard result={r} />);
    expect(screen.getByRole("heading", { name: "Méthode classique" })).toBeInTheDocument();
    expect(screen.getByText("Données insuffisantes, lancez un benchmark sur vos données.")).toBeInTheDocument();
  });

  it("compromis : front, points dominés, coûts et avertissement de comparabilité", () => {
    render(<TradeoffSection result={advice()} chartWidth={600} />);
    expect(screen.getByRole("rowheader", { name: "HEA 1c" })).toBeInTheDocument();
    expect(screen.getByText("Type A")).toBeInTheDocument();
    expect(screen.getByText("dominé")).toBeInTheDocument();
    expect(screen.getByText("40,00 €")).toBeInTheDocument();
    expect(screen.getByText(/Limites de comparabilité/)).toBeInTheDocument();
  });

  it("rapport imprimable du conseil : requête rejouée, choix et explication", async () => {
    const fetchMock = vi.fn(() => Promise.resolve(new Response(JSON.stringify(advice()), { status: 200 })));
    vi.stubGlobal("fetch", fetchMock);
    const project: Project = { id: 1, name: "Démo", slug: "demo", description: "", share_results: false, created_by: 1, created_at: "", role: "viewer" };
    render(
      <MemoryRouter initialEntries={[`/projects/1/rapport?conseil=${encodeRequest(REQUEST)}`]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <ProjectContextProvider value={{ project, permissions: DEFAULT_PERMISSIONS, can: (a) => can("viewer", a), reason: (a) => deniedReason(a), reload: () => {} }}>
          <ReportPage />
        </ProjectContextProvider>
      </MemoryRouter>,
    );
    expect(await screen.findByRole("heading", { name: "Le quantique vaut-il le coup ?" })).toBeInTheDocument();
    expect(screen.getByText(/Explication de test/)).toBeInTheDocument();
    expect(screen.getByText(/Préférence 0,25 \(compromis\)/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Imprimer" })).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toContain("/projects/1/recommend");
    expect(JSON.parse(String(init.body))).toEqual(REQUEST);
  });
});
