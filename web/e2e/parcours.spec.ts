// Parcours complet : inscription, projet, diagnostic jusqu'au résultat,
// invitation d'un lecteur qui voit le run mais ne peut pas en lancer.
// Si SCREENSHOT_DIR est défini, des captures des écrans y sont enregistrées.
import { expect, test, type Page } from "@playwright/test";

const PASSWORD = "motdepasse-solide";
const stamp = Date.now();
const owner = { name: "Ada", email: `ada-${stamp}@example.test` };
const viewer = { name: "Bob", email: `bob-${stamp}@example.test` };

async function shot(page: Page, name: string) {
  const dir = process.env.SCREENSHOT_DIR;
  if (dir) await page.screenshot({ path: `${dir}/${name}.png`, fullPage: true });
}

async function register(page: Page, person: { name: string; email: string }) {
  await page.getByLabel("Name").fill(person.name);
  await page.getByLabel("Email address").fill(person.email);
  await page.getByLabel(/^Password/).fill(PASSWORD);
  await page.getByLabel("Confirm password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create the account" }).click();
}

async function setNumber(page: Page, label: RegExp, value: number) {
  const field = page.getByLabel(label);
  await field.fill(String(value));
}

test("inscription, diagnostic, invitation d'un lecteur", async ({ page }) => {
  // 1. Inscription du propriétaire et création d'un projet.
  await page.goto("/register");
  await shot(page, "01-inscription");
  await register(page, owner);
  await expect(page.getByRole("heading", { name: "Projects", exact: true })).toBeVisible();
  await page.getByLabel("Name").fill("End-to-end project");
  await page.getByLabel("Description").fill("Playwright journey");
  await page.getByRole("button", { name: "Create the project" }).click();
  await expect(page.getByRole("heading", { name: "End-to-end project" })).toBeVisible();

  // 2. Diagnostic de petite taille, suivi jusqu'au résultat.
  await page.getByRole("link", { name: "Diagnostic", exact: true }).click();
  await expect(page.getByRole("option", { name: "HardwareEfficient" })).toBeAttached();
  await setNumber(page, /^Qubits/, 2);
  await setNumber(page, /^Layers/, 1);
  await setNumber(page, /^Samples/, 50);
  await page.getByRole("button", { name: "Diagnose" }).click();
  await expect(page.getByRole("heading", { name: "Fidelity histogram" })).toBeVisible({ timeout: 120_000 });
  await expect(page.getByText("Expressibility", { exact: true })).toBeVisible();
  await expect(page.getByText("Entanglement", { exact: true })).toBeVisible();
  await expect(page.getByText(/Inactive: \d+ of \d+/)).toBeVisible();
  await expect(page.locator(".recharts-bar-rectangle").first()).toBeVisible();
  await shot(page, "02-diagnostic");

  // Écrans sans calcul, pour la vérification visuelle.
  await page.getByRole("link", { name: "Ansatz", exact: true }).click();
  await expect(page.getByRole("img", { name: /HardwareEfficient: 4 qubits, 3 layers/ })).toBeVisible();
  await shot(page, "03-ansatz");
  await page.getByRole("link", { name: "Barren plateau" }).click();
  await page.getByLabel("Layer mode").selectOption("linear");
  await expect(page.getByText("In proportional mode, the number of layers equals the number of qubits.")).toBeVisible();
  await shot(page, "04-plateau-sterile-formulaire");

  // 3. Invitation d'un lecteur par lien (aucun e-mail envoyé).
  await page.getByRole("link", { name: "Team", exact: true }).click();
  const inviteForm = page.locator("form").filter({ has: page.getByRole("button", { name: "Create the invitation link" }) });
  await inviteForm.getByLabel("Email address").fill(viewer.email);
  await inviteForm.getByLabel(/^Role/).selectOption("viewer");
  await inviteForm.getByRole("button", { name: "Create the invitation link" }).click();
  const link = await page.getByLabel("Invitation link (valid for 7 days)").inputValue();
  expect(link).toContain("/invitations/");
  await shot(page, "05-equipe");
  await page.getByRole("button", { name: "Sign out" }).click();

  // 4. Le lecteur crée son compte depuis le lien, accepte, voit le run.
  await page.goto(new URL(link).pathname);
  await expect(page.getByText("End-to-end project")).toBeVisible();
  await page.getByRole("link", { name: "Create an account" }).click();
  await register(page, viewer);
  await page.getByRole("button", { name: "Accept the invitation" }).click();
  await expect(page.getByRole("heading", { name: "End-to-end project" })).toBeVisible();
  await expect(page.getByText("Your role: Viewer")).toBeVisible();
  await page.getByRole("tab", { name: "Runs" }).click();
  await expect(page.getByRole("cell", { name: "Diagnostic" })).toBeVisible();
  await expect(page.getByText("Done")).toBeVisible();

  // 5. Il ne peut pas lancer de run : bouton désactivé, avec la raison.
  await page.getByRole("link", { name: "Diagnostic", exact: true }).click();
  const launch = page.getByRole("button", { name: "Diagnose" });
  await expect(launch).toBeDisabled();
  await expect(launch).toHaveAccessibleDescription('Reserved for the "Editor" role or higher.');
  await shot(page, "06-diagnostic-lecteur");

  // Rendu à 390 px de large.
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("link", { name: "Team", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Team", exact: true })).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
  await shot(page, "07-equipe-390px");
});
