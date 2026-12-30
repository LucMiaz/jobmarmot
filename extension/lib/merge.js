/**
 * Two records of the same job, e.g. one from LinkedIn and one from the employer's page.
 */

import { PARTS } from "./address.js";
import { isJobBoard } from "./links.js";
import { FIELDS, matchScore, statusFromDates } from "./model.js";

const host = (url) => {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return "";
  }
};

/** The letters and digits of a reference: "R-12345" and "12345" may be the same one. */
const bare = (ref) => (ref ?? "").toLowerCase().replace(/[^a-z0-9]/g, "");

/** Name of a pair, the same in both orders. */
export const pairKey = (a, b) => [a, b].sort().join("\n");

/**
 * Whether two saved records may be the same job. Stricter than for a new page: two posts of one
 * site are two jobs, and two dates of application are two applications, which both count for
 * the ORP.
 */
export function mayBeSame(a, b) {
  if (a.uid === b.uid || host(a.url) === host(b.url)) return false;
  if (a.date_applied && b.date_applied && a.date_applied !== b.date_applied) return false;
  const [x, y] = [bare(a.ref), bare(b.ref)];
  if (x && y && !x.includes(y) && !y.includes(x)) return false;
  return matchScore(a, b) > 0;
}

/**
 * The pairs of records that may be the same job.
 *
 * @param {object[]} records The records.
 * @param {Set<string>} apart Pairs the user has called different, see pairKey().
 * @param {string} [uid] Only the pairs of this record.
 * @returns {object[][]} The pairs.
 */
export function findPairs(records, apart, uid = "") {
  const pairs = [];
  for (let i = 0; i < records.length; i++) {
    for (let j = i + 1; j < records.length; j++) {
      const [a, b] = [records[i], records[j]];
      if (uid && a.uid !== uid && b.uid !== uid) continue;
      if (mayBeSame(a, b) && !apart.has(pairKey(a.uid, b.uid))) pairs.push([a, b]);
    }
  }
  return pairs;
}

/**
 * One record out of two.
 *
 * The one with a date of application stays, since it has a row in the Excel file; else the one of
 * the job site. Its values win, and the other one fills what is empty.
 *
 * @param {object} a A full record.
 * @param {object} b The other one.
 * @returns {{record: object, drop: string}} The merged record, and the uid that goes away.
 */
export function mergeRecords(a, b) {
  const weight = (r) => (r.date_applied ? 2 : 0) + (isJobBoard(r.url) ? 1 : 0);
  const [keep, other] = weight(b) > weight(a) ? [b, a] : [a, b];
  const record = Object.fromEntries(FIELDS.map((f) => [f, keep[f] || other[f] || ""]));
  // An address is taken as a whole: a street of one and a town of the other would be wrong.
  const full = (r) => (r.street || r.po_box ? 2 : 0) + (r.postcode ? 1 : 0);
  const place = full(other) > full(keep) || !keep.location ? other : keep;
  for (const f of ["location", ...PARTS]) record[f] = place[f] ?? "";
  // "url" is where the post was found, "post_url" the post at the employer.
  const board = [keep, other].find((r) => isJobBoard(r.url));
  const own = [keep, other].find((r) => r.url && !isJobBoard(r.url));
  if (board && own) {
    record.url = board.url;
    record.site = board.site || record.site;
    record.post_url = own.url;
  }
  if (keep.notes && other.notes && !keep.notes.includes(other.notes)) {
    record.notes = `${keep.notes}\n\n${other.notes}`;
  }
  for (const f of ["created_at", "date_saved"]) {
    record[f] = [keep[f], other[f]].filter(Boolean).sort()[0] ?? "";
  }
  record.status = [keep.status, other.status].includes("withdrawn") ? "withdrawn" : statusFromDates(record);
  return { record, drop: other.uid };
}
