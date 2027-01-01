"""The extension in a real Firefox, talking to the real application.

The popup is opened with the keyboard shortcut and driven with real key
presses (``xdotool``), because Firefox grants access to the page only after a
gesture of the user and destroys the popup when it loses the focus. Both are
what these tests are about.

They need Linux with ``xvfb-run``, ``xdotool``, a window manager
(``openbox``), Firefox, geckodriver and the ``selenium`` package, and are
skipped otherwise:

    xvfb-run -s "-screen 0 1300x900x24" pytest tests/test_extension.py
"""

import datetime as dt
import functools
import http.server
import json
import os
import shutil
import subprocess
import threading
import time
import zipfile
from pathlib import Path

import pytest

selenium = pytest.importorskip("selenium")
from selenium import webdriver  # noqa: E402
from selenium.webdriver.common.by import By  # noqa: E402

import town_cases  # noqa: E402
from jobmarmot import __version__, chatbots, firefox, jobroom  # noqa: E402
from jobmarmot.models import Application  # noqa: E402
from jobmarmot.storage import open_store  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FIREFOX = os.environ.get("FIREFOX_BIN") or shutil.which("firefox")

pytestmark = pytest.mark.skipif(
    not (os.environ.get("DISPLAY") and shutil.which("xdotool") and shutil.which("openbox")
         and FIREFOX), reason="needs a display, xdotool, openbox and Firefox")


@pytest.fixture(scope="module")
def pages():
    """Serve tests/pages; returns the port."""
    class Quiet(http.server.SimpleHTTPRequestHandler):
        """Does not log each request."""

        def log_message(self, *_args):
            """Say nothing."""

    handler = functools.partial(Quiet, directory=str(ROOT / "tests" / "pages"))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_port
    server.shutdown()


class Browser:
    """Firefox with the extension, and what a user can do with it."""

    def __init__(self, tmp_path, port):
        self.port = port
        self.downloads = tmp_path / "downloads"
        self.downloads.mkdir()
        self.shots = Path(os.environ.get("SCREENSHOTS", tmp_path))
        opts = webdriver.FirefoxOptions()
        opts.binary_location = FIREFOX
        for name, value in {
            # Pages of job sites are played by the local server.
            "network.dns.localDomains": "www.linkedin.com,jobs.example.org,other.example.org,"
                                        "www.job-room.ch,jobs.sbb.ch,jobs.admin.ch,"
                                        "chat.example.org",
            "network.stricttransportsecurity.preloadlist": False,
            "dom.security.https_first": False,
            "dom.security.https_first_schemeless": False,
            "browser.download.folderList": 2, "browser.download.dir": str(self.downloads),
            "browser.download.useDownloadDir": True, "intl.locale.requested": "fr",
        }.items():
            opts.set_preference(name, value)
        # Pages of an extension are privileged: scripts may run there only so.
        service = webdriver.FirefoxService(service_args=["--allow-system-access"])
        self.driver = webdriver.Firefox(options=opts, service=service)
        xpi = tmp_path / "ext.xpi"
        with zipfile.ZipFile(xpi, "w") as z:
            for f in (ROOT / "extension").rglob("*"):
                if f.is_file():
                    z.write(f, f.relative_to(ROOT / "extension"))
        # On an empty tab, Firefox would load the settings page in that tab.
        self.driver.get(f"http://127.0.0.1:{port}/poor.html")
        self.driver.install_addon(str(xpi), temporary=True)
        time.sleep(1.5)
        # The installation opens the settings page. WebDriver may not load a
        # page of an extension itself, so this tab is kept to run scripts in.
        self.main, self.helper = self.driver.window_handles
        self.driver.switch_to.window(self.main)

    def visit(self, page, host="jobs.example.org"):
        self.driver.switch_to.window(self.main)
        self.driver.get(f"http://{host}:{self.port}/{page}")

    def keys(self, *keys):
        subprocess.run(["xdotool", "key", "--clearmodifiers", *keys], check=True)
        time.sleep(0.15)

    def type(self, text):
        subprocess.run(["xdotool", "type", "--delay", "15", text], check=True)

    def open_popup(self):
        self.driver.switch_to.window(self.main)
        subprocess.run(["xdotool", "search", "--onlyvisible", "--class", "firefox",
                        "windowactivate", "--sync"], check=True, capture_output=True)
        self.keys("alt+shift+j")
        time.sleep(2.5)

    def click(self, x, y):
        """Click at a position of the screen."""
        subprocess.run(["xdotool", "mousemove", str(x), str(y), "click", "1"], check=True)
        time.sleep(0.2)

    def add_to_title(self, text):
        """Click in the title field of the open popup and type at its end.

        The popup hangs from the right of the 1300 px wide window; its first
        field is about 135 px below its top.
        """
        self.click(1050, 235)
        self.keys("End")
        self.type(text)

    def click_away(self):
        """Click in the page, outside of the popup.

        The page receives this click too. It goes to the left margin, where no page has
        anything: further in, the fonts of the machine decide what is under the mouse.
        """
        self.click(4, 700)

    def shot(self, name):
        subprocess.run(["scrot", "-o", str(self.shots / f"{name}.png")], check=False)

    def in_extension(self, script, *args):
        """Run a script in the settings page of the extension."""
        self.driver.switch_to.window(self.helper)
        return self.driver.execute_async_script(
            "const done = arguments[arguments.length - 1];"
            f"(async () => {{ {script} }})().then(done, (e) => done('ERROR ' + e));", *args)

    def storage(self):
        return self.in_extension("return await browser.storage.local.get(null);")

    def drafts(self):
        return {k: v for k, v in self.storage().items() if k.startswith("draft:")}

    def editor(self, uid):
        """Open the form of *uid* in a tab, where it can be inspected."""
        before = set(self.driver.window_handles)
        self.in_extension("await browser.tabs.create({url: '/ui/editor.html?tab=1&uid=' + "
                          "encodeURIComponent(arguments_[0])});".replace("arguments_[0]", repr(uid)))
        (new,) = wait_for(lambda: set(self.driver.window_handles) - before)
        self.driver.switch_to.window(new)
        time.sleep(1.2)

    def value(self, field):
        return self.driver.find_element(By.NAME, field).get_property("value")


