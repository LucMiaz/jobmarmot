"""Posts, profile and criteria in the storage, and the files of version 1.8."""

import dataclasses
import json

import pytest

from jobmarmot import config, jobroom, posts, userdata
from jobmarmot.dossier import StoredText, Dossier
from jobmarmot.posts import Post, PostBox, Version
from jobmarmot.profiles import Item, Note, Profile
from jobmarmot.storage import StoreError, open_store
from jobmarmot.storage.tables import DECISIONS, POSTS

LONG = "https://jobs.example/" + "é" * 300
PROFILE = Profile([Item("Bibliothécaire", ["bibliothécaire*", "Bibliothekar*"], 3)], [],
                  [Item("RFID", ["RFID"], 1)], [], {"fr": "NATIVE"}, "bachelor",
                  "Deux phrases.\nOui.", "2026-12-20")
NOTES = {"a:1": Note(80, ["Une raison", "Une autre"], [], "Osez.", "2026-12-27"),
         LONG: Note(0, day="2026-12-27")}


def box() -> PostBox:
    made = PostBox()
    made.posts = {
        "a:1": Post("a:1", "a", {"fr": Version("Titre", text="- un\n- deux"),
                                 "de": Version("Titel")}, ["BE", "JU"], low=80, high=100,
                    closes="2027-01-20", complete=False),
        LONG: Post(LONG, "https://jobs.example", {"": Version("=1+1")}, abroad=True)}
    made.kept = {"a:1": made.posts["a:1"], "gone": Post("gone", "a", {"": Version("Fermé")})}
    made.dismissed, made.seen = {LONG: "2026-12-24"}, {"a:1": "2026-12-23", LONG: "2026-12-23"}
    made.last = "2026-12-26"
    return made


@pytest.fixture
def storage(opener, monkeypatch):
    """Every kind of storage in turn, as the one that is configured."""
    monkeypatch.setattr(userdata, "open_store", lambda *_a: opener())
    return opener


@pytest.fixture
def keeper(storage):
    """It has read the storage, and must not fail."""
    failures = []
    made = userdata.Keeper(failures.append)
    made.load()
    yield made
    made.flush()
    assert not failures


def read() -> userdata.Data:
    """What the next start finds."""
    return userdata.Keeper(print).load()


def test_everything_comes_back(keeper):
    keeper.keep_posts(box())
    keeper.keep_profile(PROFILE)
    keeper.keep_notes(NOTES)
    search = dataclasses.asdict(posts.Search(words=["RFID"], sites=[{"url": LONG}]))
    keeper.keep_settings({"search": search, "chatbots": ["https://ai.example/"]})
    text = StoredText("1", "url:a", "letter", "Madame,\n\n=Texte", "l.docx", "file", "2026-12-26")
    keeper.keep_documents(Dossier([text]))
    keeper.flush()
    data = read()
    assert data.dossier.documents == {"1": text}
    assert vars(data.box) == vars(box())
    assert data.profile == PROFILE and data.notes == NOTES
    assert data.settings == {"search": search, "chatbots": ["https://ai.example/"]}


def test_only_changes_are_written(keeper, storage):
    """Another computer may use the same database: its rows stay."""
    mine = box()
    keeper.keep_posts(mine)
    keeper.flush()
    with storage() as store:
        store.put(DECISIONS, [{"uid": "z", "post_key": "z", "decision": "dismissed",
                               "decided": "2026-12-26"}])
        store.remove(POSTS, ["a:1"])
    mine.put_back(mine.posts["a:1"])
    del mine.posts[LONG], mine.dismissed[LONG], mine.seen[LONG]
    keeper.keep_posts(mine)
    keeper.keep_profile(PROFILE)
    keeper.keep_profile(None)
    keeper.flush()
    data = read()
    assert data.box.dismissed == {"z": "2026-12-26"} and data.box.seen == {"a:1": "2026-12-23"}
    # Taken away by the other one, and not changed here.
    assert list(data.box.kept) == ["gone"] and "a:1" not in data.box.posts
    assert data.profile is None
    with storage() as store:
        assert {r["uid"]: r["decision"] for r in store.rows(DECISIONS)} == {
            "z": "dismissed", "a:1": "", "gone": "kept"}


