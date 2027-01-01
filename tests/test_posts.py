"""Which posts fit, and what is remembered about them."""

import datetime as dt

import pytest

from jobmarmot import places, posts, userdata
from jobmarmot.models import Application, clean_record, without_icons
from jobmarmot.posts import Post, PostBox, Search, Version, match
from jobmarmot.storage.tables import APPLICATIONS
from jobmarmot.webpage import main_text

TODAY = dt.date(2027, 1, 4)


def library_post(**changes) -> Post:
    """A post in two languages, as the federal portal has them."""
    values = {"closes": "2027-01-20", "cantons": ["BE", "JU"], "low": 80, "high": 100,
              "published": "2027-01-02", "ref": "JRQ$540-99999", **changes}
    return Post("jobs.admin.ch:99999", "jobs.admin.ch", {
        "de": Version("Fachperson RFID-Technik", "Bundesamt für Beispiele BFB", "Ittigen",
                      "https://jobs.example/de/1", "Technik für Bibliotheken"),
        "fr": Version("Spécialiste en étiquettes RFID", "Office fédéral des exemples OFEX",
                      "Ittigen", "https://jobs.example/fr/1", "Fonds anciens et prêts",
                      "Gérer les fonds anciens.")}, **values)


@pytest.mark.parametrize("word, text, found", [
    ("RFID", "Lesegeräte RFIA", False),  # one letter differs
    ("RFID", "RFID-Etiketten", True),
    ("rfid", "Lecteurs RFID.", True),
    ("fonds anciéns", "des Fonds\nanciens", True),
    ("Biblioth", "Bibliotheken", False),
    ("Biblioth*", "die Bibliotheken", True),
    ("*schutz", "Kulturschutz", True),
    ("data scientist", "Data-Scientist (80 %)", True),
    ("R", "Mitarbeiter", False),
    ("C++", "Kenntnisse in C++", True),
    ("Bücher", "sachbearbeiter buecher", True),  # from the address of a post
])
def test_words_are_exact(word, text, found):
    assert bool(posts.found_in([word], text)) is found


def test_names_of_icons_are_removed():
    """Sites draw their arrows with a font that replaces such words; a reader sees the words."""
    text = "chevron_left\nchevron_right\nIhre Aufgaben\n\nchevron_right\n\n• Proben expand_more\n• keyboard_arrow_down"
    clean = "Ihre Aufgaben\n\n• Proben"
    kept = Version("chevron_right Chemiker", text=text, description=text)  # by an earlier version
    assert (kept.title, kept.text, kept.description) == ("Chemiker", clean, clean)
    assert clean_record({"uid": "x", "description": text})["description"] == clean
    same = "snake_case, data_engineer\n\n\n\n  first_name  "
    assert without_icons(same) == same
    page = ('<main><h2>Ihr Profil<i class="material-icons">place</i></h2><mat-icon>schedule</mat-icon>'
            "<ul><li>Latein</li></ul><i>chevron_right</i></main>")
    assert main_text(page).split() == ["Ihr", "Profil", "•", "Latein"]


def test_a_word_without_letters_finds_nothing():
    assert posts.pattern("*") is None and posts.found_in(["*", "-"], "tout") == []


def test_places_to_colour_fit_the_original_text():
    text = "Straße, Œuvre: Böden und BÖDEN"
    assert [text[a:b] for a, b in posts.spans(["böden"], text)] == ["Böden", "BÖDEN"]


def test_the_title_counts_more_and_the_language_is_chosen():
    hit = match(library_post(), Search(words=["RFID", "Biblioth*", "anciens"]), "fr", TODAY)
    # "Biblioth*" is only in the German version, "anciens" only in the French one.
    assert (hit.in_title, hit.in_text) == (["RFID"], ["Biblioth*", "anciens"])
    assert hit.score == 5 and hit.language == "fr"
    # A word of one version only shows that version, whatever the language of the user.
    assert match(library_post(), Search(words=["Biblioth*"]), "fr", TODAY).language == "de"


@pytest.mark.parametrize("post, search", [
    ({"closes": "2027-01-03"}, {}),
    ({}, {"cantons": ["GE"]}),
    ({"low": 100}, {"high": 90}),
    ({"abroad": True, "cantons": []}, {"abroad": False}),
    ({}, {"exclude": ["Fachperson"]}),  # in one of the versions is enough
])
def test_filters_hide_a_post(post, search):
    assert match(library_post(**post), Search(words=["RFID"], **search), today=TODAY) is None


