/**
 * Make the screenshots for the store of Edge, 1280 × 800, from the pictures of the extension.
 *
 *     node docs/pictures/store.cjs <folder>
 *
 * The folder holds the results of shoot_extension.cjs, one sub-folder for each language.
 * Writes packaging/edge/screenshots/<language>-<number>.png.
 */

const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const shots = process.argv[2];
const root = path.resolve(__dirname, "../..");
const out = `${root}/packaging/edge/screenshots`;
const data = (file, type) => `data:${type};base64,${fs.readFileSync(file).toString("base64")}`;

/** For each picture: a title and a sentence. */
const TEXTS = {
  fr: { popup: ["Une annonce, un clic", "Le formulaire est rempli depuis la page. Ce qui n'est pas sûr est marqué, et vous corrigez avant d'enregistrer."],
    applications: ["Toutes vos postulations", "Entretiens, réponses et engagements dans une seule liste."],
    jobroom: ["Le Job-Room rempli pour vous", "L'extension remplit le formulaire de job-room.ch. Vous vérifiez et enregistrez."] },
  de: { popup: ["Ein Inserat, ein Klick", "Das Formular wird aus der Seite ausgefüllt. Unsicheres ist markiert, und Sie korrigieren vor dem Speichern."],
    applications: ["Alle Ihre Bewerbungen", "Gespräche, Antworten und Anstellungen in einer einzigen Liste."],
    jobroom: ["Job-Room für Sie ausgefüllt", "Die Erweiterung füllt das Formular von job-room.ch aus. Sie prüfen und speichern."] },
  it: { popup: ["Un annuncio, un clic", "Il modulo è compilato dalla pagina. Ciò che non è sicuro è segnalato, e voi correggete prima di salvare."],
    applications: ["Tutte le vostre candidature", "Colloqui, risposte e assunzioni in un solo elenco."],
    jobroom: ["Job-Room compilato per voi", "L'estensione compila il modulo di job-room.ch. Voi verificate e salvate."] },
  en: { popup: ["One job post, one click", "The form is filled from the page. Whatever is not sure is marked, and you correct it before saving."],
    applications: ["All your applications", "Interviews, answers and contracts in a single list."],
    jobroom: ["Job-Room filled for you", "The extension fills the form of job-room.ch. You check and save it."] },
};

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const font = (weight) => data(`${root}/extension/fonts/Inter-${weight}.woff2`, "font/woff2");
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  for (const [language, texts] of Object.entries(TEXTS)) {
    for (const [i, [name, [title, text]]] of Object.entries(texts).entries()) {
      await page.setContent(`<!doctype html><html lang="${language}"><style>
        @font-face { font-family: Inter; src: url(${font("Regular")}); font-weight: 400 }
        @font-face { font-family: Inter; src: url(${font("SemiBold")}); font-weight: 600 }
        body { margin: 0; height: 800px; display: flex; align-items: center; justify-content: space-between;
          box-sizing: border-box; padding: 0 110px; font-family: Inter; background: #eef1f4; color: #1d2730 }
        .words { width: 500px } .logo { width: 84px } h1 { font-size: 46px; line-height: 1.15; margin: 28px 0 20px }
        p { font-size: 23px; line-height: 1.5; margin: 0 }
        .shot { width: 480px; border-radius: 12px; box-shadow: 0 12px 40px #1d273033 }
        </style><div class="words"><img class="logo" src="${data(`${root}/packaging/edge/logo.png`, "image/png")}">
        <h1>${title}</h1><p>${text.replace("job-room.ch", "job\u2011room.ch")}</p></div>
        <img class="shot" src="${data(`${shots}/${language}/${name}.png`, "image/png")}"></html>`);
      await page.evaluate(() => document.fonts.ready);
      await page.screenshot({ path: `${out}/${language}-${i + 1}.png` });
    }
  }
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
