/**
 * The post of a job at the employer itself, and its number.
 *
 * Job sites link to the employer or to the tool of its HR department, often through an address
 * of their own that counts the clicks. The address there usually holds the number of the post.
 * The same rules are in jobmarmot/identifiers.py; tests/link_cases.json checks both.
 */

import { TRACKING } from "./model.js";

/** Sites that publish the posts of others. */
const JOB_BOARDS = new RegExp("(^|\\.)(linkedin\\.com|indeed\\.[a-z.]+|jobup\\.ch|jobs\\.ch|jobscout24\\.ch|" +
  "alpha\\.ch|jobagent\\.ch|job-room\\.ch|jobcloud\\.ch|jobwinner\\.ch|topjobs\\.ch|ictjobs\\.ch|glassdoor\\.[a-z.]+|" +
  "monster\\.[a-z.]+|xing\\.com|stepstone\\.[a-z.]+|academics\\.[a-z]+|euraxess\\.ec\\.europa\\.eu|" +
  "welcometothejungle\\.com|talent\\.com|jooble\\.org|adzuna\\.[a-z.]+|careerjet\\.[a-z]+|experteer\\.[a-z]+|" +
  "efinancialcareers\\.[a-z.]+|google\\.[a-z.]+)$");

/** Sites a page links to beside the post: networks, applications, help. */
const NOT_A_POST = /(^|\.)(facebook|instagram|youtube|youtu|twitter|x|tiktok|whatsapp|wa|apple|kununu|wikipedia|microsoft|onetrust|cookiebot|licdn)\.(com|be|me|org|net)$/;

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-/i;
const NAMED = /^(job_?id|gh_jid|career_job_req_id|job_?(req|requisition)(_?id)?|req_?id|requisition_?id|vacancy_?(id|no|nr)?|position_?id|stellen_?(id|nr)|offer_?id|offre_?id|job_?(nr|no|ref)|ref(erence|erenz|nr|no|_?id)?|jid|yid)$/i;
const PLACE = /job|career|karriere|carriere|vacan|stelle|emploi|position|offre|offer|lavor|recruit|posting/i;

const LABELLED = new RegExp("(?:^|[^\\p{L}\\d])(?:job[ -]?(?:id|ref(?:erence)?|nr|no|number|code)|" +
  "req(?:uisition)?[ .-]?(?:id|nr|no|number)|n[°o]\\.? de r[ée]f[ée]rence|" +
  "r[ée]f[ée]rence(?: (?:de l['’]annonce|du poste|de l['’]offre|interne|number|no|n°))?|r[ée]f(?:-?nr)?|" +
  "referenz(?:-?(?:nummer|nr|code))?|kennziffer|stellen-?(?:nummer|nr|id)|vacancy (?:id|no|number)|" +
  "(?:numero di )?riferimento)(?!\\p{L})\\.?\\s*[:#]?\\s*([A-Z0-9][\\w./$-]{2,29})", "giu");

function parse(url) {
  try {
    const u = new URL(url);
    return /^https?:$/.test(u.protocol) ? u : null;
  } catch {
    return null;
  }
}

/** Whether an address belongs to a site that publishes the posts of others. */
export const isJobBoard = (url) => JOB_BOARDS.test(parse(url)?.hostname ?? "");

/**
 * The address a job site sends the visitor to, without what counts the clicks.
 * @returns {string} "" when it leads to no other site.
 */
export function employerLink(url) {
  let u = parse(url);
  for (let i = 0; u && i < 4 && JOB_BOARDS.test(u.hostname); i++) {
    u = parse(["url", "q", "u", "target", "redirect", "redirectUrl", "externalUrl"]
      .map((k) => u.searchParams.get(k)).find((v) => /^https?:/.test(v ?? "")) ?? "");
  }
  if (!u || JOB_BOARDS.test(u.hostname) || NOT_A_POST.test(u.hostname)) return "";
  const drop = [...u.searchParams.keys()].filter((k) => TRACKING.test(k) || /^(gh_src|lever-source.*|jobsource|sid)$/i.test(k));
  for (const k of drop) u.searchParams.delete(k);
  return u.href;
}

