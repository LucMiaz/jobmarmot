/**
 * Connection to the JobMarmot application (native messaging).
 *
 * The browser starts the application's bridge program when the port opens and
 * ends it when the port closes. The port is shared by the requests of one
 * session and closed after IDLE_MS, so that no process stays behind.
 */

import "./browser.js";

/** Name of the host; must match HOST_NAME in jobmarmot/firefox.py. */
const HOST = "io.github.lucmiaz.jobmarmot";

/** Version of the messages; must match PROTOCOL in jobmarmot/native_host.py. */
const PROTOCOL = 1;

/** Longest wait for an answer. A database server gets 8 s to connect. */
const TIMEOUT_MS = 20000;

/** Delay before closing an unused port. */
const IDLE_MS = 20000;

/** Longest wait for a page of an employer, which the application reads after its robots.txt. */
const PAGE_TIMEOUT_MS = 45000;

let port = null;
let nextId = 1;
let idleTimer = null;
const waiting = new Map();

function failAll(message) {
  for (const { reject, timer } of waiting.values()) {
    clearTimeout(timer);
    reject(new Error(message));
  }
  waiting.clear();
}

function open() {
  if (port) return;
  const p = browser.runtime.connectNative(HOST);
  p.onMessage.addListener((answer) => {
    const entry = waiting.get(answer.id);
    if (!entry) return; // answered after its timeout
    waiting.delete(answer.id);
    clearTimeout(entry.timer);
    if (answer.ok) entry.resolve(answer);
    else entry.reject(Object.assign(new Error(answer.error), { fromHost: true }));
  });
  p.onDisconnect.addListener(() => {
    if (port === p) port = null;
    // Firefox gives the reason on the port, Chrome in lastError.
    failAll((p.error ?? browser.runtime.lastError)?.message || "disconnected");
  });
  port = p;
}

/**
 * Send one command and wait for its answer.
 *
 * @param {string} cmd Command of jobmarmot/native_host.py.
 * @param {object} [args] Its arguments.
 * @returns {Promise<object>} The answer.
 * @throws {Error} With `fromHost` set when the application answered with an
 *   error, unset when it could not be reached.
 */
export function call(cmd, args = {}) {
  return new Promise((resolve, reject) => {
    const id = nextId++;
    const timer = setTimeout(() => {
      waiting.delete(id);
      reject(new Error("timeout"));
    }, TIMEOUT_MS);
    waiting.set(id, { resolve, reject, timer });
    try {
      open();
      port.postMessage({ id, cmd, ...args });
    } catch (e) {
      waiting.delete(id);
      clearTimeout(timer);
      reject(e);
    }
    clearTimeout(idleTimer);
    idleTimer = setTimeout(close, IDLE_MS);
  });
}

/**
 * Send one command to a program of its own, so that a slow answer does not hold up the others.
 * @returns {Promise<object>} As call().
 */
export function callAlone(cmd, args = {}) {
  return new Promise((resolve, reject) => {
    const p = browser.runtime.connectNative(HOST);
    const timer = setTimeout(() => end(reject, new Error("timeout")), PAGE_TIMEOUT_MS);
    function end(how, value) {
      clearTimeout(timer);
      how(value);
      p.disconnect();
    }
    p.onMessage.addListener((answer) => (answer.ok ? end(resolve, answer)
      : end(reject, Object.assign(new Error(answer.error), { fromHost: true }))));
    p.onDisconnect.addListener(() => {
      clearTimeout(timer);
      reject(new Error((p.error ?? browser.runtime.lastError)?.message || "disconnected"));
    });
    p.postMessage({ id: 1, cmd, ...args });
  });
}

function close() {
  if (waiting.size) {
    idleTimer = setTimeout(close, IDLE_MS);
    return;
  }
  port?.disconnect();
  port = null;
}

/**
 * State of the link with the application.
 * @returns {Promise<{linked: boolean, backend: string, error: string}>}
 */
export async function hello() {
  try {
    const a = await call("hello");
    if (a.protocol !== PROTOCOL) {
      return { linked: false, backend: "", error: browser.i18n.getMessage("errProtocol") };
    }
    return { linked: true, backend: a.backend, error: a.store_error };
  } catch (e) {
    return { linked: false, backend: "", error: e.message };
  }
}
