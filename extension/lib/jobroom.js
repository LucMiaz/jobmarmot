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

/**
 * Split "Rue du Marché 1, 1700 Fribourg" or "Chur, Graubünden, Switzerland".
 * @returns {{street: string, number: string, postal: string, city: string}}
 */
export function splitAddress(text) {
  const out = { street: "", number: "", postal: "", city: "" };
  const parts = (text ?? "").split(",").map((p) => p.trim()).filter(Boolean);
  const town = parts.findIndex((p) => /^(?:CH-)?\d{4}\s+\D/.test(p));
  if (town >= 0) {
    [, out.postal, out.city] = parts[town].match(/^(?:CH-)?(\d{4})\s+(.+?)(?:\s*\([A-Z]{2}\))?$/) ?? [];
    const street = parts[town - 1]?.match(/^(.*\D)\s+(\d+\s?[a-z]?)$/i);
    if (street) [, out.street, out.number] = street;
    else out.street = parts[town - 1] ?? "";
  } else if (parts.length && !/\d/.test(parts[0])) {
    // LinkedIn: "town, canton, country", or "Greater Zurich Area".
    out.city = parts[0].replace(/\s*\([A-Z]{2}\)$/, "");
  }
  return out;
}

/** "100", "60" or "80-100" → FULLTIME, PARTTIME; "" when unknown. */
function workload({ activity = "", rate = "" }) {
  if (activity === "plein temps") return "FULLTIME";
  if (activity === "temps partiel") return "PARTTIME";
  const numbers = (rate.match(/\d+/g) ?? []).map(Number).filter((n) => n > 0 && n <= 100);
  if (!numbers.length) return "";
  // As on the PDF form, a range that reaches 100 % counts as full time.
  return Math.max(...numbers) === 100 ? "FULLTIME" : "PARTTIME";
}

/**
 * The values of the site's form for one application.
 *
 * @param {object} r An entry prepared by the application (jobmarmot/jobroom.py)
 *   or a record of the extension.
 */
export function toJobRoom(r) {
  const info = r.contact_info ?? "";
  const result = r.result || r.status || "en suspens";
  return {
    date: (r.date_applied ?? "").split("-").reverse().join("."),
    mode: MODES[r.mode] ?? "electronic",
    company: r.company ?? "",
    ...splitAddress(r.location),
    contact: r.contact ?? "",
    email: info.match(/[^\s,;<>()]+@[^\s,;<>()]+\.[a-z]{2,}/i)?.[0] ?? "",
    phone: info.match(/(?:\+|00|0)\d[\d\s/().'-]{7,18}\d/)?.[0].trim() ?? "",
    title: r.title ?? "",
    url: /^https?:/.test(r.url ?? "") ? r.url : "",
    assigned: r.assigned === "oui",
    workload: workload(r),
    result: RESULTS[result] ?? "PENDING",
    interview: result === "entretien" || result === "interview",
    reason: r.reason || (r.status === "withdrawn" ? "Candidature retirée" : ""),
  };
}

/**
 * Fill the form in the page. Runs inside the page: it may use nothing from
 * outside of its own body.
 *
 * @param {object} d From toJobRoom.
 * @returns {Promise<string[] | null>} Names of the fields left to the user, or
 *   null when the page does not show the form.
 */
export async function fillPage(d) {
  const wait = (ms) => new Promise((done) => setTimeout(done, ms));
  const find = (...parts) => {
    for (const part of parts) {
      const el = document.querySelector(`input[id*="${part}"], textarea[id*="${part}"]`);
      if (el) return el;
    }
    return null;
  };
  /** A field that the site only shows after another choice. */
  const appear = async (part) => {
    for (let i = 0; i < 20; i++) {
      const el = find(part);
      if (el) return el;
      await wait(100);
    }
    return null;
  };
  const left = [];
  const leave = (name, el) => {
    left.push(name);
    if (el) el.style.outline = "3px solid #c77700";
  };
  const type = (name, el, value) => {
    if (!value) return;
    if (!el) {
      leave(name);
      return;
    }
    el.value = value;
    for (const kind of ["input", "change", "blur"]) el.dispatchEvent(new Event(kind, { bubbles: true }));
  };
  const tick = (name, el, on = true) => {
    if (!el) leave(name);
    else if (el.checked !== on) el.click();
  };
  const radio = (name, value) =>
    tick(name, document.querySelector(`input[type="radio"][id$="-${value}"]`));

  if (!find("company.name")) return null;
  for (const el of document.querySelectorAll("input, textarea")) el.style.outline = "";

  type("date", find("date-input", "date"), d.date);
  tick("mode", find(`apply-channel.${d.mode}`));
  type("company", find("company.name"), d.company);
  type("street", find("company.street"), d.street);
  type("number", find("house-number"), d.number);
  type("contact", find("contact-person"), d.contact);
  type("title", find("job-title"), d.title);
  radio("assigned", d.assigned ? "true" : "false");
  if (d.workload) radio("workload", d.workload);
  else leave("workload");
  radio("result", d.result);
  if (d.interview) {
    tick("interview", document.querySelector('input[type="checkbox"][id*="interview"]') ??
      [...document.querySelectorAll("label")]
        .find((l) => /entretien|vorstellungsgespr|colloquio|interview/i.test(l.textContent))?.control);
  }
  if (d.result === "REJECTED") {
    const el = await appear("rejection-reason");
    if (d.reason) type("reason", el, d.reason);
    else leave("reason", el);
  }
  type("email", d.email ? await appear("contact.email") : null, d.email);
  type("phone", d.phone ? await appear("global.phone") : null, d.phone);
  type("url", d.url ? await appear("online-form-url") : null, d.url);
  if (d.mode === "electronic" && !d.email && !d.url) leave("url", find("online-form-url"));

  // The town must be picked from the list the site offers. Leaving the field
  // closes that list, so no "blur" here.
  const town = find("postal-code", "single-typeahead");
  const wanted = d.postal || d.city;
  if (!town || !wanted) {
    leave("city", town);
    return left;
  }
  town.focus();
  town.value = wanted;
  town.dispatchEvent(new Event("input", { bubbles: true }));
  for (let i = 0; i < 40; i++) {
    await wait(100);
    const offers = [...document.querySelectorAll('ngb-typeahead-window button, [role="listbox"] [role="option"]')];
    if (!offers.length) continue;
    const fits = offers.filter((o) => {
      const text = o.textContent.toLowerCase();
      return text.includes(d.city.toLowerCase()) && text.includes(d.postal);
    });
    // Several towns share a name: only the user knows which one it is.
    if (fits.length === 1 || (fits.length && d.postal && d.city)) {
      fits[0].click();
      return left;
    }
    break;
  }
  leave("city", town);
  return left;
}
