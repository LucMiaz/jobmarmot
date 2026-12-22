"""Updates, against answers made up here instead of those of GitHub."""

import hashlib
import io
import json

import pytest

from jobmarmot import __version__, update

INSTALLER = b"MZ" + bytes(500_000)
NAME = "jobmarmot-v99.0-windows-x64-setup.exe"
BASE = "https://example.org/"


@pytest.fixture
def github(monkeypatch):
    """Serve a release from memory; returns its files, which a test may change."""
    files = {NAME: INSTALLER,
             "SHA256SUMS.txt": f"{hashlib.sha256(INSTALLER).hexdigest()}  {NAME}\n".encode()}

    def answer(url):
        if url.startswith("https://api.github.com/"):
            return io.BytesIO(json.dumps({
                "tag_name": "v99.0", "html_url": BASE,
                "assets": [{"name": n, "browser_download_url": BASE + n} for n in files]}).encode())
        return io.BytesIO(files[url.removeprefix(BASE)])
    monkeypatch.setattr(update, "_open", answer)
    monkeypatch.setattr(update.platform, "machine", lambda: "AMD64")
    return files


def test_download_is_checked(github):
    release = update.latest()
    assert release.version == "99.0" and update.is_newer(release)
    seen = []
    path = update.download(release, seen.append)
    assert path.name == NAME and path.read_bytes() == INSTALLER
    assert seen[-1] == len(INSTALLER)


def test_altered_installer_is_refused(github):
    github[NAME] = INSTALLER + b"x"
    with pytest.raises(update.UpdateError):
        update.download(update.latest())


def test_release_without_installer_for_this_computer(github, monkeypatch):
    monkeypatch.setattr(update.platform, "machine", lambda: "ARM64")
    assert update.installer_name(update.latest()) is None
    with pytest.raises(update.UpdateError):
        update.download(update.latest())


def test_running_version_is_not_an_update():
    assert not update.is_newer(update.Release(__version__))
    assert not update.is_newer(update.Release("0.9"))


def test_only_encrypted_addresses_are_opened():
    with pytest.raises(update.UpdateError):
        update._open("http://example.org/x")


def test_run_from_python_is_not_installed():
    """Without the installer, only the page of the release is offered."""
    assert not update.installed()