def test_a_failure_is_told_and_tried_again(storage, monkeypatch):
    failures = []
    keeper = userdata.Keeper(failures.append)
    keeper.keep_posts(box())
    assert not keeper.waiting()  # not read yet: nothing may be replaced
    keeper.load()

    def broken(*_args):
        raise StoreError("hors service")
    with monkeypatch.context() as patch:
        patch.setattr(userdata, "open_store", broken)
        keeper.keep_notes(NOTES)
        with pytest.raises(StoreError):
            keeper.flush()
    assert keeper.waiting()
    keeper.flush()
    assert not keeper.waiting() and read().notes == NOTES


def old_files(home):
    """The settings folder of version 1.8."""
    def as_dict(entries):
        return {key: dataclasses.asdict(value) for key, value in entries.items()}
    home.mkdir(exist_ok=True)
    mine = box()
    for name, data in {
        "posts.json": {"kept": as_dict(mine.kept), "dismissed": mine.dismissed, "seen": mine.seen},
        "posts_cache.json": {"last": mine.last, "posts": as_dict(mine.posts)},
        "profile.json": PROFILE.as_data(), "ai_notes.json": as_dict(NOTES),
        "jobroom.json": {"month": "2026-12", "entries": [
            {"uid": "li:1", "date_applied": "2026-12-04", "company": "Exemple SA"}]},
    }.items():
        (home / name).write_text(json.dumps(data), encoding="utf-8")
    config.save_config({"xlsx": "a.xlsx", "search": {"words": ["RFID"]}, "chatbot": "https://x/"})


def test_files_of_the_former_version_are_taken_over(storage, home, monkeypatch):
    old_files(home)
    data = read()
    assert vars(data.box) == vars(box())
    assert data.profile == PROFILE and data.notes == NOTES
    assert data.settings == {"search": {"words": ["RFID"]}, "chatbot": "https://x/"}
    monkeypatch.setattr(jobroom, "open_store", storage)
    assert jobroom.prepared()["entries"][0]["uid"] == "li:1"
    assert config.load_config() == {"xlsx": "a.xlsx"}
    assert data.imported == home / userdata.OLD_FILES
    assert len(list(data.imported.iterdir())) == 5 and not list(home.glob("p*.json"))
    assert read().imported is None and vars(read().box) == vars(box())


def test_files_stay_if_the_storage_fails(home, monkeypatch):
    old_files(home)
    before = {p.name: p.read_bytes() for p in home.iterdir()}

    def broken(*_args):
        raise StoreError("hors service")
    monkeypatch.setattr(userdata.Store, "add", broken)
    keeper = userdata.Keeper(print)
    with pytest.raises(StoreError):
        keeper.load()
    assert not keeper.ready
    assert {p.name: p.read_bytes() for p in home.glob("*.json")} == before


def test_damaged_files_do_not_stop_the_application(home):
    home.mkdir()
    (home / "posts.json").write_text('{"kept": {"x": {"nothing": 1}}, "seen": 3}')
    (home / "posts_cache.json").write_text("{")
    (home / "profile.json").write_text("[]")
    (home / "ai_notes.json").write_text('{"x": 1}')
    data = read()
    assert vars(data.box) == vars(PostBox()) and data.profile is None and data.notes == {}


def test_values_changed_by_hand_do_not_stop_the_application():
    with open_store() as store:
        store.put(userdata.SETTINGS, [{"uid": "search", "content": "{"}])
        store.put(userdata.PROFILE, [{"uid": "1", "kind": "skills"}, {"uid": "2", "kind": "?"}])
        store.put(POSTS, [{"uid": "x", "post_key": "x", "listed": 1}])
    data = read()
    assert not data.box.posts and data.profile is None and data.settings == {}
