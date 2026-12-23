/** Texts of the extension, from _locales. */

import "./browser.js";

/** The message *key* in the user's language. */
export const t = (key, ...args) => browser.i18n.getMessage(key, args.map(String)) || key;

/** Fill the texts of a page from its data-i18n attributes. */
export function translate(root = document) {
  document.documentElement.lang = browser.i18n.getUILanguage();
  for (const el of root.querySelectorAll("[data-i18n]")) el.textContent = t(el.dataset.i18n);
  for (const el of root.querySelectorAll("[data-i18n-title]")) {
    el.title = t(el.dataset.i18nTitle);
    el.setAttribute("aria-label", el.title);
  }
  for (const el of root.querySelectorAll("[data-i18n-placeholder]")) {
    el.placeholder = t(el.dataset.i18nPlaceholder);
  }
  for (const el of root.querySelectorAll("[data-i18n-label]")) {
    el.setAttribute("aria-label", t(el.dataset.i18nLabel));
  }
}
