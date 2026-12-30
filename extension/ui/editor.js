/**
 * The form of one application, and the list of all of them.
 *
 * The page runs in two places: as the popup of the toolbar button, and in a
 * tab of its own (?tab=1), which stays open when the user clicks elsewhere.
 *
 * The browser destroys the popup without warning, so nothing may wait for a
 * "save" or for the popup to close: every change goes to the background
 * script at once and comes back when the form is opened again.
 */

import "../lib/browser.js";
import { composeAddress, PARTS, partsOf, splitAddress } from "../lib/address.js";
import { fillChat, sameSite } from "../lib/chat.js";
import { send } from "../lib/messages.js";
import { canonicalUid, FIELDS, STATUSES, statusFromDates, today } from "../lib/model.js";
import { fillPage, isJobRoom, toJobRoom } from "../lib/jobroom.js";
import { COUNTRIES } from "../lib/countries.js";
import { isJobBoard, readLinks } from "../lib/links.js";
import { draw, withoutIcons } from "../lib/sections.js";
import { mergeFrames, suggest, SURE } from "../lib/suggest.js";
import { t, translate } from "../lib/i18n.js";

const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
const inTab = params.has("tab");

/** Fields the page reader fills. The others come only from the user. */
const READABLE = ["title", "company", "location", "contact", "contact_info", "rate", "ref",
  "description", "date_applied", "post_url"];

/** Date set to today when the user picks a status. An interview is usually ahead. */
const DATE_OF_STATUS = { applied: "date_applied", rejected: "date_rejected", hired: "date_hired" };

/** Kind of control per field; a text input when absent. */
const CONTROLS = {
  status: { tag: "select", options: STATUSES.map((s) => [s, `status_${s}`]) },
  // The values are those of the ORP form, whatever the language shown.
  mode: { tag: "select", options: [["électronique", "mode_online"], ["lettre", "mode_letter"],
    ["visite", "mode_visit"], ["téléphone", "mode_phone"]] },
  assigned: { tag: "select", options: [["non", "no"], ["oui", "yes"]] },
  date_applied: { type: "date" },
  date_interview: { type: "date" },
  date_rejected: { type: "date" },
  date_hired: { type: "date" },
  // Names in the language of the browser; the value is the ISO code.
  country: { tag: "select", names: () => {
    const names = new Intl.DisplayNames([browser.i18n.getUILanguage(), "en"], { type: "region" });
    return [["", ""], ["CH", names.of("CH")], ...Object.keys(COUNTRIES).filter((c) => c !== "CH")
      .map((c) => [c, names.of(c)]).sort((a, b) => a[1].localeCompare(b[1]))];
  } },
  url: { type: "url" },
  post_url: { type: "url" },
  description: { tag: "textarea" },
  notes: { tag: "textarea" },
};

/**
 * What is being edited:
 *   uid, values     the record;
 *   toCheck         fields whose value the user has not confirmed;
 *   options         suggestions per field;
 *   edited          whether there is something to save;
 *   session         number of this edit, see "closed" in background.js;
 *   reading         promise while the employer's page is read, else unset.
 */
let state = null;

// ── Form ───────────────────────────────────────────────────────────────

const control = (field) => document.querySelector(`[name="${field}"]`);

/** Create the label and control of every data-field element. */
function buildForm() {
  for (const box of document.querySelectorAll("[data-field]")) {
    const field = box.dataset.field;
    const kind = CONTROLS[field] ?? {};
    const label = document.createElement("label");
    label.htmlFor = `f-${field}`;
    label.textContent = t(`field_${field}`);
    // The title of their section already says it.
    if (field === "description" || field === "notes") label.className = "unseen";
    const input = document.createElement(kind.tag ?? "input");
    input.id = `f-${field}`;
    input.name = field;
    if (kind.type) input.type = kind.type;
    for (const [value, key] of kind.options ?? []) input.add(new Option(t(key), value));
    for (const [value, name] of kind.names?.() ?? []) input.add(new Option(name, value));
    if (kind.type === "date") {
      const row = document.createElement("div");
      row.className = "label-line";
      const now = button(t("today"), () => edit(field, today()), "link");
      // Four buttons say "today"; a screen reader needs to know which is which.
      now.setAttribute("aria-label", `${label.textContent}: ${t("today")}`);
      row.append(label, now);
      box.append(row, input);
    } else {
      box.append(label, input);
    }
    if (field === "description") {
      const view = document.createElement("div");
      view.id = "description-view";
      const turn = button("", () => {
        reading = !reading;
        renderDescription();
        if (!reading) input.focus();
      }, "link");
      turn.id = "description-turn";
      box.prepend(turn, view);
    }
    // "input" also fires for pasted text, date pickers and lists.
    input.addEventListener("input", () => edit(field, input.value, { fromControl: true }));
  }
}

