"""The profile of the user, its comparison with posts, and the files for an AI."""

import datetime as dt
import json
import re

import pytest

from jobmarmot import i18n, posts, profiles
from jobmarmot.models import Application
from jobmarmot.profiles import Item, Profile

ANSWER = {
    "format": "jobmarmot-profile", "version": 1, "updated": "2026-12-01", "degree": "Bachelor",
    "summary": "Dix ans en bibliothèque.", "languages": {"fr": "native", "de": "B1", "x": "?"},
    "roles": [{"name": "Bibliothécaire", "terms": ["bibliothécaire*", "Bibliothekar*"],
               "weight": 3}],
    "fields": [{"name": "Fonds anciens", "terms": ["fonds anciens", "alte Drucke"], "weight": 9}],
    "skills": ["RFID", {"name": "R", "terms": ["R"]}, {"terms": ["sans nom"]}, 7],
    "avoid": [{"name": "Stage", "terms": ["stage", "Praktikum"]}]}


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBMARMOT_HOME", str(tmp_path))
    i18n.use("fr")
    return tmp_path


def post(title, text="", key="x:1"):
    return posts.Post(key, "x", {"fr": posts.Version(title, "Exemple", "Berne",
                                                     "https://e.example/1", text, text)})


def test_profile_is_read_from_an_answer_with_text_around():
    profile = Profile.from_text(f"Voici:\n```json\n{json.dumps(ANSWER)}\n```\nBonne chance!")
    assert profile.roles == [Item("Bibliothécaire", ["bibliothécaire*", "Bibliothekar*"], 3)]
    assert profile.fields[0].weight == 3  # at most
    assert [s.name for s in profile.skills] == ["RFID"]  # "R" would be found everywhere
    assert profile.languages == {"fr": "NATIVE", "de": "B1"} and profile.degree == "bachelor"
    profiles.save(profile)
    assert profiles.load() == profile


@pytest.mark.parametrize("text", [
    "", "Je ne peux pas.", "Voici: {", "} {", "[1]", '{"format": "autre"}', '{"format": "jobmarmot-profile"}',
    '{"format": "jobmarmot-profile", "skills": "RFID"}'])
def test_what_is_no_profile_is_refused(text):
    with pytest.raises(ValueError):
        Profile.from_text(text)


def test_a_damaged_file_is_no_profile():
    assert profiles.load() is None
    profiles.profile_path().write_text("{", encoding="utf-8")
    assert profiles.load() is None and profiles.load_notes() == {}


def test_the_better_post_has_more_points():
    profile = Profile.from_text(json.dumps(ANSWER))
    best = profile.fit(post("Bibliothécaire, fonds anciens", "Étiquettes RFID"))
    good = profile.fit(post("Bibliothécaire"))
    some = profile.fit(post("Archiviste", "Étiquettes RFID. Une bibliothécaire vous aide."))
    none = profile.fit(post("Juriste", "Droit"))
    assert 100 > best.score > good.score > some.score > none.score == 0
    assert good.score >= profiles.GOOD
    assert best.found == {"roles": ["Bibliothécaire"], "fields": ["Fonds anciens"],
                          "skills": ["RFID"]}
    assert some.found == {"skills": ["RFID"]}  # an occupation counts in the title only
    assert profile.fit(post("Stage de bibliothécaire")).score < good.score


def test_the_best_language_of_a_post_counts():
    both = post("Juriste")
    both.versions["de"] = posts.Version("Bibliothekar", "", "", "", "", "")
    assert Profile.from_text(json.dumps(ANSWER)).fit(both).score > 0


def test_a_post_read_later_is_compared_again():
    profile, one = Profile.from_text(json.dumps(ANSWER)), post("Archiviste")
    assert profile.fit(one).score == 0
    one.versions["fr"].text = "Étiquettes RFID"
    assert profile.fit(one).score > 0


def test_gaps():
    profile = Profile.from_text(json.dumps(ANSWER))
    fit = profile.fit(post("Archiviste", "• Allemand C1, français B2\n• Doctorat en histoire"))
    assert fit.gaps == ["allemand: C1 demandé, B1 dans votre profil", "Diplôme demandé: doctorat"]
    # Neither a wish nor a lower alternative is missing.
    assert not profile.fit(post("Archiviste", "Allemand C1 souhaité.\nBachelor ou master")).gaps
    # Without languages or degree in the profile, nothing can be said.
    assert not Profile(skills=[Item("RFID", ["RFID"])]).fit(post("A", "Allemand C1, PhD")).gaps


