import { test, expect, type Page, type Browser } from "@playwright/test";
import { randomUUID } from "node:crypto";

const adminName = process.env.CARDIOLAB_ADMIN_USERNAME;
const adminPassword = process.env.CARDIOLAB_ADMIN_PASSWORD;
const password = "Contrasenya-ficticia-de-permisos-2026!";
const csrfHeaders = async (page: Page) => ({
  Origin: new URL(page.url()).origin,
  "X-CSRF-Token": (await (await page.request.get("/api/me")).json()).csrf,
});

async function signIn(page: Page, username: string, password: string) {
  await page.goto("/");
  await page.getByLabel("Nom d’usuari", { exact: true }).fill(username);
  await page.getByLabel("Contrasenya", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Entra a CardioLab" }).click();
  await expect(page.getByRole("navigation", { name: "Navegació principal" })).toBeVisible();
}

async function signInSeparately(browser: Browser, username: string, baseURL: string) {
  const page = await browser.newPage({ baseURL });
  await signIn(page, username, password);
  return page;
}

async function addUser(page: Page, label: string, username: string, name?: string, assigned?: string) {
  await page.getByRole("button", { name: label, exact: true }).click();
  const dialog = page.getByRole("dialog", { name: label });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole("button", { name: "Desa els canvis" })).toHaveCount(0);
  await page.getByLabel("Nom d’usuari", { exact: true }).fill(username);
  await page.getByLabel("Contrasenya", { exact: true }).fill(password);
  if (name) {
    await page.getByLabel("Nom", { exact: true }).fill(name);
    await page.getByLabel("Cognoms", { exact: true }).fill("Fictici");
  }
  if (assigned) {
    await page.getByLabel("Cerca esportistes").fill(assigned);
    await page.getByRole("list", { name: "Suggeriments d’esportistes" }).getByRole("button", { name: new RegExp(assigned) }).click();
  }
  await dialog.getByRole("button", { name: "Crea el compte" }).click();
  await expect(dialog).toHaveCount(0);
  await expect(page.getByRole("button", { name: `Edita ${username}` })).toBeVisible();
}

async function completeProfile(athlete: Page, kg: string, height = "175") {
  await expect(athlete.getByRole("heading", { name: "Completa el teu perfil" })).toBeVisible();
  await athlete.getByLabel("Alçada (cm)", { exact: true }).fill(height);
  await athlete.getByLabel("Pes inicial (kg)", { exact: true }).fill(kg);
  await athlete.getByRole("button", { name: "Desa i comença" }).click();
  await expect(athlete.getByRole("heading", { name: "Últim entrenament" })).toBeVisible();
}

async function finishAndRegister(athlete: Page, kg: string, objective: string) {
  await completeProfile(athlete, kg);
  const response = await athlete.request.post("/api/workouts", {
    headers: await csrfHeaders(athlete),
    multipart: {
      document: JSON.stringify({
        id: "mateixa-sessio",
        local_date: new Date().toISOString().slice(0, 10),
        plan: { objective },
        resultado: { metrics: { duration_s: { value: 1800, source: "user" } } },
      }),
      request_id: "mateixa-operacio",
      expected_revision: "0",
      files: { name: "adjunt-fictici.csv", mimeType: "text/csv", buffer: Buffer.from("a,b\n1,2\n") },
    },
  });
  expect(response.ok(), await response.text()).toBeTruthy();
}

test.beforeEach(() => {
  test.skip(!adminName || !adminPassword, "Calen les credencials d’un administrador fictici.");
});

