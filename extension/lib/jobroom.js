/**
 * Filling the form "Preuves de recherches personnelles d'emploi" of the
 * Job-Room (job-room.ch), one application at a time.
 *
 * The site has no import, so the extension types what the user would type. It
 * never clicks "save": the entries are a declaration to the ORP, and the user
 * checks each of them.
 *
 * The ids of the fields are those of the site in December 2026. They are matched
 * by their stable part. A field that is not found is reported and left to the
 * user, never guessed.
 */

import { COUNTRIES } from "./countries.js";
import { partsOf } from "./address.js";

/**
 * What the user wants written where a post says too little. The application has the same
 * settings (jobmarmot/jobroom.py), and gives "contact" as the text to write, "" for none.
 */
export const JOBROOM_DEFAULTS = { workload: "max", percent: 80, contact: "" };

/** Whether an address is the page of the Job-Room this works on. */
export function isJobRoom(url) {
  try {
    const { hostname, pathname } = new URL(url);
    return /(^|\.)job-room\.ch$/.test(hostname) && pathname.includes("work-efforts");
  } catch {
    return false;
  }
}

const MODES = { "électronique": "electronic", lettre: "mail", visite: "personal", "téléphone": "phone" };

/** Results of the workbook, and statuses of the records kept by the extension. As on the PDF
    form, a withdrawn application counts as negative. */
const RESULTS = {
  "en suspens": "PENDING", entretien: "PENDING", engagement: "EMPLOYED", "négatif": "REJECTED",
  applied: "PENDING", interview: "PENDING", hired: "EMPLOYED", rejected: "REJECTED", withdrawn: "REJECTED",
};

const RANGE = /(?<!\d)(\d{2,3})\s*%?\s*(?:-|–|—|à|bis|to|a)\s*(\d{2,3})\s*%/;

/**
 * The rate a post offers, as "80-100" or "80"; "" when it says none. As guess_rate() in
 * jobmarmot/jobroom.py; tests/rate_cases.json checks both.
 */
