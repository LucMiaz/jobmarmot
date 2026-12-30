/**
 * Background script: the only place that writes data.
 *
 * Three kinds of entries live in storage.local:
 *
 *   draft:<uid>   edits not saved yet. The popup sends every keystroke here,
 *                 because the browser destroys the popup as soon as the user
 *                 clicks elsewhere;
 *   rec:<uid>     saved records the application has not received. In "app"
 *                 mode they are sent as soon as it answers; in "csv" mode they
 *                 stay here and the CSV file is made from them;
 *   settings      { mode: "app" | "csv", autoCsv: boolean, palette: one of PALETTES in
 *                 lib/headings.js, theme: "system" | "light" | "dark",
 *                 jrWorkload, jrPercent, jrContact: see JOBROOM_DEFAULTS in lib/jobroom.js;
 *                 only used in "csv" mode, as the application has its own;
 *                 readEmployer: whether the application reads the employer's page of a post }.
 *
 * The month chosen on the Job-Room and the entries filled in there are kept as well, and
 * "apart", the pairs of similar records that the user has called different jobs.
 */

import "./lib/browser.js";
import { canonicalUid, findSimilar, toCsv, today } from "./lib/model.js";
import { call, callAlone, hello } from "./lib/bridge.js";
import { JOBROOM_DEFAULTS } from "./lib/jobroom.js";
import { findPairs, mergeRecords, pairKey } from "./lib/merge.js";
import { serve } from "./lib/messages.js";

const DEFAULTS = { mode: "app", autoCsv: true, palette: "simple", theme: "system",
  jrWorkload: JOBROOM_DEFAULTS.workload, jrPercent: JOBROOM_DEFAULTS.percent, jrContact: false,
  readEmployer: true };

/** Path of the CSV file, below the download folder. */
const CSV_PATH = "jobmarmot/postulations.csv";

const area = browser.storage.local;

async function settings() {
  return { ...DEFAULTS, ...(await area.get("settings")).settings };
}

/** Entries of storage.local whose key starts with *prefix*, without it. */
async function entries(prefix) {
  const all = await area.get(null);
  return Object.entries(all).filter(([k]) => k.startsWith(prefix)).map(([, v]) => v);
}

// ── Drafts ─────────────────────────────────────────────────────────────

/**
 * uids saved or dropped since a given edit number. A keystroke sent just
 * before "save" may arrive after it and must not bring the draft back.
 */
const closed = new Map();

async function setDraft({ uid, draft }) {
  if (draft.session === closed.get(uid)) return;
  await area.set({ [`draft:${uid}`]: { ...draft, uid, updated: Date.now() } });
  await badge();
}

async function dropDraft({ uid, session }) {
  if (session) closed.set(uid, session);
  await area.remove(`draft:${uid}`);
  await badge();
}

/** Show the number of drafts on the button, as a reminder. */
async function badge() {
  const n = (await entries("draft:")).length;
  await browser.action.setBadgeText({ text: n ? String(n) : "" });
  await browser.action.setBadgeBackgroundColor({ color: "#8a4b00" });
  await browser.action.setBadgeTextColor({ color: "#ffffff" });
  await browser.action.setTitle({
    title: browser.i18n.getMessage("actionTitle") +
      (n ? ` — ${browser.i18n.getMessage("draftCount", [String(n)])}` : ""),
  });
}

// ── Records ────────────────────────────────────────────────────────────

let flushing = null;

/**
 * Send the waiting records to the application. Concurrent calls share one run.
 * @returns {Promise<{left: number, error: string}>} What could not be sent.
 */
function flush() {
  flushing ??= (async () => {
    let error = "";
    try {
      if ((await settings()).mode !== "app") return { left: 0, error };
      for (const rec of await entries("rec:")) {
        try {
          await call("upsert", { record: rec });
        } catch (e) {
          error = e.message;
          // Unreachable: the next ones would fail as well.
          if (!e.fromHost) break;
          continue;
        }
        // Keep it if it was edited again while it was being sent.
        const key = `rec:${rec.uid}`;
        const now = (await area.get(key))[key];
        if (now?.updated_at === rec.updated_at) await area.remove(key);
      }
      return { left: (await entries("rec:")).length, error };
    } finally {
      flushing = null;
    }
  })();
  return flushing;
}

async function save({ record, session }) {
  const stamp = new Date().toISOString();
  const rec = { date_saved: today(), created_at: stamp, ...record, updated_at: stamp };
  // Stored in Firefox first, so nothing is lost whatever happens next.
  await area.set({ [`rec:${rec.uid}`]: rec });
  await dropDraft({ uid: rec.uid, session });
  const { mode, autoCsv } = await settings();
  if (mode === "csv") {
    if (!autoCsv) return { where: "local" };
    try {
      await exportCsv();
      return { where: "csv" };
    } catch (e) {
      return { where: "local", error: e.message };
    }
  }
  const { error } = await flush();
  const key = `rec:${rec.uid}`;
  return (await area.get(key))[key] ? { where: "queued", error } : { where: "app" };
}

