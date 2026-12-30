/**
 * Data model of a job application, shared by the background script and the
 * pages of the extension.
 *
 * A record is a plain object with the keys of FIELDS and string values; dates
 * are "YYYY-MM-DD". The same model exists in jobmarmot/models.py. The two
 * must give the same uid for the same address: tests/uid_cases.json holds the
 * cases both are tested with.
 */

import { PARTS } from "./address.js";

/** Keys of a record, in the order of the CSV columns; see RECORD_FIELDS in jobmarmot/models.py. */
export const FIELDS = [
  "uid", "status", "title", "company", "location", ...PARTS, "contact", "contact_info",
  "rate", "mode", "assigned", "ref", "url", "post_url", "site", "description", "notes",
  "reason", "date_saved", "date_applied", "date_interview", "date_rejected",
  "date_hired", "created_at", "updated_at",
];

/** Statuses, in the order of the list shown to the user. */
export const STATUSES = ["saved", "applied", "interview", "hired", "rejected", "withdrawn"];

/**
 * Status implied by a date, the most advanced first. A record with a
 * rejection date is rejected even if there was an interview before.
 */
const STATUS_OF_DATE = [
  ["date_hired", "hired"],
  ["date_rejected", "rejected"],
  ["date_interview", "interview"],
  ["date_applied", "applied"],
];

/**
 * Query parameters that describe the visit, not the job post. Keep in step
 * with TRACKING_PARAMS in jobmarmot/models.py.
 */
export const TRACKING = new RegExp(
  "^(utm_.*|trk.*|track|tracking.*|refid|ref_?src|src|source|gclid|fbclid|msclkid|" +
  "mc_[ce]id|jobpipeline|sessionid|campaign.*)$", "i");

/** Longest uid; see MAX_UID in jobmarmot/models.py. */
const MAX_UID = 180;

/** Today's date in the user's time zone, as "YYYY-MM-DD". */
export function today() {
  const d = new Date();
  // toISOString() would give yesterday's date shortly after midnight.
  return [d.getFullYear(), String(d.getMonth() + 1).padStart(2, "0"),
    String(d.getDate()).padStart(2, "0")].join("-");
}

/** Numeric id of a LinkedIn job from any LinkedIn job address, or "". */
export function linkedinJobId(url) {
  let host;
  try {
    host = new URL(url).hostname;
  } catch {
    return "";
  }
  if (!/(^|\.)linkedin\.com$/.test(host)) return "";
  const m = url.match(/(?:currentJobId=|\/jobs\/view\/(?:[^/?#]*?-)?|jobPosting\/)(\d{6,})/);
  return m ? m[1] : "";
}

/** Percent-encode as Python's urllib.parse.quote_plus does. */
function quotePlus(text) {
  return encodeURIComponent(text)
    .replace(/[!'()*]/g, (c) => "%" + c.charCodeAt(0).toString(16).toUpperCase())
    .replace(/%20/g, "+");
}

/**
 * Identity of a job post, from its address: "li:<id>" on LinkedIn, else
 * "url:<host><path>?<query>" without the parts that vary between visits.
 *
 * @param {string} url Address of the page.
 * @returns {Promise<string>} The uid, "" for an address that is not http(s).
 */
export async function canonicalUid(url) {
  let u;
  try {
    u = new URL(url);
  } catch {
    return "";
  }
  if (!/^https?:$/.test(u.protocol)) return "";
  const job = linkedinJobId(url);
  if (job) return `li:${job}`;
  const query = [...u.searchParams].filter(([k]) => !TRACKING.test(k))
    .sort(([a, x], [b, y]) => (a < b ? -1 : a > b ? 1 : x < y ? -1 : x > y ? 1 : 0))
    .map(([k, v]) => `${quotePlus(k)}=${quotePlus(v)}`).join("&");
  let uid = "url:" + u.hostname.replace(/^www\./, "") + u.pathname.replace(/\/+$/, "") +
    (query ? "?" + query : "");
  // Single-page sites keep the job id after "#/"; a plain "#top" does not count.
  if (/^#[/!]/.test(u.hash)) uid += u.hash;
  if (uid.length > MAX_UID) {
    const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(uid));
    const hex = [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
    uid = uid.slice(0, MAX_UID - 17) + "~" + hex.slice(0, 16);
  }
  return uid;
}

/** Status implied by the dates of a record; "saved" when there is none. */
export function statusFromDates(record) {
  const hit = STATUS_OF_DATE.find(([key]) => record[key]);
  return hit ? hit[1] : "saved";
}

/** Text without accents, case and punctuation, for comparisons. */
function fold(text) {
  return (text || "").normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase()
    .replace(/\d{2,3}\s*(?:[-–]\s*\d{2,3}\s*)?%|\((?:[mwfdhx]\/?){2,}\)/g, " ")
    .replace(/[^a-z0-9]+/g, " ").trim();
}

/** The words of texts already seen: comparing all records asks for each of them many times. */
const wordsOf = new Map();

function words(text) {
  if (!wordsOf.has(text)) wordsOf.set(text, new Set(fold(text).split(" ").filter((w) => w.length > 1)));
  return wordsOf.get(text);
}

/** Share of common words between two texts (Dice coefficient), in [0, 1]. */
function similarity(a, b) {
  const [x, y] = [words(a), words(b)];
  if (!x.size || !y.size) return 0;
  let common = 0;
  for (const w of x) if (y.has(w)) common++;
  return (2 * common) / (x.size + y.size);
}

/** Whether one of two records gives the page of the other as the post at the employer. */
function linked(a, b) {
  return [[a, b], [b, a]].some(([x, y]) => x.post_url && (x.post_url === y.url || x.post_url === y.post_url));
}

/**
 * How much two records look like the same job; 0 if they do not.
 * The reference settles it; otherwise the title must be nearly identical and the employer
 * similar. With the same link to the employer, half of the title is enough, since some links
 * lead to the list of all its posts.
 */
export function matchScore(a, b) {
  const sameRef = a.ref && b.ref && fold(a.ref) === fold(b.ref);
  const title = similarity(a.title, b.title);
  const employer = similarity(a.company, b.company);
  if (sameRef) return 2 + employer;
  if (linked(a, b) && title >= 0.5) return 2 + title;
  return title >= 0.85 && employer >= 0.5 ? title + employer : 0;
}

/**
 * An existing record that looks like the same job seen on another site.
 *
 * @param {object} record The new record.
 * @param {object[]} others Existing records.
 * @returns {object|null} The closest record, or null.
 */
export function findSimilar(record, others) {
  let best = null;
  let bestScore = 0;
  for (const o of others) {
    if (o.uid === record.uid) continue;
    const score = matchScore(record, o);
    if (score > bestScore) {
      best = o;
      bestScore = score;
    }
  }
  return best;
}

/** One CSV cell. "=" and "@" would start a formula in a spreadsheet. */
function csvCell(value) {
  let text = value ?? "";
  if (/^[=@]/.test(text)) text = "'" + text;
  return /[",\r\n;\t]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

/**
 * The text of a records file, readable by the application's CSV back end
 * (jobmarmot/storage/csvfile.py). The byte order mark makes Excel read the
 * accents correctly.
 */
export function toCsv(records) {
  const lines = [FIELDS.join(",")];
  for (const r of records) lines.push(FIELDS.map((f) => csvCell(r[f])).join(","));
  return "\ufeff" + lines.join("\r\n") + "\r\n";
}
