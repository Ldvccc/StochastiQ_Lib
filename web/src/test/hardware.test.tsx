import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { hardwareErrors, hardwareSentence, MachinesTable, type HardwareCompareResult, type MachineResult } from "../pages/HardwarePage";

function machine(id: string, label: string, tvd: number, std: number, unstable = false): MachineResult {
  return {
    id,
    label,
    vendor: "X",
    technology: "supraconducteur",
    connectivity: "line",
    basis_gates: ["cz", "rz", "sx", "x"],
    compile: { n1q: 20, n2q: 6, depth: 25, duration_us: 2.1 },
    repetitions: [{ index: 0, metrics: { tvd, kl: 0.1, hellinger: 0.1, fidelity: 0.97 }, calibration: {} }],
    summary: { n_repetitions: 3, tvd_mean: tvd, tvd_std: std, fidelity_mean: 0.97, fidelity_std: 0.01, unstable },
    cost: { shots: 1000, currency: "EUR", evaluation_qpu_s: 0.25, evaluation_cost: 0.4, training_circuits: 2100, training_qpu_s: 530, training_cost: 848 },
  };
}

function result(machines: MachineResult[]): HardwareCompareResult {
  return {
    ideal: { metrics: { tvd: 0.02, kl: 0.01, hellinger: 0.05, fidelity: 0.99 }, n_iterations: 200 },
    baselines: { independent: { metrics: { tvd: 0.2 } }, chow_liu: { metrics: { tvd: 0.1 } } },
    machines,
    protocol: { eval_shots: 1000, repetitions: 3, drift: 0.1, instability_threshold: 0.02, seed: 0 },
    warning: "Comparaison entre fabricants indicative seulement.",
  };
}

describe("comparaison de matériels", () => {
  it("désigne la meilleure machine quand l'écart dépasse la variabilité", () => {
    const sentence = hardwareSentence(result([machine("a", "Machine A", 0.05, 0.002), machine("b", "Machine B", 0.12, 0.003)]));
    expect(sentence).toContain("Machine A donne la TVD moyenne la plus basse (0,0500");
    expect(sentence).toContain("devant Machine B");
  });

  it("ne départage pas deux machines dont l'écart est dans la variabilité, et signale l'instabilité", () => {
    const sentence = hardwareSentence(result([machine("a", "Machine A", 0.05, 0.03, true), machine("b", "Machine B", 0.06, 0.01)]));
    expect(sentence).toContain("ne sont pas départagées");
    expect(sentence).toContain("Instable (écart-type de la TVD au-dessus du seuil) : Machine A.");
  });

  it("tableau : simulation idéale, référence classique, une ligne par machine avec coût", () => {
    render(<MachinesTable result={result([machine("a", "Machine A", 0.05, 0.002)])} />);
    expect(screen.getByRole("rowheader", { name: "Simulation idéale" })).toBeInTheDocument();
    expect(screen.getByRole("rowheader", { name: /Référence classique/ })).toBeInTheDocument();
    expect(screen.getByText("0,0500 ± 0,0020")).toBeInTheDocument();
    expect(screen.getByText("848 €")).toBeInTheDocument();
    expect(screen.getByText("Stable")).toBeInTheDocument();
  });

  it("valide le formulaire comme l'API", () => {
    const form = {
      problem: null, ansatz: "cat:hardware_efficient", layers: 2, max_iter: 200, profiles: [], exact: false,
      shots: 50, repetitions: 11, driftPercent: 60, threshold: 0, seed: 0,
    };
    const errors = hardwareErrors(form);
    expect(Object.keys(errors).sort()).toEqual(["drift", "problem", "profiles", "repetitions", "shots", "threshold"]);
  });
});
