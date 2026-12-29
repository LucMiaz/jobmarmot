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
 *                 lib/headings.js, theme: "system" | "light" | "dark" }.
 */

import "./lib/browser.js";
import { findSimilar, toCsv, today } from "./lib/model.js";
import { call, hello } from "./lib/bridge.js";
import { serve } from "./lib/messages.js";

const DEFAULTS = { mode: "app", autoCsv: true, palette: "simple", theme: "system" };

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
  const done = (await area.get("jobroom")).jobroom ?? {};
  let prepared = { month: "", entries: [] };
  if ((await settings()).mode === "app") {
    try {
      const { month, entries: rows } = await call("jobroom");
      prepared = { month, entries: rows };
    } catch (e) {
      // An application older than 1.1 does not know the command; the records
      // are still offered. "fromHost" is unset when it cannot be reached.
      if (!e.fromHost) return { prepared, done, records: await dated(), error: e.message };
    }
  }
  return { prepared, done, records: await dated(), error: "" };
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
  similar: async ({ record }) => findSimilar(record, (await list()).records),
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