/** Whether the description is shown in colour; otherwise it can be changed. */
let reading = true;

/** Show the description with its sections, unless it is empty, to be checked or being changed. */
function renderDescription() {
  const text = state.values.description ?? "";
  const possible = !!text.trim() && !state.toCheck.has("description");
  const shown = reading && possible;
  $("description-view").hidden = !shown;
  control("description").hidden = shown;
  $("description-turn").hidden = !possible;
  $("description-turn").textContent = t(shown ? "change" : "read");
  if (shown) $("description-view").replaceChildren(...draw(text));
}

/**
 * The line around the page: "no" while something is not saved, "yes" once it is, "waiting" if
 * the application does not have it yet, "" before there is anything to save.
 */
function showSaved(saved) {
  document.body.dataset.saved = saved;
}

function button(text, onClick, className = "") {
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = text;
  b.className = className;
  b.addEventListener("click", onClick);
  return b;
}

/** Change one field, on behalf of the user, and keep the draft. */
function edit(field, value, { fromControl = false } = {}) {
  state.values[field] = value;
  state.toCheck.delete(field);
  if (field === "description" && fromControl) reading = false; // not while it is typed
  if (!fromControl) control(field).value = value;
  if (field === "location" || PARTS.includes(field)) keepAddress(field);
  if (field === "status") {
    const date = DATE_OF_STATUS[value];
    if (date && !state.values[date]) {
      state.values[date] = today();
      control(date).value = today();
    }
  } else if (field.startsWith("date_") && state.values.status !== "withdrawn") {
    state.values.status = statusFromDates(state.values);
    control("status").value = state.values.status;
  }
  keepDraft();
  renderChecks();
}

/** Bring the line of the address and its fields in step after a change of *field*. */
function keepAddress(field) {
  const { values } = state;
  if (field === "location") Object.assign(values, splitAddress(values.location));
  else values.location = composeAddress(values, values.location);
  for (const other of ["location", ...PARTS]) {
    if (other !== field) control(other).value = values[other];
  }
}

/** Send the current edits to the background script, now. */
function keepDraft() {
  state.edited = true;
  send("draft:set", {
    uid: state.uid,
    draft: { values: state.values, toCheck: [...state.toCheck], options: state.options,
      stored: state.stored, session: state.session },
  }).catch((e) => showMessage("bad", t("draftFailed", e.message)));
  renderActions();
}

function renderActions() {
  $("draft-state").textContent = state.edited ? t("draftKept") : "";
  if (state.edited) showSaved("no");
  $("discard").hidden = !state.edited;
  $("delete").hidden = !state.stored;
}

/** Show which fields are to be checked, with their suggestions. */
function renderChecks() {
  for (const box of document.querySelectorAll("[data-field]")) {
    const field = box.dataset.field;
    box.querySelectorAll(".check-line, .chips").forEach((e) => e.remove());
    const check = state.toCheck.has(field);
    box.classList.toggle("check", check);
    const input = control(field);
    if (check) {
      const line = document.createElement("div");
      line.className = "check-line";
      line.id = `c-${field}`;
      const text = document.createElement("span");
      text.textContent = t(state.values[field] ? "toCheck" : "toFill");
      line.append(text);
      if (state.values[field]) line.append(button(t("correct"), () => edit(field, state.values[field])));
      box.append(line);
      input.setAttribute("aria-describedby", line.id);
    } else {
      input.removeAttribute("aria-describedby");
    }
    const others = (state.options[field] ?? []).filter((o) => o.value !== state.values[field]);
    if (others.length && (check || !state.values[field])) {
      const chips = document.createElement("div");
      chips.className = "chips";
      for (const o of others) {
        const b = button(o.value.slice(0, 80), () => edit(field, o.value));
        b.title = o.value.slice(0, 600);
        chips.append(b);
      }
      box.append(chips);
    }
  }
  control("status").dataset.status = state.values.status;
  renderDescription();
  // A field to check must not stay hidden in the closed section.
  if ([...state.toCheck].some((f) => $("more").contains(control(f)))) $("more").open = true;
}

