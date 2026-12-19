/** Ouverture des documents d'étude (HTML prêts pour l'impression A4), partagée par l'étude et l'écran « Reports ». */

/** Application de bureau : la fenêtre ne peut pas ouvrir d'onglet, les documents s'ouvrent dans le navigateur du poste. */
export const DESKTOP = Boolean(import.meta.env.VITE_DESKTOP);

/**
 * Application de bureau : le document est déposé auprès du serveur local (api/stochastiq_api/desktop.py), puis son adresse
 * est ouverte ; la fenêtre la passe au navigateur par défaut, qui affiche le document et sa fenêtre d'impression.
 */
async function openInBrowser(html: string): Promise<void> {
  const response = await fetch("/desktop/documents", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-StochastiQ-Desktop": "1" },
    body: JSON.stringify({ html }),
  });
  if (!response.ok) throw new Error(`The document could not be prepared (HTTP ${response.status}).`);
  const { url } = (await response.json()) as { url: string };
  window.open(new URL(url, window.location.href).href, "_blank");
}

/** Ouvre un document dans un nouvel onglet et lance l'impression (enregistrer en PDF). Faux si l'onglet a été bloqué. */
function openForPrint(html: string): boolean {
  const url = URL.createObjectURL(new Blob([html], { type: "text/html" }));
  const tab = window.open(url, "_blank");
  if (!tab) {
    URL.revokeObjectURL(url);
    return false;
  }
  tab.addEventListener("load", () => {
    tab.focus();
    tab.print();
  });
  // L'onglet garde son document : l'adresse peut être libérée une fois chargée.
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
  return true;
}

/** Ouvre un document d'étude ; l'erreur (onglet bloqué, serveur local) est levée avec un message lisible. */
export async function openDocument(html: string): Promise<void> {
  if (DESKTOP) return openInBrowser(html);
  if (!openForPrint(html)) throw new Error("The browser blocked the new tab: allow pop-ups for this site, then click again.");
}

export const PRINT_HINT = `${DESKTOP ? "Each document opens in your web browser" : "Each document opens in a new tab"} with the print dialog: choose "Save as PDF", A4, and untick "Headers and footers" (the documents print their own).`;
