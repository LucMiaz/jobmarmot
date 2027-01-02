"""
The data of the application in the storage: posts, decisions, profile, criteria.

The other modules work with objects such as :class:`~jobmarmot.posts.PostBox`. Here they
become rows of the tables of :mod:`jobmarmot.storage.tables`, and back. :class:`Keeper` reads
everything once and then only writes the rows that have changed, in a thread, because a
database server may be slow or not answer.

Up to version 1.8 these data were in JSON files of the settings folder.
:func:`import_files` takes them over.

What stays in the settings folder belongs to one computer: paths, language, look, how to
reach the database, the signature and the files exchanged with an AI.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import hashlib
import json
import os
import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from . import config, jobroom, posts, profiles
from .dossier import KINDS, StoredText, Dossier
from .posts import Post, PostBox, Version
from .profiles import Note, Profile
from .sync import MERGED
from .storage import Store, StoreError, open_store
from .storage.tables import (
    APPLICATIONS, DECISIONS, DOCUMENTS, JOBROOM, NOTES, POST_TEXTS, POSTS, PROFILE, SETTINGS, Table)

#: Settings that go with the data. The others stay in ``config.json``.
SHARED = ("search", "chatbot", "chatbots", "jobroom", "letters", "letter_forms")

#: Name of the setting with the day of the last search.
LAST = "last_search"

#: Folder that receives the files of version 1.8 once they are in the storage.
OLD_FILES = "before-1.9"

#: Longest key used as an identity. MariaDB allows 191 characters, and the texts of a post
#: add the language.
LONGEST = 150

#: Rows of some tables.
Rows = dict[Table, list[dict]]


@dataclass
class Data:
    """Everything the application works with, besides the workbook.

    Attributes
    ----------
    box : PostBox
        The posts and the decisions about them.
    profile : Profile or None
        The profile.
    notes : dict of str to Note
        What an AI has said, by the key of the post.
    dossier : Dossier
        The texts sent with the applications.
    settings : dict
        Those of :data:`SHARED` that were saved.
    imported : pathlib.Path or None
        Where the files of version 1.8 are now, if they were taken over this time.
    """

    box: PostBox = field(default_factory=PostBox)
    profile: Profile | None = None
    notes: dict[str, Note] = field(default_factory=dict)
    dossier: Dossier = field(default_factory=Dossier)
    settings: dict = field(default_factory=dict)
    imported: Path | None = None


# ── From objects to rows ──────────────────────────────────────────────

def identity(key: str) -> str:
    """The key of a post, shortened if a database could not use it as an identity.

    Examples
    --------
    >>> identity("publicjobs.ch:1")
    'publicjobs.ch:1'
    >>> len(identity("https://jobs.example/" + "a" * 300))
    117
    """
    if len(key) <= LONGEST and key == key.strip():
        return key
    return key[:100].strip() + "~" + hashlib.sha1(key.encode()).hexdigest()[:16]


def post_rows(box: PostBox) -> Rows:
    """The posts last read and those kept, with their texts."""
    rows, texts = [], []
    for key, post in {**box.kept, **box.posts}.items():
        uid = identity(key)
        rows.append({
            **{f: getattr(post, f) for f in POSTS.fields if hasattr(post, f)}, "uid": uid,
            "post_key": key, "cantons": " ".join(post.cantons), "abroad": int(post.abroad),
            "complete": int(post.complete), "listed": int(key in box.posts)})
        texts += [{"uid": f"{uid}#{language}", "post_uid": uid, "language": language,
                   **vars(version)} for language, version in post.versions.items()]
    return {POST_TEXTS: texts, POSTS: rows}


def decision_rows(box: PostBox) -> Rows:
    """What the user decided, and which posts were shown; the oldest are forgotten."""
    limit = (dt.date.today() - dt.timedelta(days=posts.FORGET_AFTER)).isoformat()
    dismissed = {k: d for k, d in box.dismissed.items() if d > limit}
    seen = {k: d for k, d in box.seen.items() if d > limit}
    return {DECISIONS: [{
        "uid": identity(key), "post_key": key,
        "decided": box.preparing.get(key) or dismissed.get(key),
        "decision": "preparing" if key in box.preparing else "kept" if key in box.kept
        else "dismissed" if key in dismissed else "",
        "seen": seen.get(key)} for key in {**box.kept, **box.preparing, **dismissed, **seen}]}


def note_rows(notes: dict[str, Note]) -> Rows:
    """What an AI has said."""
    return {NOTES: [{
        "uid": identity(key), "post_key": key, "score": note.score, "advice": note.advice,
        "reasons": "\n".join(note.reasons), "gaps": "\n".join(note.gaps), "judged": note.day}
        for key, note in notes.items()]}


def document_rows(documents: Iterable[StoredText]) -> Rows:
    """The texts of the applications."""
    return {DOCUMENTS: [vars(d) for d in documents]}


def profile_rows(profile: Profile | None) -> Rows:
    """The profile, one row for each entry; none without a profile."""
    if profile is None:
        return {PROFILE: []}
    rows = [(kind, item.name, item.weight, "\n".join(item.terms))
            for kind in profiles.KINDS for item in getattr(profile, kind)]
    rows += [("languages", code, "", level) for code, level in profile.languages.items()]
    rows += [(kind, "", "", getattr(profile, kind)) for kind in ("degree", "summary", "updated")]
    return {PROFILE: [
        {"uid": f"{kind}/{n:03}", "kind": kind, "position": n, "name": name, "weight": weight,
         "content": content} for n, (kind, name, weight, content) in enumerate(rows)]}


def setting_rows(values: dict) -> Rows:
    """Settings, each as JSON."""
    return {SETTINGS: [{"uid": name, "content": json.dumps(value, ensure_ascii=False)}
                       for name, value in values.items()]}


# ── From rows to objects ──────────────────────────────────────────────

def saved_posts(records: Iterable[dict]) -> dict[str, Post]:
    """The posts saved in the browser without an application yet."""
    return {r["uid"]: posts.from_record(r) for r in records
            if r["status"] == "saved" and not r["date_applied"]}


def _box(rows: dict[Table, list[dict]]) -> PostBox:
    box = PostBox()
    versions: dict[str, dict[str, Version]] = {}
    for r in rows[POST_TEXTS]:
        versions.setdefault(r["post_uid"], {})[r["language"]] = Version(
            **{f.name: r[f.name] for f in dataclasses.fields(Version)})
    kept = set()
    for r in rows[DECISIONS]:
        if r["decision"] in ("kept", "preparing"):
            kept.add(r["post_key"])
            if r["decision"] == "preparing":
                box.preparing[r["post_key"]] = r["decided"]
        elif r["decision"] == "dismissed":
            box.dismissed[r["post_key"]] = r["decided"]
        if r["seen"]:
            box.seen[r["post_key"]] = r["seen"]
    for r in rows[POSTS]:
        key = r["post_key"]
        if r["uid"] not in versions:
            continue  # only half written; it is read again
        post = Post(
            key, r["source"], versions[r["uid"]], r["cantons"].split(), r["abroad"] == "1",
            r["country"], int(r["low"] or 0), int(r["high"] or 0), r["published"], r["closes"],
            r["ref"], r["contact"], r["contact_info"], r["complete"] == "1")
        if r["listed"] == "1":
            box.posts[key] = post
        if key in kept:
            box.kept[key] = post
    box.saved = saved_posts(rows[APPLICATIONS])
    return box


def _profile(rows: list[dict]) -> Profile | None:
    data: dict = {"format": profiles.PROFILE_FORMAT, "languages": {}}
    for r in sorted(rows, key=lambda r: int(r["position"] or 0)):
        if r["kind"] in profiles.KINDS:
            data.setdefault(r["kind"], []).append(
                {"name": r["name"], "weight": r["weight"], "terms": r["content"].split("\n")})
        elif r["kind"] == "languages":
            data["languages"][r["name"]] = r["content"]
        else:
            data[r["kind"]] = r["content"]
    try:
        return Profile.from_text(json.dumps(data))
    except ValueError:  # no profile, or changed by hand in the database
        return None


def _notes(rows: list[dict]) -> dict[str, Note]:
    return {r["post_key"]: Note(
        int(r["score"] or 0), r["reasons"].split("\n") if r["reasons"] else [],
        r["gaps"].split("\n") if r["gaps"] else [], r["advice"], r["judged"]) for r in rows}


def _dossier(rows: list[dict], merged) -> Dossier:
    """The texts; those of an application merged into another one go with it."""
    merged = merged if isinstance(merged, dict) else {}
    return Dossier(StoredText(**{
        **r, "kind": r["kind"] if r["kind"] in KINDS else "other",
        "application_uid": str(merged.get(r["application_uid"], r["application_uid"]))})
        for r in rows)


def _data(rows: dict[Table, list[dict]]) -> Data:
    settings = {}
    for r in rows[SETTINGS]:
        try:
            settings[r["uid"]] = json.loads(r["content"])
        except ValueError:
            pass  # changed by hand
    data = Data(_box(rows), _profile(rows[PROFILE]), _notes(rows[NOTES]), _dossier(rows[DOCUMENTS], settings.pop(MERGED, None)), settings)
    data.box.last = str(settings.pop(LAST, ""))
    return data


# ── The files of version 1.8 ──────────────────────────────────────────

def _json(name: str) -> dict:
    try:
        data = json.loads((config.config_dir() / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _old_posts(entries) -> dict[str, Post]:
    try:
        return {key: Post.from_dict(post) for key, post in entries.items()}
    except (TypeError, KeyError, AttributeError):
        return {}  # written by another version


def _old_data(cfg: dict) -> Rows:
    """The rows of the files and of the settings of version 1.8."""
    mine, cache = _json("posts.json"), _json("posts_cache.json")
    box = PostBox()
    box.posts, box.kept = _old_posts(cache.get("posts", {})), _old_posts(mine.get("kept", {}))
    for name in ("dismissed", "seen"):
        if isinstance(mine.get(name), dict):
            setattr(box, name, {k: str(day) for k, day in mine[name].items()})
    settings = {k: cfg[k] for k in SHARED if cfg.get(k)}
    if cache.get("last"):
        settings[LAST] = cache["last"]
    try:
        profile = Profile.from_text(json.dumps(_json("profile.json")))
    except ValueError:
        profile = None
    try:
        notes = note_rows({key: Note(**n) for key, n in _json("ai_notes.json").items()})
    except (TypeError, AttributeError):
        notes = {}
    month = _json("jobroom.json")
    return {**post_rows(box), **decision_rows(box), **notes, **profile_rows(profile),
            **setting_rows(settings),
            JOBROOM: jobroom.rows(month.get("month", ""), month.get("entries") or [])}


def import_files(store: Store) -> Path | None:
    """Take over the data of version 1.8, once.

    What the storage already holds is not changed, because another computer may use the same
    database. The files are then moved to the folder :data:`OLD_FILES`, not deleted.

    Parameters
    ----------
    store : Store
        Where the data go.

    Returns
    -------
    pathlib.Path or None
        The folder with the old files; None if there was nothing to take over.

    Raises
    ------
    StoreError
        If the storage cannot be written. The files are then still in place.
    """
    folder, cfg = config.config_dir(), config.load_config()
    files = [path for name in ("posts.json", "posts_cache.json", "profile.json", "ai_notes.json",
                               "jobroom.json") if (path := folder / name).exists()]
    if not files and not any(key in cfg for key in SHARED):
        return None
    for table, rows in _old_data(cfg).items():
        store.add(table, rows)
    if any(key in cfg for key in SHARED):
        config.save_config({k: v for k, v in cfg.items() if k not in SHARED})
    if not files:
        return None
    old = folder / OLD_FILES
    old.mkdir(exist_ok=True)
    for path in files:
        try:
            os.replace(path, old / path.name)
        except OSError:
            pass  # open in another program; the next start tries again
    return old


# ── Reading and writing ───────────────────────────────────────────────

class Keeper:
    """Reads the data once, then writes what has changed, in a thread.

    What could not be written waits and is tried again with the next change.

    Parameters
    ----------
    failed : callable
        Called with the error when something could not be written, from the thread that writes.
    """

    def __init__(self, failed: Callable[[Exception], None]):
        self.failed = failed
        #: Whether the data were read. Nothing is written before, since it would replace what
        #: is in the storage.
        self.ready = False
        self._known: dict[Table, dict[str, int]] = {}  # a hash of each row in the storage
        self._waiting: dict[str, Callable[[], Rows]] = {}
        self._lock = threading.Lock()  # for the two above it
        self._storage = threading.Lock()  # held while reading or writing
        self._writing = False

    # Each kind of data has one place in the queue, so only its latest state is written. The
    # rows are made in the thread, from copies: thousands of posts take a moment.
    def keep_posts(self, box: PostBox) -> None:
        """Write the posts, the decisions and the day of the last search."""
        copy = PostBox()
        copy.posts, copy.kept = dict(box.posts), dict(box.kept)
        self._save("posts", lambda: post_rows(copy))
        self._save("last", lambda last=box.last: setting_rows({LAST: last}))
        self.keep_decisions(box)

    def keep_decisions(self, box: PostBox) -> None:
        """Write only the decisions; the posts themselves have not changed."""
        copy = PostBox()
        copy.kept, copy.preparing = dict(box.kept), dict(box.preparing)
        copy.dismissed, copy.seen = dict(box.dismissed), dict(box.seen)
        self._save("decisions", lambda: decision_rows(copy))

    def keep_profile(self, profile: Profile | None) -> None:
        """Write the profile, or delete it."""
        rows = profile_rows(profile)
        self._save("profile", lambda: rows)

    def keep_notes(self, notes: dict[str, Note]) -> None:
        """Write what an AI has said."""
        rows = note_rows(notes)
        self._save("notes", lambda: rows)

    def keep_documents(self, dossier: Dossier) -> None:
        """Write the texts of the applications."""
        documents = list(dossier.documents.values())
        self._save("documents", lambda: document_rows(documents))

    def keep_settings(self, values: dict) -> None:
        """Write settings; those not given stay as they are."""
        for name, value in values.items():
            rows = setting_rows({name: value})
            self._save(f"settings/{name}", lambda rows=rows: rows)

    def _save(self, name: str, make: Callable[[], Rows]) -> None:
        if not self.ready:
            return
        with self._lock:
            self._waiting[name] = make
            if self._writing:
                return
            self._writing = True
        threading.Thread(target=self._work, daemon=True).start()

    def _work(self) -> None:
        try:
            while self._write_waiting():
                pass
        except Exception as exc:  # noqa: BLE001 - shown; the next change tries again
            with self._lock:
                self._writing = False
            self.failed(exc)

    def _write_waiting(self) -> bool:
        """Write what waits. Returns False, and ends the thread, when there was nothing."""
        with self._storage:
            with self._lock:
                jobs = dict(self._waiting)
                if not jobs:
                    self._writing = False
                    return False
            with open_store() as store:
                for name, make in jobs.items():
                    self._write(store, make(), name.startswith("settings/") or name == "last")
                    with self._lock:
                        if self._waiting.get(name) is make:  # else it has changed meanwhile
                            del self._waiting[name]
        return True

    def _write(self, store: Store, rows_of: Rows, only_add: bool) -> None:
        for table, rows in rows_of.items():
            known = self._known.setdefault(table, {})
            new = {r["uid"]: r for r in map(table.clean, rows)}
            hashes = {uid: _hash(row) for uid, row in new.items()}
            store.put(table, [row for uid, row in new.items() if known.get(uid) != hashes[uid]])
            known.update(hashes)
            if not only_add:
                # Only what was here before: another computer may have added rows.
                gone = known.keys() - new.keys()
                store.remove(table, gone)
                for uid in gone:
                    del known[uid]

    def flush(self) -> None:
        """Write what still waits, and return when it is done.

        Raises
        ------
        StoreError
            If the storage cannot be written.
        """
        while self._write_waiting():
            pass

    def news(self) -> tuple[dict[str, Note], list[StoredText]] | None:
        """The opinions and texts that another program has written since, such as an AI.

        What was deleted there stays here. Call it from a thread. The caller then keeps them
        like its own, with :meth:`keep_notes` and :meth:`keep_documents`; until then they are
        given again.

        Returns
        -------
        (dict of str to Note, list of StoredText) or None
            None if there is nothing new, or while something waits to be written.

        Raises
        ------
        StoreError
            If the storage cannot be read.
        """
        with self._storage:
            if not self.ready or self.waiting():
                return None
            with open_store() as store:
                rows = {table: store.rows(table) for table in (NOTES, DOCUMENTS)}
            new = {}
            for table, found in rows.items():
                known = self._known.get(table, {})
                new[table] = [r for r in found if known.get(r["uid"]) != _hash(r)]
        if not any(new.values()):
            return None
        return _notes(new[NOTES]), list(_dossier(new[DOCUMENTS], None).documents.values())

    def waiting(self) -> bool:
        """Whether something is not written yet."""
        with self._lock:
            return bool(self._waiting)

    def forget_waiting(self) -> None:
        """Give up what could not be written."""
        with self._lock:
            self._waiting.clear()

    def load(self, settings: dict | None = None, password: str | None = None) -> Data:
        """Read everything. It may take a while, so call it from a thread.

        Parameters
        ----------
        settings, password
            As for :func:`~jobmarmot.storage.open_store`.

        Raises
        ------
        StoreError
            If the storage cannot be reached.
        """
        tables = (APPLICATIONS, POSTS, POST_TEXTS, DECISIONS, NOTES, DOCUMENTS, PROFILE,
                  SETTINGS)
        with self._storage, open_store(settings, password) as store:
            imported = import_files(store)
            rows = {table: store.rows(table) for table in tables}
            self._known = {table: {r["uid"]: _hash(r) for r in rows[table]}
                           for table in tables if table is not APPLICATIONS}
            self.ready = True
        data = _data(rows)
        data.imported = imported
        return data


def _hash(row: dict[str, str]) -> int:
    return hash(tuple(row.values()))