@pytest.fixture
def ff(tmp_path, pages, home, monkeypatch):
    """Firefox linked to the application, with an empty SQLite store."""
    # Firefox looks for the host manifest in the user's home.
    monkeypatch.setenv("HOME", str(tmp_path))
    firefox.register()
    wm = subprocess.Popen(["openbox"], stderr=subprocess.DEVNULL)
    browser = Browser(tmp_path, pages)
    yield browser
    browser.driver.quit()
    wm.terminate()


def stored(uid):
    with open_store() as store:
        return store.get(uid)


def wait_for(check, seconds=8):
    """Poll until *check()* is true; returns its value."""
    end = time.time() + seconds
    while time.time() < end:
        value = check()
        if value:
            return value
        time.sleep(0.2)
    return check()


def test_linkedin_edit_survives_clicking_away_then_saves(ff):
    """The scenario the extension was made for."""
    uid = "li:1234567890"
    ff.visit("linkedin.html?currentJobId=1234567890", host="www.linkedin.com")
    ff.open_popup()
    ff.shot("popup-linkedin")
    ff.add_to_title(" MODIF")
    ff.shot("popup-typed")
    ff.click_away()  # at once: no pause for the extension to finish
    draft = wait_for(lambda: ff.drafts().get(f"draft:{uid}"))
    assert draft, "the edit was lost"
    assert draft["values"]["title"] == "Graphic Designer (80 – 100 %) MODIF"
    assert draft["values"]["company"] == "Institut Exemple"
    assert draft["values"]["location"] == "Coire, Grisons, Suisse"
    assert stored(uid) is None

    ff.visit("linkedin.html?currentJobId=1234567890", host="www.linkedin.com")
    ff.open_popup()
    ff.shot("popup-draft-restored")
    ff.click_away()

    ff.editor(uid)
    assert ff.value("title").endswith("MODIF")
    ff.driver.find_element(By.ID, "save").click()
    review = ff.driver.find_elements(By.CSS_SELECTOR, "#msg-save button")
    if review:
        review[0].click()
    assert wait_for(lambda: stored(uid))
    rec = stored(uid)
    assert "Mise en page de brochures" in rec["description"]
    assert rec["site"] == "linkedin.com"
    assert ff.drafts() == {}


