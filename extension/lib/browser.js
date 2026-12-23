/**
 * One name for the extension API. Firefox calls it "browser", Chrome and Edge
 * "chrome"; both return promises. Import this file before any use of it.
 */
globalThis.browser ??= globalThis.chrome;
