// Export CSV côté client : UTF-8, virgule séparatrice, point décimal, noms de
// colonnes techniques, première ligne de commentaire « # » avec les paramètres.

import { refLabel } from "./reading";

export const CSV_LABEL = "Download as CSV";
export const APP_VERSION = "0.4.0";

function cell(value: unknown): string {
  if (value === null || value === undefined) return "";
  const text = typeof value === "number" ? String(value) : typeof value === "object" ? JSON.stringify(value) : String(value);
  return /[",\n\r]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

/** Paramètres d'un run pour la ligne de commentaire : l'ansatz (nom ou ansatz personnalisé complet) devient son libellé. */
export function csvParams(params: Record<string, unknown>): Record<string, unknown> {
  const ansatz = params.ansatz;
  if (ansatz === undefined) return params;
  return { ...params, ansatz: Array.isArray(ansatz) ? ansatz.map(refLabel).join(" + ") : refLabel(ansatz) };
}

function commentValue(value: unknown): string {
  const text = typeof value === "object" && value !== null ? JSON.stringify(value) : String(value);
  return text.replace(/[\r\n]+/g, " "); // le commentaire tient sur une ligne
}

export function toCsv(rows: Record<string, unknown>[], params: Record<string, unknown>): string {
  const comment = "# " + Object.entries({ ...params, version: APP_VERSION }).map(([key, value]) => `${key}=${commentValue(value)}`).join("; ");
  const columns = rows.length > 0 ? Object.keys(rows[0]) : [];
  const lines = [comment, columns.join(","), ...rows.map((row) => columns.map((column) => cell(row[column])).join(","))];
  return lines.join("\n") + "\n";
}

/**
 * Téléchargement d'un fichier produit dans la page. L'adresse « blob: » est libérée après une minute, pas tout de suite :
 * dans l'application de bureau, l'enregistrement attend la boîte « Enregistrer sous ».
 */
export function downloadFile(filename: string, content: string, type: string): void {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

export function downloadCsv(filename: string, content: string): void {
  downloadFile(filename, content, "text/csv;charset=utf-8");
}
