import { AdvisorPanel } from "./AdvisorPanel";

/**
 * Analysis : la question du client (« le quantique vaut-il le coup sur mes données ? ») en un seul écran.
 * 1. Verdict prédit par la base de benchmarks, instantané. 2. Vérification sur ses données et rapport (l'étude).
 */
export function AnalysisPage() {
  return (
    <>
      <h1>Analysis</h1>
      <p className="muted" style={{ maxWidth: 820 }}>
        Is quantum worth it on your data, and on which machine? First a <strong>predicted verdict</strong>, in seconds, from the benchmark database. Then,
        in a few minutes, the <strong>measured verdict</strong>: the recommended setup trained on your data against strong classical models, with the
        report to share.
      </p>
      <AdvisorPanel />
    </>
  );
}
