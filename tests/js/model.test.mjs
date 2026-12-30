/** Tests of the extension's modules that need no browser: node --test tests/js */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { canonicalUid, FIELDS, findSimilar, statusFromDates, toCsv } from "../../extension/lib/model.js";
import { mergeFrames, suggest } from "../../extension/lib/suggest.js";

const read = (path) => readFileSync(new URL(path, import.meta.url), "utf8");

test("the uid is the one the application computes", async () => {
  for (const [url, uid] of JSON.parse(read("../uid_cases.json"))) {
    const got = await canonicalUid(url);
    if (uid) assert.equal(got, uid);
    else assert.equal(got.length, 180);
  }
  // The hash of a long address must agree too; value printed by models.canonical_uid.
  const long = "https://example.org/" + "a".repeat(300);
  assert.equal(await canonicalUid(long), "url:example.org/" + "a".repeat(147) + "~" + LONG_HASH);
});
/** First 16 digits of sha256("url:example.org/" + 300 times "a"). */
const LONG_HASH = "cbe13288f9814776";

test("both sides use the same fields", () => {
  const python = read("../../jobmarmot/models.py").match(/^RECORD_FIELDS[^(]*\(([^)]*)\)/m)[1];
  const python6 = read("../../jobmarmot/addresses.py").match(/^PARTS[^(]*\(([^)]*)\)/m)[1];
  assert.deepEqual(FIELDS, [...python.replace("*addresses.PARTS", python6).matchAll(/"(\w+)"/g)].map((m) => m[1]));
});

test("the most advanced date gives the status", () => {
  assert.equal(statusFromDates({}), "saved");
  assert.equal(statusFromDates({ date_applied: "2026-12-01", date_interview: "2027-01-01" }), "interview");
  assert.equal(statusFromDates({ date_interview: "2027-01-01", date_rejected: "2027-01-09" }), "rejected");
});

test("a sure value is filled without question", () => {
  const s = suggest([{ value: "Graphic Designer", conf: 0.95, source: "ld" }]);
  assert.deepEqual([s.value, s.sure], ["Graphic Designer", true]);
});

test("a doubtful value is to be checked, a poor one only suggested", () => {
  assert.equal(suggest([{ value: "OFX", conf: 0.6, source: "page" }]).sure, false);
  const poor = suggest([{ value: "ofx", conf: 0.25, source: "page:host" }]);
  assert.deepEqual([poor.value, poor.options.length], ["", 1]);
});

test("agreement between sources raises the confidence", () => {
  const s = suggest([{ value: "Graphic Designer", conf: 0.75, source: "page:h1" },
    { value: "graphic designer", conf: 0.45, source: "page:title" }]);
  assert.equal(s.sure, true);
});

test("two likely but different values are to be checked", () => {
  const s = suggest([{ value: "Muster", conf: 0.9, source: "site" }, { value: "Novartis", conf: 0.85, source: "ld" }]);
  assert.equal(s.sure, false);
});

test("the source kept before on a site comes first", () => {
  const list = [{ value: "A", conf: 0.6, source: "page:h1" }, { value: "B", conf: 0.5, source: "label" }];
  assert.equal(suggest(list, "label").value, "B");
});

test("the frame holding the job counts, an advert does not", () => {
  const c = (value) => [{ value, conf: 0.6, source: "x" }];
  const m = mergeFrames([{ url: "u", selection: "", fields: { title: c("Jobs") } },
    { selection: "", fields: { title: c("Chemist"), description: c("Long text") } },
    { selection: "", fields: { title: c("Buy now") } }]);
  assert.deepEqual(m.fields.title.map((x) => x.value), ["Jobs", "Chemist"]);
});

test("the same job on another site is found", () => {
  const others = [
    { uid: "a", title: "Event logistics planner", company: "Swiss Federal Example Office" },
    { uid: "b", title: "Spécialiste en exemples 80%", company: "OFX", ref: "JRQ$540-12345" }];
  assert.equal(findSimilar({ uid: "c", title: "Specialist", company: "FOX", ref: "JRQ$540-12345" }, others).uid, "b");
  assert.equal(findSimilar({ uid: "c", title: "Event Logistics Planner (80–100%)", company: "Federal Example Office" }, others).uid, "a");
  assert.equal(findSimilar({ uid: "c", title: "Graphic Designer", company: "OFX" }, others), null);
});