/** The saved record *uid*: waiting in Firefox, else in the application. */
async function load({ uid }) {
  const key = `rec:${uid}`;
  const local = (await area.get(key))[key];
  if (local) return { record: local };
  if ((await settings()).mode !== "app") return { record: null };
  try {
    return { record: (await call("get", { uid })).record };
  } catch (e) {
    return { record: null, error: e.message };
  }
}

/**
 * The uid under which the page *uid* is saved: another one if two records were merged, since only
 * one of their uids stays.
 */
async function resolve({ uid }) {
  const [draft, rec] = [`draft:${uid}`, `rec:${uid}`];
  const here = await area.get([draft, rec]);
  if (here[draft] || here[rec]) return uid;
  const { records } = await list();
  if (records.some((r) => r.uid === uid)) return uid;
  for (const r of records) if (r.url && await canonicalUid(r.url) === uid) return r.uid;
  return uid;
}

/** Pairs of saved records that may be the same job; only those of *uid* if it is given. */
async function pairs({ uid = "" }) {
  const { apart = [] } = await area.get("apart");
  return findPairs((await list()).records, new Set(apart), uid);
}

/** The user says that two records are different jobs. */
async function setApart({ uids }) {
  const { apart = [] } = await area.get("apart");
  await area.set({ apart: [...new Set([...apart, pairKey(...uids)])] });
}

/** Make one record out of two; see mergeRecords() in lib/merge.js. */
async function merge({ uids }) {
  const { mode, autoCsv } = await settings();
  if (mode === "app") {
    // What still waits here would come back after the merge.
    const { left, error } = await flush();
    if (left) return { ok: false, error };
  }
  const found = [];
  for (const uid of uids) {
    const { record, error } = await load({ uid });
    if (!record) return { ok: false, error: error ?? "" };
    found.push(record);
  }
  const { record, drop } = mergeRecords(...found);
  if (mode === "app") {
    try {
      await call("merge", { record, drop });
    } catch (e) {
      return { ok: false, error: e.message };
    }
  } else {
    await area.set({ [`rec:${record.uid}`]: { ...record, updated_at: new Date().toISOString() } });
    await area.remove(`rec:${drop}`);
    if (autoCsv) await exportCsv();
  }
  await dropDraft({ uid: drop });
  const done = (await area.get("jobroom")).jobroom ?? {};
  if (done[drop]) await area.set({ jobroom: { ...done, [record.uid]: done[record.uid] ?? done[drop] } });
  return { ok: true, uid: record.uid };
}

/**
 * What the employer's page adds to a post of a job site. The application reads the page, if the
 * site allows programs to do so: the extension has no right to read other pages than the open one.
 *
 * @returns {Promise<{found: object, error: string} | null>} null if this is turned off.
 */
async function employer({ record }) {
  const { mode, readEmployer } = await settings();
  if (mode !== "app" || !readEmployer) return null;
  try {
    const { found, error } = await callAlone("employer", { record });
    return { found, error };
  } catch {
    return null; // not linked, which the popup says already, or older than 1.16
  }
}

/** Every saved record without its long texts, the latest first. */
async function list() {
  const byUid = new Map();
  let error = "";
  if ((await settings()).mode === "app") {
    try {
      for (const r of (await call("list")).records) byUid.set(r.uid, r);
    } catch (e) {
      error = e.message;
    }
  }
  for (const r of await entries("rec:")) byUid.set(r.uid, { ...r, waiting: true });
  const records = [...byUid.values()]
    .sort((a, b) => (b.updated_at || "").localeCompare(a.updated_at || ""));
  return { records, error };
}

/**
 * What the popup offers on the Job-Room: the month prepared by the
 * application, the records with a date of application, and when each entry was
 * filled in.
 */
async function jobroom() {
  const { jobroom: done = {}, jobroomMonth: choice = null } = await area.get(["jobroom", "jobroomMonth"]);
  const { mode, jrWorkload, jrPercent, jrContact } = await settings();
  let options = { workload: jrWorkload, percent: jrPercent,
    contact: jrContact ? browser.i18n.getMessage("noContact") : "" };
  let prepared = { month: "", entries: [] };
  if (mode === "app") {
    options = JOBROOM_DEFAULTS;
    try {
      const { month, entries: rows, options: own } = await call("jobroom");
      prepared = { month, entries: rows };
      options = own ?? options; // an application older than 1.16 has none
    } catch (e) {
      // An application older than 1.1 does not know the command; the records
      // are still offered. "fromHost" is unset when it cannot be reached.
      if (!e.fromHost) return { prepared, done, choice, options, records: await dated(), error: e.message };
    }
  }
  return { prepared, done, choice, options, records: await dated(), error: "" };
}

