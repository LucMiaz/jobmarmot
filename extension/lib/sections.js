/**
 * The parts of a job description, to show them in colour.
 *
 * The same as numbered() in jobmarmot/posts.py and sections() in jobmarmot/headings.py;
 * tests/section_cases.json checks both.
 */

import { ICONS, KINDS, OWN } from "./headings.js";

const PATTERNS = Object.entries(KINDS).map(([kind, pattern]) => [kind, new RegExp(pattern)]);
const BULLET = /^\s*[•·▪●◦‣–—*-]\s+(?=\S)/;

/** A text without capitals and accents. */
const fold = (text) => text.toLowerCase().replaceAll("ß", "ss").normalize("NFKD").replace(/\p{Mn}/gu, "");

const ICON = new RegExp(`[ \\t]*${ICONS}[ \\t]*`, "g");

/** A text without the names of icons; the same as without_icons() in jobmarmot/models.py. */
export function withoutIcons(text) {
  const out = text.split("\n").flatMap((line) => {
    const rest = line.replace(ICON, " ");
    if (rest === line) return [line];
    return /[^ \t\r•·–|-]/.test(rest) ? [rest.trim()] : [];
  });
  return out.join("\n").replace(/\n{3,}/g, "\n\n");
}

/** The kind of section below a heading; "" if it is not recognised. */
export function kindOf(heading) {
  const folded = fold(heading);
  return PATTERNS.find(([, pattern]) => pattern.test(folded))?.[0] ?? "";
}

/**
 * The lines of a description that hold something.
 * @param {string} text
 * @returns {{form: "head"|"bullet"|"text", kind: string, line: string}[]}
 */
export function sections(text) {
  const lines = withoutIcons(text).split("\n").map((line) => line.trim());
  const out = [];
  let kind = "";
  lines.forEach((line, i) => {
    if (!line) return;
    const bullet = line.match(BULLET);
    if (bullet) {
      out.push({ form: "bullet", kind, line: line.slice(bullet[0].length) });
      return;
    }
    const next = lines.slice(i + 1).find(Boolean) ?? "";
    const starts = i === 0 || !lines[i - 1] || BULLET.test(lines[i - 1]);
    const short = line.length <= 80 && line.split(/\s+/).length <= 10 && /\p{L}/u.test(line)
      && !/[.,;!]$|https?:|@/.test(line);
    const head = OWN.includes(line) || (next && starts && short
      && (BULLET.test(next) || /[:?]$/.test(line) || (next.length > 40 && next.length > 2 * line.length)));
    if (head) kind = kindOf(line);
    out.push({ form: head ? "head" : "text", kind, line });
  });
  return out;
}

/** Elements that show a description: one block for each section. */
export function draw(text) {
  const blocks = [];
  let block = null;
  let list = null;
  const add = (tag, line, parent) => {
    const el = document.createElement(tag);
    el.textContent = line;
    parent.append(el);
  };
  for (const { form, kind, line } of sections(text)) {
    if (!block || form === "head") {
      block = document.createElement("section");
      if (kind) block.dataset.kind = kind;
      blocks.push(block);
      list = null;
    }
    if (form === "bullet") {
      if (!list) {
        list = document.createElement("ul");
        block.append(list);
      }
      add("li", line, list);
    } else {
      list = null;
      add(form === "head" ? "h3" : "p", line, block);
    }
  }
  return blocks;
}