function showForm() {
  reading = true;
  showSaved("");
  for (const field of FIELDS) {
    const input = control(field);
    if (input) input.value = state.values[field] ?? "";
  }
  show("form");
  renderChecks();
  renderActions();
}

/** Show one of the views: "form", "list", "jobroom" or "chat". */
function show(view) {
  $("loading").hidden = true;
  $("chat-view").hidden = view !== "chat";
  $("show-chat").setAttribute("aria-pressed", String(view === "chat"));
  $("jobroom-view").hidden = view !== "jobroom";
  $("show-jobroom").setAttribute("aria-pressed", String(view === "jobroom"));
  $("form-view").hidden = view !== "form";
  $("list-view").hidden = view !== "list";
  $("actions").hidden = view !== "form";
  if (view !== "form") tellEmployer();
  $("show-form").hidden = !state;
  $("show-form").setAttribute("aria-pressed", String(view === "form"));
  $("show-list").setAttribute("aria-pressed", String(view === "list"));
}

/** Add a message above the form. Buttons are [text, action] pairs. */
function showMessage(kind, text, buttons = [], id = "") {
  if (id) document.getElementById(id)?.remove();
  const p = document.createElement("div");
  p.className = `notice ${kind}`;
  p.id = id;
  p.textContent = text;
  if (buttons.length) {
    p.append(document.createElement("br"),
      ...buttons.map(([label, action]) => button(label, () => { p.remove(); action(); })));
  }
  $("messages").append(p);
  p.scrollIntoView({ block: "nearest" });
}

// ── Opening a record ───────────────────────────────────────────────────

const emptyValues = () => ({
  ...Object.fromEntries(FIELDS.map((f) => [f, ""])),
  status: "saved", mode: "électronique", assigned: "non",
});

/** Start editing: a draft if there is one, else the saved record, else the page. */
async function openRecord(uid, page = null, twin = false) {
  if (page && !twin) uid = await send("resolve", { uid });
  const draft = await send("draft:get", { uid });
  const session = Date.now();
  $("messages").replaceChildren();
  tellEmployer();
  if (draft) {
    state = { uid, values: draft.values, toCheck: new Set(draft.toCheck), options: draft.options,
      stored: draft.stored, edited: true, session, page };
    Object.assign(state.values, partsOf(state.values)); // a draft of before version 1.16
    showForm();
    showMessage("", t("draftRestored", new Date(draft.updated).toLocaleString()));
    return;
  }
  const { record, error } = await send("load", { uid });
  state = { uid, values: { ...emptyValues(), ...record, uid }, toCheck: new Set(), options: {},
    stored: !!record, edited: false, session, page };
  Object.assign(state.values, partsOf(state.values));
  const added = page ? await fillFromPage(page, twin) : [];
  showForm();
  if (record) showMessage("good", t("alreadySaved", t(`status_${record.status}`)));
  if (record && added.length) {
    keepDraft();
    showMessage("warn", t("completed", added.map((f) => t(`field_${f}`)).join(", ")));
  }
  // Without the application, an earlier version of the record may exist.
  if (error) showMessage("warn", t("cannotCheckSaved"));
  // Sure of the description means that the post is in the page itself.
  const frame = page?.embedded[0];
  if (!record && frame && !page.fields.description?.some((c) => c.conf >= SURE)) {
    showMessage("warn", t("inFrame", new URL(frame).hostname), [
      [t("openFrame"), async () => { await browser.tabs.create({ url: frame }); window.close(); }],
      [t("stayHere"), () => {}]]);
  }
  if (!record && page) {
    const twin = await send("similar", { record: { ...state.values } });
    if (twin) {
      showMessage("warn", t("similar", `${twin.title} — ${twin.company}`, t(`status_${twin.status}`)),
        [[t("openIt"), () => openRecord(twin.uid, page, true)],
          [t("anotherJob"), () => send("apart", { uids: [uid, twin.uid] })]]);
    }
  }
  if (page) state.reading = readEmployer(state).catch(() => {});
}

/** What the page of an employer can give, and the names of the fields that hold it. */
const FROM_EMPLOYER = ["ref", "location", "contact", "contact_info", "description"];

