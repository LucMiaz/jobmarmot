/**
 * Postal addresses in separate fields, as the Job-Room asks for them.
 *
 * The same rules as in jobmarmot/addresses.py: a record has one line with its address
 * ("location") and the fields of PARTS, and both are kept in step. tests/address_cases.json
 * checks the two implementations.
 */

import { CANTONS, COUNTRIES } from "./countries.js";

/** The fields of an address, keys of a record. */
export const PARTS = ["street", "house_number", "po_box", "postcode", "town", "country"];

const POST_PREFIXES = { D: "DE", A: "AT", F: "FR", I: "IT", FL: "LI", L: "LU", B: "BE", S: "SE" };

const TOWN = /^(?:([A-Z]{1,2})[- ])?(\d{4,5})\s+([^\d\s].*?)(?:\s*\([A-Z]{2}\))?$/;
const DUTCH = /^(?:NL[- ])?(\d{4}\s?[A-Z]{2})\s+([^\d\s].*)$/;
const BOX = /^(.*?)\s*\b(?:case postale|postfach|casella postale|bo[iî]te postale|p\.?\s?o\.?\s?box|c\.?p\.?|b\.?p\.?)\s*(\d[\d ]*)$/i;
const BOX_ALONE = /^(?:case postale|postfach|casella postale|p\.?\s?o\.?\s?box)$/i;
const NUMBER_LAST = /^(.*[^\d\s])\s+(\d+\s?[a-z]?(?:\s?[-/–+]\s?\d+\s?[a-z]?)?)$/i;
const NUMBER_FIRST = /^(\d+\s?(?:bis|ter|[a-z])?)\s+((?:rue|avenue|av\.|chemin|ch\.|route|place|quai|boulevard|bd|all[ée]e|impasse|passage|cours)\s.*)$/i;

/** A name in small letters without accents; plain() in jobmarmot/places.py. */
export function plain(text) {
  return text.trim().toLowerCase().replaceAll("ä", "ae").replaceAll("ö", "oe").replaceAll("ü", "ue")
    .normalize("NFD").replace(/[^\x00-\x7f]/g, "").replace(/[^a-z]+/g, "-").replace(/^-+|-+$/g, "");
}

const CODES = new Map(Object.entries(COUNTRIES).flatMap(([code, names]) => names.map((n) => [plain(n), code])));

/** The ISO code of a country from its name in four languages, or from the code; else "". */
export function countryCode(text) {
  const code = text.trim().toUpperCase();
  return code in COUNTRIES ? code : CODES.get(plain(text)) ?? "";
}

const empty = () => Object.fromEntries(PARTS.map((k) => [k, ""]));

/** The fields of an address, and the lines before the street that have no field. */
function analyse(text) {
  const out = empty();
  const lines = (text ?? "").split(/[,;\n]/).map((p) => p.replace(/\s+/g, " ").trim()).filter(Boolean);
  if (lines.length) {
    const last = lines.at(-1);
    let code;
    if (/^[A-Z]{2}$/.test(last)) {
      // "BE" and "FR" are cantons too; only a longer postcode tells that it is a country.
      const canton = CANTONS.includes(last) && !/(?<!\d)\d{5}(?!\d)/.test(text);
      code = canton ? "" : countryCode(last);
      if (code || canton) lines.pop();
    } else {
      code = CODES.get(plain(last)) ?? "";
      // These are towns as well.
      if (code && (lines.length > 1 || !["LU", "MC", "SG"].includes(code))) lines.pop();
    }
    out.country = code;
  }
  let at = lines.length;
  for (const [i, line] of lines.entries()) {
    const dutch = out.country === "NL" || line.startsWith("NL") ? line.match(DUTCH) : null;
    if (dutch) {
      [, out.postcode, out.town] = dutch;
      out.country = "NL";
    } else {
      const found = line.match(TOWN);
      if (!found) continue;
      [, , out.postcode, out.town] = found;
      const prefix = POST_PREFIXES[found[1]] ?? found[1] ?? "";
      out.country ||= (prefix in COUNTRIES ? prefix : "") || (out.postcode.length === 4 ? "CH" : "");
    }
    at = i;
    break;
  }
  let before = lines.slice(0, at);
  if (at === lines.length) {
    // "Chur, Graubünden", "Greater Zurich Area", or "Rue du Marché 1, Fribourg".
    const named = lines.findIndex((line) => !/\d/.test(line) && !BOX_ALONE.test(line));
    if (named < 0) return [out, before];
    out.town = lines[named].replace(/\s*\([A-Z]{2}\)$/, "");
    before = lines.slice(0, named);
  }
  const rest = [];
  for (let line of before) {
    const box = line.match(BOX);
    if (box && !out.po_box) {
      out.po_box = box[2].trim();
      line = box[1].trim();
    }
    if (line) rest.push(line);
  }
  if (rest.length) {
    // The street stands next to the town. Another line only counts if it alone has a number.
    const digits = rest.findLastIndex((line) => /\d/.test(line));
    const i = digits < 0 ? rest.length - 1 : digits;
    const [line] = rest.splice(i, 1);
    let found;
    if (/^\d+\s?[a-zA-Z]?$/.test(line) && i < rest.length) {
      out.house_number = line; // "12, rue de la Gare"
      [out.street] = rest.splice(i, 1);
    } else if ((found = line.match(NUMBER_FIRST))) {
      [, out.house_number, out.street] = found;
    } else if ((found = line.match(NUMBER_LAST))) {
      [, out.street, out.house_number] = found;
    } else if (!(BOX_ALONE.test(line) && out.po_box)) {
      out.street = line;
    }
  }
  return [out, rest];
}

/**
 * The fields of an address written in one line; "" for what is not recognised.
 * @returns {Record<string, string>} Every key of PARTS. The country is an ISO code.
 */
export const splitAddress = (text) => analyse(text)[0];

/** The address in one line. What *former* has before the street, such as a building, is kept. */
export function composeAddress(parts, former = "") {
  const get = (key) => (parts[key] ?? "").trim();
  const country = get("country");
  return [...analyse(former)[1], `${get("street")} ${get("house_number")}`.trim(),
    get("po_box") && `Case postale ${get("po_box")}`, `${get("postcode")} ${get("town")}`.trim(),
    country && country !== "CH" ? COUNTRIES[country]?.[0] ?? country : ""].filter(Boolean).join(", ");
}

/** The fields of a record; made from its line if it was saved before there were any. */
export const partsOf = (record) => (PARTS.some((k) => record[k])
  ? Object.fromEntries(PARTS.map((k) => [k, record[k] ?? ""])) : splitAddress(record.location));
