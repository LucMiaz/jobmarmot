"""Check a packaged application: python packaging/smoke_test.py <folder>.

The folder holds both programs ("JobMarmot.app/Contents/MacOS" on macOS).
The bridge must answer with each back end, which shows that the database
drivers were packaged, and the window must stay open.
"""

import json
import os
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def ask(program: Path, home: Path, message: dict) -> dict:
    """Send one message to the bridge and return its answer."""
    data = json.dumps(message).encode()
    out = subprocess.run([program, "manifest.json", "jobmarmot@lucmiaz.github.io"],
                         input=struct.pack("=I", len(data)) + data, capture_output=True,
                         timeout=120, check=True, env={**os.environ, "JOBMARMOT_HOME": str(home)})
    return json.loads(out.stdout[4:])


def main() -> int:
    """Run the checks; an exception means failure."""
    folder = Path(sys.argv[1]).resolve()
    ext = ".exe" if sys.platform.startswith("win") else ""
    host, gui = folder / f"jobmarmot-host{ext}", folder / f"JobMarmot{ext}"
    if (folder / "Uninstall.exe").exists():  # from the Windows installer
        language = (folder / "language.txt").read_text(encoding="utf-8")
        assert language in ("fr", "de", "it", "en"), language
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        home = Path(tmp)
        rec = {"url": "https://example.org/1", "title": "Été 語"}
        assert ask(host, home, {"id": 1, "cmd": "upsert", "record": rec})["record"]["title"] == "Été 語"
        for backend in ("mariadb", "postgresql"):
            (home / "config.json").write_text(json.dumps(
                {"store": {"backend": backend, "host": "127.0.0.1", "port": 1}}), encoding="utf-8")
            error = ask(host, home, {"id": 1, "cmd": "hello"})["store_error"]
            # No server listens there; a missing driver would say "Pilote … absent".
            assert "127.0.0.1" in error, error
        # The window links the browsers when it opens. On Windows that would send the
        # registry of this computer to the temporary folder, which is deleted below.
        (home / "config.json").write_text('{"unlinked": true}', encoding="utf-8")
        window = subprocess.Popen([gui], env={**os.environ, "JOBMARMOT_HOME": str(home),
                                              "HOME": tmp, "USERPROFILE": tmp})
        time.sleep(10)
        alive = window.poll() is None
        window.kill()
        window.wait()
        assert alive, f"the window closed with status {window.returncode}"
        assert not list(home.rglob("io.github.lucmiaz.jobmarmot*.json")), \
            "the window linked the browsers to a temporary folder"
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