/** Say something about the employer's page, under the form: above it, the fields would move while one types. */
function tellEmployer(kind = "", text = "", buttons = []) {
  $("employer").hidden = !text;
  $("employer").className = `notice ${kind}`;
  $("employer").replaceChildren(text, ...buttons.map(([label, action]) =>
    button(label, () => { tellEmployer(); action(); })));
}

/**
 * Complete a post of a job site from the employer's page it links to.
 * @param {object} mine The state at the start: the user may open another record meanwhile.
 */
async function readEmployer(mine) {
  const { values } = mine;
  if (!isJobBoard(values.url) || !/^https?:/.test(values.post_url) || isJobBoard(values.post_url) ||
    mine.toCheck.has("post_url")) return;
  if (values.ref && values.street && values.postcode && values.contact && values.description) return;
  tellEmployer("", t("employerReading", URL.canParse(values.post_url) ? new URL(values.post_url).hostname : ""));
  const answer = await send("employer", { record: { ...values } });
  if (state !== mine) return;
  tellEmployer();
  if (!answer) return;
  const added = [];
  for (const field of FROM_EMPLOYER) {
    const value = answer.found[field];
    // The user may have typed something in the meantime. A town gives way to its full address.
    const free = field === "location" ? !values.street && !values.po_box : !values[field] || mine.toCheck.has(field);
    if (!value || !free || value === values[field]) continue;
    values[field] = value;
    control(field).value = value;
    mine.toCheck.delete(field);
    if (field === "location") keepAddress(field);
    added.push(field);
  }
  if (added.length) {
    keepDraft();
    renderChecks();
    tellEmployer("good", t("employerRead", added.map((f) => t(`field_${f}`)).join(", ")));
  } else if (answer.error) {
    tellEmployer("warn", t("employerFailed", answer.error), [
      [t("employerOpen"), async () => { await browser.tabs.create({ url: values.post_url }); window.close(); }],
      [t("stayHere"), () => {}]]);
  }
}

/**
 * Fill the empty fields from the page, and note what to check.
 *
 * @param {object} page From readPage().
 * @param {boolean} [twin] Whether the page shows the same job on another site than the one it was
 *   saved from.
 * @returns {Promise<string[]>} The fields a saved record received.
 */
async function fillFromPage(page, twin = false) {
  const added = [];
  const learned = await send("learn:get", { host: page.host });
  for (const field of READABLE) {
    const s = suggest(page.fields[field], learned[field]);
    // The text the user selected in the page is offered for doubtful fields.
    const selected = page.selection.replace(/\s+/g, " ");
    if (selected && (!s.sure || !s.value) && field !== "date_applied") {
      const value = withoutIcons(field === "description" ? page.selection : selected).trim();
      if (field === "description" || value.length <= 200) {
        s.options.unshift({ value, conf: 1, sources: ["selection"] });
      }
    }
    state.options[field] = s.options;
    if (state.stored) {
      // Only what is certain, since the user may have left the field empty on purpose. "Chur"
      // gives way to an address in the same place; nothing else is replaced.
      const better = field === "location" && s.value && !state.values.postcode && ((there) =>
        there.postcode && (!state.values.town || there.town.toLowerCase()
          .includes(state.values.town.toLowerCase())))(splitAddress(s.value));
      if (s.value && s.sure && field !== "date_applied" && (!state.values[field] || better)) {
        state.values[field] = s.value;
        added.push(field);
      }
      continue;
    }
    if (state.values[field]) continue;
    state.values[field] = s.value;
    const required = field === "title" || field === "company";
    if ((s.value && !s.sure) || (required && !s.value)) state.toCheck.add(field);
  }
  if (added.includes("location") || !state.stored) Object.assign(state.values, splitAddress(state.values.location));
  if (twin && state.values.url && !state.values.post_url && !isJobBoard(page.url) && isJobBoard(state.values.url)) {
    state.values.post_url = page.url;
    added.push("post_url");
  }
  state.values.url ||= page.url;
  state.values.site ||= page.host;
  if (!state.stored) state.values.status = statusFromDates(state.values);
  return added;
}

/** Read the current page; null when the browser does not allow it. */
async function readPage(tab) {
  if (!/^https?:/.test(tab?.url ?? "")) return null;
  const file = { files: ["/content/extract.js"] };
  let results;
  try {
    results = await browser.scripting.executeScript({ target: { tabId: tab.id, allFrames: true }, ...file });
  } catch {
    try {
      results = await browser.scripting.executeScript({ target: { tabId: tab.id }, ...file });
    } catch {
      return null; // a page reserved by the browser, such as its own store
    }
  }
  const pages = results.sort((a, b) => a.frameId - b.frameId).map((r) => r.result).filter(Boolean);
  return pages.length ? readLinks(mergeFrames(pages)) : null;
}

