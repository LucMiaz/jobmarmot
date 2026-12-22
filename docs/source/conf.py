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
myst_enable_extensions = ["colon_fence", "deflist"]
myst_heading_anchors = 3

html_theme = "sphinx_rtd_theme"
html_title = f"JobMarmot {release}"