def test_a_post_without_a_word_is_shown_if_it_suits():
    search = posts.Search(words=["RFID"])
    assert posts.match(post("Archiviste"), search) is None
    assert posts.match(post("Archiviste"), search, suits=lambda _p: True)
    hidden = posts.Search(words=["RFID"], exclude=["archiv*"])
    assert posts.match(post("Archiviste"), hidden, suits=lambda _p: True) is None


def test_files_for_an_ai_hold_no_private_data(home):
    profile = Profile.from_text(json.dumps(ANSWER))
    found = posts.match(post("Bibliothécaire", "RFID"), posts.Search(words=["RFID"]))
    app = Application(date=dt.date(2026, 12, 3), company="Musée", title="Archiviste",
                      contact="Personne Secrète", description="secret")
    folder = profiles.export(profile, [found], [app], "fr", 12)
    assert folder == home / "ai"
    assert {p.name for p in folder.iterdir()} == {
        "INSTRUCTIONS.md", "profile.json", "jobs.json", "applications.json"}
    assert "ecr" not in (folder / "applications.json").read_text(encoding="utf-8")
    job, = json.loads((folder / "jobs.json").read_text(encoding="utf-8"))["jobs"]
    assert job["key"] == "x:1" and job["text"] == "RFID" and job["words_found"] == ["RFID"]


def test_notes_of_an_ai():
    notes = profiles.read_notes(json.dumps({"format": "jobmarmot-matches", "matches": [
        {"key": "x:1", "score": "140", "reasons": "Une raison", "gaps": None, "advice": "Osez."},
        {"key": "x:2", "score": "beaucoup"}, {"score": 3}, "x"]}))
    assert list(notes) == ["x:1"]
    assert (notes["x:1"].score, notes["x:1"].reasons, notes["x:1"].gaps) == (100, ["Une raison"], [])
    profiles.save_notes(notes)
    assert profiles.load_notes() == notes
    with pytest.raises(ValueError):
        profiles.read_notes('{"format": "jobmarmot-matches", "matches": []}')


def test_an_answer_in_the_folder_is_read_once():
    assert profiles.new_answer(0) is None
    profiles.ai_folder().mkdir()
    (profiles.ai_folder() / "matches.json").write_text("{}", encoding="utf-8")
    text, time = profiles.new_answer(0)
    assert text == "{}" and profiles.new_answer(time) is None


@pytest.mark.parametrize("name, read", [("cv_to_profile", Profile.from_text),
                                        ("match_jobs", profiles.read_notes)])
def test_the_examples_of_the_instructions_can_be_read(name, read):
    text = profiles.instructions(name)
    example, = re.findall(r"```json\n(.*?)```", text, re.S)
    assert read(example)
    # The user looks for the buttons that the instructions name.
    for language in i18n.LANGUAGES if name == "cv_to_profile" else ("en", "fr"):
        i18n.use(language)
        for label in ("Profil et comparaison",
                      "Coller le profil" if name == "cv_to_profile" else "Coller la réponse"):
            assert i18n.tr(label) in " ".join(text.split())


def test_the_instructions_name_the_real_files():
    text = profiles.instructions("match_jobs")
    for name in posts.PostBox._files():
        assert f"`{name.name}`" in text
    assert "`postulations.sqlite3`" in text and "`orp_applications`" in text


def test_layout_of_a_description():
    text = ("L'Office des exemples cherche quelqu'un.\n\nVos tâches\n"
            "Vous cataloguez les fonds anciens et conseillez les chercheurs.\n\n"
            "Votre profil\n- Latin\n- 80-100 % possible\nEntrée: mars 2027.")
    assert posts.layout(text) == [
        ("text", "L'Office des exemples cherche quelqu'un."), ("head", "Vos tâches"),
        ("text", "Vous cataloguez les fonds anciens et conseillez les chercheurs."),
        ("head", "Votre profil"), ("bullet", "Latin"), ("bullet", "80-100 % possible"),
        ("text", "Entrée: mars 2027.")]
    assert posts.layout("") == []