/** Remember which source the user kept, to rank it higher next time. */
async function learn() {
  if (!state.page) return;
  const choices = {};
  for (const field of READABLE) {
    const kept = (state.options[field] ?? []).find((o) => o.value === state.values[field]);
    if (kept && kept.sources[0] !== "selection") choices[field] = kept.sources[0];
  }
  await send("learn:set", { host: state.page.host, choices });
}

// ── Saving ─────────────────────────────────────────────────────────────

async function save(event) {
  event?.preventDefault();
  if (state.reading) {
    // Saved with what the employer's page gives, unless its site is slow.
    $("save").disabled = true;
    await Promise.race([state.reading, new Promise((done) => setTimeout(done, 8000))]);
    $("save").disabled = false;
    state.reading = null;
  }
  for (const field of ["title", "company"]) {
    if (!state.values[field].trim()) {
      state.toCheck.add(field);
      renderChecks();
      showMessage("bad", t("missing", t(`field_${field}`)), [], "msg-save");
      control(field).focus();
      return;
    }
  }
  // A half-typed date reads as "" and would be lost without a word.
  const badDate = [...document.querySelectorAll('input[type="date"]')].find((i) => i.validity.badInput);
  if (badDate) {
    showMessage("bad", t("badDate", t(`field_${badDate.name}`)), [], "msg-save");
    badDate.focus();
    return;
  }
  if (state.toCheck.size) {
    const names = [...state.toCheck].map((f) => t(`field_${f}`)).join(", ");
    showMessage("warn", t("reviewFirst", names), [
      [t("allCorrect"), () => { state.toCheck.clear(); renderChecks(); save(); }],
      [t("letMeCheck"), () => control([...state.toCheck][0]).focus()],
    ], "msg-save");
    return;
  }
  $("save").disabled = true;
  $("save").classList.add("busy");
  try {
    const record = Object.fromEntries(FIELDS.map((f) => [f, (state.values[f] ?? "").trim()]));
    // Set by whoever stores the record.
    for (const f of ["created_at", "updated_at", "date_saved"]) if (!record[f]) delete record[f];
    const { where, error } = await send("save", { record, session: state.session });
    await learn();
    state.edited = false;
    state.stored = true;
    state.session = Date.now();
    $("messages").replaceChildren();
    showSaved(where === "queued" ? "waiting" : "yes");
    if (where === "queued") showMessage("warn", t("savedQueued", error || ""));
    else if (error) showMessage("warn", t("savedNoCsv", error));
    else showMessage("good", t(where === "csv" ? "savedCsv" : where === "app" ? "savedApp" : "savedLocal"));
    renderActions();
    await askMerge("messages", state.uid);
  } catch (e) {
    showMessage("bad", t("saveFailed", e.message));
  } finally {
    $("save").classList.remove("busy");
    $("save").disabled = false;
  }
}

// ── Merging ────────────────────────────────────────────────────────────

/** "Texter — Muster AG (linkedin.com, 03.12.2026)" */
function nameOf(r) {
  const facts = [r.site || (URL.canParse(r.url) ? new URL(r.url).hostname : ""), r.location, formatDate(r.date_applied)];
  return `${r.title || t("untitled")} — ${r.company} (${facts.filter(Boolean).join(", ")})`;
}

/**
 * Ask whether two similar records are the same job, one pair after the other.
 *
 * @param {string} place Id of the element for the question.
 * @param {string} [uid] Only ask about this record.
 */
