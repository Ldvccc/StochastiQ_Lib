import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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
      justification: ["Nearest neighbour: 4-qubit Gaussian."],
      message: null,
    },
    proposals: [{ ...points[1], reason: "uncertainty 0.0300 for €90", score: 0.1 }],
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
        explanation: "Recommendation: the QCBM on a simulator. Test explanation.",
      },
      summary: "Preference 0.00: chosen point HEA 1L.",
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
    expect(preferenceLabel(0)).toBe("performance first");
    expect(preferenceLabel(0.5)).toBe("balanced");
    expect(preferenceLabel(1)).toBe("cost first");
    expect(backendLabel("simulateur_ideal")).toBe("ideal simulator");
    expect(backendLabel("aer:moyen:line")).toBe("medium noise (line)");
    expect(decodeRequest(encodeRequest(REQUEST))).toEqual(REQUEST);
    expect(decodeRequest("pas du json")).toBeNull();
    expect(decodeRequest(null)).toBeNull();
  });

  it("verdict : décision explicite et configuration conseillée", () => {
    render(<VerdictCard result={advice()} />);
    expect(screen.getByRole("heading", { name: "QCBM on a simulator" })).toBeInTheDocument();
    expect(screen.getByText(/Test explanation/)).toBeInTheDocument();
    expect(screen.getByText(/predicted TVD/)).toBeInTheDocument();
  });

  it("verdict : données insuffisantes", () => {
    const r = advice("classical");
    r.recommendation = { ...r.recommendation, status: "insufficient_data", config: null, message: "Insufficient data, run a benchmark on your data." };
    render(<VerdictCard result={r} />);
    expect(screen.getByRole("heading", { name: "Classical method" })).toBeInTheDocument();
    expect(screen.getByText("Insufficient data, run a benchmark on your data.")).toBeInTheDocument();
  });

  it("compromis : front, points dominés, coûts et avertissement de comparabilité", () => {
    render(<TradeoffSection result={advice()} chartWidth={600} />);
    expect(screen.getByRole("rowheader", { name: "HEA 1c" })).toBeInTheDocument();
    expect(screen.getByText("Type A")).toBeInTheDocument();
    expect(screen.getByText("dominated")).toBeInTheDocument();
    expect(screen.getByText("40.00 €")).toBeInTheDocument();
    expect(screen.getByText(/Comparability limits/)).toBeInTheDocument();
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
    expect(await screen.findByRole("heading", { name: "Is quantum worth it?" })).toBeInTheDocument();
    expect(screen.getByText(/Test explanation/)).toBeInTheDocument();
    expect(screen.getByText(/Preference 0.25 \(balanced\)/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Print" })).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls.find(([u]) => u.endsWith("/recommend")) as unknown as [string, RequestInit];
    expect(url).toContain("/projects/1/recommend");
    expect(JSON.parse(String(init.body))).toEqual(REQUEST);
    expect(await screen.findByRole("heading", { name: "Validation" })).toBeInTheDocument();
  });

  it("étude PDF : entraînement de la configuration conseillée, puis les deux documents", async () => {
    const study = {
      verdict: ["NOT YET", "Classical today, quantum to watch"],
      summary_html: "<html>summary</html>",
      report_html: "<html>report</html>",
      model: { model: "rbm" },
      study: { meta: { study_id: "SQ-20261215-3" } },
    };
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      const method = init?.method ?? "GET";
      let body: unknown = advice();
      if (url.endsWith("/validation")) body = VALIDATION;
      else if (url.endsWith("/runs") && method === "POST") body = { id: 42, status: "pending" };
      else if (url.endsWith("/runs/42")) body = { id: 42, status: "done", error: null };
      else if (url.endsWith("/study")) body = study;
      return Promise.resolve(new Response(JSON.stringify(body), { status: url.endsWith("/runs") ? 202 : 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);
    const project: Project = { id: 1, name: "Démo", slug: "demo", description: "", share_results: false, created_by: 1, created_at: "", role: "viewer" };
    render(
      <MemoryRouter initialEntries={[`/projects/1/rapport?conseil=${encodeRequest(REQUEST)}`]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <ProjectContextProvider value={{ project, permissions: DEFAULT_PERMISSIONS, can: (a) => can("viewer", a), reason: (a) => deniedReason(a), reload: () => {} }}>
          <ReportPage />
        </ProjectContextProvider>
      </MemoryRouter>,
    );
    await userEvent.type(await screen.findByLabelText("Prepared for (optional)"), "ACME");
    await userEvent.click(screen.getByRole("button", { name: "Build the study" }));
    expect(await screen.findByText("NOT YET")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Summary (1 page)" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Full report" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Delivered model (JSON)" })).toBeInTheDocument();
    const [, runInit] = fetchMock.mock.calls.find(([u, i]) => u.endsWith("/runs") && i?.method === "POST") as unknown as [string, RequestInit];
    expect(JSON.parse(String(runInit.body))).toEqual({
      kind: "training",
      params: { problem_id: 3, ansatz: "hardware_efficient", layers: 1, loss: "kl", optimizer: "adam", max_iter: 200, seed: 0 },
    });
    const [, studyInit] = fetchMock.mock.calls.find(([u]) => u.endsWith("/study")) as unknown as [string, RequestInit];
    expect(JSON.parse(String(studyInit.body))).toEqual({
      problem_id: 3,
      machines: ["a", "b"],
      preference: 0.25,
      tolerance: 0.1,
      uncertainty_threshold: 0.05,
      training_run_id: 42,
      client: "ACME",
    });
  });

  it("étude PDF sur échantillons avec partie de test : 5 partages dans le run d'entraînement", async () => {
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      const method = init?.method ?? "GET";
      let body: unknown = advice();
      if (url.endsWith("/validation")) body = VALIDATION;
      else if (url.endsWith("/problems/3")) body = { id: 3, holdout_probabilities: [0.5, 0.5] };
      else if (url.endsWith("/runs") && method === "POST") body = { id: 42, status: "pending" };
      else if (url.endsWith("/runs/42")) body = { id: 42, status: "done", error: null };
      else if (url.endsWith("/study")) body = { verdict: ["NOT YET", ""], summary_html: "", report_html: "", model: null, study: { meta: { study_id: "SQ" } } };
      return Promise.resolve(new Response(JSON.stringify(body), { status: url.endsWith("/runs") ? 202 : 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);
    const project: Project = { id: 1, name: "Démo", slug: "demo", description: "", share_results: false, created_by: 1, created_at: "", role: "viewer" };
    render(
      <MemoryRouter initialEntries={[`/projects/1/rapport?conseil=${encodeRequest(REQUEST)}`]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <ProjectContextProvider value={{ project, permissions: DEFAULT_PERMISSIONS, can: (a) => can("viewer", a), reason: (a) => deniedReason(a), reload: () => {} }}>
          <ReportPage />
        </ProjectContextProvider>
      </MemoryRouter>,
    );
    await userEvent.click(await screen.findByRole("button", { name: "Build the study" }));
    expect(await screen.findByText("NOT YET")).toBeInTheDocument();
    const [, runInit] = fetchMock.mock.calls.find(([u, i]) => u.endsWith("/runs") && i?.method === "POST") as unknown as [string, RequestInit];
    expect(JSON.parse(String(runInit.body)).params.resplits).toBe(4);
  });

  it("validation : phrase, tableau et absence de synthèse", () => {
    expect(validationSentence(VALIDATION)).toBe(
      "Leave-one-out validation on 24 distributions (1 family, 3 to 6 qubits): the recommended configuration is the best one in 50% of cases, " +
        "the best one is among the first 3 in 75% of cases, mean TVD regret 0.0120 (fixed rule: 25% and 0.0300), 98% of training runs avoided.",
    );
    const { unmount } = render(<ValidationSection summary={VALIDATION} />);
    expect(screen.getByRole("rowheader", { name: "Top-3" })).toBeInTheDocument();
    expect(screen.getByRole("rowheader", { name: "Gaussian mixtures" })).toBeInTheDocument();
    expect(screen.getByText("25%")).toBeInTheDocument();
    unmount();
    render(<ValidationSection summary={null} />);
    expect(screen.getByText(/Validation not computed/)).toBeInTheDocument();
  });
});
