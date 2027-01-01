"""The SQL that an AI is told to use, on every database, and what the window takes over from it."""

import re

from jobmarmot import profiles, userdata
from jobmarmot.posts import Post, PostBox, Version
from jobmarmot.storage.sql import SQLStore
from jobmarmot.storage.tables import DOCUMENTS, NOTES

KEY = "publicjobs.ch:000123456"  # the one of the instructions


def test_an_ai_writes_opinions_and_letters(opener, monkeypatch):
    with opener() as store:
        if not isinstance(store, SQLStore):
            return  # CSV files have no accounts
    monkeypatch.setattr(userdata, "open_store", lambda *_a: opener())
    keeper = userdata.Keeper(print)
    keeper.load()
    box = PostBox()
    box.posts = {KEY: Post(KEY, "a", {"fr": Version("Titre", url="https://jobs.example/1")})}
    keeper.keep_posts(box)
    keeper.flush()
    assert keeper.news() is None
    select, note, letter = re.findall(r"```sql\n(.*?);\n```", profiles.instructions("database"), re.S)
    with opener() as store:
        assert [row[0] for row in store._run(select)] == [KEY]
        store._run(note)
        store._run(letter)
        store._commit()
    notes, (document,) = keeper.news()
    assert notes[KEY].score == 78 and len(notes[KEY].reasons) == 2
    assert (document.application_uid, document.kind, document.origin) == (KEY, "letter", "ai")
    assert document.text.startswith("Dear Ms Muster,\n\nFirst")
    keeper.keep_notes(notes)
    keeper.keep_documents(userdata.Dossier([document]))
    keeper.flush()
    assert keeper.news() is None
    with opener() as store:
        assert len(store.rows(NOTES)) == len(store.rows(DOCUMENTS)) == 1