def test_progress_is_added_to_a_saved_post(ff, record):
    """Reopening a saved post shows it; dates move the status."""
    with open_store() as store:
        uid = store.upsert(record)["uid"]
    ff.editor(uid)
    d = ff.driver
    assert ff.value("contact") == "Mme Dupont"
    d.execute_script("const i=document.querySelector('[name=date_interview]');"
                     "i.value='2027-01-12'; i.dispatchEvent(new Event('input'));")
    assert ff.value("status") == "interview"
    d.execute_script("const s=document.querySelector('[name=status]');"
                     "s.value='rejected'; s.dispatchEvent(new Event('input'));")
    assert ff.value("date_rejected") == time.strftime("%Y-%m-%d")
    d.find_element(By.ID, "save").click()
    assert wait_for(lambda: stored(uid)["status"] == "rejected")
    assert stored(uid)["date_interview"] == "2027-01-12"
    assert stored(uid)["description"] == record["description"]


EXTRACT = (ROOT / "extension" / "content" / "extract.js").read_text(encoding="utf-8")


@pytest.mark.parametrize("host, page, expected", [
    ("jobs.example.org", "jsonld.html", {"title": "Buchhändler/in 60 %", "company": "Muster AG", "ref": "MU-117",
                     "location": "Beispielweg 3, 7000 Chur", "contact": "Frau Anna Beispiel",
                     "contact_info": "jobs@muster.example", "rate": "60 %"}),
    ("jobs.admin.ch", "federal.html", {
                      "title": "Conducteur ou conductrice de travaux",
                      "company": "Office fédéral des exemples OFEX",
                      "location": "Espace de l’Exemple 10, 3003 Berne",
                      "rate": "80-100%", "ref": "JRQ$540-99999",
                      "contact": "Mme Claire Dupont-Exemple",
                      "contact_info": "+41 58 000 00 00, claire@exemple.example"}),
    # Their title is "Search job", and they have no data for search engines.
    ("www.job-room.ch", "job-room.html", {
        "title": "Bibliothécaire documentaliste", "company": "Bibliothèque Exemple SA",
        "location": "2942 Alle", "rate": "80% - 100%", "contact": "Mme Claire Dupont-Exemple",
        "contact_info": "claire@exemple.example"}),
    # Its data for search engines name the seat of the railways as the place.
    ("jobs.sbb.ch", "sbb.html", {
        "title": "Fachperson Archiv", "company": "SBB CFF FFS", "location": "Olten",
        "rate": "60-80%", "ref": "199999", "contact": "Anna Beispiel",
        "contact_info": "+41 79 000 00 00"}),
])
def test_reading_of_other_sites(ff, host, page, expected):
    ff.visit(page, host)
    # The file is one expression; "return" must be on its first line.
    result = ff.driver.execute_script("return " + EXTRACT[EXTRACT.index("(() => {"):])
    assert result["errors"] == []
    best = {f: max(c, key=lambda x: x["conf"])["value"] for f, c in result["fields"].items()}
    assert {k: best.get(k) for k in expected} == expected


def test_job_inside_a_frame(ff):
    """The page of a recruiting service embedded by an employer.

    Firefox does not let the extension read it, so the extension offers to
    open it in a tab of its own.
    """
    ff.visit("frame.html")
    ff.open_popup()
    ff.shot("popup-frame")
    before = set(ff.driver.window_handles)
    ff.click(935, 247)  # the first button of the message
    (new,) = wait_for(lambda: set(ff.driver.window_handles) - before)
    ff.driver.switch_to.window(new)
    assert wait_for(lambda: ff.driver.current_url.startswith("http://other.example.org"))


def test_unsure_values_are_shown_for_review(ff):
    """Nothing doubtful is saved before the user has confirmed it."""
    ff.visit("poor.html")
    ff.driver.execute_script("getSelection().selectAllChildren(document.getElementById('job'))")
    ff.open_popup()
    ff.shot("popup-review")
    ff.click(1213, 666)  # the "save" button, at the bottom right of the popup
    ff.shot("popup-review-asked")
    ff.click_away()
    with open_store() as store:
        assert store.list() == []