async function askMerge(place, uid = "") {
  const found = await send("pairs", { uid });
  document.getElementById("msg-merge")?.remove();
  if (!found.length) return;
  const [a, b] = found[0];
  const uids = [a.uid, b.uid];
  const box = document.createElement("div");
  box.className = "notice warn";
  box.id = "msg-merge";
  const names = document.createElement("ul");
  names.append(...[a, b].map((r) => {
    const li = document.createElement("li");
    li.textContent = nameOf(r);
    return li;
  }));
  box.append(t("mergeAsk"), names,
    button(t("mergeYes"), async () => {
      if (uid && state?.edited) { // typed since it was saved: it would be lost
        showMessage("warn", t("mergeSaveFirst"), [], "msg-save");
        return;
      }
      for (const b2 of box.querySelectorAll("button")) b2.disabled = true;
      const answer = await send("merge", { uids });
      box.remove();
      if (!answer.ok) {
        say(place === "messages" ? "messages" : "pairs", "bad", t("mergeFailed", answer.error));
      } else if (uid) {
        await openRecord(answer.uid);
        $("messages").replaceChildren();
        showMessage("good", t("merged"));
        await askMerge(place, answer.uid);
      } else {
        await openList();
      }
    }),
    button(t("mergeNo"), async () => {
      await send("apart", { uids });
      await askMerge(place, uid);
    }));
  $(place).append(box);
}

async function discard() {
  await send("draft:drop", { uid: state.uid, session: state.session });
  await openRecord(state.uid, state.page);
  $("messages").replaceChildren();
}

function askDelete() {
  showMessage("bad", t("deleteAsk"), [
    [t("deleteYes"), async () => {
      const { ok, error } = await send("remove", { uid: state.uid });
      if (!ok) {
        showMessage("bad", t("deleteFailed", error));
        return;
      }
      state = null;
      await openList();
    }],
    [t("cancel"), () => {}],
  ], "msg-delete");
}

// ── List ───────────────────────────────────────────────────────────────

let records = [];

/** Only the records with this status are listed; all if empty. */
let onlyStatus = "";

/** One line of a list. With a *status*, it has its colour and says it in a few words. */
function item(record, info, onOpen, status = "") {
  const li = document.createElement("li");
  if (status) li.dataset.status = status;
  const b = button("", onOpen);
  const title = document.createElement("div");
  title.className = "item-title";
  title.textContent = [record.title || t("untitled"), record.company].filter(Boolean).join(" — ");
  const sub = document.createElement("div");
  sub.className = "item-info";
  if (status) {
    const badge = document.createElement("span");
    badge.className = "badge";
    badge.textContent = t(`badge_${status}`);
    sub.append(badge, " ");
  }
  sub.append(info);
  b.append(title, sub);
  li.append(b);
  return li;
}

const formatDate = (iso) => (iso ? iso.split("-").reverse().join(".") : "");

/** "12.01.2027 · Berne · en attente d'envoi" */
function describe(r) {
  const date = { applied: r.date_applied, interview: r.date_interview, rejected: r.date_rejected,
    hired: r.date_hired }[r.status];
  return [formatDate(date), r.location,
    r.waiting && waitingMatters ? t("waiting") : ""].filter(Boolean).join(" · ");
}

/** Records kept in Firefox are "waiting" only if an application is expected. */
let waitingMatters = true;

function renderList() {
  const words = $("search").value.toLowerCase().split(/\s+/).filter(Boolean);
  const hits = records.filter((r) => {
    if (onlyStatus && r.status !== onlyStatus) return false;
    const text = [r.title, r.company, r.location, r.ref, t(`status_${r.status}`)].join(" ").toLowerCase();
    return words.every((w) => text.includes(w));
  });
  $("records").replaceChildren(...hits.map((r) => item(r, describe(r), () => openRecord(r.uid), r.status)));
  renderFilters();
  $("list-state").textContent = hits.length ? t("count", hits.length) : t("nothing");
}

/** One button for each status there is, with the number of records. */
function renderFilters() {
  const there = STATUSES.filter((s) => records.some((r) => r.status === s));
  $("filters").replaceChildren(...(there.length > 1 ? there : []).map((status) => {
    const n = records.filter((r) => r.status === status).length;
    const b = button(`${t(`badge_${status}`)} ${n}`, () => {
      onlyStatus = onlyStatus === status ? "" : status;
      renderList();
      // The buttons were made again; the keyboard stays where it was.
      document.querySelector(`#filters [data-status="${status}"]`)?.focus();
    });
    b.dataset.status = status;
    b.setAttribute("aria-pressed", String(onlyStatus === status));
    return b;
  }));
}