test("tauler, primera entrada de dos esportistes i canvi i revocació de l’entrenador", async ({ page, browser, baseURL }) => {
  const tag = randomUUID().slice(0, 7);
  const a = `a-${tag}`, b = `b-${tag}`, coach = `coach-${tag}`;
  await signIn(page, adminName!, adminPassword!);
  await expect(page.getByRole("navigation").getByRole("link")).toHaveText(["Usuaris"]);
  await expect(page.getByRole("heading", { name: "Esportistes", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Entrenadors", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Convidat", exact: true })).toBeVisible();
  const addAthlete = page.getByRole("button", { name: "Afegir esportista" });
  await addAthlete.click();
  const draft = page.getByRole("dialog", { name: "Afegir esportista" });
  await draft.getByRole("button", { name: "Crea el compte" }).click();
  await expect(draft.getByRole("alert")).toBeVisible();
  await draft.getByLabel("Nom d’usuari").fill("alta-cancel·lada");
  await page.keyboard.press("Escape");
  await expect(draft).toHaveCount(0);
  await addUser(page, "Afegir esportista", a, "Anna");
  await addAthlete.click();
  await draft.getByLabel("Nom", { exact: true }).fill("Bernat");
  await draft.getByLabel("Cognoms", { exact: true }).fill("Fictici");
  await draft.getByLabel("Nom d’usuari", { exact: true }).fill(a);
  await draft.getByLabel("Contrasenya", { exact: true }).fill(password);
  await draft.getByRole("button", { name: "Crea el compte" }).click();
  await expect(draft.getByRole("alert")).toContainText("Aquest nom d’usuari ja existeix.");
  await expect(draft.getByLabel("Nom", { exact: true })).toHaveValue("Bernat");
  await expect(draft.getByLabel("Cognoms", { exact: true })).toHaveValue("Fictici");
  await expect(draft.getByLabel("Nom d’usuari", { exact: true })).toHaveValue(a);
  await expect(draft.getByLabel("Contrasenya", { exact: true })).toHaveValue(password);
  await draft.getByLabel("Nom d’usuari", { exact: true }).fill(b);
  await draft.getByRole("button", { name: "Crea el compte" }).click();
  await expect(draft).toHaveCount(0);
  await expect(page.getByRole("button", { name: `Edita ${b}` })).toBeVisible();
  await expect(page.locator('section[aria-label="Esportistes"] thead th')).toHaveCount(4);
  await page.getByRole("button", { name: `Edita ${b}` }).click();
  await page.getByLabel("Nom", { exact: true }).fill("Bernat");
  await page.getByLabel("Cognoms", { exact: true }).fill("de Prova");
  await page.getByRole("button", { name: "Desa els canvis" }).click();
  await expect(page.getByRole("row").filter({
    has: page.getByRole("button", { name: `Edita ${b}`, exact: true }),
  })).toContainText("Bernat de Prova");
  await addUser(page, "Afegir esportista", `recent-u-${tag}`, "Primer recent");
  await addUser(page, "Afegir esportista", `recent-dos-${tag}`, "Segon recent");
  await addUser(page, "Afegir entrenador", coach, "Cesc", a);

  const athleteA = await signInSeparately(browser, a, baseURL!);
  const athleteB = await signInSeparately(browser, b, baseURL!);
  await finishAndRegister(athleteA, "74", "Sessió exclusiva de l’Anna");
  await finishAndRegister(athleteB, "82", "Sessió exclusiva d’en Bernat");
  const aId = (await (await athleteA.request.get("/api/me")).json()).id;
  const bId = (await (await athleteB.request.get("/api/me")).json()).id;
  const aFile = (await (await athleteA.request.get("/api/workouts/mateixa-sessio")).json()).attachments[0].id;

  await page.getByRole("button", { name: `Edita ${b}` }).click();
  await page.getByLabel("Nom d’usuari", { exact: true }).fill(a);
  await page.getByLabel("Contrasenya nova (opcional)").fill(password);
  await page.getByRole("button", { name: "Desa els canvis" }).click();
  await expect(page.getByRole("alert")).toContainText("Aquest nom d’usuari ja existeix.");
  await expect(page.getByLabel("Contrasenya nova (opcional)")).toHaveAttribute("type", "password");
  await page.getByRole("button", { name: "Cancel·la l’edició" }).click();
  await page.getByRole("button", { name: `Edita ${b}` }).click();
  await expect(page.getByLabel("Nom d’usuari", { exact: true })).toHaveValue(b);
  await expect(page.getByLabel("Contrasenya nova (opcional)")).toHaveValue("");
  await page.getByRole("button", { name: "Cancel·la l’edició" }).click();

  const view = await signInSeparately(browser, coach, baseURL!);
  const active = view.getByLabel("Entrenant a");
  await expect(view.getByText("Cesc Fictici", { exact: true })).toBeVisible();
  await expect(active.locator("option")).toHaveCount(1);
  await expect(view.getByText("Sessió exclusiva de l’Anna", { exact: true }).first()).toBeVisible();
  await expect(view.getByRole("link", { name: "Registra una sessió" })).toHaveCount(0);
  expect((await view.request.get(`/api/sport-profile?athlete_id=${bId}`)).status()).toBe(404);

  await page.getByRole("button", { name: `Edita ${coach}` }).click();
  await expect(page.getByRole("list", { name: "Suggeriments d’esportistes" }).getByRole("button")).toHaveText([
    `Segon recent Fictici (recent-dos-${tag})`,
    `Primer recent Fictici (recent-u-${tag})`,
    `Bernat de Prova (${b})`,
  ]);
  await page.getByLabel("Cerca esportistes").fill(b);
  await page.getByRole("list", { name: "Suggeriments d’esportistes" }).getByRole("button", { name: new RegExp(b) }).click();
  await expect(page.getByRole("heading", { name: "Usuaris entrenats" })).toBeVisible();
  await expect(page.getByRole("list", { name: "Usuaris entrenats" })).toContainText(b);
  await expect(page.getByRole("list", { name: "Suggeriments d’esportistes" })).not.toContainText(b);
  await page.getByRole("button", { name: "Desa els canvis" }).click();
  await expect(page.getByRole("row").filter({ hasText: coach })).toContainText(b);
  await view.evaluate(() => window.dispatchEvent(new Event("focus")));
  await expect(active.locator("option")).toHaveCount(2);
  await view.getByRole("link", { name: "Estadístiques" }).click();
  await expect(view).toHaveURL(/#\/stats$/);
  await expect(view.getByText(/74 kg/).first()).toBeVisible();
  await active.selectOption(String(bId));
  await expect(view).toHaveURL(/#\/stats$/);
  await expect(view.getByText(/82 kg/).first()).toBeVisible();
  await expect(view.getByText(/74 kg/)).toHaveCount(0);
  await view.goto(`/#/workouts/mateixa-sessio?athlete_id=${aId}`);
  await expect(view.getByText("Sessió exclusiva de l’Anna", { exact: true }).first()).toBeVisible();
  await expect(view.getByRole("link", { name: "Edita" })).toHaveCount(0);
  await active.selectOption(String(bId));
  await expect(view).toHaveURL(/#\/workouts$/);
  await expect(view.getByText("Sessió exclusiva d’en Bernat", { exact: true })).toBeVisible();

  await view.goto(`/#/workouts/mateixa-sessio?athlete_id=${aId}`);
  await expect(view.getByText("Sessió exclusiva de l’Anna", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: `Edita ${coach}` }).click();
  await page.getByRole("button", { name: new RegExp(`^Retira .*${a}`) }).click();
  await page.getByRole("button", { name: "Desa els canvis" }).click();
  await expect(page.getByRole("button", { name: `Edita ${coach}` })).toBeVisible();
  for (const resource of ["/api/export", `/api/attachments/${aFile}`, "/api/workouts/mateixa-sessio"]) {
    expect((await view.request.get(`${resource}?athlete_id=${aId}`)).status()).toBe(404);
  }
  await view.evaluate(() => window.dispatchEvent(new Event("focus")));
  await expect(active.locator("option")).toHaveCount(1);
  await expect(view.getByRole("heading", { name: "Aquest entrenament no està disponible" })).toBeVisible();
  await expect(view.getByText("Sessió exclusiva de l’Anna")).toHaveCount(0);
  await view.close();
  await athleteA.close();
  await athleteB.close();
});

test("perfil esportiu de l’entrenador, canvi de dades i revocació", async ({ page, browser, baseURL }) => {
  const tag = randomUUID().slice(0, 7);
  const a = `perfil-a-${tag}`, b = `perfil-b-${tag}`, coach = `perfil-coach-${tag}`;
  await signIn(page, adminName!, adminPassword!);
  await addUser(page, "Afegir esportista", a, "Abril");
  await addUser(page, "Afegir esportista", b, "Biel");
  await addUser(page, "Afegir entrenador", coach, "Clara", a);
  await page.getByRole("button", { name: `Edita ${coach}` }).click();
  await page.getByLabel("Cerca esportistes").fill(b);
  await page.getByRole("list", { name: "Suggeriments d’esportistes" }).getByRole("button", { name: new RegExp(b) }).click();
  await page.getByRole("button", { name: "Desa els canvis" }).click();
  await expect(page.getByRole("row").filter({ hasText: coach })).toContainText(b);

  const athleteA = await signInSeparately(browser, a, baseURL!);
  const athleteB = await signInSeparately(browser, b, baseURL!);
  await completeProfile(athleteA, "61", "164");
  await completeProfile(athleteB, "78", "182");
  const bId = (await (await athleteB.request.get("/api/me")).json()).id;
  const earlierWeight = await athleteB.request.post("/api/weights", {
    headers: await csrfHeaders(athleteB),
    data: { id: "pes-anterior-fictici", date: "2026-10-15", kg: 80 },
  });
  expect(earlierWeight.ok(), await earlierWeight.text()).toBeTruthy();

  const view = await signInSeparately(browser, coach, baseURL!);
  await view.setViewportSize({ width: 390, height: 844 });
  const active = view.getByLabel("Entrenant a");
  const main = view.getByRole("main");
  const profileLink = view.getByRole("link", { name: "Perfil esportiu", exact: true });
  await profileLink.click();
  await expect(profileLink).toHaveAttribute("aria-current", "page");
  await expect(main.getByRole("heading", { name: "Perfil esportiu" })).toBeVisible();
  await expect(main.getByText("Abril Fictici", { exact: true })).toBeVisible();
  await expect(main.getByText("164 cm", { exact: true })).toBeVisible();
  await expect(main.getByText("61 kg", { exact: true })).toBeVisible();
  await expect(main.getByText(/· 61 kg$/)).toBeVisible();

  await active.selectOption(String(bId));
  await expect(view).toHaveURL(/#\/profile$/);
  await expect(main.getByText("Biel Fictici", { exact: true })).toBeVisible();
  await expect(main.getByText("182 cm", { exact: true })).toBeVisible();
  await expect(main.getByText("78 kg", { exact: true })).toBeVisible();
  await expect(main.getByText(/· 78 kg$/)).toBeVisible();
  await expect(main.getByText(/· 80 kg$/)).toBeVisible();
  await expect(main.getByText(/61 kg/)).toHaveCount(0);
  await expect(main.getByRole("button", { name: /Desa les dades|Registra el pes|Corregeix|Suprimeix/ })).toHaveCount(0);
  await expect(view.getByRole("link", { name: "Dades d’usuari" })).toHaveCount(0);
  expect(await view.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);

  await page.getByRole("button", { name: `Edita ${coach}` }).click();
  await page.getByRole("button", { name: new RegExp(`^Retira .*${b}`) }).click();
  await page.getByRole("button", { name: "Desa els canvis" }).click();
  await expect(page.getByRole("button", { name: `Edita ${coach}` })).toBeVisible();
  for (const resource of ["/api/sport-profile", "/api/weights"]) {
    expect((await view.request.get(`${resource}?athlete_id=${bId}`)).status()).toBe(404);
  }
  await view.evaluate(() => window.dispatchEvent(new Event("focus")));
  await expect(active.locator("option")).toHaveCount(1);
  await expect(main.getByText("Abril Fictici", { exact: true })).toBeVisible();
  await expect(main.getByText(/Biel Fictici|78 kg|80 kg|182 cm/)).toHaveCount(0);
  await expect(main.getByText(/· 61 kg$/)).toBeVisible();
  await view.close();
  await athleteA.close();
  await athleteB.close();
});

test("convidat amb mostra de només lectura, baixa i recreació", async ({ page, browser, baseURL }) => {
  const tag = randomUUID().slice(0, 7);
  const guest = `visitant-${tag}`, nextGuest = `nova-visita-${tag}`;
  await signIn(page, adminName!, adminPassword!);
  const add = page.getByRole("button", { name: "Afegir convidat" });
  await expect(add).toBeEnabled();
  await addUser(page, "Afegir convidat", guest);
  await expect(add).toBeDisabled();
  await expect(page.getByLabel("Rol del convidat")).toBeDisabled();
  await page.getByRole("button", { name: `Edita ${guest}` }).click();
  await page.getByLabel("Nom", { exact: true }).fill("Visita");
  await page.getByLabel("Cognoms", { exact: true }).fill("Fictícia");
  await page.getByRole("button", { name: "Desa els canvis" }).click();
  await expect(page.getByText("Visita Fictícia", { exact: true })).toBeVisible();
  const view = await signInSeparately(browser, guest, baseURL!);
  await expect(view.getByText("Mostra amb dades fictícies · Només lectura")).toBeVisible();
  await expect(view.getByRole("heading", { name: "Completa el teu perfil" })).toHaveCount(0);
  await expect(view.getByRole("link", { name: "Registra una sessió" })).toHaveCount(0);
  await view.goto("/#/workouts/mostra-3/edit");
  await expect(view.getByRole("heading", { name: "Accés de només lectura" })).toBeVisible();
  await view.goto("/#/workouts/mostra-3");
  await expect(view.getByRole("heading", { name: "Dades generals" })).toBeVisible();
  await expect(view.getByRole("link", { name: "Edita" })).toHaveCount(0);
  await view.setViewportSize({width:360,height:800});
  await view.goto("/#/workouts/garmin-80001");
  for (const name of ["Resum","Cor i respiració","Ritme i moviment","Potència i dinàmica de cursa","Totes les dades de Garmin"]) {
    await view.getByRole("button",{name,exact:true}).click();
    if(name==="Ritme i moviment"){
      await expect(view.getByText("Distància inicial")).toBeVisible();
      await expect(view.getByText("Distància final",{exact:true})).toBeVisible();
    }
    await view.getByText("Accions",{exact:true}).click();
    await expect(view.getByRole("link",{name:"FIT original"})).toBeVisible();
    await expect(view.getByText("Gestió de l’entrenament")).toHaveCount(0);
    expect(await view.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
    await view.getByText("Accions",{exact:true}).click();
  }
  await view.goto("/#/workouts/garmin-80002");
  await expect(view.getByRole("heading",{name:"Força de mostra"})).toBeVisible();
  await view.goto("/#/stats");
  await expect(view.getByRole("heading",{name:/Força · 2 sessions/})).toBeVisible();
  expect(await view.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
  const original = await (await view.request.get("/api/export")).json();
  const file = await (await view.request.get("/api/attachments/adjunt-de-mostra")).body();

  async function deleteGuest(username: string) {
    await page.getByRole("button", { name: `Elimina ${username}` }).click();
    const dialog = page.getByRole("alertdialog", { name: `Vols eliminar el compte ${username}?` });
    await expect(dialog).toContainText("es conservarà la mostra");
    await dialog.getByRole("button", { name: "Elimina el compte" }).click();
    await expect(add).toBeEnabled();
  }
  await deleteGuest(guest);
  expect((await view.request.get("/api/me")).status()).toBe(401);
  await addUser(page, "Afegir convidat", nextGuest);
  await signIn(view, nextGuest, password);
  expect(await (await view.request.get("/api/export")).json()).toEqual(original);
  expect(await (await view.request.get("/api/attachments/adjunt-de-mostra")).body()).toEqual(file);
  await view.close();
  await deleteGuest(nextGuest);
});
