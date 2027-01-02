/**
 * Add numbers, arrows and explanations to the pictures of the guide.
 *
 *     node docs/pictures/annotate.cjs <folder with one folder for each language>
 *
 * Reads what shoot_app.py, shoot_extension.cjs and shoot_installer.sh have written, and the texts of
 * captions.json. Writes docs/source/<language>/images. Without texts, a picture only gets its frame.
 */

const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const raw = path.resolve(process.argv[2]);
const captions = JSON.parse(fs.readFileSync(path.join(__dirname, "captions.json"), "utf8"));
const LANGUAGES = ["fr", "de", "it", "en"];

/** Pictures without explanations that are used in the pages, and in which languages. */
const PLAIN = { editor: LANGUAGES, profile: LANGUAGES, letters: LANGUAGES, letter: LANGUAGES, setup: LANGUAGES, person: ["en"],
  files: ["en"], criteria: ["en"], sites: ["en"], review: ["en"], draft: ["en"] };

/** Texts of the warning of Windows, which cannot be photographed elsewhere: it is drawn. */
const WARNING = {
  fr: ["Windows a protégé votre ordinateur", "Informations complémentaires", "Exécuter quand même", "Ne pas exécuter"],
  de: ["Der Computer wurde durch Windows geschützt", "Weitere Informationen", "Trotzdem ausführen", "Nicht ausführen"],
  it: ["PC protetto da Windows", "Ulteriori informazioni", "Esegui comunque", "Non eseguire"],
  en: ["Windows protected your PC", "More info", "Run anyway", "Don't run"],
};

/** The same places in every language, in parts of the page: the installer always has one size. */
const INSTALLER = {
  installer_language: { language: [0.235, 0.47, 0.73, 0.14], ok: [0.39, 0.75, 0.26, 0.17] },
  installer_folder: { folder: [0.075, 0.587, 0.635, 0.056], install: [0.652, 0.906, 0.152, 0.062] },
  installer_end: { open: [0.36, 0.41, 0.21, 0.04], firefox: [0.36, 0.5, 0.39, 0.04], close: [0.652, 0.906, 0.152, 0.062] },
};

const escape = (text) => text.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

const STYLE = `
  * { box-sizing: border-box; }
  body { margin: 0; background: #fff; font: 16px/1.35 Selawik, "Segoe UI", "Open Sans", sans-serif; color: #1c1c1c; }
  #all { position: relative; display: inline-block; padding: 14px; background: #fff; }
  .window { border: 1px solid #9aa4ae; border-radius: 8px; overflow: hidden; box-shadow: 0 3px 12px #0003; background: #fff; }
  .bar { display: flex; align-items: center; height: 30px; padding: 0 12px; font-size: 13px; background: #f3f3f3; border-bottom: 1px solid #ddd; }
  .bar span:first-child { flex: 1; } .bar span:last-child { letter-spacing: 12px; color: #555; }
  img { display: block; }
  .note { display: flex; gap: 9px; align-items: flex-start; padding: 8px 11px; background: #fff7ed; border: 1px solid #c2410c; border-radius: 7px; }
  .number, .badge { display: grid; place-items: center; flex: none; width: 25px; height: 25px; border-radius: 50%; background: #c2410c;
    color: #fff; font: 700 15px/1 Selawik, "Segoe UI", sans-serif; }
  .badge { position: absolute; border: 2px solid #fff; width: 25px; height: 25px; font-size: 13px; box-shadow: 0 1px 4px #0006; }
  svg { position: absolute; inset: 0; pointer-events: none; }
  .legend { display: grid; grid-template-columns: 1fr 1fr; gap: 9px 14px; margin-top: 14px; font-size: 18px; }
  .warnings { display: flex; gap: 16px; }
  .warning { position: relative; width: 300px; height: 250px; padding: 22px 20px; background: #0a5cad; color: #fff; }
  .warning b { display: block; font-size: 20px; font-weight: 400; line-height: 1.25; margin-bottom: 14px; }
  .warning i { display: block; height: 7px; margin: 7px 0; border-radius: 4px; background: #ffffff55; }
  .warning u { display: inline-block; margin-top: 10px; }
  .warning p { position: absolute; right: 16px; bottom: 16px; left: 16px; display: flex; gap: 8px; justify-content: flex-end; margin: 0; }
  .warning p span { padding: 6px 10px; border: 2px solid #fff; font-size: 14px; }`;