/** A number of a post, or "" for a date, a UUID or anything too short. */
function plausible(text) {
  const value = text.replace(/[./-]+$/, "");
  const digits = value.replace(/\D/g, "").length;
  if (value.length > 30 || UUID.test(value) || /^(19|20)\d\d$/.test(value)) return "";
  if (/^\d{1,2}[./-]\d{1,2}([./-]\d{2,4})?$|^\d{4}-\d\d-\d\d$/.test(value)) return "";
  return digits >= (/[A-Z]/i.test(value) ? 3 : 4) && /^[\w.$/-]+$/.test(value) ? value : "";
}

/**
 * The number of a post in its address.
 * @returns {{value: string, conf: number}} conf as in content/extract.js; value "" if none.
 */
export function refFromUrl(url) {
  const none = { value: "", conf: 0 };
  const u = parse(url);
  if (!u || JOB_BOARDS.test(u.hostname)) return none;
  const inHash = parse("https://x/" + u.hash.replace(/^#[!/]*/, ""));
  for (const [key, text] of [...u.searchParams, ...inHash.searchParams]) {
    const value = NAMED.test(key) ? plausible(text) : "";
    if (value) return { value, conf: 0.85 };
  }
  const path = decodeURI(u.pathname + "/" + inHash.pathname);
  const known = /myworkday(jobs|site)\.com$/.test(u.hostname) ? path.match(/_([A-Z]{0,4}[-_]?\d{3,}(?:-\d+)?)(?:\/|$)/)
    : /greenhouse\.io$/.test(u.hostname) ? path.match(/\/jobs\/(\d{5,})/)
      : /smartrecruiters\.com$/.test(u.hostname) ? path.match(/\/(\d{9,})(?:-|\/|$)/)
        : path.match(/\/Vacancies\/(\d{2,})\//i);
  if (known) return { value: known[1], conf: 0.85 };
  if (PLACE.test(u.hostname + path)) {
    const numbers = path.split("/").filter((s) => !UUID.test(s))
      .flatMap((s) => [...s.matchAll(/(?<![\da-f])\d{4,12}(?![\da-f])/gi)].map((m) => plausible(m[0]))).filter(Boolean);
    if (numbers.length) return { value: numbers.at(-1), conf: 0.6 };
  }
  return none;
}

/** The number of a post in its text: "Job ID: 12345", "Stellennummer 12345", "JRQ$540-12345". */
export function refFromText(text) {
  const federal = text.match(/JRQ\$?\d{3}-\d{4,6}/);
  if (federal) return federal[0];
  for (const m of text.matchAll(LABELLED)) {
    const value = plausible(m[1]);
    if (value) return value;
  }
  return "";
}

/**
 * Add the address at the employer and the number of the post to what content/extract.js read.
 * @param {object} page Its result, changed in place.
 */
export function readLinks(page) {
  const add = (field, value, conf, source) => {
    if (value) (page.fields[field] ??= []).push({ value, conf, source });
  };
  if (isJobBoard(page.url)) {
    const best = new Map();
    for (const { url, apply } of page.links ?? []) {
      const link = employerLink(url);
      const conf = !link ? 0 : apply ? 0.9 : refFromUrl(link).value ? 0.55 : 0;
      if (conf > (best.get(link) ?? 0)) best.set(link, conf);
    }
    for (const [link, conf] of best) add("post_url", link, conf, "page:apply");
    const [sure] = [...best].filter(([, conf]) => conf >= 0.8);
    if (sure) {
      const { value, conf } = refFromUrl(sure[0]);
      add("ref", value, conf, "page:link");
    }
  } else {
    const { value, conf } = refFromUrl(page.url);
    add("ref", value, conf, "page:address");
  }
  add("ref", refFromText(page.fields.description?.[0]?.value ?? ""), 0.7, "page:text");
  return page;
}
