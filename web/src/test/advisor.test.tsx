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
  validationSentence,
  ValidationSection,
  VerdictCard,
  type ValidationBlock,
  type ValidationSummary,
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

function block(top1: number, topk: number, regret: number): ValidationBlock {
  return {
    n_problems: 24, top1_accuracy: top1, topk_accuracy: topk, near_optimal_rate: 0.7, mean_regret_tvd: regret, median_regret_tvd: 0, max_regret_tvd: 0.1,
    mean_regret_tvd_topk: regret / 2, mean_regret_fidelity: 0.01, avoided_fraction: 0.976, circuits_avoided_fraction: 0.99,
    rule_top1_accuracy: 0.25, rule_mean_regret_tvd: 0.03, random_top1_accuracy: 1 / 126, random_mean_regret_tvd: 0.2,
  };
}

const VALIDATION: ValidationSummary = {
  top_k: 3,
  near: 0.01,
  overall: block(0.5, 0.75, 0.012),
  confident: { ...block(0.6, 0.8, 0.01), share: 0.5 },
  by_qubits: { "3": block(0.5, 1, 0.01) },
  by_family: { gaussian_mixture: block(0.4, 0.7, 0.02) },
  grid: { rows: 3024, problems: 24, configs_per_problem: 126, seeds: [0], qubits: [3, 4, 5, 6] },
};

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
    const fetchMock = vi.fn((url: string) =>
      Promise.resolve(new Response(JSON.stringify(url.endsWith("/validation") ? VALIDATION : advice()), { status: 200 })),
    );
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
    const [url, init] = fetchMock.mock.calls.find(([u]) => u.endsWith("/recommend")) as unknown as [string, RequestInit];
    expect(url).toContain("/projects/1/recommend");
    expect(JSON.parse(String(init.body))).toEqual(REQUEST);
    expect(await screen.findByRole("heading", { name: "Validation" })).toBeInTheDocument();
  });

  it("validation : phrase, tableau et absence de synthèse", () => {
    expect(validationSentence(VALIDATION)).toBe(
      "Validation leave-one-out sur 24 distributions (1 famille, 3 à 6 qubits) : la configuration recommandée est la meilleure dans 50 % des cas, " +
        "la meilleure est parmi les 3 premières dans 75 % des cas, regret moyen 0,0120 en TVD (règle fixe : 25 % et 0,0300), 98 % des entraînements évités.",
    );
    const { unmount } = render(<ValidationSection summary={VALIDATION} />);
    expect(screen.getByRole("rowheader", { name: "Top-3" })).toBeInTheDocument();
    expect(screen.getByRole("rowheader", { name: "Mélanges de gaussiennes" })).toBeInTheDocument();
    expect(screen.getByText("25 %")).toBeInTheDocument();
    unmount();
    render(<ValidationSection summary={null} />);
    expect(screen.getByText(/Validation non calculée/)).toBeInTheDocument();
  });
});
