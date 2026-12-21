// Parcours v0.3 : problème de référence, ansatz personnalisé, entraînement,
// recommandation, rapport imprimable, puis vérification à 390 px de large.
// La configuration (playwright.config.ts) entraîne un modèle de prédiction réduit dans un
// MODELS_DIR temporaire avant de démarrer l'API.
import { expect, test, type Page } from "@playwright/test";

const PASSWORD = "motdepasse-solide";
const owner = { name: "Chloé", email: `chloe-${Date.now()}@example.test` };

async function shot(page: Page, name: string) {
  const dir = process.env.SCREENSHOT_DIR;
  if (dir) await page.screenshot({ path: `${dir}/${name}.png`, fullPage: true });
}

async function noHorizontalScroll(page: Page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(0);
}

test("problème, ansatz personnalisé, entraînement, recommandation et rapport", async ({ page }) => {
  // 1. Compte et projet.
  await page.goto("/register");
  await page.getByLabel("Name").fill(owner.name);
  await page.getByLabel("Email address").fill(owner.email);
  await page.getByLabel(/^Password/).fill(PASSWORD);
  await page.getByLabel("Confirm password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create the account" }).click();
  await expect(page.getByRole("heading", { name: "Projects", exact: true })).toBeVisible();
  await page.getByLabel("Name").fill("Recommendation project");
  await page.getByRole("button", { name: "Create the project" }).click();
  await expect(page.getByRole("heading", { name: "Recommendation project" })).toBeVisible();

  // 2. Problème depuis une distribution de référence (gaussienne, 3 qubits).
  await page.getByRole("link", { name: "Problems", exact: true }).click();
  await page.getByRole("tab", { name: "Reference shape" }).click();
  const reference = page.getByRole("form", { name: "Problem from a reference" });
  await expect(reference.getByRole("option", { name: /auss/i }).first()).toBeAttached();
  await reference.getByLabel("Name", { exact: true }).fill("Gauss 3");
  await reference.getByLabel("Distribution").selectOption("gaussian");
  await reference.getByLabel(/^Qubits/).fill("3");
  await reference.getByRole("button", { name: "Create the problem" }).click();
  await expect(page.getByRole("cell", { name: "Gauss 3" })).toBeVisible();

  // 3. Ansatz personnalisé par spec (valeurs par défaut du formulaire).
  await page.getByRole("link", { name: "My ansätze", exact: true }).click();
  const spec = page.getByRole("form", { name: "Ansatz from a spec" });
  await spec.getByLabel("Name", { exact: true }).fill("My ansatz");
  await spec.getByRole("button", { name: "Save the ansatz" }).click();
  await expect(page.getByRole("img", { name: /My ansatz/ })).toBeVisible();

  // 4. Entraînement court de l'ansatz personnalisé.
  await page.getByRole("link", { name: "Training", exact: true }).click();
  const training = page.getByRole("form", { name: "Training parameters" });
  await training.getByRole("combobox", { name: /^Problem/ }).selectOption({ label: "Gauss 3 (3 qubits)" });
  await training.getByRole("combobox", { name: /^Ansatz/ }).selectOption({ label: "My ansatz (custom)" });
  await training.getByLabel(/^Layers/).fill("1");
  await training.getByLabel(/^Iterations/).fill("20");
  await training.getByRole("button", { name: "Start training" }).click();
  await expect(page.getByRole("heading", { name: "Quantum vs classical" })).toBeVisible({ timeout: 120_000 });

  // 5. Classement des ansatz (outil avancé) : deux ansatz du catalogue et l'ansatz personnalisé, déjà entraîné.
  await page.getByRole("link", { name: "Ansatz ranking", exact: true }).click();
  const form = page.getByRole("form", { name: "Recommendation parameters" });
  await form.getByRole("combobox", { name: /^Problem/ }).selectOption({ label: "Gauss 3 (3 qubits)" });
  await form.getByLabel(/^Layers/).fill("1");
  await form.getByRole("checkbox", { name: "My ansatz (custom)" }).check();
  await form.getByRole("button", { name: "Rank" }).click();
  await expect(page.getByRole("heading", { name: "Verdict" })).toBeVisible({ timeout: 180_000 });
  await expect(page.getByText(/Quantum is justified|Quantum is not justified|Undetermined/).first()).toBeVisible();
  await expect(page.getByText(/Measured training \(run #\d+\)/)).toBeVisible();
  await expect(page.getByText("Classical baseline: Chow-Liu tree")).toBeVisible();
  await shot(page, "10-recommandation");

  // 6. Rapport imprimable : navigation masquée à l'impression.
  await page.getByRole("link", { name: "Open the printable report" }).click();
  await expect(page.getByRole("heading", { name: "Ansatz ranking report" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Export as JSON" })).toBeVisible();
  await page.emulateMedia({ media: "print" });
  await expect(page.getByRole("navigation", { name: "Main navigation" })).toBeHidden();
  await expect(page.getByRole("button", { name: "Print" })).toBeHidden();
  await shot(page, "11-rapport-impression");
  await page.emulateMedia({ media: "screen" });

  // 7. Largeur de téléphone : aucun défilement horizontal de la page.
  await page.setViewportSize({ width: 390, height: 844 });
  await noHorizontalScroll(page);
  await shot(page, "12-rapport-390");
  await page.getByRole("link", { name: "Back to the ansatz ranking" }).click();
  await expect(page.getByRole("heading", { name: "Verdict" })).toBeVisible();
  await noHorizontalScroll(page);
  await shot(page, "13-recommandation-390");
});