/** Runs in the page: place the explanations beside the picture, and draw the arrows. */
function connect({ notes, wide }) {
  const all = document.querySelector("#all");
  const base = all.getBoundingClientRect();
  const place = (key) => {
    const target = document.querySelector(`[data-key="${key}"]`).getBoundingClientRect();
    return { left: target.left - base.left, top: target.top - base.top, width: target.width, height: target.height };
  };
  const number = (i) => `<span class="number">${i + 1}</span>`;
  const targets = notes.map(([key]) => place(key));
  if (wide) {
    all.style.width = `${document.querySelector("#picture").offsetWidth + 28}px`;
    const legend = document.createElement("div");
    legend.className = "legend";
    legend.innerHTML = notes.map(([, text], i) => `<div class="note">${number(i)}<span>${text}</span></div>`).join("");
    all.append(legend);
    targets.forEach((t, i) => {
      const badge = document.createElement("span");
      badge.className = "badge";
      badge.textContent = i + 1;
      badge.style.left = `${t.left + t.width - 11}px`;
      badge.style.top = `${t.top - 12}px`;
      all.append(badge);
    });
    return;
  }
  const edge = document.querySelector("#picture").getBoundingClientRect().right - base.left;
  const left = edge + 62;
  const boxes = notes.map(([, text], i) => {
    const box = document.createElement("div");
    box.className = "note";
    box.style.cssText = `position:absolute;left:${left}px;width:290px`;
    box.innerHTML = `${number(i)}<span>${text}</span>`;
    all.append(box);
    return box;
  });
  // From top to bottom, each beside its target if the one above leaves the place.
  const heights = boxes.map((b) => b.offsetHeight);
  let free = 14;
  const tops = targets.map((t, i) => {
    const top = Math.max(free, t.top + t.height / 2 - heights[i] / 2);
    free = top + heights[i] + 10;
    return top;
  });
  // What went too far down pushes the ones above up again.
  let limit = Math.max(all.offsetHeight - 14, heights.reduce((a, b) => a + b + 10, 4));
  for (let i = tops.length - 1; i >= 0; i -= 1) {
    tops[i] = Math.min(tops[i], limit - heights[i]);
    limit = tops[i] - 10;
  }
  boxes.forEach((b, i) => { b.style.top = `${tops[i]}px`; });
  all.style.width = `${left + 290 + 14}px`;
  all.style.height = `${Math.max(all.offsetHeight, tops.at(-1) + heights.at(-1) + 14)}px`;
  const lines = targets.map((t, i) => {
    const x = t.left + t.width + 4, y = t.top + t.height / 2, from = tops[i] + heights[i] / 2;
    const bend = Math.max(30, (left - x) * 0.4);
    const d = `M${left},${from} C${left - 34},${from} ${x + bend},${y} ${x + 9},${y}`;
    return `<path d="${d}" stroke="#fff" stroke-width="4.5" fill="none"/><path d="${d}" stroke="#c2410c" stroke-width="2.6" fill="none"/>`
      + `<path d="M${x},${y} l12,-6.5 v13 z" fill="#c2410c" stroke="#fff"/>`
      + `<rect x="${t.left - 3}" y="${t.top - 3}" width="${t.width + 6}" height="${t.height + 6}" rx="5" fill="none" stroke="#c2410c" stroke-width="2.4"/>`;
  });
  all.insertAdjacentHTML("beforeend", `<svg width="${all.offsetWidth}" height="${all.offsetHeight}">${lines.join("")}</svg>`);
}

