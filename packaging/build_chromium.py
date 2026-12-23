#!/usr/bin/env python3
"""
build_chromium.py
=================
Make the extension for Edge, Chrome and other browsers based on Chromium.

The code is the one of ``extension/``, which Firefox uses as it is. Only the
manifest differs: Chromium runs the background script as a service worker, does
not know the keys of Firefox, and wants icons in PNG.

Usage
-----
  python packaging/build_chromium.py [--test]

Inputs
------
  extension/                 the extension for Firefox
  packaging/chromium/*.png   icons made from packaging/icon.png

Outputs
-------
  dist/chromium/                              the unpacked extension
  dist/jobmarmot-v<version>-edge.zip          the file for the store of Edge
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

#: Public key that gives an unpacked copy a fixed id, TEST_ID in
#: jobmarmot/chromium.py, so that the application accepts it. Nobody needs the
#: private part. A store refuses a manifest with a key and gives its own id.
TEST_KEY = (
    "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAwzTqGNhHuEIfugQurMj95+PnTYV+Xnfos+/v"
    "JnAfQqjBV3nWoOE+MjbwhjPL72qrXFTqLoE2FQOsunPbSpsqMVVoAI6mMNccFHuhni4sYiPLUc+lpZTK"
    "sQMc7m/4Gqxdv4r/rxIp6f48GJfH3BT3eILm8x94BBtEGjpKPIk5D3lUICuSFIj0h7iMja/EdGB/4su+"
    "7jQ3UX7/O9qBtU8bspjPEAuYF3pjh/fNKD3ux1lBTVpUo2Yb5I+QjV7U4UhHSs1CJgYT4RCSzjYN0OOJ"
    "7IH5PhHscUdeTSOWQh9W061eaS4Tb4WZVIx2lD0sMB97oi14VDcX3f1s4zapBA5ReQIDAQAB"
)

#: Oldest browser supported. 116 keeps the service worker alive while the
#: application is connected; the margin avoids versions nobody tests.
MINIMUM_CHROME = "120"

ICON_SIZES = (16, 32, 48, 128)


def chromium_manifest(manifest: dict, test: bool = False) -> dict:
    """The manifest for Chromium, from the one for Firefox.

    Parameters
    ----------
    manifest : dict
        Content of ``extension/manifest.json``; not changed.
    test : bool, default False
        Add :data:`TEST_KEY`.

    Returns
    -------
    dict
        The new manifest.
    """
    new = {k: v for k, v in manifest.items() if k != "browser_specific_settings"}
    icons = {str(size): f"icons/icon{size}.png" for size in ICON_SIZES}
    new["icons"] = icons
    new["action"] = {k: v for k, v in manifest["action"].items() if k != "default_area"}
    new["action"]["default_icon"] = icons
    (script,) = manifest["background"]["scripts"]
    new["background"] = {"service_worker": script, "type": "module"}
    new["minimum_chrome_version"] = MINIMUM_CHROME
    if test:
        new["key"] = TEST_KEY
    return new


def build(out: Path, test: bool = False) -> Path:
    """Write the unpacked extension and, unless *test*, its zip file.

    Parameters
    ----------
    out : pathlib.Path
        Folder for the results. Its sub-folder ``chromium`` is replaced.
    test : bool, default False
        Make a copy to load by hand instead of the file for the store.

    Returns
    -------
    pathlib.Path
        The unpacked extension if *test*, else the zip file.
    """
    source, folder = ROOT / "extension", out / "chromium"
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(source, folder, ignore=shutil.ignore_patterns("*.svg"))
    for size in ICON_SIZES:
        shutil.copy(ROOT / "packaging" / "chromium" / f"icon{size}.png", folder / "icons")
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    (folder / "manifest.json").write_text(
        json.dumps(chromium_manifest(manifest, test), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    if test:
        return folder
    target = out / f"jobmarmot-v{manifest['version']}-edge.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(folder.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(folder).as_posix())
    return target


def main(argv: list[str] | None = None) -> int:
    """Command line."""
    parser = argparse.ArgumentParser(description="Make the extension for Edge and Chrome.")
    parser.add_argument("--test", action="store_true",
                        help="a copy to load by hand, accepted by the application")
    parser.add_argument("--out", type=Path, default=ROOT / "dist", help="folder for the results")
    args = parser.parse_args(argv)
    print(build(args.out, args.test))
    return 0


if __name__ == "__main__":
    sys.exit(main())