def test_without_the_application_nothing_is_lost(ff, record):
    """Posts wait in Firefox and are sent when the application is linked."""
    firefox.unregister()
    # The settings page has just used the bridge, which stays open for a while.
    subprocess.run(["pkill", "-f", "jobmarmot.native_host"], check=False)
    time.sleep(1)
    message = json.dumps({"type": "save", "record": {**record, "uid": "li:1"}})
    answer = ff.in_extension(f"return (await browser.runtime.sendMessage({message})).value;")
    assert answer["where"] == "queued"
    assert "rec:li:1" in ff.storage()
    firefox.register()
    answer = ff.in_extension("return (await browser.runtime.sendMessage({type: 'flush'})).value;")
    assert answer == {"left": 0, "error": ""}
    assert stored("li:1")["title"] == record["title"]
    assert "rec:li:1" not in ff.storage()


def test_csv_mode_writes_a_file_the_application_reads(ff, record):
    from jobmarmot.importers import is_records_file
    from jobmarmot.storage.csvfile import CSVStore
    script = ("await browser.runtime.sendMessage({type:'settings:set', values:{mode:'csv'}});"
              "for (const uid of ['li:1', 'li:2']) await browser.runtime.sendMessage("
              "{type:'save', record: {...%s, uid}});"
              "return (await browser.runtime.sendMessage({type:'list'})).value;" % json.dumps(record))
    assert len(ff.in_extension(script)["records"]) == 2
    files = list(ff.downloads.rglob("*.csv"))
    assert [f.name for f in files] == ["postulations.csv"]  # replaced, not numbered
    assert is_records_file(files[0])
    rows = CSVStore(files[0]).list()
    assert {r["uid"] for r in rows} == {"li:1", "li:2"}
    assert rows[0]["description"] == record["description"]


def test_the_prepared_month_fills_the_job_room(ff):
    """The popup fills the site's form; saving it is left to the user."""
    form, company = "portal.work-efforts.edit-form.", "home.tools.job-publication.company."
    jobroom.prepare([
        Application(date=dt.date(2026, 12, 3), company="Exemple SA", title="Graphic Designer",
                    address="Rue du Marché 1, 1700 Fribourg", contact="Mme Dupont",
                    phone="a@exemple.example", activity="temps partiel", rate="80",
                    result="négatif", reason="Poste repourvu", url="https://example.org/job/1"),
        Application(date=dt.date(2026, 12, 9), company="Muster AG", title="Buchhändler/in",
                    address="8001 Zürich", mode="téléphone", phone="026 000 00 00",
                    assigned="oui", activity="plein temps", result="entretien"),
        Application(date=dt.date(2026, 12, 10), company="Beispiel GmbH", title="Texter",
                    address="Hauptstrasse 5, Postfach 12, 79100 Freiburg, Deutschland",
                    url="https://www.linkedin.com/jobs/view/1", rate="80-100",
                    post_url="https://example.org/job/2"),
        Application(date=dt.date(2026, 11, 9), company="Avant", title="Autre mois"),
    ], "2026-12")
    expected = [
        {"alv-date-input-portal.global.date-1": "03.12.2026",
         f"alv-checkbox-{form}apply-channel.electronic-0": True,
         f"alv-input-field-{company}name-0": "Exemple SA",
         f"alv-input-field-{company}street-0": "Rue du Marché",
         f"alv-input-field-{company}house-number-0": "1",
         f"alv-input-field-{form}contact-person-0": "Mme Dupont",
         "alv-input-field-global.contact.email-0": "a@exemple.example",
         f"alv-input-field-{form}company.online-form-url.label-0": "https://example.org/job/1",
         "alv-input-field-portal.global.job-title-0": "Graphic Designer",
         "r0": "false", "r1": "PARTTIME", "r2": "REJECTED", "town": "1700 Fribourg",
         f"alv-textarea-{form}rejection-reason-0": "Poste repourvu"},
        {"alv-date-input-portal.global.date-1": "09.12.2026",
         f"alv-checkbox-{form}apply-channel.phone-0": True,
         f"alv-input-field-{company}name-0": "Muster AG",
         "alv-input-field-portal.global.phone-0": "026 000 00 00",
         "alv-input-field-portal.global.job-title-0": "Buchhändler/in",
         "r0": "true", "r1": "FULLTIME", "r2": "PENDING", "town": "8001 Zürich",
         "alv-checkbox-0": True},
        {"alv-date-input-portal.global.date-1": "10.12.2026",
         f"alv-checkbox-{form}apply-channel.electronic-0": True,
         f"alv-input-field-{company}name-0": "Beispiel GmbH",
         f"alv-input-field-{company}street-0": "Hauptstrasse",
         f"alv-input-field-{company}house-number-0": "5",
         f"alv-input-field-{company}postbox-number-0": "12", "country": "2: DE",
         f"alv-select-{company}country-0": "2: DE", "zip": "79100", "city": "Freiburg",
         "alv-input-field-zip1": "79100", "alv-input-field-city1": "Freiburg",
         f"alv-input-field-{form}company.online-form-url.label-0": "https://example.org/job/2",
         "alv-input-field-portal.global.job-title-0": "Texter",
         "r0": "false", "r1": "FULLTIME", "r2": "PENDING"},
    ]
    # What is filled goes last, so the next one is always at the top.
    for n, values in enumerate(expected):
        ff.visit("work-efforts/create.html", host="www.job-room.ch")
        ff.open_popup()
        ff.shot(f"jobroom-{n}-list")
        ff.click(1050, 300)
        time.sleep(3)
        ff.shot(f"jobroom-{n}-filled")
        ff.click_away()
        ff.driver.switch_to.window(ff.main)
        model = ff.driver.execute_script("return window.model")
        typed = "alv-single-typeahead-npa-/-lieu-0"
        assert {k: v for k, v in model.items() if k != typed and v} == values
        assert not ff.driver.execute_script("return window.saved")
    assert len(ff.storage()["jobroom"]) == 3