def test_what_a_post_does_not_say_never_hides_it():
    post = library_post(closes="", cantons=[], low=0, high=0)
    for version in post.versions.values():
        version.location = ""
    assert match(post, Search(words=["RFID"], cantons=["GE"], low=50, high=60), today=TODAY)


@pytest.mark.parametrize("app, known", [
    ({"url": "https://jobs.example/de/1?utm_source=mail"}, True),
    ({"ref": "JRQ-540-99999"}, True),
    ({"company": "office federal des exemples OFEX", "title": "spécialiste en étiquettes RFID"},
     True),
    ({"ref": "JRQ$540-999991"}, False),
    ({"company": "Office fédéral des exemples OFEX", "title": "Autre poste"}, False),
])
def test_applications_already_made_are_recognised(app, known):
    assert posts.is_applied(library_post(), [Application(**app)]) is known
    # Taken back: the row stays, the post is only kept.
    assert not posts.is_applied(library_post(), [Application(at_status="enregistrée", **app)])


def test_decisions_hide_posts():
    search, box = Search(words=["RFID"]), PostBox()
    post = library_post(closes="")
    box.replace({post.key: post}, TODAY)
    assert [m.post.key for m in box.matches(search, [])] == [post.key]
    box.keep(post)
    assert box.matches(search, []) == [] and box.last == TODAY.isoformat()
    # The site removes a closed post, the user still wants it.
    box.replace({}, TODAY)
    assert [m.post for m in box.chosen("kept", search, [])] == [post]
    assert box.chosen("kept", search, [Application(ref="JRQ$540-99999")]) == []
    box.dismiss(post)
    assert box.chosen("kept", search, []) == []
    assert len(box.chosen("dismissed", search, [])) == 1  # in reach, although the site has it no more
    box.replace({}, TODAY)
    assert box.chosen("dismissed", search, []) == []
    box.replace({post.key: post}, TODAY)
    assert box.matches(search, []) == [] and len(box.chosen("dismissed", search, [])) == 1
    box.put_back(post)
    assert len(box.matches(search, [])) == 1


def test_a_vacancy_on_two_sites_is_listed_once():
    box, first = PostBox(), library_post(closes="")
    copy = Post("feed:1", "feed", {"": Version(
        first.versions["fr"].title, first.versions["fr"].company, url="https://b.example")})
    box.posts = {first.key: first, copy.key: copy}
    assert [m.post.key for m in box.matches(Search(words=["RFID"]), [])] == [first.key]


def test_a_post_saved_in_the_browser_counts_as_kept(record):
    saved = posts.from_record({"uid": "url:job-room.ch/job-search/1", **{
        **record, "url": "https://www.job-room.ch/job-search/1", "status": "saved"}})
    box = PostBox()
    box.saved = {saved.key: saved}
    (hit,) = box.chosen("kept", Search(), [])
    app = posts.as_application(hit.post, hit.version, TODAY)
    assert (app.company, app.rate, app.url) == (
        "Exemple SA", "80-100", "https://www.job-room.ch/job-search/1")
    # The same post read from its site is not proposed again.
    twin = Post("x:1", "x", {"": Version("RFID", url="https://job-room.ch/job-search/1")})
    box.posts = {"x:1": twin}
    assert box.matches(Search(words=["RFID"]), []) == []
    box.dismiss(saved)
    assert box.chosen("kept", Search(), []) == []
    assert len(box.chosen("dismissed", Search(), [])) == 1


def test_application_from_a_post():
    app = posts.as_application(library_post(), library_post().version("fr"), TODAY)
    assert (app.date, app.activity, app.rate, app.ref) == (
        TODAY, "plein temps", "80-100", "JRQ$540-99999")
    assert app.description == "Gérer les fonds anciens."


def test_only_real_closing_dates_are_shown():
    assert posts.shown_deadline(library_post(), TODAY) == dt.date(2027, 1, 20)
    assert posts.shown_deadline(library_post(closes="2028-12-20"), TODAY) is None


