/** Settings page: where the records go, and the state of the application. */

import "../lib/browser.js";
import { installerFor, RELEASES } from "../lib/download.js";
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
    box.className = "notice";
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

async function start() {
  translate();
  await showDownload();
  const { mode, autoCsv } = await send("settings:get");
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