function warning(language) {
  const [title, more, run, stop] = WARNING[language].map(escape);
  const page = (first) => `<div class="window warning"><b>${title}</b><i></i><i style="width:80%"></i>`
    + `${first ? `<u data-key="more">${more}</u>` : '<i style="width:60%"></i>'}`
    + `<p>${first ? "" : `<span data-key="run">${run}</span>`}<span>${stop}</span></p></div>`;
  return `<div id="picture" class="warnings">${page(true)}${page(false)}</div>`;
}

(async () => {
  const browser = await chromium.launch();
  await Promise.all(LANGUAGES.map(async (language) => {
    const folder = path.join(raw, language);
    const out = path.resolve(__dirname, "../source", language, "images");
    fs.mkdirSync(out, { recursive: true });
    const read = (name) => JSON.parse(fs.readFileSync(path.join(folder, name), "utf8"));
    const targets = { ...read("targets.json"), ...read("targets-extension.json") };
    const page = await browser.newPage({ viewport: { width: 1500, height: 1600 }, deviceScaleFactor: 1.6 });

    const compose = async (name, inner, notes = [], wide = false) => {
      await page.setContent(`<style>${STYLE}</style><div id="all">${inner}</div>`);
      await page.evaluate(() => Promise.all([...document.images].map((i) => i.decode())));
      if (notes.length) await page.evaluate(connect, { notes: notes.map(([key, text]) => [key, escape(text)]), wide });
      await page.locator("#all").screenshot({ path: path.join(out, `${name}.png`) });
    };
    const source = (file) => `data:image/png;base64,${fs.readFileSync(file).toString("base64")}`;
    const size = (file) => { const b = fs.readFileSync(file); return [b.readUInt32BE(16), b.readUInt32BE(20)]; };

    const names = [...Object.keys(captions), ...Object.keys(PLAIN).filter((name) => PLAIN[name].includes(language))];
    for (const name of names) {
      const notes = captions[name]?.[language] ?? [];
      if (name === "warning") { await compose(name, warning(language), notes); continue; }
      const file = path.join(folder, `${name}.png`);
      if (!fs.existsSync(file)) { console.log(`${language}/${name}: not taken again, the old one stays`); continue; }
      const [w, h] = size(file);
      const wide = ["window", "posts"].includes(name);
      const width = wide ? 1000 : { popup: 400, applications: 400, jobroom: 400, review: 400, draft: 400, letter: 860, installer_language: 330 }[name] ?? 600;
      const scale = width / w;
      const at = INSTALLER[name]
        ? Object.fromEntries(Object.entries(INSTALLER[name]).map(([k, [x, y, a, b]]) => [k, [x * w, y * h, a * w, b * h]]))
        : targets[name].at;
      const marks = notes.map(([key]) => {
        const [x, y, a, b] = at[key].map((v) => v * scale);
        return `<div data-key="${key}" style="position:absolute;left:${x}px;top:${y}px;width:${Math.min(a, width - x - 4)}px;height:${b}px"></div>`;
      }).join("");
      const title = INSTALLER[name] ? "JobMarmot" : targets[name].title;
      const bar = title ? `<div class="bar"><span>${escape(title)}</span><span>–□✕</span></div>` : "";
      await compose(name, `<div id="picture" class="window" style="width:${width + 2}px">${bar}<div style="position:relative">`
        + `<img src="${source(file)}" width="${width}">${marks}</div></div>`, notes, wide);
    }
    // Every menu below its name.
    const menus = targets.menus.map(([title, file]) => {
      const [w] = size(path.join(folder, file));
      return `<div style="break-inside:avoid;margin:0 0 16px"><b>${escape(title)}</b><div class="window" style="width:${w / 2 + 2}px;margin-top:5px">`
        + `<img src="${source(path.join(folder, file))}" width="${w / 2}"></div></div>`;
    });
    await compose("menus", `<div style="width:960px;columns:3;column-gap:20px">${menus.join("")}</div>`);
    await page.close();
  }));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
