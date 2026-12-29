/**
 * For the guide: the links to download lead straight to the file of the latest release, and the
 * page says in which language it is. Without this script, the links open the page of the release.
 */

(() => {
  const LATEST = "https://api.github.com/repos/lucmiaz/jobmarmot/releases/latest";
  const ENDINGS = { "windows-x64-setup": ".exe", "windows-arm64-setup": ".exe", "macos-apple-silicon": ".zip",
    "macos-intel": ".zip", "linux-x64": ".tar.gz" };
  const WORDS = { fr: ["Précédent", "Suivant"], de: ["Zurück", "Weiter"], it: ["Indietro", "Avanti"] };

  async function linkFiles() {
    const links = Object.keys(ENDINGS).flatMap((name) =>
      [...document.querySelectorAll(`a.${name}`)].map((link) => [link, name + ENDINGS[name]]));
    if (!links.length) return;
    const answer = await fetch(LATEST);
    if (!answer.ok) return;
    const { assets } = await answer.json();
    for (const [link, ending] of links) {
      const file = assets.find((a) => a.name.endsWith(ending));
      if (file) link.href = file.browser_download_url;
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    const language = location.pathname.match(/\/(fr|de|it|en)\/[^/]*$/)?.[1];
    if (language) document.documentElement.lang = language;
    for (const [i, side] of ["prev", "next"].entries()) {
      const words = WORDS[language];
      const link = document.querySelector(`.rst-footer-buttons a[rel="${side}"]`);
      const text = words && [...link?.childNodes ?? []].find((n) => n.nodeType === 3 && n.data.trim());
      if (text) text.data = ` ${words[i]} `;
    }
    linkFiles().catch(() => {}); // GitHub does not answer: the links stay as they are
  });
})();
