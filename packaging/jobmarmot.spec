# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller recipe: one folder holding the application and its bridge.

    pyinstaller --noconfirm packaging/jobmarmot.spec

A folder is used instead of a single file because a single-file program
unpacks itself at each start. Firefox starts the bridge each time the
extension needs it, so this delay would be felt every time.
"""

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).parent
sys.path.insert(0, str(ROOT))
from jobmarmot import __version__  # noqa: E402

ICON = str(ROOT / "packaging" / "icon.png")
# release.yml puts the extension signed by Mozilla there, when it has the keys.
XPI = [(str(f), "jobmarmot/data") for f in (ROOT / "packaging" / "firefox").glob("jobmarmot.xpi")]
rl_datas, rl_binaries, rl_hidden = collect_all("reportlab")

gui = Analysis(
    [str(ROOT / "packaging" / "run_gui.py")], pathex=[str(ROOT)],
    datas=[(str(ROOT / "jobmarmot" / "data"), "jobmarmot/data"), *XPI, *rl_datas],
    binaries=rl_binaries, hiddenimports=["jobmarmot.gui", *rl_hidden])
host = Analysis(
    [str(ROOT / "packaging" / "run_host.py")], pathex=[str(ROOT)],
    excludes=["tkinter", "openpyxl", "reportlab", "pypdf", "PIL"])

gui_exe = EXE(PYZ(gui.pure), gui.scripts, [], exclude_binaries=True, name="JobMarmot",
              console=False, icon=ICON)
# The bridge talks through its standard streams, so it is a console program.
# Firefox starts it without showing a window.
host_exe = EXE(PYZ(host.pure), host.scripts, [], exclude_binaries=True, name="jobmarmot-host",
               console=True, icon=ICON)
folder = COLLECT(gui_exe, gui.binaries, gui.datas, host_exe, host.binaries, host.datas,
                 name="JobMarmot", upx=False)
if sys.platform == "darwin":
    app = BUNDLE(folder, name="JobMarmot.app", icon=ICON,
                 bundle_identifier="io.github.lucmiaz.jobmarmot", version=__version__)
