"""JobMarmot — track job applications and fill the Swiss form 716.007 f.

The package holds the desktop application (:mod:`jobmarmot.gui`), the bridge
to the Firefox extension (:mod:`jobmarmot.native_host`) and the storage
back ends the two share (:mod:`jobmarmot.storage`).
"""

#: Version of the application and of the extension; ``pyproject.toml`` reads it
#: from here. ``extension/manifest.json`` and the first entry of ``CHANGELOG.md``
#: must hold the same number; ``tests/test_packaging.py`` checks it.
__version__ = "1.4.1"
