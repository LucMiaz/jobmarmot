"""What an AI gets to adapt a cover letter to the posts kept."""

import datetime as dt
import json

from jobmarmot import coverletters, posts, profiles
from jobmarmot.profiles import Item, Note, Profile

SOON = (dt.date.today() + dt.timedelta(days=9)).isoformat()


def hit(key, language="fr", text="RFID et latin.", **values):
    version = posts.Version("Bibliothécaire", "Exemple SA", "Berne", "https://e.example/1", text)
    post = posts.Post(key, "x", {language: version, "it": version}, **values)
    return posts.Match(post, language, [], [])


def exported(*args):
    folder, files = coverletters.export(*args, "fr")
    # The last one is not for a chat, but for an AI with an account in the database.
    assert sorted([*files, "DATABASE.md"]) == sorted(p.name for p in folder.iterdir())
    return json.loads((folder / "kept_posts.json").read_text(encoding="utf-8"))["posts"], files


def test_posts_are_written_with_what_helps_a_letter():
    profile = Profile(skills=[Item("RFID", ["RFID"])], avoid=[Item("Latin", ["latin"])])
    later = hit("x:1", low=80, high=100)
    first = hit("x:2", "de", closes=SOON, ref="JRQ$540-1", contact="Claude Exemple")
    note = Note(80, ["Une raison"], ["Allemand C1"], "Parlez du projet.")
    entries, files = exported([later, first], profile, {"x:2": note})
    assert "profile.json" in files
    assert [e["number"] for e in entries] == [1, 2]
    assert (entries[0]["closes"], entries[0]["language"], entries[0]["other_languages"]) == (
        SOON, "de", ["it"])
    assert (entries[0]["reference"], entries[0]["contact"]) == ("JRQ$540-1", "Claude Exemple")
    assert (entries[0]["strengths"], entries[0]["to_check"], entries[0]["advice"]) == (
        ["Une raison"], ["Allemand C1"], "Parlez du projet.")
    # Without the opinion of an AI, the comparison with the profile; never what is to be avoided.
    assert entries[1]["strengths"] == ["RFID"] and entries[1]["workload"] == [80, 100]
    assert entries[1]["text_complete"] and entries[1]["text"] == "RFID et latin."


def test_a_text_that_is_missing_or_cut_is_named():
    entries, _ = exported([hit("a", text=""), hit("b", complete=False),
                           hit("c", text="x" * (coverletters.LONGEST + 1))], None, {})
    assert not any(e["text_complete"] for e in entries)
    assert len(entries[2]["text"]) == coverletters.LONGEST


def test_a_deleted_profile_is_not_given_away():
    exported([hit("a")], Profile(skills=[Item("RFID", ["RFID"])]), {})
    assert "profile.json" not in exported([hit("a")], None, {})[1]


def test_the_instructions_describe_the_files():
    text = profiles.instructions("cover_letters")
    entries, files = exported([hit("a")], Profile(), {})
    for name in (*files, *entries[0]):
        assert f"`{name}`" in text or name in ("INSTRUCTIONS.md", "contact_info")
