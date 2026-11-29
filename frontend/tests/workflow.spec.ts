import { test, expect } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
const password = process.env.SYNTHETIC_PASSWORD || "ProvaFicticia-2026!";
const root = process.env.CARDIOLAB_REPO || path.resolve("..");
async function login(page: any) {
  await page.goto("/");
  await page.getByLabel("Nom d’usuari", { exact: true }).fill("prova");
  await page.getByLabel("Contrasenya", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Entra a CardioLab" }).click();
  await expect(
    page.getByRole("navigation", { name: "Navegació principal" }),
  ).toBeVisible();
}
test("flux complet: perfil, imports, historial, correccions, pes i exportacions", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.setViewportSize({ width: 1440, height: 1000 });
  await login(page);
  if (
    await page
      .getByRole("heading", { name: "Completa el teu perfil" })
      .isVisible({ timeout: 5000 })
      .catch(() => false)
  ) {
    await page.getByLabel("Alçada (cm)", { exact: true }).fill("175");
    await page.getByLabel("Pes inicial (kg)", { exact: true }).fill("74");
    await page.getByRole("button", { name: "Desa i comença" }).click();
  }
  await expect(
    page.getByRole("heading", { name: "Hola, Usuari." }),
  ).toBeVisible();
  await page
    .getByRole("link", { name: "Registra una sessió", exact: true })
    .first()
    .click();
  await page
    .locator('input[type=file][accept=".json,application/json"]')
    .setInputFiles(path.join(root, "examples/sessio-completa.json"));
  await page.locator("input[type=file][multiple]").setInputFiles([
    {
      name: "captura-ficticia.png",
      mimeType: "image/png",
      buffer: Buffer.from(
        "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAALUlEQVR4nGMM2DKbgZaAiaamj1owasGoBaMWjFowasGoBaMWjFowasGoBVQEADWyAd+mVaBsAAAAAElFTkSuQmCC",
        "base64",
      ),
    },
    {
      name: "divisions-ficticies.csv",
      mimeType: "text/csv",
      buffer: Buffer.from("temps,distancia\n60,100"),
    },
  ]);
  await expect(page.locator(".file-list")).toContainText(
    "captura-ficticia.png",
  );
  await page.getByRole("button", { name: "Previsualitza la sessió" }).click();
  await expect(
    page.getByRole("heading", { name: /Confirma la/ }),
  ).toBeVisible();
  await expect(page.locator("main")).toContainText("captura-ficticia.png");
  await page.getByRole("button", { name: "Confirma i desa" }).click();
  await expect(
    page.getByRole("heading", { name: "Dades generals", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "FC durant la sessió" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "captura-ficticia.png" }).click();
  await expect(
    page.getByRole("dialog", { name: "Captura ampliada" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Tanca la captura" }).click();
  await page.getByRole("link", { name: "Edita", exact: true }).click();
  await page.getByLabel("Durada (s)", { exact: true }).fill("1900");
  await page.getByRole("button", { name: "Previsualitza la sessió" }).click();
  await expect(
    page.getByRole("heading", { name: "Canvis respecte de la sessió desada" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Confirma i desa" }).click();
  await expect(
    page.getByText("Fora de l’objectiu", { exact: true }).first(),
  ).toBeVisible();
  await page
    .getByRole("link", { name: "Entrenaments", exact: true })
    .first()
    .click();
  await page.getByRole("button", { name: "Calendari", exact: true }).click();
  await page.getByLabel("Mes", { exact: true }).fill("2026-11");
  await page
    .getByRole("button", { name: /24 de novembre del 2026: 1 sessions/ })
    .click();
  await expect(page.locator(".session-card")).toHaveCount(1);
  await page.getByText("Exporta el filtre actual", { exact: true }).click();
  const download = page.waitForEvent("download");
  await page
    .locator(".export-menu")
    .filter({ hasText: "Exporta el filtre actual" })
    .getByRole("link", { name: "JSON", exact: true })
    .click();
  const file = await download;
  expect(file.suggestedFilename()).toContain(".json");
  await page.goto("/#/register");
  await page
    .getByRole("button", { name: "Introdueix les dades manualment" })
    .click();
  await page.getByLabel("Data de l’entrenament").fill("2026-11-25");
  await page.getByLabel("Durada (s)", { exact: true }).fill("1200");
  await page.getByLabel("Distància (m)", { exact: true }).fill("1500");
  await page.getByRole("button", { name: "Previsualitza la sessió" }).click();
  await page.getByRole("button", { name: "Confirma i desa" }).click();
  await expect(
    page.getByRole("heading", { name: "Dades generals", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Suprimeix", exact: true }).click();
  await expect(page.getByRole("alertdialog")).toBeVisible();
  await page.getByRole("button", { name: "Cancel·la", exact: true }).click();
  await page.getByRole("button", { name: "Suprimeix", exact: true }).click();
  await page
    .getByRole("button", { name: "Suprimeix la sessió", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Entrenaments", exact: true }),
  ).toBeVisible();
  await page.goto("/#/register");
  await page
    .locator('input[type=file][accept=".json,application/json"]')
    .setInputFiles(path.join(root, "examples/sessio-parcial.json"));
  await page.getByRole("button", { name: "Previsualitza la sessió" }).click();
  await page.getByRole("button", { name: "Confirma i desa" }).click();
  await expect(
    page.getByRole("heading", { name: "Dades generals", exact: true }),
  ).toBeVisible();
  await page.goto("/#/");
  await page
    .getByRole("button", { name: "Registra el pes", exact: true })
    .click();
  await page.getByLabel("Pes (kg)", { exact: true }).fill("73.5");
  await page.getByRole("button", { name: "Desa el pes", exact: true }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await page.getByRole("link", { name: "Estadístiques", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Compara dues sessions" }),
  ).toBeVisible();
  await page
    .getByLabel("Primera sessió")
    .selectOption("ficticia-completa-20261124");
  await page
    .getByLabel("Segona sessió")
    .selectOption("ficticia-resum-20261120");
  await expect(page.getByText("Diferència (segona − primera)")).toBeVisible();
  await page.goto("/#/");
  await page.screenshot({ path: "/tmp/cardiolab-desktop.png", fullPage: true });
  await page.getByRole("button", { name: "Activa el tema fosc" }).click();
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.screenshot({ path: "/tmp/cardiolab-dark.png", fullPage: true });
  await page.getByRole("button", { name: "Activa el tema clar" }).click();
  expect(errors).toEqual([]);
});
test("mòbil, textos i protecció de dades", async ({ page, request }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.setViewportSize({ width: 390, height: 844 });
  await login(page);
  await expect(
    page.getByRole("heading", { name: "Hola, Usuari." }),
  ).toBeVisible();
  for (const route of [
    "/",
    "/workouts",
    "/stats",
    "/workouts/ficticia-completa-20261124",
    "/register",
    "/profile",
  ]) {
    await page.goto("/#" + route);
    await page.waitForTimeout(250);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth + 1,
      ),
      route,
    ).toBeTruthy();
    expect(await page.locator("body").innerText()).not.toMatch(
      /No data|Loading|Submit|Delete|Guardar|Iniciar sesión|Not Found|Internal Server Error/,
    );
  }
  await page.goto("/#/workouts/ficticia-completa-20261124");
  await expect(
    page.getByRole("heading", { name: "Dades generals", exact: true }),
  ).toBeVisible();
  await page.screenshot({ path: "/tmp/cardiolab-mobile.png", fullPage: true });
  expect((await request.get("/api/workouts")).status()).toBe(401);
  expect((await request.get("/api/export")).status()).toBe(401);
  expect(errors).toEqual([]);
});
