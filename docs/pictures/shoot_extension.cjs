/**
 * Take the pictures of the extension for the guide, in one language, with invented data.
 *
 *     node docs/pictures/shoot_extension.cjs fr <folder>
 *
 * The real pages of the extension are shown with a stand-in for the browser. The job post is
 * read by the real content/extract.js. Writes the PNG files and targets-extension.json.
 */

const { chromium } = require("playwright");
const http = require("http");
const fs = require("fs");
const path = require("path");

const [language, out] = process.argv.slice(2);
const root = path.resolve(__dirname, "../../extension");
const types = { ".js": "text/javascript", ".css": "text/css", ".html": "text/html", ".json": "application/json" };
const messages = JSON.parse(fs.readFileSync(`${root}/_locales/${language}/messages.json`, "utf8"));
const version = JSON.parse(fs.readFileSync(`${root}/manifest.json`, "utf8")).version;

/** Title and employer of the post, other titles and employers, and the description. */
const DEMO = {
  fr: ["Bibliothécaire 80 %", "Bibliothèque Exemple", ["Archiviste", "Archives Modèle"],
    ["Responsable des collections", "Musée Exemple"], ["Collaborateur administratif", "Commune de Modèle"],
    ["Vos tâches", "Conseiller le public", "Classer et décrire les fonds"],
    ["Votre profil", "Formation en information documentaire", "Bonnes connaissances de l'allemand"]],
  de: ["Bibliothekar 80 %", "Bibliothek Muster", ["Archivar", "Archiv Beispiel"],
    ["Leitung Sammlungen", "Museum Muster"], ["Sachbearbeitung Administration", "Gemeinde Beispiel"],
    ["Ihre Aufgaben", "Beratung des Publikums", "Bestände ordnen und beschreiben"],
    ["Ihr Profil", "Ausbildung in Information und Dokumentation", "Gute Französischkenntnisse"]],
  it: ["Bibliotecario 80 %", "Biblioteca Esempio", ["Archivista", "Archivio Modello"],
    ["Responsabile delle collezioni", "Museo Esempio"], ["Collaboratore amministrativo", "Comune di Modello"],
    ["I suoi compiti", "Consigliare il pubblico", "Ordinare e descrivere i fondi"],
    ["Il suo profilo", "Formazione in documentazione", "Buone conoscenze del tedesco"]],
  en: ["Librarian 80 %", "Example Library", ["Archivist", "Sample Archives"],
    ["Head of collections", "Example Museum"], ["Administrative assistant", "Town of Sample"],
    ["Your tasks", "Advise the public", "Sort and describe the records"],
    ["Your profile", "Degree in information studies", "Good knowledge of German"]],
};
const [title, company, ...rest] = DEMO[language];
const others = rest.slice(0, 3);
const parts = rest.slice(3);
const description = parts.map(([h, ...lines]) => [h, ...lines.map((l) => `• ${l}`)].join("\n")).join("\n\n");

/** The post: the employer is only in its name, so the extension asks to check it. */
const post = `<!doctype html><html lang="${language}"><head><title>${title} – ${company}</title>
<script type="application/ld+json">${JSON.stringify({
    "@context": "https://schema.org", "@type": "JobPosting", title,
    jobLocation: { "@type": "Place", address: { postalCode: "3000", addressLocality: "Bern", addressCountry: "CH" } },
    description: parts.map(([h, ...lines]) => `<h2>${h}</h2><ul>${lines.map((l) => `<li>${l}</li>`).join("")}</ul>`).join(""),
  })}</script></head><body><h1>${title}</h1><div class="company">${company}</div></body></html>`;
const poor = '<!doctype html><html lang="en"><head><title>Join us</title></head><body><div>We are looking for a '
  + '<b>Laboratory technician</b> in our team.</div><h1>Join us</h1><h2>Example Laboratories Ltd</h2></body></html>';

const targets = {};