/** What the application has left for the chat of an AI; null if there is nothing. */
async function chat() {
  if ((await settings()).mode !== "app") return null;
  try {
    const { chat: left } = await call("chat");
    return left && { ...left, done: (await area.get("chatDone")).chatDone === left.id };
  } catch {
    return null; // not linked, which the popup says already, or older than 1.8
  }
}

const dated = async () => (await list()).records.filter((r) => r.date_applied);

async function remove({ uid }) {
  if ((await settings()).mode === "app") {
    try {
      await call("delete", { uid });
    } catch (e) {
      return { ok: false, error: e.message };
    }
  }
  await area.remove(`rec:${uid}`);
  await dropDraft({ uid });
  if ((await settings()).mode === "csv" && (await settings()).autoCsv) await exportCsv();
  return { ok: true };
}

// ── CSV ────────────────────────────────────────────────────────────────

/** Write every record kept in Firefox to CSV_PATH, replacing the file. */
async function exportCsv() {
  const records = (await entries("rec:"))
    .sort((a, b) => (a.created_at || "").localeCompare(b.created_at || ""));
  // The service worker of Chrome has no createObjectURL, and Firefox does not
  // download "data:" addresses.
  const blob = typeof URL.createObjectURL === "function";
  const url = blob ? URL.createObjectURL(new Blob([toCsv(records)], { type: "text/csv" }))
    : `data:text/csv;charset=utf-8,${encodeURIComponent(toCsv(records))}`;
  try {
    const id = await browser.downloads.download({
      url, filename: CSV_PATH, conflictAction: "overwrite", saveAs: false,
    });
    await finished(id);
  } finally {
    if (blob) URL.revokeObjectURL(url);
  }
  return { count: records.length, path: CSV_PATH };
}

/** Wait for a download to end. */
function finished(id) {
  return new Promise((resolve, reject) => {
    const check = (item) => {
      if (item.state === "complete" || item.state === "interrupted") {
        browser.downloads.onChanged.removeListener(onChanged);
        if (item.state === "complete") resolve();
        else reject(new Error(item.error || "interrupted"));
      }
    };
    const onChanged = (delta) => {
      if (delta.id === id && delta.state) {
        check({ state: delta.state.current, error: delta.error?.current });
      }
    };
    browser.downloads.onChanged.addListener(onChanged);
    // It may have ended before the listener was added.
    browser.downloads.search({ id }).then(([item]) => item && check(item));
  });
}

// ── Messages from the pages of the extension ───────────────────────────

const handlers = {
  "draft:set": setDraft,
  "draft:drop": dropDraft,
  "draft:get": async ({ uid }) => (await area.get(`draft:${uid}`))[`draft:${uid}`] ?? null,
  "draft:list": () => entries("draft:"),
  save,
  load,
  list,
  remove,
  resolve,
  pairs,
  apart: setApart,
  merge,
  employer,
  similar: async ({ record }) => {
    const { apart = [] } = await area.get("apart");
    return findSimilar(record, (await list()).records.filter((r) => !apart.includes(pairKey(r.uid, record.uid))));
  },
  flush,
  "csv:export": exportCsv,
  "settings:get": settings,
  "settings:set": async ({ values }) => {
    await area.set({ settings: { ...(await settings()), ...values } });
    return settings();
  },
  hello,
  jobroom,
  "jobroom:done": async ({ uid, date }) => {
    const done = (await area.get("jobroom")).jobroom ?? {};
    await area.set({ jobroom: { ...done, [uid]: date } });
  },
  // "prepared" is the month the application had prepared when the user chose.
  "jobroom:month": ({ month, prepared }) => area.set({ jobroomMonth: { month, prepared } }),
  chat,
  "chat:done": ({ id }) => area.set({ chatDone: id }),
  // Which source the user preferred for each field of a site; see editor.js.
  "learn:get": async ({ host }) => (await area.get("learned")).learned?.[host] ?? {},
  "learn:set": async ({ host, choices }) => {
    const learned = (await area.get("learned")).learned ?? {};
    learned[host] = { ...learned[host], ...choices };
    await area.set({ learned });
  },
};

serve(handlers);

browser.runtime.onStartup.addListener(() => {
  badge();
  flush();
});
browser.runtime.onInstalled.addListener(({ reason }) => {
  badge();
  if (reason === "install") browser.runtime.openOptionsPage();
});
