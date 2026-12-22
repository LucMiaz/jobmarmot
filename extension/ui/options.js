/** Settings page: where the records go, and the state of the application. */

import { t, translate } from "../lib/i18n.js";

const $ = (id) => document.getElementById(id);
const send = (type, args = {}) => browser.runtime.sendMessage({ type, ...args });

/** Check the application and send what is waiting. */
async function test() {
  const box = $("state");
  box.className = "notice";
  box.textContent = t("loading");
  const { linked, backend, error } = await send("hello");
  $("steps").hidden = linked;
  if (!linked) {
    box.classList.add("warn");
    box.textContent = t("notLinkedLong", error);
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

function showMode(mode) {
  $("app-part").hidden = mode !== "app";
  $("csv-part").hidden = mode !== "csv";
  if (mode === "app") test();
}

async function start() {
  translate();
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
  $("test").addEventListener("click", test);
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
