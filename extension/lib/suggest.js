/**
 * Turns the candidates of content/extract.js into a value and suggestions
 * for each field.
 */

import { withoutIcons } from "./sections.js";

/** Below this confidence the user is asked to check the value. */
export const SURE = 0.8;

/** Below this confidence a value is only suggested, not filled in. */
export const FILL = 0.5;

/** Added for each further source that found the same value. */
const AGREEMENT = 0.1;

/** Added when the user preferred this source on this site before. */
const LEARNED = 0.25;

/** Most suggestions shown under a field. */
const MAX_SUGGESTIONS = 4;

const same = (s) => s.normalize("NFKC").toLowerCase().replace(/[\s,;.:–-]+/g, " ").trim();

/**
 * Group equal values and rank them.
 *
 * @param {{value: string, conf: number, source: string}[]} candidates
 * @param {string} [preferred] Source the user chose before for this field.
 * @returns {{value: string, conf: number, sources: string[]}[]} Best first.
 */
export function rank(candidates, preferred = "") {
  const groups = new Map();
  for (const found of candidates ?? []) {
    const c = { ...found, value: withoutIcons(found.value).trim() };
    const key = same(c.value);
    if (!key) continue;
    const conf = Math.min(0.97, c.conf + (c.source === preferred ? LEARNED : 0));
    const g = groups.get(key);
    if (!g) {
      groups.set(key, { value: c.value, conf, sources: [c.source] });
    } else if (!g.sources.includes(c.source)) {
      g.sources.push(c.source);
      if (conf > g.conf) g.value = c.value;
      g.conf = Math.min(0.97, Math.max(g.conf, conf) + AGREEMENT);
    }
  }
  return [...groups.values()].sort((a, b) => b.conf - a.conf);
}

/**
 * Merge the results of the frames of a page. Firefox only allows those of the
 * page's own domain; see embedded() in content/extract.js for the others.
 *
 * @param {object[]} results Results of content/extract.js, main frame first.
 * @returns {object} One result with the candidates of all frames.
 */
export function mergeFrames(results) {
  const [main, ...others] = results;
  const merged = { ...main, fields: { ...main.fields } };
  for (const r of others) {
    merged.selection ||= r.selection;
    // An advert or a cookie banner in a frame has a title but no job text.
    if (!r.fields.description) continue;
    for (const [field, list] of Object.entries(r.fields)) {
      merged.fields[field] = [...(merged.fields[field] ?? []), ...list];
    }
  }
  return merged;
}

/**
 * The value to fill in, and whether to have it checked.
 *
 * @param {object[]} candidates Candidates of one field.
 * @param {string} [preferred] Source the user chose before.
 * @returns {{value: string, sure: boolean, source: string, options: object[]}}
 *   *options* holds the ranked alternatives, the chosen value included.
 */
export function suggest(candidates, preferred) {
  const options = rank(candidates, preferred).slice(0, MAX_SUGGESTIONS);
  const [best, second] = options;
  if (!best) return { value: "", sure: true, source: "", options: [] };
  // Two different values that are nearly as likely need a human eye. "Chur"
  // and "Chur, Switzerland" do not contradict each other, and two readings
  // of a long description always differ a little.
  const compatible = second && (best.value.length > 300 ||
    same(best.value).includes(same(second.value)) || same(second.value).includes(same(best.value)));
  const contested = second && !compatible && best.conf - second.conf < 0.1 && second.conf >= FILL;
  return {
    value: best.conf >= FILL ? best.value : "",
    sure: best.conf >= SURE && !contested,
    source: best.sources[0],
    options,
  };
}
