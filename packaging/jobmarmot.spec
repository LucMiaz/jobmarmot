# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller recipe: one folder holding the application and its bridge.

    pyinstaller --noconfirm packaging/jobmarmot.spec

A folder is used instead of a single file because a single-file program
unpacks itself at each start. The browser starts the bridge each time the
extension needs it, so this delay would be felt every time.
"""

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files

ROOT = Path(SPECPATH).parent
sys.path.insert(0, str(ROOT))
from jobmarmot import __version__  # noqa: E402

ICON = str(ROOT / "packaging" / "icon.png")
# release.yml puts the extension signed by Mozilla there, when it has the keys.
XPI = [(str(f), "jobmarmot/data") for f in (ROOT / "packaging" / "firefox").glob("jobmarmot.xpi")]
rl_datas, rl_binaries, rl_hidden = collect_all("reportlab")



def version_info(program: str, description: str):
    """The details Windows shows for a program, or None on the other systems.

    SignPath only signs files that carry the name and version of the product.
    """
    if sys.platform != "win32":
        return None
    from PyInstaller.utils.win32 import versioninfo as vi  # Windows only
    numbers = tuple(([int(n) for n in __version__.split(".")] + [0, 0, 0])[:4])
    texts = {"CompanyName": "JobMarmot", "FileDescription": description,
             "FileVersion": __version__, "InternalName": program,
             "LegalCopyright": "MIT licence", "OriginalFilename": f"{program}.exe",
             "ProductName": "JobMarmot", "ProductVersion": __version__}
    return vi.VSVersionInfo(
        ffi=vi.FixedFileInfo(filevers=numbers, prodvers=numbers),
        kids=[vi.StringFileInfo([vi.StringTable(  # US English, Unicode
            "040904B0", [vi.StringStruct(k, v) for k, v in texts.items()])]),
              vi.VarFileInfo([vi.VarStruct("Translation", [0x0409, 1200])])])


gui = Analysis(
    [str(ROOT / "packaging" / "run_gui.py")], pathex=[str(ROOT)],
    datas=[(str(ROOT / "jobmarmot" / "data"), "jobmarmot/data"), *XPI, *rl_datas,
           *collect_data_files("sv_ttk")],
    # Pillow imports its link with Tk by name, on Linux only, where PyInstaller misses it.
    binaries=rl_binaries, hiddenimports=["jobmarmot.gui", "PIL._tkinter_finder", *rl_hidden])
host = Analysis(
    [str(ROOT / "packaging" / "run_host.py")], pathex=[str(ROOT)],
    excludes=["tkinter", "openpyxl", "reportlab", "pypdf", "PIL"])

gui_exe = EXE(PYZ(gui.pure), gui.scripts, [], exclude_binaries=True, name="JobMarmot",
              console=False, icon=ICON, version=version_info("JobMarmot", "JobMarmot"))
# The bridge talks through its standard streams, so it is a console program.
# The browser starts it without showing a window.
host_exe = EXE(PYZ(host.pure), host.scripts, [], exclude_binaries=True, name="jobmarmot-host",
               console=True, icon=ICON,
               version=version_info("jobmarmot-host", "JobMarmot – link with the browser"))
folder = COLLECT(gui_exe, gui.binaries, gui.datas, host_exe, host.binaries, host.datas,
                 name="JobMarmot", upx=False)
if sys.platform == "darwin":
    app = BUNDLE(folder, name="JobMarmot.app", icon=ICON,
                 bundle_identifier="io.github.lucmiaz.jobmarmot", version=__version__)
