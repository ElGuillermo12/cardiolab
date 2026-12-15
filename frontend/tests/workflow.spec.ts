import { test, expect, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { randomUUID } from "node:crypto";
const password = process.env.SYNTHETIC_PASSWORD || "ProvaFicticia-2026!";
const root = process.env.CARDIOLAB_REPO || path.resolve("..");
async function login(page: Page) {
  await page.goto("/");
  await page.getByLabel("Nom d’usuari", { exact: true }).fill("prova");
  await page.getByLabel("Contrasenya", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Entra a CardioLab" }).click();
  await expect(
    page.getByRole("navigation", { name: "Navegació principal" }),
  ).toBeVisible();

  const response = await page.request.get("/api/me");
  expect(response.ok()).toBeTruthy();
  const me = await response.json();
  if (!me.initialized) {
    await expect(
      page.getByRole("heading", { name: "Completa el teu perfil" }),
    ).toBeVisible();
    const firstName = page.getByLabel("Nom", { exact: true });
    const lastName = page.getByLabel("Cognoms", { exact: true });
    if (!(await firstName.inputValue())) await firstName.fill("Usuari");
    if (!(await lastName.inputValue())) await lastName.fill("Fictici");
    await page.getByLabel("Alçada (cm)", { exact: true }).fill("175");
    await page.getByLabel("Pes inicial (kg)", { exact: true }).fill("74");
    await page.getByRole("button", { name: "Desa i comença" }).click();
    await expect(
      page.getByRole("heading", { name: "Últim entrenament" }),
    ).toBeVisible();
  }
  return me.csrf;
}

test("Garmin Connect des del perfil i entrada del registre", async ({ page }) => {
  test.skip(process.env.CARDIOLAB_TEST_GARMIN !== "yes", "Cal habilitar Garmin a la base de proves.");
  await login(page);
  await page.setViewportSize({ width: 390, height: 844 });
  const upload = page.getByRole("button", { name: "Puja fitxers", exact: true });
  const importGarmin = page.getByRole("button", { name: "Importa de Garmin Connect" });
  await page.goto("/#/register");
  await expect(importGarmin).toBeDisabled();
  await expect(page.getByText("Afegeix una clau a Dades d’usuari.")).toBeVisible();
  await expect(upload).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: "Introdueix les dades manualment" }).click();
  await expect(upload).toHaveAttribute("aria-pressed", "false");

  await page.goto("/#/profile");
  const section = page.getByRole("region", { name: "Garmin Connect" });
  const input = section.getByLabel("Clau API personal de Garmin");
  await expect(input).toHaveAttribute("type", "password");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.getByRole("button", { name: "Activa el tema fosc" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  const fakeKey = "clau-de-prova-de-garmin";
  await expect(section.getByRole("combobox", { name: "Validesa", exact: true })).toHaveValue("year");
  await input.fill(fakeKey);
  await section.getByRole("button", { name: "Desa la clau" }).click();
  await expect(section.getByText("Clau desada", { exact: true })).toBeVisible();
  await expect(section.getByText("Validesa: 1 any")).toBeVisible();
  await expect(section.getByText(/Caduca el/)).toBeVisible();
  await expect(input).toHaveCount(0);
  await page.reload();
  await expect(section.getByText("Clau desada", { exact: true })).toBeVisible();
  await expect(input).toHaveCount(0);
  for (const storage of ["localStorage", "sessionStorage"] as const) {
    expect(await page.evaluate((name) => JSON.stringify(window[name]), storage)).not.toContain(fakeKey);
  }
  await page.route("**/api/garmin/test", (route) => route.fulfill({
    status: 422, json: { detail: "Garmin ha rebutjat la clau. Comprova que sigui vigent." },
  }));
  await section.getByRole("button", { name: "Prova la connexió" }).click();
  await expect(section.getByRole("alert")).toContainText("Garmin ha rebutjat la clau");
  await page.unroute("**/api/garmin/test");
  const savedStatus = await (await page.request.get("/api/garmin")).json();
  await page.route("**/api/garmin/test", (route) => route.fulfill({
    json: { ...savedStatus, message: "Connexió amb Garmin Connect correcta.",
      last_checked_at: "2026-12-07T10:00:00Z" },
  }));
  await section.getByRole("button", { name: "Prova la connexió" }).click();
  await expect(section.getByRole("status")).toContainText("Connexió amb Garmin Connect correcta.");
  await expect(section.getByText(/Última comprovació correcta.*11:00/)).toBeVisible();
  await section.getByRole("button", { name: "Edita la caducitat" }).click();
  await section.getByLabel("Com vols indicar la caducitat?").selectOption("expiry");
  const in30Days = new Date();
  in30Days.setDate(in30Days.getDate() + 30);
  const expiry = new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Madrid" }).format(in30Days);
  await section.getByLabel("Data de caducitat", { exact: true }).fill(expiry);
  await section.getByRole("button", { name: "Desa la caducitat" }).click();
  await expect(section.getByText(/Queden 30 dies/)).toBeVisible();
  await section.getByRole("button", { name: "Edita la caducitat" }).click();
  await section.getByLabel("Data de caducitat", { exact: true }).fill("2025-01-01");
  await section.getByRole("button", { name: "Desa la caducitat" }).click();
  await expect(section.getByText("Clau caducada", { exact: true })).toBeVisible();

  await page.goto("/#/register");
  await expect(importGarmin).toBeDisabled();
  await expect(page.getByText(/La clau ha caducat/)).toBeVisible();
  await expect(upload).toHaveAttribute("aria-pressed", "true");
  let activityRequests = 0;
  await page.route("**/api/garmin/activities", (route) => {
    activityRequests++;
    if (activityRequests > 1) return route.fulfill({
      status: 503, json: { detail: "No s’han pogut consultar les activitats de Garmin Connect." },
    });
    return route.fulfill({ json: { activities: [
      { id: "1", category: "treadmill", name: "Entrenamiento en cinta", started_local: "2026-10-12T08:30:00", duration_s: 755.9, distance_m: 2300 },
      { id: "2", category: "strength", name: "Fuerza", started_local: "2026-10-12T09:00:00", duration_s: 4011.7 },
      ...Array.from({length:10},(_,i)=>({id:String(10+i),category:"strength",name:"Exemple "+i,started_local:null,duration_s:60})),
      { id: "3", category: "treadmill", name: "Entrenamiento en cinta · Prova personalitzada", started_local: "2026-10-11T08:00:00", duration_s: 1800 },
    ] } });
  });
  await page.route("**/api/garmin",route=>route.fulfill({json:savedStatus}));
  await page.reload();
  const activities = page.getByRole("dialog", { name: "Activitats de Garmin Connect" });
  await expect(activities.getByRole("heading", { name: "Entrenament en cinta", exact: true })).toBeVisible();
  await expect(activities.getByRole("heading", { name: "Entrenamiento en cinta · Prova personalitzada", exact: true })).toBeVisible();
  await expect(activities.getByText(/12 min 35 s/)).toBeVisible();
  await expect(activities.getByText(/08:30/)).toBeVisible();
  await expect(activities.getByText(/2,3 km/)).toBeVisible();
  await activities.getByRole("tab", { name: "Força" }).click();
  await expect(activities.getByRole("heading", { name: "Força", exact: true })).toBeVisible();
  await expect(activities.getByText(/1 h 6 min 51 s/)).toBeVisible();
  await expect(activities.getByText(/Distància/)).toHaveCount(0);
  await expect(activities.getByRole("listitem")).toHaveCount(10);
  await activities.getByRole("button",{name:"Carrega més activitats"}).click();
  await expect(activities.getByRole("listitem")).toHaveCount(11);
  expect(activityRequests).toBe(1);
  await activities.getByRole("button", { name: "Tanca" }).click();
  await importGarmin.click();
  await expect(activities.getByRole("alert")).toBeVisible();
  await expect(activities.getByText(/Cap activitat recent/)).toHaveCount(0);
  await activities.getByRole("tab", { name: "Força" }).click();
  expect(activityRequests).toBe(2);
  await activities.getByRole("button", { name: "Tanca" }).click();
  await page.unroute("**/api/garmin");
  await page.goto("/#/profile");
  const remove = section.getByRole("button", { name: "Elimina la clau", exact: true });
  await remove.click();
  const dialog = page.getByRole("dialog", { name: "Vols eliminar la clau de Garmin?" });
  await dialog.getByRole("button", { name: "Cancel·la" }).click();
  await expect(section.getByText("Clau caducada", { exact: true })).toBeVisible();
  await remove.click();
  await dialog.getByRole("button", { name: "Elimina la clau" }).click();
  await expect(input).toHaveValue("");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test("regressions de revisió, comparació, trams i exportació", async ({ page, context }) => {
  const csrf = await login(page);
  const prefix = `revisio-${randomUUID()}`;
  async function register(id: string, duration: number) {
    const response = await page.request.post("/api/workouts", {
      headers: { Origin: new URL(page.url()).origin, "X-CSRF-Token": csrf },
      multipart: {
        document: JSON.stringify({
          id,
          local_date: "2026-10-15",
          plan: {
            objective: id,
            segments: [{ id: "previst-1", activity: "walk" }, { id: "previst-sense-resultat" }],
          },
          resultado: {
            metrics: {
              duration_s: { value: duration, source: "user" },
              speed_avg_kmh: { value: 7.2, source: "user" },
            },
            segments: [
              { id: "vinculat-1", planned_id: "previst-1", activity: "walk", start_s: 0, end_s: 300, source: "user" },
              { id: "sense-pla-1", activity: "run", start_s: 300, end_s: 450, source: "user" },
            ],
          },
        }),
        request_id: randomUUID(),
        expected_revision: "0",
      },
    });
    expect(response.ok(), await response.text()).toBeTruthy();
  }
  const first = `${prefix}-a`;
  const second = `${prefix}-b`;
  await register(first, 1800);
  await register(second, 1500);

  const staleTab = await context.newPage();
  for (const tab of [page, staleTab]) {
    await tab.goto(`/#/workouts/${first}/edit`);
    await expect(tab.getByRole("textbox", { name: "Objectiu", exact: true })).toHaveValue(first);
  }
  await page.getByRole("textbox", { name: "Objectiu", exact: true }).fill("Objectiu de la primera pestanya");
  await page.getByRole("button", { name: "Previsualitza la sessió" }).click();
  await page.getByRole("button", { name: "Confirma i desa" }).click();
  await expect(page.getByRole("heading", { name: "Dades generals" })).toBeVisible();
  await expect(page.getByRole("row").filter({ hasText: "previst-1" })).toContainText("vinculat-1");
  await expect(page.getByRole("row").filter({ hasText: "previst-sense-resultat" })).toContainText("No registrat");
  await expect(page.getByRole("row").filter({ hasText: "sense-pla-1" })).toContainText("No registrat");

  await staleTab.getByRole("textbox", { name: "Observacions i incidències" }).fill("Canvi de la pestanya antiga");
  await staleTab.getByRole("button", { name: "Previsualitza la sessió" }).click();
  await expect(staleTab.getByRole("alert")).toContainText("Recarrega-la");
  await expect(staleTab.getByRole("button", { name: "Confirma i desa" })).toHaveCount(0);
  expect((await (await page.request.get(`/api/workouts/${first}`)).json()).document.plan.objective)
    .toBe("Objectiu de la primera pestanya");
  await staleTab.close();

  await page.goto("/#/stats");
  await page.getByLabel("Primera sessió").selectOption(first);
  await page.getByLabel("Segona sessió").selectOption(second);
  const durationRow = page.getByRole("row", { name: /^Durada 30 min 0 s 25 min 0 s/ });
  await expect(durationRow.getByRole("cell").last()).toHaveText("−5 min 0 s");
  const paceRow = page.getByRole("row", { name: /^Ritme mitjà / });
  await expect(paceRow.getByRole("cell", { name: "8 min 20 s/km · Càlcul", exact: true })).toHaveCount(2);

  await page.goto("/#/workouts");
  await page.getByLabel("Des de", { exact: true }).fill("2026-10-01");
  await page.getByLabel("Fins a", { exact: true }).fill("2026-10-31");
  await page.getByRole("button", { name: "Calendari", exact: true }).click();
  await page.getByLabel("Mes", { exact: true }).fill("2026-09");
  const unavailable = page.getByRole("button", { name: "Exporta el filtre actual", exact: true });
  await expect(unavailable).toBeDisabled();
  await expect(page.getByText(/les dates seleccionades no coincideixen/)).toBeVisible();
  const all = page.locator(".export-menu").filter({ hasText: "Exporta-ho tot" });
  await all.locator("summary").click();
  await expect(all.getByRole("link", { name: "JSON", exact: true })).toHaveAttribute("href", "/api/export?format=json");
  await all.locator("summary").click();

  const filtered = page.locator(".export-menu").filter({ hasText: "Exporta el filtre actual" });
  const jsonExport = filtered.getByRole("link", { name: "JSON", exact: true });
  await page.getByLabel("Mes", { exact: true }).fill("2026-10");
  await page.getByLabel("Modalitat").selectOption("treadmill");
  await filtered.locator("summary").click();
  await expect(jsonExport).toHaveAttribute("href", /modality=treadmill/);
  await expect(jsonExport).toHaveAttribute("href", /start=2026-10-01&end=2026-10-31.*format=json/);
  await page.getByRole("button", { name: /15 d’octubre.*sessions/ }).click();
  await expect(jsonExport).toHaveAttribute("href", /day=2026-10-15.*format=json/);
  await page.getByRole("button", { name: "Cronològic", exact: true }).click();
  await page.getByLabel("Des de", { exact: true }).fill("2026-11-01");
  await expect(unavailable).toBeDisabled();

  await page.route("**/api/statistics", (route) => route.fulfill({
    status: 503, json: { detail: "Error fictici" },
  }));
  await page.goto("/#/");
  await expect(page.getByRole("alert")).toContainText("No s’han pogut carregar les estadístiques.");
  await expect(page.locator(".session-card")).toBeVisible();
});

test("flux complet: perfil, imports, historial, correccions, pes i exportacions", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.setViewportSize({ width: 1440, height: 1000 });
  await login(page);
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
  await page.getByText("Accions", {exact:true}).click();
  await page.getByRole("link", { name: "Edita l’entrenament" }).click();
  await page.getByLabel("Durada (min)", { exact: true }).fill("31");
  await page.getByLabel("Durada (s)", { exact: true }).fill("40");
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
  await page.getByLabel("Modalitat").selectOption("strength");
  await expect(page.getByLabel("Distància (km)")).toHaveCount(0);
  await page.getByLabel("Modalitat").selectOption("treadmill");
  await page.getByLabel("Durada (min)", { exact: true }).fill("20");
  await page.getByLabel("Distància (km)", { exact: true }).fill("1.5");
  await page.getByText("Ritme i moviment",{exact:true}).click();
  await page.getByLabel("Ritme mitjà (min)",{exact:true}).fill("8");
  await page.getByLabel("Ritme mitjà (s)",{exact:true}).fill("0");
  await page.getByRole("button", { name: "Previsualitza la sessió" }).click();
  await page.getByRole("button", { name: "Confirma i desa" }).click();
  await expect(
    page.getByRole("heading", { name: "Dades generals", exact: true }),
  ).toBeVisible();
  await page.getByText("Accions", {exact:true}).click();
  await page.getByRole("button", { name: "Elimina l’entrenament" }).click();
  await expect(page.getByRole("alertdialog")).toBeVisible();
  await page.getByRole("button", { name: "Cancel·la", exact: true }).click();
  await page.getByText("Accions", {exact:true}).click();
  await page.getByRole("button", { name: "Elimina l’entrenament" }).click();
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

test("confirma, reprèn i consulta una importació de Garmin", async ({ page }) => {
  await login(page);
  const activity = {
    id: "4312", category: "treadmill", name: "Entrenamiento en cinta",
    started_local: "2026-10-04T10:00:00", duration_s: 25, distance_m: 32,
  };
  await page.route("**/api/garmin", (route) => route.fulfill({
    json: { available: true, configured: true },
  }));
  let imported = false;
  await page.route("**/api/garmin/activities", (route) => route.fulfill({
    json: { activities: imported ? [] : [activity] },
  }));
  let attempts = 0;
  await page.route("**/api/garmin/activities/4312/import", async (route) => {
    attempts++;
    expect(route.request().postDataJSON()).toEqual(attempts === 1 ? {} : { manual_distance: true });
    if (attempts === 1) return route.fulfill({ status: 502, json: { detail: "No s’ha pogut recuperar el FIT original." } });
    imported = true;
    return route.fulfill({ json: { id: "garmin-4312" } });
  });
  const workout = "**/api/workouts/garmin-4312";
  await page.route(workout, (route) => route.fulfill({ json: { garmin_import: true } }));
  const table = {
    id: "fit:20", title: "record · 20", source: "FIT", category: "samples", count: 21, page: 1,
    fields: { "135": { id: 135, unit: null } },
    rows: [{ "135": 0 }, { "135": null }, {}, ...Array.from({ length: 17 }, () => ({ "135": 1 }))],
  };
  await page.route(workout + "/garmin", (route) => route.fulfill({ json: {
    activity, manual_distance: true, sample_distance: 28.8, summary: {
      distance_m: { value: 32, source: "Detall JSON", field: "summaryDTO.distance", factor: 1, original: 32 },
    },
    tables: [table, {
      id: "fit:definitions", title: "definitions", source: "FIT", category: "technical",
      count: 2, page: 1, fields: { definition: { id: "definition", unit: null } },
      rows: [{ definition: "0" }, { definition: "1" }],
    }], zones: [], movement: {}, respiration: null,
    charts: [{ category: "heart", title: "Freqüència cardíaca", unit: "bpm",
      fields: ["heart_rate"], factor: 1, points: [[0, 110], [1, null], [2, 112], [3, 119], [4, 125], [5, 120]] }],
  } }));
  await page.route(workout + "/garmin/table?**", (route) => route.fulfill({
    json: { ...table, page: 2, rows: [{ "135": 21 }] },
  }));
  await page.goto("/#/register");
  const choice = page.getByRole("button", { name: /Entrenament en cinta/ });
  await choice.click();
  const confirmation = page.getByRole("dialog", { name: "Importa l’activitat de Garmin" });
  await confirmation.getByRole("button", { name: "Cancel·la" }).click();
  expect(attempts).toBe(0);
  await choice.click();
  await expect(confirmation.getByText("Calibratge desconegut.")).toBeVisible();
  const confirmDistance = confirmation.getByRole("checkbox", { name: /distància final/ });
  expect((await confirmDistance.boundingBox())!.height).toBeLessThanOrEqual(20);
  await confirmation.getByRole("button", { name: "Importa l’activitat" }).click();
  await expect(confirmation.getByRole("alert")).toContainText("FIT original");
  await confirmDistance.check();
  await confirmation.getByRole("button", { name: "Torna-ho a provar" }).click();
  await expect(page.getByRole("heading", { name: "Resum" })).toBeVisible();
  expect(attempts).toBe(2);
  await expect(page.getByText("Distància de la cinta introduïda manualment al rellotge")).toBeVisible();
  await page.getByRole("button", { name: "Cor i respiració", exact: true }).click();
  await expect(page.getByRole("img", { name: "Freqüència cardíaca" })).toBeVisible();
  await expect(page.getByText("No registrada", { exact: true })).toBeVisible();
  await expect(page.getByLabel("Punt (s)")).toHaveCount(0);
  const plot = page.getByRole("group", { name: "Consulta Freqüència cardíaca" });
  await plot.focus();
  await plot.press("ArrowRight");
  await plot.press("ArrowRight");
  await expect(plot.locator("output")).toContainText("Sense mostra");
  await plot.press("ArrowRight");
  await expect(plot.locator("output")).toContainText("112 bpm");
  await expect(page.getByText("summaryDTO.distance")).toHaveCount(0);
  await plot.scrollIntoViewIfNeeded();
  const rect = (await plot.boundingBox())!;
  await page.mouse.move(rect.x + 55, rect.y + 90);
  await page.mouse.down();
  await page.mouse.move(rect.x + rect.width * .7, rect.y + 90);
  await page.mouse.up();
  await page.getByRole("button", { name: "Tota la sessió" }).click();
  await page.getByRole("button", { name: "Totes les dades de Garmin" }).click();
  await page.getByText("Accions", {exact:true}).click();
  await expect(page.getByRole("link", { name: "FIT original" })).toHaveAttribute("href", /format=fit/);
  await expect(page.getByRole("link", { name: "JSON complet per a l’entrenador" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Totes les taules CSV (ZIP)" })).toHaveAttribute("href", /format=zip/);
  await page.getByText("Accions", {exact:true}).click();
  await page.getByLabel("Navegació per categories").selectOption("samples");
  await expect(page.getByRole("heading", { name: "Mostres temporals" })).toBeFocused();
  await expect(page.getByRole("cell", { name: "Buit", exact: true })).toBeVisible();
  await expect(page.getByRole("cell", { name: "Absent", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Següent" }).click();
  await expect(page.getByLabel("Pàgina de Mostres del rellotge")).toHaveValue("2");
  await expect(page.getByRole("cell", { name: "21", exact: true })).toBeVisible();
  await page.setViewportSize({ width: 360, height: 800 });
  await page.getByRole("button", { name: "Activa el tema fosc" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await expect(page.getByRole("link", { name: "CSV · Definicions dels missatges FIT" })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
  await page.goto("/#/register");
  await expect(page.getByText(/Cap activitat recent de cinta/)).toBeVisible();
});