test("a CSV keeps line breaks and quotes, and starts no formula", () => {
  const csv = toCsv([{ uid: "a", title: '=1+1', description: 'x "y"\nz' }]);
  assert.ok(csv.startsWith("\ufeffuid,"));
  assert.ok(csv.includes("'=1+1"));
  assert.ok(csv.includes('"x ""y""\nz"'));
});

test("an application becomes an entry of the Job-Room", async () => {
  const { guessRate, toJobRoom, isJobRoom } = await import("../../extension/lib/jobroom.js");
  const fromExcel = toJobRoom({ date_applied: "2026-12-04", title: "Graphic Designer", company: "Exemple SA",
    location: "Rue du Marché 1, 1700 Fribourg", contact: "Mme Dupont", contact_info: "+41 26 000 00 00, a@exemple.example",
    activity: "temps partiel", rate: "80", mode: "téléphone", assigned: "oui", result: "négatif", reason: "Complet", url: "" });
  assert.deepEqual(fromExcel, { date: "04.12.2026", mode: "phone", company: "Exemple SA", street: "Rue du Marché",
    number: "1", box: "", postal: "1700", city: "Fribourg", country: "CH", countryNames: ["Suisse", "Schweiz",
      "Svizzera", "Switzerland"], contact: "Mme Dupont", email: "a@exemple.example",
    phone: "+41 26 000 00 00", title: "Graphic Designer", url: "", assigned: true, workload: "PARTTIME",
    result: "REJECTED", interview: false, reason: "Complet" });
  // A record of the extension has a status, and a range of workloads.
  const own = toJobRoom({ date_applied: "2026-12-04", status: "interview", rate: "80 - 100 %", url: "https://example.org/1" });
  assert.deepEqual([own.result, own.interview, own.workload, own.mode], ["PENDING", true, "FULLTIME", "electronic"]);
  assert.equal(toJobRoom({ rate: "" }).workload, ""); // unknown: left to the user
  assert.equal(own.url, "https://example.org/1");
  assert.equal(toJobRoom({ url: "https://www.linkedin.com/jobs/view/1", post_url: "https://example.org/2" }).url, "https://example.org/2");
  const answer = (r, workload, percent = 80) => toJobRoom(r, { workload, percent, contact: "Personne" });
  assert.equal(answer({ rate: "80-100" }, "preferred").workload, "PARTTIME");
  assert.equal(answer({ rate: "80-100" }, "preferred", 100).workload, "FULLTIME");
  assert.equal(answer({ rate: "100" }, "preferred").workload, "FULLTIME"); // the post allows nothing else
  assert.equal(answer({ rate: "80-100", activity: "plein temps" }, "preferred").workload, "PARTTIME");
  assert.equal(answer({ rate: "80-100", activity: "temps partiel" }, "max").workload, "PARTTIME"); // chosen by the user
  assert.equal(answer({ guessed_rate: "50-60" }, "max").workload, "PARTTIME");
  assert.equal(answer({ rate: "100" }, "empty").workload, "");
  assert.deepEqual([answer({}, "max").contact, answer({ contact: "Mme X" }, "max").contact], ["Personne", "Mme X"]);
  for (const [title, text, expected] of JSON.parse(read("../rate_cases.json"))) assert.equal(guessRate(title, text), expected, title + text);
  assert.ok(isJobRoom("https://www.job-room.ch/work-efforts/create"));
  assert.ok(!isJobRoom("https://www.job-room.ch/job-search"));
  assert.ok(!isJobRoom("https://job-room.ch.example.org/work-efforts"));
});