async function openList() {
  show("list");
  showSaved("");
  onlyStatus = "";
  const drafts = (await send("draft:list")).sort((a, b) => b.updated - a.updated);
  $("drafts").replaceChildren();
  if (drafts.length) {
    const h = document.createElement("h2");
    h.textContent = t("draftCount", drafts.length);
    const ul = document.createElement("ul");
    ul.className = "entries";
    ul.append(...drafts.map((d) => item(d.values, new Date(d.updated).toLocaleString(), () => openRecord(d.uid))));
    $("drafts").append(h, ul);
  }
  $("list-state").textContent = "";
  $("records").replaceChildren();
  $("loading").hidden = false;
  const answer = await send("list");
  // Another view may have been opened meanwhile, which has hidden it.
  if (!$("list-view").hidden) $("loading").hidden = true;
  records = answer.records;
  renderList();
  $("pairs").replaceChildren();
  await askMerge("pairs");
}

// ── Job-Room ───────────────────────────────────────────────────────────

/**
 * What can be sent to the Job-Room: the month prepared by the application,
 * else the applications saved with the extension.
 */
let jobroom = { months: new Map(), done: {}, options: undefined };

async function openJobRoom(tab) {
  show("jobroom");
  $("show-jobroom").hidden = false;
  const { prepared, records: own, done, choice, options, error } = await send("jobroom");
  const months = new Map();
  for (const r of own) {
    const month = r.date_applied.slice(0, 7);
    if (!months.has(month)) months.set(month, []);
    months.get(month).push(r);
  }
  // The prepared month comes from the Excel file, which may hold corrections.
  if (prepared.month) months.set(prepared.month, prepared.entries);
  jobroom = { months, done, options };
  const names = [...months.keys()].sort().reverse();
  $("jr-month").replaceChildren(...names.map((m) =>
    new Option(m === prepared.month ? t("jrPrepared", m) : m, m)));
  // The month chosen last stays, until the application prepares another one.
  if (choice && months.has(choice.month) && choice.prepared === prepared.month) {
    $("jr-month").value = choice.month;
  } else if (prepared.month) {
    $("jr-month").value = prepared.month;
  }
  $("jr-month").onchange = () => {
    // At once: the popup closes without warning.
    send("jobroom:month", { month: $("jr-month").value, prepared: prepared.month });
    renderJobRoom(tab);
  };
  if (error) jobRoomMessage("warn", t("notLinked"));
  else if (!names.length) jobRoomMessage("warn", t("jrNothing"));
  renderJobRoom(tab);
}

/** Replace what a view says at its top. */
function say(place, kind, text) {
  const p = document.createElement("div");
  p.className = `notice ${kind}`;
  p.textContent = text;
  $(place).replaceChildren(p);
}

const jobRoomMessage = (kind, text) => say("jr-messages", kind, text);

function renderJobRoom(tab) {
  const entries = [...(jobroom.months.get($("jr-month").value) ?? [])]
    // Those already filled in go last.
    .sort((a, b) => !!jobroom.done[a.uid] - !!jobroom.done[b.uid] || a.date_applied.localeCompare(b.date_applied));
  $("jr-entries").replaceChildren(...entries.map((r) => {
    const filled = jobroom.done[r.uid];
    const info = [formatDate(r.date_applied), filled ? t("jrFilledOn", formatDate(filled)) : ""];
    const li = item(r, info.filter(Boolean).join(" · "), () => fillJobRoom(tab, r));
    li.classList.toggle("done", !!filled);
    return li;
  }));
}

/** Fill the form of the site with one application, and say what is left. */
async function fillJobRoom(tab, record) {
  let left;
  try {
    [{ result: left }] = await browser.scripting.executeScript({
      target: { tabId: tab.id }, func: fillPage, args: [toJobRoom(record, jobroom.options)],
    });
  } catch (e) {
    jobRoomMessage("bad", t("jrFailed", e.message));
    return;
  }
  if (!left) {
    jobRoomMessage("warn", t("jrNoForm"));
    return;
  }
  jobroom.done[record.uid] = today();
  await send("jobroom:done", { uid: record.uid, date: today() });
  renderJobRoom(tab);
  jobRoomMessage(left.length ? "warn" : "good", left.length
    ? t("jrLeft", record.company, left.map((f) => t(`jr_${f}`)).join(", "))
    : t("jrFilled", record.company));
}

// ── Chat of an AI ──────────────────────────────────────────────────────

/** What the application has left for the page of *tab*; null if nothing or another site. */
async function chatFor(tab) {
  const chat = await send("chat");
  return chat && sameSite(chat.url, tab?.url) ? chat : null;
}

/**
 * Put the text into this chat, and say which files to add. The user asked for it in the
 * application, and has now clicked the button of the extension on the right page.
 */
