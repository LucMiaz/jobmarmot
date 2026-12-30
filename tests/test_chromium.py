"""The extension in a real Edge, talking to the real application.

What differs from Firefox: the manifest, the service worker, the messages
between the pages, the download of the CSV file and the registration. The form
itself is the subject of test_extension.py.

Needs Linux with ``xvfb-run``, ``xdotool``, ``openbox``, the ``selenium`` package
(for its WebSocket client) and Edge. Skipped otherwise:

    EDGE_BIN=/usr/bin/microsoft-edge-stable xvfb-run -s "-screen 0 1300x900x24" pytest tests/test_chromium.py
"""

import base64
import datetime as dt
import functools
import http.server
import importlib.util
import itertools
import json
import os
import shutil
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import pytest

websocket = pytest.importorskip("websocket")

import town_cases  # noqa: E402
from jobmarmot import __version__, chatbots, chromium, jobroom  # noqa: E402
from jobmarmot.importers import is_records_file  # noqa: E402
from jobmarmot.models import Application  # noqa: E402
from jobmarmot.storage import open_store  # noqa: E402
from jobmarmot.storage.tables import SETTINGS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EDGE = os.environ.get("EDGE_BIN")
EXTENSION = f"chrome-extension://{chromium.TEST_ID}"

pytestmark = pytest.mark.skipif(
    not (EDGE and os.environ.get("DISPLAY") and shutil.which("xdotool") and shutil.which("openbox")),
    reason="needs a display, xdotool, openbox and EDGE_BIN")


def wait_for(check, seconds=10):
    """Poll until *check()* is true; returns its value."""
    end = time.time() + seconds
    while time.time() < end:
        value = check()
        if value:
            return value
        time.sleep(0.2)
    return check()


class Page:
    """One tab or popup, through the DevTools protocol."""

    def __init__(self, address):
        self.socket = websocket.create_connection(address, suppress_origin=True, timeout=20)
        self.numbers = itertools.count(1)

    def send(self, method, **params):
        n = next(self.numbers)
        self.socket.send(json.dumps({"id": n, "method": method, "params": params}))
        while True:
            answer = json.loads(self.socket.recv())
            if answer.get("id") == n:
                assert "error" not in answer, answer
                return answer["result"]

    def run(self, script):
        """The value of an asynchronous function with this body."""
        result = self.send("Runtime.evaluate", expression=f"(async () => {{ {script} }})()",
                           awaitPromise=True, returnByValue=True)
        assert "exceptionDetails" not in result, result
        return result["result"].get("value")

    def request(self, message):
        """Ask the service worker."""
        answer = self.run(f"return await chrome.runtime.sendMessage({json.dumps(message)});")
        assert "failure" not in answer, answer
        return answer.get("value")


