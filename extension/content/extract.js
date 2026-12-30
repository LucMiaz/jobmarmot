/**
 * Reads a job post from the current page. Injected on demand by the popup.
 *
 * Every value found is a *candidate* {value, conf, source}: conf in [0, 1]
 * says how sure the reading is, source names where it comes from. Several
 * readers run on every page:
 *
 *   ld        schema.org JobPosting in JSON-LD, which most job sites publish
 *             for search engines (0.95);
 *   micro     the same as microdata attributes (0.85);
 *   site      selectors of a known site, see SITES (0.75 to 0.9);
 *   label     "Lieu de travail: …", "Arbeitsort: …", "Reference: …" (0.6);
 *   page      headings, page title, meta tags, contact section (0.25 to 0.7).
 *
 * The editor adds up the readers that agree and asks the user to check what
 * stays below its threshold. No reader is trusted alone except ld.
 *
 * The script changes nothing in the page and sends nothing: its result is the
 * value of the last expression, returned to the popup by scripting.executeScript.
 */
(() => {
  "use strict";

  const found = {};

  /** One line of text, without invisible characters. */
  const line = (s) => (s || "").replace(/[\u200b\u00ad\ufeff]/g, "").replace(/\s+/g, " ").trim();

  /** Words LinkedIn and others put where a place is expected. */
  const NOT_A_PLACE = /%|\||see more|jobs like|voir plus|\((?:[mwfdhx]\/?){2,}\)|engineer|scientist|analyst|manager|developer/i;

  function add(field, value, conf, source) {
    const text = field === "description" ? (value || "").trim() : line(value);
    if (!text) return;
    if (field !== "description" && text.length > 200) return;
    if (field === "location" && NOT_A_PLACE.test(text)) return;
    (found[field] ??= []).push({ value: text, conf, source });
  }

  const visible = (el) => !!el && el.getClientRects().length > 0;

  /** Text of an element with its paragraphs and bullets. */
  function blockText(el) {
    // Icons are words that a font draws as pictures, such as "place" or "schedule". The names
    // that no sentence holds are removed later, see lib/sections.js.
    const icons = new Set([...el?.querySelectorAll?.(
      'mat-icon, [class*="material-icons"], [class*="material-symbols"]') ?? []].map((i) => line(i.textContent)));
    // innerText follows the layout, so paragraphs and lists keep their lines.
    return (el?.innerText ?? el?.textContent ?? "").replace(/[ \t\u00a0]+/g, " ")
      .replace(/ ?\n ?/g, "\n").split("\n").filter((l) => !l || !icons.has(l)).join("\n").replace(/\n{3,}/g, "\n\n").trim();
  }

  /** Plain text of an HTML fragment. DOMParser runs no script and loads nothing. */
  function htmlToText(html) {
    let doc = new DOMParser().parseFromString(html, "text/html");
    // Some sites escape the markup twice.
    if (!doc.body.children.length && /<\w+/.test(doc.body.textContent)) {
      doc = new DOMParser().parseFromString(doc.body.textContent, "text/html");
    }
    for (const br of doc.querySelectorAll("br")) br.replaceWith("\n");
    for (const li of doc.querySelectorAll("li")) li.prepend("• ");
    for (const el of doc.querySelectorAll("p,div,li,ul,ol,h1,h2,h3,h4,h5,tr")) el.append("\n");
    return doc.body.textContent.replace(/[ \t\u00a0]+/g, " ").replace(/ ?\n ?/g, "\n")
      .replace(/\n{3,}/g, "\n\n").trim();
  }

  // ── schema.org ───────────────────────────────────────────────────────

  const asList = (x) => (Array.isArray(x) ? x : x == null ? [] : [x]);
  const isPosting = (o) => asList(o?.["@type"]).some((t) => /(^|\/)JobPosting$/.test(t));

  function* walk(node) {
    if (Array.isArray(node)) {
      for (const n of node) yield* walk(n);
    } else if (node && typeof node === "object") {
      yield node;
      for (const v of Object.values(node)) if (v && typeof v === "object") yield* walk(v);
    }
  }

  function readPosting(p, conf, source) {
    add("title", p.title || p.name, conf, source);
    const org = asList(p.hiringOrganization)[0];
    add("company", typeof org === "string" ? org : org?.name, conf, source);
    for (const place of asList(p.jobLocation)) {
      const a = place?.address ?? place;
      if (typeof a === "string") {
        add("location", a, conf, source);
      } else if (a) {
        const town = [a.postalCode, a.addressLocality].filter(Boolean).join(" ");
        const country = typeof a.addressCountry === "object" ? a.addressCountry?.name : a.addressCountry;
        const swiss = /^(CHE?|Switzerland|Schweiz|Suisse|Svizzera)$/i.test(country ?? "");
        add("location", [a.streetAddress, town || a.addressRegion, town && swiss ? "" : country]
          .filter(Boolean).join(", "), conf, source);
      }
    }
    if (typeof p.description === "string") add("description", htmlToText(p.description), conf, source);
    const id = p.identifier;
    add("ref", typeof id === "object" ? id?.value : id, conf - 0.2, source);
    const c = asList(p.applicationContact)[0];
    if (c) {
      add("contact", c.name, conf, source);
      add("contact_info", [c.telephone, c.email].filter(Boolean).join(", "), conf, source);
    }
  }

  function readJsonLd() {
    const postings = [];
    for (const script of document.querySelectorAll('script[type="application/ld+json"]')) {
      let data;
      try {
        data = JSON.parse(script.textContent);
      } catch {
        try {
          // Raw line breaks inside strings are a common error of job sites.
          data = JSON.parse(script.textContent.replace(/[\u0000-\u001f]+/g, " "));
        } catch {
          continue;
        }
      }
      for (const o of walk(data)) if (isPosting(o)) postings.push(o);
    }
    if (!postings.length) return;
    // A result list may describe many jobs: keep the one the page is about.
    const heading = line(document.title + " " + (document.querySelector("h1")?.textContent ?? "")).toLowerCase();
    const match = postings.find((p) => p.title && heading.includes(line(p.title).toLowerCase()));
    if (match) readPosting(match, 0.95, "ld");
    else if (postings.length === 1) readPosting(postings[0], 0.85, "ld");
  }

  function readMicrodata() {
    const roots = document.querySelectorAll('[itemtype*="schema.org/JobPosting"]');
    if (roots.length !== 1) return; // several: a list, not a post
    const prop = (name, root = roots[0]) => {
      const el = root.querySelector(`[itemprop~="${name}"]`);
      return el ? el.getAttribute("content") || el : null;
    };
    const text = (x) => (typeof x === "string" ? x : line(x?.textContent));
    add("title", text(prop("title")), 0.85, "micro");
    const org = prop("hiringOrganization");
    add("company", org instanceof Element ? text(prop("name", org)) || text(org) : org, 0.85, "micro");
    add("location", text(prop("addressLocality")) || text(prop("jobLocation")), 0.8, "micro");
    const d = prop("description");
    if (d instanceof Element) add("description", blockText(d), 0.85, "micro");
  }

  // ── Known sites ──────────────────────────────────────────────────────

  /**
   * Selectors per site: field -> [confidence, selector, …]; the first visible
   * element wins. Sites change their markup often, hence the confidence below
   * the one of schema.org data, and the generic readers that still run.
   */
  const SITES = [
    {
      host: /(^|\.)linkedin\.com$/,
      root: ".jobs-search__job-details, .job-view-layout, .jobs-details, main, body",
      fields: {
        title: [0.9, ".job-details-jobs-unified-top-card__job-title",
          ".jobs-unified-top-card__job-title", ".top-card-layout__title", ".topcard__title"],
        company: [0.9, ".job-details-jobs-unified-top-card__company-name",
          ".jobs-unified-top-card__company-name", ".topcard__org-name-link"],
        location: [0.85, ".job-details-jobs-unified-top-card__primary-description-container",
          ".job-details-jobs-unified-top-card__tertiary-description-container",
          ".jobs-unified-top-card__bullet", ".topcard__flavor--bullet"],
        description: [0.9, "#job-details", ".jobs-description__content",
          ".show-more-less-html__markup", ".description__text"],
        contact: [0.75, ".hirer-card__hirer-information strong", ".jobs-poster__name"],
      },
      extra: readLinkedIn,
    },
    {
      host: /(^|\.)indeed\.[a-z.]+$/,
      fields: {
        title: [0.9, '[data-testid="jobsearch-JobInfoHeader-title"]', ".jobsearch-JobInfoHeader-title"],
        company: [0.9, '[data-testid="inlineHeader-companyName"]', '[data-company-name="true"]'],
        location: [0.85, '[data-testid="inlineHeader-companyLocation"]',
          '[data-testid="job-location"]'],
        description: [0.9, "#jobDescriptionText"],
      },
    },
    {
      host: /(^|\.)(jobs|jobup|jobscout24|alpha)\.ch$/,
      fields: {
        title: [0.9, '[data-cy="vacancy-title"]'],
        company: [0.8, '[data-cy="company-link"]', '[data-cy="vacancy-logo"]'],
        location: [0.8, '[data-cy="info-location-link"]', '[data-cy="info-location"]'],
        rate: [0.85, '[data-cy="info-workload"]'],
        description: [0.85, '[data-cy="vacancy-description"]'],
      },
    },
    {
      // The page is built by a script: it has no schema.org data, and its title is
      // "Search job" whatever the post.
      host: /(^|\.)job-room\.ch$/,
      root: "alv-job-detail",
      fields: {
        title: [0.95, '[data-test="jobAdHeader"]', ".job-title"],
        company: [0.95, "alv-job-content .job-company", ".address-name"],
        rate: [0.95, ".badge-workload"],
        description: [0.95, "alv-job-content .job-description"],
      },
      extra: readJobRoom,
    },
    {
      host: /^jobs\.admin\.ch$/,
      fields: {},
      extra: readConfederation,
    },
    {
      host: /^jobs\.sbb\.ch$/,
      fields: {},
      extra: readRailways,
    },
  ];

  /** What LinkedIn shows outside of stable class names. */
  function readLinkedIn(root) {
    // "(3) Graphic Designer | Exemple SA | LinkedIn" on the page of one job.
    const m = document.title.match(/^(?:\(\d+\+?\)\s*)?(.+?)\s+\|\s+(.+?)\s+\|\s+LinkedIn$/);
    if (m && /\/jobs\/view\//.test(location.pathname)) {
      add("title", m[1], 0.8, "site:title");
      add("company", m[2], 0.8, "site:title");
    }
    const link = [...root.querySelectorAll('a[href*="/company/"]')].find((a) => visible(a) && line(a.textContent));
    add("company", link?.textContent, 0.7, "site:link");
    // "Applied 3 days ago", "Candidature envoyée il y a 2 semaines".
    const words = /(?:applied|application submitted|candidature envoyée|postulé|beworben)\D{0,20}(\d+)\s*(minute|hour|heure|stunde|day|jour|tag|week|semaine|woche|month|mois|monat)/i;
    const a = root.innerText?.match(words);
    if (a) {
      const days = { d: 1, j: 1, t: 1, w: 7, s: 7, m: 30, h: 0 };
      const unit = a[2].toLowerCase();
      const n = /^minute|^stunde/.test(unit) ? 0 : days[unit[0]];
      const d = new Date(Date.now() - n * Number(a[1]) * 864e5);
      const iso = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
      // Weeks and months are rounded by LinkedIn, so the day is uncertain.
      add("date_applied", iso, n > 1 ? 0.4 : 0.7, "site:applied");
    }
  }

  /** What the Job-Room of the unemployment insurance shows beside the text. */
  function readJobRoom(root) {
    const town = (s) => line(s).replace(/\s*\([A-Z]{2}\)$/, ""); // "2942 Alle (JU)"
    add("location", town(root.querySelector(".badge-job-workplace")?.textContent), 0.95, "site");
    // The employer may have its address elsewhere; the form 716.007 asks for that one.
    const address = root.querySelector("alv-post-address address");
    if (address) {
      const name = line(address.querySelector(".address-name")?.textContent);
      add("location", blockText(address).split("\n").map(line).filter((t) => t && t !== name)
        .join(", "), 0.55, "site:employer");
    }
    // Panels under the text: application by post or phone, contact person, reference.
    for (const item of root.querySelectorAll("alv-list-item-content")) {
      const label = line(item.querySelector("strong")?.textContent);
      const value = blockText(item).split("\n").map(line).filter((t) => t && t !== label);
      if (!value.length) continue;
      if (/kontakt|contact|contatto/i.test(label)) add("contact", value[0], 0.85, "site");
      if (/referen|r[ée]f[ée]ren|nummer|num[ée]ro|numero|number/i.test(label)) {
        add("ref", value.join(" "), 0.85, "site");
      }
    }
    // "mailto:?body=…" is the button that sends the address of the page to a friend.
    const links = [...root.querySelectorAll('a[href^="tel:"], a[href^="mailto:"]')]
      .map((a) => decodeURIComponent(a.getAttribute("href").replace(/^\w+:/, "").split("?")[0]).trim());
    add("contact_info", [...new Set(links.filter(Boolean))].join(", "), 0.9, "site");
  }

  /** The federal portal: "Spécialiste en … - Office fédéral de l'environnement OFEV". */
  function readConfederation() {
    const at = document.title.lastIndexOf(" - ");
    if (at > 0) add("company", document.title.slice(at + 3), 0.95, "site");
    // "Ittigen, Suisse | 80-80% |"
    const m = document.body.innerText.match(/\b(\d{2,3})\s*-\s*(\d{2,3})\s*%/);
    if (m) add("rate", m[1] === m[2] ? `${m[1]}%` : `${m[1]}-${m[2]}%`, 0.9, "site");
  }

  /** The SBB give Bern, their seat, as the place of every post in the schema.org data. */
  function readRailways() {
    const lines = (document.body.innerText || "").split("\n").map(line);
    // "Olten / Work Smart, 01.03.2027 oder nach Vereinbarung, 60-100%"
    const head = lines.find((t) => /^\p{Lu}[^,]{1,60},.*\d{2,3}\s*%$/u.test(t));
    if (head) {
      delete found.location;
      add("location", head.split(/,|\s\/\s/)[0], 0.95, "site");
      add("rate", head.match(/\d{2,3}(?:\s*[-–]\s*\d{2,3})?\s*%$/)?.[0], 0.95, "site");
    }
    if (found.company) found.company = [];
    add("company", "SBB CFF FFS", 0.95, "site");
    add("ref", document.body.innerText.match(/\bJob ID:? (\d{4,})/)?.[1], 0.95, "site");
    // The person stands right below the number, before the recruiting service.
    const at = lines.findIndex((t) => /^Job ID:? \d/.test(t));
    const near = lines.slice(at + 1, at + 5).filter(Boolean);
    if (at >= 0 && /^\p{Lu}[\p{L}'’.-]+ \p{Lu}/u.test(near[0] ?? "")) {
      add("contact", near[0].split(",")[0], 0.9, "site");
      add("contact_info", near[1]?.match(/\+?\s?\d[\d\s]{8,}\d/)?.[0], 0.9, "site");
    }
  }

  function readSite() {
    const site = SITES.find((s) => s.host.test(location.hostname));
    if (!site) return;
    const root = [...document.querySelectorAll(site.root ?? "body")].find(visible) ?? document.body;
    for (const [field, [conf, ...selectors]] of Object.entries(site.fields)) {
      for (const sel of selectors) {
        const el = [...root.querySelectorAll(sel)].find(visible);
        if (!el) continue;
        // "Chur, Switzerland · 2 days ago · 50 applicants"
        const text = field === "description" ? blockText(el)
          : field === "location" ? line(el.textContent).split(/\s*·\s*/)[0] : el.textContent;
        add(field, text, conf, "site");
        break;
      }
    }
    site.extra?.(root);
  }

  // ── Any other page ───────────────────────────────────────────────────

  /** Sites that publish the jobs of others: their name is not the employer. */
  const JOB_BOARDS = /linkedin|indeed|jobup|jobs\.ch|jobscout|glassdoor|monster|xing|stepstone|jobagent|job-room|myjobs|academics|euraxess|welcometothejungle|prospective|refline|greenhouse|lever\.co|workday|smartrecruiters|softgarden|umantis/i;

  const LABELS = {
    company: /^(?:employeur|entreprise|société|arbeitgeber|unternehmen|firma|employer|company|organi[sz]ation)$/i,
    location: /^(?:lieu(?: de travail)?|localisation|arbeitsort|ort|standort|location|work(?:ing)? location|place of work|workplace)$/i,
    ref: /^(?:r[ée]f[ée]rence(?: number| no\.?)?|n° de référence|r[ée]f\.?(?:-?nr\.?)?|referenz(?:nummer)?|kennziffer|job[ -]?id|requisition(?: id)?|stellen-?nr\.?)$/i,
    rate: /^(?:taux(?: d['’]activité| d['’]occupation)?|pensum|besch[äa]ftigungsgrad|arbeitspensum|workload|employment level)$/i,
    contact: /^(?:personne de contact|contact|kontakt(?:person)?|ansprechperson|contact person)$/i,
  };

  /** "Label: value" lines, definition lists and two-column tables. */
  function readLabels() {
    const seen = {};
    const take = (label, value) => {
      const l = line(label).replace(/\s*:$/, "");
      const v = line(value);
      if (!v || v.length > 120) return;
      for (const [field, re] of Object.entries(LABELS)) {
        if (!seen[field] && re.test(l)) {
          seen[field] = true;
          add(field, v, field === "contact" ? 0.5 : 0.6, "label");
        }
      }
    };
    for (const dt of document.querySelectorAll("dt")) {
      if (visible(dt)) take(dt.textContent, dt.nextElementSibling?.textContent);
    }
    for (const tr of document.querySelectorAll("tr")) {
      if (tr.cells?.length === 2 && visible(tr)) take(tr.cells[0].textContent, tr.cells[1].textContent);
    }
    const lines = (document.body.innerText || "").split("\n").map(line);
    lines.forEach((text, i) => {
      const m = text.match(/^([^:]{2,30}?)\s*:\s*(.*)$/);
      if (m) take(m[1], m[2] || lines[i + 1]);
    });
  }

  function readHeadings() {
    const title = line(document.title);
    for (const h of [...document.querySelectorAll("h1")].filter(visible).slice(0, 3)) {
      const text = line(h.textContent);
      // A heading repeated in the page title is what the page is about.
      add("title", text, title.toLowerCase().includes(text.toLowerCase()) && text ? 0.75 : 0.55, "page:h1");
    }
    const meta = (name) => document.querySelector(`meta[property="${name}"],meta[name="${name}"]`)?.content;
    const og = line(meta("og:title"));
    const parts = (og || title).split(/\s+[|–—·-]\s+/);
    add("title", parts[0], 0.45, "page:title");
    const at = (og || title).match(/\s(?:chez|bei|at|@)\s+([^|–—·]{2,60}?)(?:\s+[|–—·-]\s|$)/i);
    add("company", at?.[1], 0.6, "page:title");
    if (!JOB_BOARDS.test(location.hostname)) {
      add("company", meta("og:site_name"), 0.6, "page:site_name");
      if (parts.length > 1) add("company", parts.at(-1), 0.4, "page:title-end");
      add("company", location.hostname.replace(/^(www|jobs?|careers?|karriere|emplois?)\./, "").split(".")[0],
        0.25, "page:host");
    }
  }

  // Spaces only, no line break: the function or the town often follows on the
  // next line and would become part of the name.
  const PERSON = /(?:Mme|Madame|Monsieur|M\.|Mr\.?|Mrs\.?|Ms\.?|Frau|Herrn?|Prof\.|Dr\.)[ \u00a0]+(?:(?:Prof\.|Dr\.|med\.|phil\.|rer\.|nat\.)[ \u00a0]*)*(?:\p{Lu}[\p{L}'’.-]+[ \u00a0]+){1,3}\p{Lu}[\p{L}'’-]+/u;

  function readDetails() {
    const text = document.body.innerText || "";
    const title = line(document.querySelector("h1")?.textContent) || line(document.title);
    const pct = /\d{2,3}\s*%?\s*(?:[-–—]|à|bis|to)\s*\d{2,3}\s*%|\b\d{2,3}\s*%/;
    add("rate", title.match(pct)?.[0], 0.85, "page:title");
    // The federal administration prints "JRQ$540-12345".
    add("ref", text.match(/JRQ\$?\d{3}-\d{4,6}/)?.[0], 0.95, "page:jrq");
    // A Swiss postcode followed by a town.
    add("location", text.match(/\b[1-9]\d{3}[ \u00a0]+\p{Lu}[\p{L}'’.-]+(?:[ -]\p{Lu}[\p{L}'’.-]+){0,2}/u)?.[0], 0.45, "page:postcode");

    // The person to contact stands near a heading or sentence about questions.
    const at = text.search(/personne de contact|pour (?:toute|plus d['’]?|de plus amples)\s*(?:question|information|renseignement)s?|des questions|haben sie fragen|f[üu]r (?:weitere )?(?:fragen|ausk[üu]nfte)|kontakt(?:person)?\b|contact person|for (?:further|more) information|any questions/i);
    const near = at >= 0 ? text.slice(at, at + 700) : "";
    add("contact", near.match(PERSON)?.[0], 0.65, "page:contact");
    const phone = /(?:\+|00)\d{2}[\s()./-]*(?:\d[\s()./-]*){8,10}|\b0\d{2}[\s./-]?\d{3}[\s./-]?\d{2}[\s./-]?\d{2}\b/;
    const mail = /[\w.+-]+@[\w-]+(?:\.[\w-]+)+/;
    add("contact_info", [near.match(phone)?.[0]?.trim(), near.match(mail)?.[0]].filter(Boolean).join(", "),
      0.65, "page:contact");
    const link = [...document.querySelectorAll('a[href^="mailto:"]')].find(visible);
    add("contact_info", decodeURIComponent(link?.getAttribute("href").slice(7).split("?")[0] ?? ""),
      0.4, "page:mailto");
  }

  function readDescription() {
    // The deepest element that still holds most of the text of the page.
    let el = [...document.querySelectorAll("article, main, [role=main]")].find(visible) ?? document.body;
    const size = (e) => (e.innerText || "").length;
    for (;;) {
      const total = size(el);
      const child = [...el.children].find((c) => visible(c) && size(c) > 0.8 * total);
      if (!child) break;
      el = child;
    }
    const text = blockText(el);
    if (text.length > 200) add("description", text, el === document.body ? 0.4 : 0.6, "page:main");
  }

  /**
   * Large frames of other domains, the largest first. Firefox does not let
   * the extension read them, but the job post may be in one of them.
   */
  function embedded() {
    const media = /youtube|vimeo|google|facebook|doubleclick|recaptcha|cookie|consent/i;
    return [...document.querySelectorAll("iframe[src]")]
      .map((f) => ({ url: f.src, box: f.getBoundingClientRect() }))
      .filter(({ url, box }) => /^https?:/.test(url) && !media.test(url) &&
        new URL(url).origin !== location.origin && box.width > 300 && box.height > 200)
      .sort((a, b) => b.box.width * b.box.height - a.box.width * a.box.height)
      .map(({ url }) => url);
  }

  /**
   * Links to other sites, and what is known of LinkedIn's button "Apply". lib/links.js finds
   * the employer's own post among them.
   */
  function links() {
    const out = [];
    const words = /\bapply|postul|bewerb|candid/i;
    for (const a of document.querySelectorAll('a[href^="http"], a[href^="/"]')) {
      const url = a.href;
      const forwards = /[?&](?:url|q|u|target|redirect|redirectUrl|externalUrl)=http/i.test(url);
      if (!forwards && new URL(url).hostname === location.hostname) continue;
      const text = `${line(a.textContent).slice(0, 80)} ${a.getAttribute("aria-label") ?? ""} ${a.className} ${a.id}`;
      out.push({ url, apply: words.test(text) || /externalApply/.test(url) });
    }
    // Without a link, the button leaves its address in a comment or in the data of the page.
    const hidden = document.querySelector("code#applyUrl")?.innerHTML.match(/https?:[^"<>\s]+/)?.[0];
    if (hidden) out.push({ url: hidden.replaceAll("&amp;", "&"), apply: true });
    const own = new Set();
    for (const code of document.querySelectorAll("code")) {
      for (const m of code.textContent.matchAll(/"companyApplyUrl":("(?:[^"\\]|\\.)+")/g)) own.add(JSON.parse(m[1]));
    }
    if (own.size === 1) out.push({ url: [...own][0], apply: true }); // else: several jobs
    return out.sort((a, b) => b.apply - a.apply).slice(0, 80);
  }

  // One failing reader must not hide the results of the others.
  const errors = [];
  let outside = [];
  for (const read of [readJsonLd, readMicrodata, readSite, readLabels, readHeadings, readDetails, readDescription,
    function readLinks() { outside = links(); }]) {
    try {
      read();
    } catch (e) {
      errors.push(`${read.name}: ${e.message}`);
    }
  }
  return {
    url: location.href,
    host: location.hostname.replace(/^www\./, ""),
    selection: String(getSelection() ?? "").trim().slice(0, 32000),
    fields: found,
    links: outside,
    embedded: embedded(),
    errors,
  };
})();
