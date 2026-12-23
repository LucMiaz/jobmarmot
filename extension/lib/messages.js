/**
 * Requests from the pages of the extension to its background script.
 *
 * Firefox lets a listener return a promise; Chrome needs a call of `respond`
 * and drops the reason of an error. This way works in both.
 */

import "./browser.js";

/**
 * Ask the background script for something.
 *
 * @param {string} type Name of the handler.
 * @param {object} [args] Its arguments.
 * @returns {Promise<any>} Its answer.
 * @throws {Error} With the message of the handler's error.
 */
export async function send(type, args = {}) {
  const answer = await browser.runtime.sendMessage({ type, ...args });
  if (answer?.failure !== undefined) throw new Error(answer.failure);
  return answer?.value;
}

/** Answer the requests with *handlers*, an object {type: function}. */
export function serve(handlers) {
  browser.runtime.onMessage.addListener((message, _sender, respond) => {
    const handler = handlers[message?.type];
    if (!handler) return false;
    Promise.resolve().then(() => handler(message)).then(
      (value) => respond({ value }),
      (e) => respond({ failure: e?.message || String(e) }));
    return true; // the answer comes later
  });
}
