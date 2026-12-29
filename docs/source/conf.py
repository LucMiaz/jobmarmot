"""Configuration of the Sphinx documentation, built by Read the Docs."""

from importlib.metadata import version as package_version

project = "JobMarmot"
author = "Luc T. Miaz"
copyright = "2026, Luc T. Miaz"  # noqa: A001 - name required by Sphinx

# Read from the installed package, so the pages never show another version.
release = version = package_version("jobmarmot")

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
    "myst_parser",
]
napoleon_google_docstring = False
autodoc_member_order = "bysource"
autodoc_typehints = "description"
myst_enable_extensions = ["attrs_inline", "colon_fence", "deflist"]
myst_heading_anchors = 3

html_theme = "sphinx_rtd_theme"
html_title = f"JobMarmot {release}"
html_static_path = ["_static"]
html_css_files = ["guide.css"]
html_js_files = ["guide.js"]

#: Folders of the guide, which has the same pages in every language.
LANGUAGES = {"fr": "Français", "de": "Deutsch", "it": "Italiano", "en": "English"}


def add_languages(_app, docname, source):
    """Put links to the other languages at the top of a page of the guide."""
    folder, _, page = docname.partition("/")
    if folder in LANGUAGES and page:
        links = [f"**{name}**" if code == folder else f"[{name}](../{code}/{page}.md)"
                 for code, name in LANGUAGES.items()]
        title, _, rest = source[0].partition("\n")
        source[0] = f"{title}\n\n{' · '.join(links)}\n{rest}"


def setup(app):
    """Called by Sphinx."""
    app.connect("source-read", add_languages)