@pytest.mark.parametrize("wanted, post, shown", [
    # Cantons alone filter as before places existed.
    ("JU", {}, True), ("GE", {}, False), ("GE", {"cantons": []}, True),
    ("GE", {"cantons": [], "abroad": True}, False),
    ("GE, Suède", {"cantons": [], "abroad": True, "country": "SE"}, True),
    # Places, by town, region or country, in any language.
    ("Lyon", {"cantons": [], "abroad": True, "at": "69000 Lyon"}, True),
    ("Lyon", {"cantons": [], "abroad": True, "at": "75000 Paris"}, False),
    ("Lyon", {"cantons": [], "at": "Olten"}, False), ("Lyon", {"cantons": []}, True),
    ("Lyon", {}, False), ("GE, Lyon", {"cantons": ["GE"]}, True),
    ("Suède", {"cantons": [], "abroad": True, "country": "SE"}, True),
    ("Suède", {"cantons": [], "abroad": True, "at": "Stockholm, Sweden"}, True),
    ("France", {"cantons": ["FR"]}, False), ("FR", {"cantons": ["FR"]}, True),
    # Names of cantons, and Switzerland.
    ("Giura", {}, True), ("Suisse, Lyon", {}, True),
    ("Suisse", {"cantons": [], "at": "Olten"}, True),
    ("Suisse", {"cantons": [], "country": "DE", "abroad": True}, False),
    ("Suisse", {"cantons": [], "at": "Paris", "source": "https://e.example"}, False),
])
def test_places(wanted, post, shown):
    values = {k: v for k, v in post.items() if k not in ("at", "source")}
    found, at = library_post(**values), post.get("at", "")
    found.source = post.get("source", found.source)
    for version in found.versions.values():
        version.location = at
    cantons, others = places.split(posts.split_words(wanted))
    # A foreign place that is named is shown even without the wish for posts abroad.
    for abroad in (True, False) if others else (True,):
        search = Search(words=["RFID"], cantons=cantons, places=others, abroad=abroad)
        assert bool(match(found, search, today=TODAY)) == shown


def test_sites_of_the_settings():
    """An entry edited by hand is dropped, and feeds of the first form are kept."""
    whole = {"url": "https://muster.example/jobs", "name": "Muster", "kind": "page"}
    search = Search.from_config({"search": {
        "words": ["RFID"], "sites": [whole, {"url": "https://x.example"}],
        "feeds": ["https://muster.example/rss"], "unknown": 1}})
    assert search.words == ["RFID"]
    assert search.sites == [whole, {"url": "https://muster.example/rss", "kind": "feed",
                                    "name": "https://muster.example/rss"}]


@pytest.mark.parametrize("at, regions, shown", [
    # The region of the SBB "Zürich (ZH/AG/SH/ZG)" holds a canton that is wanted.
    ("Zürich", ["AG", "SH", "ZG", "ZH"], False), ("Winterthur", ["AG", "ZH"], False),
    ("Lenzburg", ["AG", "SH", "ZG", "ZH"], True), ("Deutschschweiz", ["AG", "ZH"], True),
    ("Alle Standorte", ["BE", "ZH"], True),
    # The Confederation sometimes puts a town in the wrong region.
    ("Dübendorf", ["BE", "FR", "JU", "NE", "SO"], False),
    # Sites that name a town only.
    ("Birmensdorf", [], False), ("8135 Sihlwald", [], False), ("Zürich oder Fribourg", [], False),
    ("Windisch AG", [], True), ("Zürich, Lausanne oder Thun", [], True), ("Homeoffice", [], True),
    ("Rue de Berne 5, 1201 Genève", [], False), ("Singapore", [], False), ("", [], True),
])
def test_the_town_counts_more_than_the_region(at, regions, shown):
    post = library_post(cantons=regions)
    for version in post.versions.values():
        version.location = at
    search = Search(words=["RFID"], cantons=["BE", "JU", "NE", "BS", "BL", "SO", "AG"])
    assert bool(match(post, search, today=TODAY)) == shown


def test_preparing_is_a_step_between_kept_and_applied():
    search, box = Search(), PostBox()
    found = library_post(closes="")
    saved = posts.from_record(clean_record({"url": "https://jobs.example/9", "title": "Archiviste"}))
    box.saved = {saved.key: saved}

    def shown(which):
        return [m.post.key for m in box.chosen(which, search, [])]
    for post in (found, saved):
        box.prepare(post)
    assert sorted(shown("preparing")) == sorted([found.key, saved.key]) and not shown("kept")
    assert list(box.kept) == [found.key]  # the other one stays where the browser saved it
    copy = userdata._box({APPLICATIONS: [], **userdata.post_rows(box), **userdata.decision_rows(box)})
    assert copy.preparing == box.preparing and list(copy.kept) == [found.key]
    box.keep(found)
    assert shown("kept") == [found.key] and shown("preparing") == [saved.key]
    box.dismiss(saved)
    assert shown("dismissed") == [saved.key] and not box.preparing
    box.prepare(saved)
    box.keep_again(saved.key)
    assert saved.key in shown("kept")