class Edge:
    """Edge with the extension."""

    def __init__(self, home, port):
        self.pages_port, self.downloads = port, home / "downloads"
        # Edge refuses remote control of its usual profile, so this is another one. It
        # looks for the application there, hence the link to what register() writes.
        profile, usual = home / "profile", home / ".config" / "microsoft-edge"
        profile.mkdir()
        (profile / "NativeMessagingHosts").symlink_to(usual / "NativeMessagingHosts")
        folder = load_builder().build(home / "dist", test=True)
        log = open(home / "edge.log", "w", encoding="utf-8")  # noqa: SIM115 - open while it runs
        self.process = subprocess.Popen([
            EDGE, f"--user-data-dir={profile}", f"--load-extension={folder}", "--no-first-run",
            "--no-default-browser-check", "--remote-debugging-port=0", "--no-sandbox", "--lang=fr",
            "--window-size=1300,900", "--window-position=0,0", "--disable-gpu",
            "--host-resolver-rules=MAP * 127.0.0.1",
            # Not an empty tab: Edge would open the settings page in that one.
            f"http://127.0.0.1:{port}/poor.html"],
            stdout=log, stderr=log, env={**os.environ, "HOME": str(home), "LANGUAGE": "fr"})
        self.port = int(wait_for(lambda: (profile / "DevToolsActivePort").exists()
                                 and (profile / "DevToolsActivePort").read_text(), 30).split()[0])

    def targets(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json/list") as answer:
            return json.load(answer)

    def page(self, start):
        """The open page whose address starts with *start*."""
        found = wait_for(lambda: [t for t in self.targets() if t["url"].startswith(start)
                                  and t["type"] in ("page", "other")])
        assert found, [t["url"] for t in self.targets()]
        return Page(found[0]["webSocketDebuggerUrl"])

    def settings(self):
        """The settings page, which the installation opens, once it is ready."""
        page = self.page(f"{EXTENSION}/ui/options.html")
        assert wait_for(lambda: page.run("return !!document.querySelector('[name=mode]:checked')"))
        return page

    def popup(self, address):
        """Open a page, then the popup with the keyboard, as only a gesture allows."""
        self.settings()  # opens in front, after the installation
        tab = self.page(f"http://127.0.0.1:{self.pages_port}/")
        tab.send("Page.navigate", url=address)
        tab.send("Page.bringToFront")
        time.sleep(1.5)
        subprocess.run(["xdotool", "search", "--onlyvisible", "--class", "microsoft-edge",
                        "windowactivate", "--sync"], check=False, capture_output=True)
        subprocess.run(["xdotool", "key", "--clearmodifiers", "alt+shift+j"], check=True)
        popup = self.page(f"{EXTENSION}/ui/editor.html")
        time.sleep(1.5)
        if os.environ.get("SCREENSHOTS"):
            subprocess.run(["scrot", "-o", f"{os.environ['SCREENSHOTS']}/edge-popup.png"], check=False)
        return tab, popup


def load_builder():
    """The module packaging/build_chromium.py, which is not in a package."""
    spec = importlib.util.spec_from_file_location("build", ROOT / "packaging" / "build_chromium.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def employer_site(tmp_path, monkeypatch):
    """A program linked to the browser that finds one page of an employer, and nothing else."""
    folder = tmp_path / "patch"
    folder.mkdir()
    (folder / "sitecustomize.py").write_text(f"""
from jobmarmot import sources
def follow(url, accept=""):
    if url.startswith("https://example.wd3.myworkdayjobs.com/ext/job/"):
        return open({str(ROOT / "tests" / "pages" / "jsonld.html")!r}, "rb").read(), url
    raise sources.SourceError("404")
sources.follow = follow
""", encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", str(folder))


@pytest.fixture
def edge(tmp_path, home, monkeypatch):
    """Edge linked to the application, with an empty SQLite store."""
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / ".config" / "microsoft-edge").mkdir(parents=True)
    chromium.register()
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=str(ROOT / "tests" / "pages"))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    wm = subprocess.Popen(["openbox"], stderr=subprocess.DEVNULL)
    browser = Edge(tmp_path, server.server_port)
    yield browser
    browser.process.terminate()
    browser.process.wait(20)
    wm.terminate()
    server.shutdown()


def test_saves_through_the_application(edge, record):
    """The settings page opens at the installation and shows the link."""
    page = edge.settings()
    assert wait_for(lambda: "SQLite" in page.run("return document.getElementById('state').textContent"))
    answer = page.request({"type": "save", "record": {**record, "uid": "li:1"}})
    assert answer == {"where": "app"}
    with open_store() as store:
        assert store.get("li:1")["description"] == record["description"]
    assert [r["uid"] for r in page.request({"type": "list"})["records"]] == ["li:1"]


def test_setup_page_until_the_application_is_there(edge):
    page = edge.settings()
    chromium.unregister()
    subprocess.run(["pkill", "-f", "jobmarmot.native_host"], check=False)
    time.sleep(1)
    page.run("location.reload()")
    time.sleep(2)
    page = edge.settings()
    visible = "return !document.getElementById('setup').hidden"
    assert wait_for(lambda: page.run(visible))
    assert f"v{__version__}-linux-x64" in page.run("return document.getElementById('download').href")
    if os.environ.get("SCREENSHOTS"):
        data = page.send("Page.captureScreenshot")["data"]
        Path(os.environ["SCREENSHOTS"], "edge-setup.png").write_bytes(base64.b64decode(data))
    chromium.register()
    assert wait_for(lambda: not page.run(visible), 15)


def test_popup_reads_the_page(edge):
    _, popup = edge.popup(f"http://jobs.example.org:{edge.pages_port}/jsonld.html")
    title = "return document.querySelector('[name=title]').value"
    assert wait_for(lambda: popup.run(title))
    popup.run("document.querySelector('[name=title]').value += ' MODIF';"
              "document.querySelector('[name=title]').dispatchEvent(new Event('input', {bubbles: true}));")
    page = edge.settings()
    drafts = wait_for(lambda: page.request({"type": "draft:list"}))
    assert drafts[0]["values"]["title"].endswith("MODIF")


def test_csv_file_without_the_application(edge, record):
    """The service worker has no createObjectURL; accents must survive its replacement."""
    page = edge.settings()
    edge.downloads.mkdir()
    page.send("Browser.setDownloadBehavior", behavior="allow", downloadPath=str(edge.downloads))
    page.request({"type": "settings:set", "values": {"mode": "csv", "autoCsv": False}})
    page.request({"type": "save", "record": {**record, "uid": "li:1"}})
    assert page.request({"type": "csv:export"})["count"] == 1
    (file,) = wait_for(lambda: [f for f in edge.downloads.rglob("*") if f.is_file()])
    assert is_records_file(file)
    assert "Rue du Marché" in file.read_text(encoding="utf-8-sig")


def test_job_room_is_filled(edge):
    jobroom.prepare([Application(dt.date(2026, 12, 4), "Exemple SA", "Rue du Marché 1, 1700 Fribourg",
                                 title="Graphiste", rate="80", activity="temps partiel")], "2026-12")
    tab, popup = edge.popup(f"http://www.job-room.ch:{edge.pages_port}/work-efforts/create.html")
    entry = "document.querySelector('#jr-entries button')"
    assert wait_for(lambda: popup.run(f"return !!{entry}"))
    popup.run(f"{entry}.click()")
    company = "return [...document.querySelectorAll('input')].map((e) => e.value).join('|')"
    assert wait_for(lambda: "Exemple SA" in tab.run(company))


def test_the_mention_replaces_a_missing_contact(edge):
    with open_store() as store:
        store.put(SETTINGS, [{"uid": jobroom.SETTING, "content": json.dumps({"contact": True})}])
    jobroom.prepare([Application(dt.date(2026, 12, 4), "Exemple SA", "Rue du Marché 1, 1700 Fribourg",
                                 title="Graphiste", rate="80")], "2026-12")
    tab, popup = edge.popup(f"http://www.job-room.ch:{edge.pages_port}/work-efforts/create.html")
    entry = "document.querySelector('#jr-entries button')"
    assert wait_for(lambda: popup.run(f"return !!{entry}"))
    popup.run(f"{entry}.click()")
    contact = "return document.querySelector('input[id*=contact-person]').value"
    assert wait_for(lambda: tab.run(contact)) == "Pas de personne de contact indiquée"


def test_month_stays_and_filled_entries_go_last(edge):
    def app(day, company, **more):
        return Application(dt.date(2026, 12, day), company, title="Graphiste", **more)
    # Saved in the browser in another month than the prepared one.
    with open_store() as store:
        store.upsert({"url": "https://example.org/11", "title": "Texter", "company": "Novembre SA",
                      "date_applied": "2026-11-03"})
    jobroom.prepare([app(4, "Exemple SA"), app(5, "Muster AG")], "2026-12")
    address = f"http://www.job-room.ch:{edge.pages_port}/work-efforts/create.html"

    def again():
        """Click elsewhere, which closes the popup, and open it once more."""
        popup.run("setTimeout(() => window.close())")
        tab.send("Page.navigate", url=f"http://127.0.0.1:{edge.pages_port}/poor.html")
        time.sleep(1)
        return edge.popup(address)
    names = "return [...document.querySelectorAll('#jr-entries .item-title')].map((e) => e.textContent).join('|')"
    tab, popup = edge.popup(address)
    assert wait_for(lambda: popup.run(names)) == "Graphiste — Exemple SA|Graphiste — Muster AG"
    popup.run("document.querySelector('#jr-entries button').click()")
    assert wait_for(lambda: popup.run(names) == "Graphiste — Muster AG|Graphiste — Exemple SA")
    popup.run("const s = document.getElementById('jr-month'); s.value = '2026-11'; s.onchange()")
    assert wait_for(lambda: popup.run(names) == "Texter — Novembre SA")
    tab, popup = again()
    assert wait_for(lambda: popup.run(names)) == "Texter — Novembre SA"
    # Another month prepared by the application is shown at first.
    jobroom.prepare([Application(dt.date(2026, 10, 1), "Octobre SA", title="Texter")], "2026-10")
    tab, popup = again()
    assert wait_for(lambda: popup.run(names)) == "Texter — Octobre SA"


def test_town_and_country(edge):
    form = f"http://www.job-room.ch:{edge.pages_port}/work-efforts/create.html"
    tab, _popup = edge.popup(form)
    for address, left, values in town_cases.CASES:
        tab.send("Page.navigate", url=form)
        assert wait_for(lambda: tab.run("return !!window.model && !window.answer"))
        tab.run(town_cases.script(address))
        assert wait_for(lambda: tab.run("return !!window.answer"), 20)
        town_cases.check(tab.run("return JSON.stringify([window.answer, window.model])"),
                         left, values)


def test_the_page_of_the_employer_completes_a_saved_post(edge):
    """The post was saved on LinkedIn; the user then opens it at the employer."""
    with open_store() as store:
        store.upsert({"url": "https://www.linkedin.com/jobs/view/4100000001/",
                      "title": "Buchhändler/in 60 %", "company": "Muster AG",
                      "location": "Chur, Graubünden, Schweiz"})
    address = f"http://jobs.example.org:{edge.pages_port}/jsonld.html"
    _tab, popup = edge.popup(address)
    same = "[...document.querySelectorAll('#messages button')].find((b) => /C'est la même/.test(b.textContent))"
    assert wait_for(lambda: popup.run(f"return !!{same}"))
    popup.run(f"{same}.click()")
    value = "return document.querySelector('[name={}]').value"
    assert wait_for(lambda: popup.run(value.format("post_url")) == address)
    assert popup.run(value.format("url")) == "https://www.linkedin.com/jobs/view/4100000001/"
    popup.run("document.getElementById('save').click()")
    assert wait_for(lambda: popup.run("return document.body.dataset.saved") == "yes")
    with open_store() as store:
        new = store.get("li:4100000001")
    assert new["post_url"] == address
    assert new["postcode"] and new["location"].endswith(f"{new['postcode']} {new['town']}")


@pytest.mark.parametrize("query, posts", [("", True), ("?field", False)])
def test_chat_receives_the_text(edge, tmp_path, query, posts):
    """Adding the files and sending the message are left to the user."""
    address = f"http://chat.example.org:{edge.pages_port}/chat.html{query}"
    chatbots.leave(chatbots.Chatbot("Exemple", address), "Première ligne\nDeuxième ligne",
                   *([tmp_path, ["jobs.json"], True] if posts else []))
    tab, popup = edge.popup(address)
    assert wait_for(lambda: tab.run("return window.text")) == "Première ligne\nDeuxième ligne"
    assert not tab.run("return window.sent")
    view = wait_for(lambda: popup.run("return document.querySelector('#chat-messages .good')"
                                      " && document.getElementById('chat-view').innerText"))
    assert ("jobs.json" in view) == (str(tmp_path) in view) == posts
    # The letter to adapt is asked for only then.
    assert popup.run("return document.getElementById('chat-letter').hidden") != posts


def test_chat_without_a_field(edge):
    """Before signing in, there is often none."""
    address = f"http://chat.example.org:{edge.pages_port}/chat.html?login"
    chatbots.leave(chatbots.Chatbot("Exemple", address), "Texte")
    _tab, popup = edge.popup(address)
    assert wait_for(lambda: popup.run("return !!document.querySelector('#chat-messages .warn')"))


def test_nothing_goes_to_another_site(edge):
    chatbots.leave(chatbots.Chatbot("Exemple", "https://chat.example.org/"), "Texte")
    tab, popup = edge.popup(f"http://other.example.com:{edge.pages_port}/chat.html")
    time.sleep(1)
    assert popup.run("return document.getElementById('chat-view').hidden")
    assert not tab.run("return window.text")


def test_the_page_of_linkedin_completes_a_saved_post(edge):
    """A post saved without the link of the employer, opened again by the user."""
    with open_store() as store:
        store.upsert({"url": "https://www.linkedin.com/jobs/view/1234567890/",
                      "title": "Titre choisi", "company": "Institut Exemple"})
    _tab, popup = edge.popup(
        f"http://www.linkedin.com:{edge.pages_port}/linkedin.html?currentJobId=1234567890")
    value = "return document.querySelector('[name={}]').value"
    assert wait_for(lambda: popup.run(value.format("post_url")))
    popup.run("document.getElementById('save').click()")
    assert wait_for(lambda: popup.run("return document.body.dataset.saved") == "yes")
    with open_store() as store:
        new = store.get("li:1234567890")
    assert new["post_url"] == "https://example.wd3.myworkdayjobs.com/ext/job/Chur/Designer_R-12345"
    assert (new["ref"], new["title"]) == ("R-12345", "Titre choisi")
    assert "Mise en page de brochures" in new["description"]


def test_the_employers_page_completes_a_new_post(employer_site, edge):
    """Without a click: the post is on LinkedIn, its address and contact at the employer."""
    _tab, popup = edge.popup(
        f"http://www.linkedin.com:{edge.pages_port}/linkedin.html?currentJobId=1234567890")
    value = "return document.querySelector('[name={}]').value"
    assert wait_for(lambda: popup.run(value.format("street"))) == "Beispielweg"
    assert popup.run(value.format("contact")) == "Frau Anna Beispiel"
    assert popup.run(value.format("ref")) == "R-12345"  # from the link; what is there stays
    assert popup.run(value.format("title")).startswith("Graphic Designer")
    assert "page de l'employeur" in popup.run("return document.getElementById('employer').textContent")


def test_no_page_is_read_if_the_user_does_not_want_it(employer_site, edge):
    edge.settings().run("document.getElementById('read-employer').click()")
    _tab, popup = edge.popup(
        f"http://www.linkedin.com:{edge.pages_port}/linkedin.html?currentJobId=1234567890")
    time.sleep(2)
    assert popup.run("return document.querySelector('[name=post_url]').value")
    assert not popup.run("return document.querySelector('[name=street]').value")


def test_two_saved_entries_are_merged(edge):
    with open_store() as store:
        store.upsert({"url": "https://www.linkedin.com/jobs/view/1234567890/", "title": "Texter/in 80 %",
                      "company": "Muster AG", "location": "Bern, Schweiz", "description": "Text"})
        store.upsert({"url": "https://muster.example/7", "title": "Texter/in", "company": "Muster AG",
                      "location": "Marktgasse 1, 3011 Bern", "date_applied": "2026-12-03"})
        store.upsert({"url": "https://other.example/7", "title": "Texter/in", "company": "Muster AG",
                      "ref": "9999"})
    _tab, popup = edge.popup(f"http://127.0.0.1:{edge.pages_port}/poor.html")
    popup.run("document.getElementById('show-list').click()")
    asked = "return document.getElementById('msg-merge')?.textContent ?? ''"
    assert wait_for(lambda: "Texter/in" in popup.run(asked))
    if os.environ.get("SCREENSHOTS"):
        subprocess.run(["scrot", "-o", f"{os.environ['SCREENSHOTS']}/edge-merge.png"], check=False)
    # Every pair is asked about; only the one of LinkedIn and the application is the same job.
    for _ in range(3):
        text = wait_for(lambda: popup.run(asked))
        if not text:
            break
        same = "other.example" not in text
        popup.run(f"document.querySelectorAll('#msg-merge button')[{0 if same else 1}].click()")
        wait_for(lambda text=text: popup.run(asked) != text)
        time.sleep(1)
    with open_store() as store:
        records = {r["uid"]: r for r in store.list()}
    assert set(records) == {"url:muster.example/7", "url:other.example/7"}
    new = records["url:muster.example/7"]
    assert (new["url"], new["post_url"]) == (
        "https://www.linkedin.com/jobs/view/1234567890/", "https://muster.example/7")
    assert (new["description"], new["street"], new["date_applied"]) == ("Text", "Marktgasse", "2026-12-03")
    # The page of LinkedIn now opens the merged entry.
    page = edge.settings()
    assert page.request({"type": "resolve", "uid": "li:1234567890"}) == "url:muster.example/7"