export function guessRate(title = "", description = "") {
  const near = [...description.matchAll(
    /(?:taux|pensum|workload|taux d'activité|beschäftigungsgrad)[^\n]{0,40}/gi)].join(" ");
  const read = (text, single) => {
    const range = text.match(RANGE);
    if (range && 10 <= +range[1] && +range[1] <= +range[2] && +range[2] <= 100) return `${+range[1]}-${+range[2]}`;
    const one = single && text.match(/(?<!\d)(\d{2,3})\s*%/);
    return one && +one[1] >= 10 && +one[1] <= 100 ? one[1] : "";
  };
  // A single number elsewhere in the text may be anything, such as a discount for employees.
  return read(title, true) || read(near, true) || read(description, false);
}

/**
 * The answer to "for which workload have you applied?": FULLTIME, PARTTIME, or "" to leave it
 * to the user. "80-100" counts as 100, or as the percentage the user prefers.
 */
function workload(r, { workload: how, percent }) {
  if (how === "empty") return "";
  const chosen = { "plein temps": "FULLTIME", "temps partiel": "PARTTIME" }[r.activity] ?? "";
  const rate = r.rate || r.guessed_rate || guessRate(r.title, r.description);
  const numbers = (rate.match(/\d+/g) ?? []).map(Number).filter((n) => n > 0 && n <= 100);
  if (!numbers.length) return chosen;
  const [low, high] = [Math.min(...numbers), Math.max(...numbers)];
  const answer = (n) => (n === 100 ? "FULLTIME" : "PARTTIME");
  // The activity follows from the rate, unless the user has chosen another one.
  if (chosen && chosen !== answer(high)) return chosen;
  return answer(how === "preferred" ? Math.min(high, Math.max(low, percent)) : high);
}

/**
 * The values of the site's form for one application.
 *
 * @param {object} r An entry prepared by the application (jobmarmot/jobroom.py)
 *   or a record of the extension.
 * @param {object} options As JOBROOM_DEFAULTS.
 */
export function toJobRoom(r, options = JOBROOM_DEFAULTS) {
  const address = partsOf(r);
  const info = r.contact_info ?? "";
  const result = r.result || r.status || "en suspens";
  return {
    date: (r.date_applied ?? "").split("-").reverse().join("."),
    mode: MODES[r.mode] ?? "electronic",
    company: r.company ?? "",
    street: address.street, number: address.house_number, box: address.po_box,
    postal: address.postcode, city: address.town,
    country: address.country, countryNames: COUNTRIES[address.country] ?? [],
    contact: r.contact || options.contact,
    email: info.match(/[^\s,;<>()]+@[^\s,;<>()]+\.[a-z]{2,}/i)?.[0] ?? "",
    phone: info.match(/(?:\+|00|0)\d[\d\s/().'-]{7,18}\d/)?.[0].trim() ?? "",
    title: r.title ?? "",
    // The post at the employer says more than the site where it was found.
    url: [r.post_url, r.url].find((u) => /^https?:/.test(u ?? "")) ?? "",
    assigned: r.assigned === "oui",
    workload: workload(r, options),
    result: RESULTS[result] ?? "PENDING",
    interview: result === "entretien" || result === "interview",
    reason: r.reason || (r.status === "withdrawn" ? "Candidature retirée" : ""),
  };
}

/**
 * Fill the form in the page. Runs inside the page: it may use nothing from
 * outside of its own body.
 *
 * What an earlier entry has filled is marked with data-jobmarmot, so that it can be emptied when
 * the next entry has nothing for that field. What the user typed is not.
 *
 * @param {object} d From toJobRoom.
 * @returns {Promise<string[] | null>} Names of the fields left to the user, or
 *   null when the page does not show the form.
 */
export async function fillPage(d) {
  const wait = (ms) => new Promise((done) => setTimeout(done, ms));
  /** The same letters whatever the accents: "Zürich", "Zurich". */
  const fold = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  /** A field by a stable part of its id, else by its label. */
  const find = (parts, label = null) => {
    for (const part of [parts].flat()) {
      const el = document.querySelector(`input[id*="${part}"], textarea[id*="${part}"], select[id*="${part}"]`);
      if (el) return el;
    }
    return label && ([...document.querySelectorAll("label")]
      .find((l) => l.control && label.test(l.textContent.trim()))?.control ?? null);
  };
  /** A field that the site only shows after another choice. */
  const appear = async (parts, label = null) => {
    for (let i = 0; i < 20; i++) {
      const el = find(parts, label);
      if (el) return el;
      await wait(100);
    }
    return null;
  };
  const left = [];
  const leave = (name, el) => {
    if (!left.includes(name)) left.push(name);
    if (el) el.style.outline = "3px solid #c77700";
  };
  const enter = (el, value, kinds = ["input", "change", "blur"]) => {
    el.value = value;
    if (value) el.dataset.jobmarmot = value;
    else delete el.dataset.jobmarmot;
    for (const kind of kinds) el.dispatchEvent(new Event(kind, { bubbles: true }));
  };
  const type = (name, el, value) => {
    if (!value) {
      if (el?.dataset.jobmarmot && el.dataset.jobmarmot === el.value) enter(el, "");
      return;
    }
    if (!el) {
      leave(name);
      return;
    }
    const room = el.maxLength > 0 ? el.maxLength : value.length;
    enter(el, value.slice(0, room));
    if (value.length > room) leave(name, el); // cut: the user sees what is missing
  };
  const tick = (name, el, on = true) => {
    if (!el) {
      leave(name);
    } else if (el.checked !== on) {
      el.click();
      el.dataset.jobmarmot = "on";
    }
  };
  const radio = (name, value, label = null) => tick(name,
    document.querySelector(`input[type="radio"][id$="-${value}"], input[id*="apply-status.${value}"]`) ??
      find([], label));

  if (!find("company.name")) return null;
  for (const el of document.querySelectorAll("input, textarea, select")) el.style.outline = "";

  type("date", find(["date-input", "date"]), d.date);
  for (const mode of ["electronic", "mail", "personal", "phone"]) {
    const el = find(`apply-channel.${mode}`);
    if (mode === d.mode) tick("mode", el);
    else if (el?.checked && el.dataset.jobmarmot) el.click();
  }
  type("company", find("company.name"), d.company);
  type("street", find("company.street"), d.street);
  type("number", find("house-number"), d.number);
  type("box", find(["postbox", "post-office-box", "po-box"],
    /^(case postale|postfach|casella postale|p\.? ?o\.? ?box)/i), d.box);
  type("contact", find("contact-person"), d.contact);
  type("title", find("job-title"), d.title);
  radio("assigned", d.assigned ? "true" : "false");
  if (d.workload) {
    radio("workload", d.workload, d.workload === "FULLTIME"
      ? /^([àa] )?(plein temps|temps plein)|^vollzeit|^(a )?tempo pieno|^full[ -]?time/i
      : /^([àa] )?temps partiel|^teilzeit|^(a )?tempo parziale|^part[ -]?time/i);
  } else {
    leave("workload");
  }
  radio("result", d.result);
  const interview = document.querySelector('input[type="checkbox"][id*="interview"]') ??
    find([], /entretien|vorstellungsgespr|colloquio|interview/i);
  if (d.interview) tick("interview", interview);
  else if (interview?.checked && interview.dataset.jobmarmot) interview.click();
  if (d.result === "REJECTED") {
    const el = await appear("rejection-reason", /^(motif|raison|grund|begründung|motivo|reason)/i);
    if (d.reason) type("reason", el, d.reason);
    else leave("reason", el);
  }
  const later = async (name, part, value) => type(name, value ? await appear(part) : find(part), value);
  await later("email", "contact.email", d.email);
  await later("phone", "global.phone", d.phone);
  await later("url", "online-form-url", d.url);
  if (d.mode === "electronic" && !d.email && !d.url) leave("url", find("online-form-url"));

  // The country decides how the town is asked for: from a list in Switzerland, else in two fields.
  const select = find("country", /^(pays|land|paese|nazione|country)/i);
  const country = d.country || (select?.dataset.jobmarmot ? "CH" : "");
  const chosen = () => select?.selectedOptions?.[0];
  const names = d.countryNames.map(fold);
  const is = (o) => new RegExp(`(^|\\W)${country}(\\W|$)`).test(o.value) || names.includes(fold(o.textContent));
  if (country && select?.tagName === "SELECT") {
    if (!chosen() || !is(chosen())) {
      const option = [...select.options].find(is);
      if (option) enter(select, option.value, ["input", "change"]);
      else leave("country", select);
    }
  } else if (country && country !== "CH") {
    leave("country", select);
  }

  const townList = () => find(["postal-code", "single-typeahead"]);
  if (country && country !== "CH") {
    const ZIP = /^(npa|plz|cap|nap|code postal|postleitzahl|post(al )?code|zip)/i;
    const CITY = /^(lieu|localité|ort|luogo|località|city|town|ville)/i;
    // Until the site has replaced the list, its field may answer to the same names.
    for (let i = 0; i < 20 && townList(); i++) await wait(100);
    if (d.postal) type("city", await appear(["locality.zip", ".zip"], ZIP), d.postal);
    if (d.city) type("city", await appear(["locality.city", ".city"], CITY), d.city);
    if (!d.postal || !d.city) leave("city", find(["locality.zip", ".zip"], ZIP));
    return left;
  }

  // The town must be picked from the list the site offers. Leaving the field closes that list,
  // so no "blur" here.
  let town = null;
  for (let i = 0; i < 20 && !(town = townList()); i++) await wait(100);
  if (!town || !(d.postal || d.city)) {
    leave("city", town);
    return left;
  }
  const offered = () => [...document.querySelectorAll('ngb-typeahead-window button, [role="listbox"] [role="option"]')];
  const ask = async (text) => {
    town.focus();
    enter(town, "", ["input"]); // closes the list of an earlier search
    for (let i = 0; i < 10 && offered().length; i++) await wait(50);
    enter(town, text, ["input"]);
    for (let i = 0; i < 60 && !offered().length; i++) await wait(100);
    return offered();
  };
  // "Genève 4" and "Lausanne 25" are post offices of the town.
  const name = (s) => fold(s).replace(/^\d{4} /, "").replace(/ \d+$/, "");
  /** The canton may follow the name: "Buchs AG", "Bern (BE)". */
  const alike = (offer, town) => name(offer) === name(town) || name(offer).replace(/ [a-z]{2}$/, "") === name(town);
  const pick = async (offer) => {
    const text = fold(offer.textContent);
    const typed = fold(town.value);
    offer.click();
    for (let i = 0; i < 10; i++) {
      const now = fold(town.value);
      // The field may show less than the list, such as no canton.
      if (now === text || (now && now !== typed && text.startsWith(now))) return true;
      await wait(50);
    }
    return false;
  };
  let offers = await ask(d.postal || d.city);
  let fits = offers.filter((o) => o.textContent.includes(d.postal));
  if (d.city) {
    const exact = fits.filter((o) => name(o.textContent) === name(d.city));
    const same = exact.length ? exact : fits.filter((o) => alike(o.textContent, d.city));
    // One place with this postcode is the right one, whatever language its name is in.
    if (same.length) fits = d.postal ? same.slice(0, 1) : same;
    else if (!d.postal) fits = [];
  }
  // Several towns share a name or a postcode: only the user knows which one it is.
  if (fits.length === 1 && await pick(fits[0])) return left;
  if (d.postal && d.city && !offers.length) {
    // A postcode of a company or of boxes, such as 3003 Bern, may not be in the list.
    offers = await ask(d.city);
    fits = offers.filter((o) => alike(o.textContent, d.city));
    if (fits.length === 1) await pick(fits[0]); // another postcode, so the user has to look
  }
  leave("city", town);
  return left;
}
