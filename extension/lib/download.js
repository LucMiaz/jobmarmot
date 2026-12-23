/** Which file of a release installs the application on this computer. */

/** Page with every file, for systems not recognised. */
export const RELEASES = "https://github.com/lucmiaz/jobmarmot/releases";

/** End of the file name, by system and processor; see release.yml. */
const FILES = {
  win: { x64: "windows-x64-setup.exe", arm: "windows-arm64-setup.exe" },
  mac: { x64: "macos-intel.zip", arm: "macos-apple-silicon.zip" },
  linux: { x64: "linux-x64.tar.gz" },
};

/**
 * The file to download. It has the version of the extension: that one exists
 * as long as the extension does, and the application updates itself afterwards.
 *
 * @param {{os: string, arch: string}} platform From runtime.getPlatformInfo().
 *   Firefox and Chrome name the processors differently.
 * @param {string} version Version of the extension.
 * @returns {{os: string, url: string}} An empty `os` if there is no file for
 *   this computer; the address is then the page with every file.
 */
export function installerFor({ os, arch }, version) {
  const file = FILES[os]?.[/^(arm|aarch)/.test(arch) ? "arm" : arch === "x86-32" ? "" : "x64"];
  if (!file) return { os: "", url: `${RELEASES}/latest` };
  return { os, url: `${RELEASES}/download/v${version}/jobmarmot-v${version}-${file}` };
}