async function openChat(tab, chat) {
  $("show-chat").hidden = false;
  $("show-chat").addEventListener("click", () => show("chat"));
  $("chat-again").addEventListener("click", () => putIntoChat(tab, chat));
  $("chat-name").textContent = chat.name;
  // Adding files is left to the user, who sees what the provider of the AI will get.
  $("chat-files").textContent = chat.folder ? t("chatFiles", chat.files.join(", ")) : t("chatDocuments");
  $("chat-folder").hidden = !chat.folder;
  $("chat-path").textContent = chat.folder;
  $("chat-letter").hidden = !chat.letter;
  // Letters are for the user; the other answers go back to the application.
  $("chat-help").textContent = t(chat.letter ? "chatLetterHelp" : "chatHelp");
  $("chat-copy").addEventListener("click", async () => {
    await navigator.clipboard.writeText(chat.folder);
    $("chat-copy").textContent = t("chatCopied");
  });
  show("chat");
  if (chat.done) say("chat-messages", "", t("chatBefore"));
  else await putIntoChat(tab, chat);
}

async function putIntoChat(tab, chat) {
  $("chat-again").disabled = true;
  try {
    const [{ result }] = await browser.scripting.executeScript({
      target: { tabId: tab.id }, world: "MAIN", func: fillChat, args: [chat.text],
    });
    if (!result) {
      say("chat-messages", "warn", t("chatNoField"));
      return;
    }
    await send("chat:done", { id: chat.id });
    say("chat-messages", "good", t("chatDone"));
  } catch (e) {
    say("chat-messages", "bad", t("chatFailed", e.message));
  } finally {
    $("chat-again").disabled = false;
  }
}

// ── Start ──────────────────────────────────────────────────────────────

/** Tell how the records reach the application, if something is wrong. */
async function showLink() {
  const settings = await send("settings:get");
  showLook(settings);
  const { mode } = settings;
  waitingMatters = mode === "app";
  if (mode !== "app") return;
  const { linked, error } = await send("hello");
  const { left } = await send("flush");
  if (linked && !error && !left) return;
  $("link").hidden = false;
  $("link").classList.add("warn");
  $("link").textContent = linked ? t("storeDown", error || "") : t("notLinked");
  if (!linked) $("link").append(" ", button(t("setUp"), () => browser.runtime.openOptionsPage(), "link"));
}

async function start() {
  translate();
  buildForm();
  document.body.classList.toggle("in-tab", inTab);
  $("open-tab").hidden = inTab;
  $("form").addEventListener("submit", save);
  $("discard").addEventListener("click", discard);
  $("delete").addEventListener("click", askDelete);
  $("search").addEventListener("input", renderList);
  $("show-list").addEventListener("click", openList);
  $("show-form").addEventListener("click", () => show("form"));
  $("open-options").addEventListener("click", () => browser.runtime.openOptionsPage());
  $("new").addEventListener("click", () => openRecord(`manual:${crypto.randomUUID()}`));
  $("open-tab").addEventListener("click", async () => {
    // What was read but not touched is kept too, so the tab shows the same form.
    if (state && !$("form-view").hidden) {
      if (!state.edited) {
        await send("draft:set", { uid: state.uid, draft: { values: state.values,
          toCheck: [...state.toCheck], options: state.options, stored: state.stored,
          session: state.session } });
      }
      await browser.tabs.create({ url: `/ui/editor.html?tab=1&uid=${encodeURIComponent(state.uid)}` });
    } else {
      await browser.tabs.create({ url: "/ui/editor.html?tab=1" });
    }
    window.close();
  });
  showLink();

  if (inTab) {
    if (params.get("uid")) await openRecord(params.get("uid"));
    else await openList();
    return;
  }
  const [tab] = await browser.tabs.query({ active: true, currentWindow: true });
  if (isJobRoom(tab?.url)) {
    $("show-jobroom").addEventListener("click", () => openJobRoom(tab));
    await openJobRoom(tab);
    return;
  }
  // Asked at the same time, so that a job post does not wait for the answer.
  const waiting = chatFor(tab).catch(() => null);
  const page = await readPage(tab);
  if (page) await openRecord(await canonicalUid(tab.url), page);
  else await openList();
  const chat = await waiting;
  if (chat) await openChat(tab, chat);
}

start().catch((e) => showMessage("bad", String(e)));