def test_town_and_country(ff):
    for address, left, values in town_cases.CASES:
        ff.visit("work-efforts/create.html", host="www.job-room.ch")
        ff.driver.execute_script(town_cases.script(address))
        assert wait_for(lambda: ff.driver.execute_script("return !!window.answer"), 20)
        town_cases.check(ff.driver.execute_script(
            "return JSON.stringify([window.answer, window.model])"), left, values)


def test_the_job_room_without_an_open_form(ff):
    """On the list of months, the popup says what to do and marks nothing."""
    jobroom.prepare([Application(date=dt.date(2026, 12, 3), company="Exemple SA", title="X")],
                    "2026-12")
    ff.visit("work-efforts/", host="www.job-room.ch")
    ff.open_popup()
    ff.click(1050, 300)
    time.sleep(1)
    ff.shot("jobroom-no-form")
    ff.click_away()
    assert "jobroom" not in ff.storage()


def test_settings_page_offers_the_application_until_it_is_linked(ff):
    """The page changes by itself once the application is installed."""
    firefox.unregister()
    subprocess.run(["pkill", "-f", "jobmarmot.native_host"], check=False)
    time.sleep(1)
    ff.driver.switch_to.window(ff.helper)
    ff.driver.refresh()
    link = ff.driver.find_element(By.ID, "download")
    assert wait_for(link.is_displayed)
    assert f"/releases/download/v{__version__}/jobmarmot-v{__version__}-linux-x64" in \
        link.get_property("href")
    ff.shot("setup")
    firefox.register()
    assert wait_for(lambda: not link.is_displayed(), 12)
    assert "SQLite" in ff.driver.find_element(By.ID, "state").text


@pytest.mark.parametrize("query", ["", "?field"])
def test_chat_receives_the_text(ff, tmp_path, query):
    """The page can read what is pasted. The rest is left to the user."""
    chatbots.leave(chatbots.Chatbot("Exemple", "https://chat.example.org/"),
                   "Première ligne\nDeuxième ligne", *([tmp_path, ["a.json"]] if query else []))
    ff.visit(f"chat.html{query}", host="chat.example.org")
    ff.open_popup()
    text = wait_for(lambda: ff.driver.execute_script("return window.text"))
    ff.shot(f"chat-{query[1:] or 'editor'}")
    assert text == "Première ligne\nDeuxième ligne"
    assert not ff.driver.execute_script("return window.sent")
    ff.click_away()
    assert "chatDone" in ff.storage()
