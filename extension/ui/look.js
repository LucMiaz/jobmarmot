/**
 * Colours of the page. Not a module, so that it runs before the page is drawn: the choice is
 * read from localStorage, a copy of the settings, which only answer later.
 */

(() => {
  const dark = matchMedia("(prefers-color-scheme: dark)");
  let look = {};
  try {
    look = JSON.parse(localStorage.getItem("look")) ?? {};
  } catch { /* a damaged copy: the settings come in a moment */ }

  function paint() {
    const { palette = "simple", theme = "system" } = look;
    document.documentElement.dataset.palette = palette;
    document.documentElement.dataset.mode = theme === "system" ? (dark.matches ? "dark" : "light") : theme;
  }

  /** Show the colours of the settings { palette, theme }, and remember them. */
  globalThis.showLook = ({ palette, theme }) => {
    look = { palette, theme };
    localStorage.setItem("look", JSON.stringify(look));
    paint();
  };
  dark.addEventListener("change", paint);
  // Another page of the extension has changed them.
  addEventListener("storage", (e) => {
    if (e.key === "look" && e.newValue) {
      look = JSON.parse(e.newValue);
      paint();
    }
  });
  paint();
})();