/** Runs in the page: what the browser and the background script would answer. */
function standIn({ messages, version, look, pages, records, linked, draft, tab, prepared }) {
  const settings = { mode: "app", autoCsv: true, palette: "simple", theme: "light", ...look };
  const answers = {
    "settings:get": () => settings, "settings:set": (m) => Object.assign(settings, m.values),
    hello: () => (linked ? { linked, backend: "SQLite", error: "" } : { linked, error: "not found" }),
    flush: () => ({ left: 0, error: "" }), list: () => ({ records }), "draft:list": () => [],
    "draft:get": () => draft, load: () => ({ record: null }), "learn:get": () => ({}), similar: () => null,
    jobroom: () => ({ prepared, records: [], done: { u0: "2026-12-28" }, error: "" }), chat: () => null,
  };
  window.browser = window.chrome = {
    i18n: {
      getUILanguage: () => messages.language ?? "en",
      getMessage: (key, values = []) => Object.entries(messages[key]?.placeholders ?? {}).reduce(
        (text, [name, p]) => text.replace(new RegExp(`\\$${name}\\$`, "ig"), [values].flat()[p.content.slice(1) - 1] ?? ""),
        messages[key]?.message ?? ""),
    },
    runtime: { sendMessage: async (m) => ({ value: (await answers[m.type]?.(m)) ?? null }),
      getPlatformInfo: async () => ({ os: "win", arch: "x86-64" }), getManifest: () => ({ version }),
      openOptionsPage() {}, onMessage: { addListener() {} } },
    tabs: { query: async () => [{ id: 1, url: tab }], create() {} },
    scripting: { executeScript: async () => pages },
  };
}

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const server = http.createServer((ask, answer) => {
    const file = path.join(root, new URL(ask.url, "http://x").pathname);
    if (!fs.existsSync(file)) { answer.writeHead(404); return answer.end(); }
    answer.writeHead(200, { "content-type": types[path.extname(file)] ?? "application/octet-stream" });
    return answer.end(fs.readFileSync(file));
  }).listen(0);
  const base = `http://localhost:${server.address().port}`;
  const browser = await chromium.launch({ env: { ...process.env, LANGUAGE: language, LANG: `${language}_CH.UTF-8` }, args: [`--lang=${language}`] });

  const read = async (html) => {
    const page = await browser.newPage();
    await page.route("https://jobs.example.org/**", (r) => r.fulfill({ contentType: "text/html; charset=utf-8", body: html }));
    await page.goto("https://jobs.example.org/post/1");
    const result = await page.evaluate(fs.readFileSync(`${root}/content/extract.js`, "utf8"));
    await page.close();
    return [{ frameId: 0, result }];
  };

  const states = ["applied", "interview", "rejected"];
  const records = others.map(([t, c], i) => ({ uid: `u${i}`, status: states[i], title: t, company: c,
    location: "Bern", date_applied: `2026-12-${String(8 + 5 * i).padStart(2, "0")}`,
    date_interview: i === 1 ? "2027-01-08" : "", date_rejected: i === 2 ? "2026-12-22" : "", description, notes: "" }));

  /** Open a page of the extension, let *act* work in it, and take it. */
  const take = async (name, file, options, size, act = async () => ({})) => {
    const context = await browser.newContext({ viewport: size, deviceScaleFactor: 2, colorScheme: "light", locale: language });
    await context.addInitScript(standIn, { messages, version, records, linked: true, pages: [], tab: "about:blank", ...options });
    const page = await context.newPage();
    page.on("pageerror", (e) => { throw e; });
    await page.goto(`${base}/ui/${file}`);
    await page.waitForTimeout(500);
    const at = await act(page);
    await page.waitForTimeout(150);
    const boxes = {};
    for (const [key, locator] of Object.entries(at)) {
      const b = await locator.first().boundingBox();
      boxes[key] = [b.x, b.y, b.width, b.height].map((v) => Math.round(v * 2));
    }
    await page.screenshot({ path: `${out}/${name}.png` });
    targets[name] = { title: file === "options.html" ? "JobMarmot" : "", at: boxes };
    await context.close();
  };

  const popup = { width: 440, height: 600 };
  const tab = "https://jobs.example.org/post/1";
  const seen = await read(post);
  await take("popup", "editor.html", { pages: seen, tab }, popup, async (page) => ({
    title: page.locator("[name=title]"),
    check: page.locator('[data-field="company"] .check, [data-field="company"]'),
    today: page.locator('[data-field="date_applied"] .link'),
    status: page.locator("[name=status]"),
    list: page.locator("#show-list"), options: page.locator("#open-options"), save: page.locator("#save"),
  }));
  await take("applications", "editor.html", {}, popup, async (page) => ({
    filter: page.locator("#filters button").nth(1), search: page.locator("#search"),
    new: page.locator("#new"), record: page.locator("#records button"),
  }));
  await take("jobroom", "editor.html", { tab: "https://www.job-room.ch/work-efforts",
    prepared: { month: "2026-12", entries: records } }, { width: 440, height: 440 }, async (page) => ({
    tab: page.locator("#show-jobroom"), month: page.locator("#jr-month"),
    next: page.locator("#jr-entries button"), done: page.locator("#jr-entries button").last() }));
  await take("setup", "options.html", { linked: false }, { width: 760, height: 1000 }, async (page) => ({
    download: page.locator("#download") }));
  await take("options", "options.html", { look: { theme: "system" } }, { width: 760, height: 900 }, async (page) => ({
    where: page.locator('label[for="mode-app"]'), linked: page.locator("#state"), test: page.locator("#test"),
    theme: page.locator("#theme"), colours: page.locator("#palettes") }));
  if (language === "en") {
    await take("review", "editor.html", { pages: await read(poor), tab }, popup);
    const values = { title, company, location: "Bern", status: "applied", date_applied: "2026-12-19", description, notes: "" };
    await take("draft", "editor.html", { pages: seen, tab,
      draft: { values, toCheck: [], options: {}, stored: false, updated: Date.UTC(2026, 11, 19, 14, 5) } }, popup);
  }
  fs.writeFileSync(`${out}/targets-extension.json`, JSON.stringify(targets, null, 1));
  await browser.close();
  server.close();
})().catch((e) => { console.error(e); process.exit(1); });
