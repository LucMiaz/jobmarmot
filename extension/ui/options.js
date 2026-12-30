/** Settings page: where the records go, and the state of the application. */

import "../lib/browser.js";
import { installerFor, RELEASES } from "../lib/download.js";
import { PALETTES } from "../lib/headings.js";
import { t, translate } from "../lib/i18n.js";
import { send } from "../lib/messages.js";

const $ = (id) => document.getElementById(id);

/** Delay between two looks for an application that is being installed. */
const LOOK_AGAIN_MS = 4000;

let lookAgain = null;

/**
 * Check the application and send what is waiting. Without an application, look
 * again from time to time, so that the page is right after the installation.
 */
async function test({ quiet = false } = {}) {
  clearTimeout(lookAgain);
  const box = $("state");
  if (!quiet) {
    box.className = "notice busy";
    box.textContent = t("loading");
  }
  const { linked, backend, error } = await send("hello");
  $("setup").hidden = linked;
  box.className = "notice";
  if (!linked) {
    lookAgain = setTimeout(() => {
      if (!$("app-part").hidden) test({ quiet: true });
    }, LOOK_AGAIN_MS);
    box.classList.add("warn");
    // The browsers' own words for "not installed" are English and technical.
    box.textContent = /not found|no such native/i.test(error) ? t("notLinked") : t("notLinkedLong", error);
    return;
  }
  if (error) {
    box.classList.add("bad");
    box.textContent = t("storeDown", error);
    return;
  }
  const { left } = await send("flush");
  box.classList.add(left ? "warn" : "good");
  box.textContent = left ? t("someWaiting", left, backend) : t("linkedTo", backend);
}

/** Offer the file for this computer. The user downloads and opens it. */
async function showDownload() {
  const { os, url } = installerFor(await browser.runtime.getPlatformInfo(),
    browser.runtime.getManifest().version);
  $("download").href = url;
  $("download").textContent = t(os ? `download_${os}` : "download_other");
  $("open-hint").textContent = t(os ? `open_${os}` : "open_other");
  $("other").href = `${RELEASES}/latest`;
  $("other").hidden = !os;
}

function showMode(mode) {
  $("app-part").hidden = mode !== "app";
  $("csv-part").hidden = mode !== "csv";
  if (mode === "app") test();
}

/** Let the user choose the colours; they are shown at once. */
function showColours(settings) {
  const choose = async (values) => showLook(await send("settings:set", { values }));
  $("palettes").replaceChildren(...Object.entries(PALETTES).map(([key, name]) => {
    const label = document.createElement("label");
    const radio = document.createElement("input");
    radio.type = "radio";
    radio.name = "palette";
    radio.value = key;
    radio.checked = key === settings.palette;
    radio.addEventListener("change", () => choose({ palette: key }));
    // The dots take the colours of this palette, light or dark like the page.
    const dots = document.createElement("span");
    dots.className = "dots";
    dots.dataset.palette = key;
    dots.append(...["tasks", "profile", "offer", "company", "apply"].map((kind) => {
      const dot = document.createElement("i");
      dot.dataset.kind = kind;
      return dot;
    }));
    label.append(radio, name, dots);
    return label;
  }));
  $("theme").value = settings.theme;
  $("theme").addEventListener("change", () => choose({ theme: $("theme").value }));
}

async function start() {
  translate();
  await showDownload();
  const settings = await send("settings:get");
  const { mode, autoCsv } = settings;
  showLook(settings);
  showColours(settings);
  $(`mode-${mode}`).checked = true;
  $("auto-csv").checked = autoCsv;
  showMode(mode);
  for (const radio of document.querySelectorAll('[name="mode"]')) {
    radio.addEventListener("change", async () => {
      await send("settings:set", { values: { mode: radio.value } });
      showMode(radio.value);
    });
  }
  $("auto-csv").addEventListener("change", () =>
    send("settings:set", { values: { autoCsv: $("auto-csv").checked } }));
  $("read-employer").checked = settings.readEmployer;
  $("read-employer").addEventListener("change", () =>
    send("settings:set", { values: { readEmployer: $("read-employer").checked } }));
  $("jr-workload").value = settings.jrWorkload;
  $("jr-percent").value = settings.jrPercent;
  $("jr-contact").checked = settings.jrContact;
  const keep = () => {
    $("jr-percent").disabled = $("jr-workload").value !== "preferred";
    const percent = Math.round(Number($("jr-percent").value));
    return send("settings:set", { values: { jrWorkload: $("jr-workload").value,
      ...(percent >= 10 && percent <= 100 ? { jrPercent: percent } : {}), jrContact: $("jr-contact").checked } });
  };
  $("jr-percent").disabled = settings.jrWorkload !== "preferred";
  for (const id of ["jr-workload", "jr-percent", "jr-contact"]) $(id).addEventListener("change", keep);
  $("test").addEventListener("click", () => test());
  $("export").addEventListener("click", async () => {
    try {
      const { count, path } = await send("csv:export");
      $("csv-state").textContent = t("exported", count, path);
    } catch (e) {
      $("csv-state").textContent = t("saveFailed", e.message);
    }
  });
}

start();