test("an address is split as in the application", async () => {
  const { PARTS, composeAddress, partsOf, splitAddress } = await import("../../extension/lib/address.js");
  for (const [text, parts] of JSON.parse(read("../address_cases.json"))) {
    assert.deepEqual(Object.values(splitAddress(text)), parts, text);
    if (parts[3] && parts[5]) {
      const line = composeAddress(Object.fromEntries(PARTS.map((k, i) => [k, parts[i]])), text);
      assert.deepEqual(Object.values(splitAddress(line)), parts, line);
    }
  }
  assert.equal(partsOf({ location: "1700 Fribourg" }).postcode, "1700"); // saved before 1.16
  assert.equal(partsOf({ location: "1700 Fribourg", town: "Bulle" }).postcode, "");
});

test("links to the employer and numbers of posts are read as in the application", async () => {
  const { employerLink, readLinks, refFromText, refFromUrl } = await import("../../extension/lib/links.js");
  const cases = JSON.parse(read("../link_cases.json"));
  for (const [url, expected] of cases.links) assert.equal(employerLink(url), expected, url);
  for (const [url, expected] of cases.urls) assert.equal(refFromUrl(url).value, expected, url);
  for (const [text, expected] of cases.texts) assert.equal(refFromText(text), expected, text);
  const page = readLinks({ url: "https://www.linkedin.com/jobs/view/4100000000/", fields: {},
    links: [{ url: cases.links[1][0], apply: true }, { url: "https://example.org/", apply: false }] });
  assert.deepEqual(page.fields.post_url.map((c) => c.value), [cases.links[1][1]]);
  assert.deepEqual(page.fields.ref.map((c) => c.value), ["R-12345"]);
});

test("two records of the same job become one", async () => {
  const { findPairs, mergeRecords, pairKey } = await import("../../extension/lib/merge.js");
  const li = { uid: "li:1", url: "https://www.linkedin.com/jobs/view/1/", site: "linkedin.com", title: "Texter 80 %",
    company: "Muster", location: "Bern, Schweiz", town: "Bern", description: "kurz", notes: "A", status: "saved",
    created_at: "2026-12-02" };
  const own = { uid: "url:muster.example/7", url: "https://muster.example/7", title: "Texter", company: "Muster AG",
    location: "Marktgasse 1, 3011 Bern", street: "Marktgasse", house_number: "1", postcode: "3011", town: "Bern",
    ref: "R-7000", notes: "B", status: "applied", date_applied: "2026-12-03", created_at: "2026-12-01" };
  const uids = (list, apart = []) => findPairs(list, new Set(apart)).map((p) => p.map((r) => r.uid));
  assert.deepEqual(uids([li, own]), [["li:1", own.uid]]);
  assert.deepEqual(uids([li, own], [pairKey(own.uid, "li:1")]), []);
  // Two applications, two posts of one site, or two references are not one job.
  assert.deepEqual(uids([{ ...li, date_applied: "2026-12-09" }, own]), []);
  assert.deepEqual(uids([li, { ...li, uid: "li:2", url: "https://www.linkedin.com/jobs/view/2/" }]), []);
  assert.deepEqual(uids([{ ...li, ref: "8111" }, own]), []);
  assert.deepEqual(uids([{ ...li, ref: "7000" }, own]).length, 1);
  // The link to the employer settles it when the titles are close.
  assert.equal(uids([{ ...li, title: "Texter Bern", company: "X", post_url: own.url }, own]).length, 1);
  for (const pair of [[li, own], [own, li]]) {
    const { record, drop } = mergeRecords(...pair);
    assert.equal(drop, "li:1"); // the other one has been applied to
    assert.deepEqual([record.uid, record.url, record.post_url, record.site],
      [own.uid, li.url, own.url, "linkedin.com"]);
    assert.deepEqual([record.location, record.status, record.notes, record.description, record.created_at],
      [own.location, "applied", "B\n\nA", "kurz", "2026-12-01"]);
  }
  const { record, drop } = mergeRecords({ ...own, status: "saved", date_applied: "" }, li);
  assert.deepEqual([record.uid, drop, record.street, record.title], ["li:1", own.uid, "Marktgasse", "Texter 80 %"]);
});
