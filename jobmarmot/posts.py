"""
Search for new job posts: which ones fit, and what the user decided about them.

:mod:`jobmarmot.sources` reads the posts of several sites. This module holds them as
:class:`Post`, compares them with the criteria of the user (:class:`Search`) and
remembers which ones were kept or dismissed (:class:`PostBox`).

A post fits when at least one of the user's words is in it. Words are compared whole:
*OFEV* finds "OFEV/BAFU", but never "OFEN", which the search engines of job sites
take for a typing error. Capitals and accents do not count, and a star stands for any
ending, so that *Biblioth\\** finds "Bibliotheken". The posts that fit are sorted by

    score = 3 * (words in the title) + (words only in the tasks or requirements).

The description of the employer is not searched, because the same one is below every
post of an office.

:mod:`jobmarmot.userdata` keeps them in the storage.
"""

from __future__ import annotations

import datetime as dt
import functools
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field

from .models import STATUSES, Application, canonical_uid, parse_date, without_icons
from .places import COUNTRIES, abroad_in, cantons_in, cantons_of, country_of

#: Languages tried for a post that has no version in the one of the user.
LANGUAGE_ORDER = ("fr", "de", "en", "it", "")

#: Points of a word in the title; one that is only in the text counts 1.
TITLE_POINTS = 3

#: Days after which a decision about a post is forgotten. Sites give each post a new
#: number, so an old decision can no longer hide anything useful.
FORGET_AFTER = 400


@dataclass
class Version:
    """A post in one language.

    Attributes
    ----------
    title, company, location, url : str
        As shown to the user.
    text : str
        Tasks and requirements, where the words are searched besides the title.
    description : str
        The whole text, kept with an application.
    """

    title: str
    company: str = ""
    location: str = ""
    url: str = ""
    text: str = ""
    description: str = ""

    def __post_init__(self):
        # Posts kept by an earlier version still hold them.
        for name in ("title", "location", "text", "description"):
            setattr(self, name, without_icons(getattr(self, name)))


@dataclass
class Post:
    """One vacancy, with its versions by language code ("" when unknown).

    Attributes
    ----------
    key : str
        Identity, ``"<source>:<number>"``.
    source : str
        Key of :data:`jobmarmot.sources.SOURCES` or :data:`jobmarmot.moresites.MORE`, or the
        address of a site added by the user.
    cantons : list of str
        Codes of the cantons. The federal portal and the SBB only name the region, so
        a post in Bern may carry the codes of five cantons; :func:`is_near` then looks at
        the town. Empty when unknown.
    abroad : bool
        Whether the place of work is outside Switzerland.
    country : str
        Its ISO code, if the site gives it.
    low, high : int
        Workload in percent; 0 when unknown.
    published, closes : str
        ISO dates, or "".
    ref, contact, contact_info : str
        As in :class:`~jobmarmot.models.Application`.
    complete : bool
        False while only the title is known, not the text.
    """

    key: str
    source: str
    versions: dict[str, Version] = field(default_factory=dict)
    cantons: list[str] = field(default_factory=list)
    abroad: bool = False
    country: str = ""
    low: int = 0
    high: int = 0
    published: str = ""
    closes: str = ""
    ref: str = ""
    contact: str = ""
    contact_info: str = ""
    complete: bool = True

    @classmethod
    def from_dict(cls, data: dict) -> Post:
        """The reverse of :func:`dataclasses.asdict`."""
        return cls(**{**data, "versions": {k: Version(**v) for k, v in data["versions"].items()}})

    def version(self, language: str) -> Version:
        """The version to show to somebody who reads *language*."""
        for code in (language, *LANGUAGE_ORDER):
            if code in self.versions:
                return self.versions[code]
        return next(iter(self.versions.values()))


@dataclass
class Search:
    """What the user is looking for.

    Attributes
    ----------
    words : list of str
        Words or expressions; one of them is enough.
    exclude : list of str
        Words that hide a post when they are in its title.
    cantons : list of str
        Codes of cantons.
    places : list of str
        Towns, regions and countries, or names of cantons. A post fits if it is in one of
        the cantons or one of the places; with neither, it may be anywhere.
    abroad : bool
        Whether to show posts outside Switzerland, when neither cantons nor places are given.
    low, high : int
        Workload wanted, in percent. A post fits if the two ranges touch.
    by_profile : bool
        Whether to show posts without any of the words too, if they fit the profile well;
        see :mod:`jobmarmot.profiles`.
    off : list of str
        Keys of the sites that are not read, among those ticked at first and those added.
    on : list of str
        Keys of the sites of :data:`jobmarmot.moresites.MORE` that are read.
    sites : list of dict
        Sites added by the user, with their ``url``, which is also their key, their
        ``name`` and their ``kind``, "feed" or "page".
    """

    words: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    cantons: list[str] = field(default_factory=list)
    places: list[str] = field(default_factory=list)
    abroad: bool = True
    low: int = 0
    high: int = 100
    by_profile: bool = False
    off: list[str] = field(default_factory=list)
    on: list[str] = field(default_factory=list)
    sites: list[dict[str, str]] = field(default_factory=list)

    @classmethod
    def from_config(cls, cfg: dict) -> Search:
        """The criteria kept in the settings; keys of another version are ignored."""
        saved = cfg.get("search") or {}
        search = cls(**{k: v for k, v in saved.items() if k in vars(cls())})
        # A page needs all three; an entry edited by hand must not stop the application.
        search.sites = [s for s in search.sites if {"url", "name", "kind"} <= s.keys()]
        # Before 1.5 was released, only feeds could be added, by their address alone.
        search.sites += [{"url": url, "name": url, "kind": "feed"}
                         for url in saved.get("feeds") or []]
        return search


@dataclass
class Match:
    """A post that fits, and why.

    Attributes
    ----------
    post : Post
    language : str
        The version that shows the words, preferably the one of the user.
    in_title, in_text : list of str
        The words of the user found there; a word is only named once.
    """

    post: Post
    language: str
    in_title: list[str]
    in_text: list[str]

    @property
    def version(self) -> Version:
        """The version to show."""
        return self.post.versions[self.language]

    @property
    def score(self) -> int:
        """Rank among the posts that fit; higher is better."""
        return TITLE_POINTS * len(self.in_title) + len(self.in_text)


#: Accents once separated from their letters.
_ACCENTS = re.compile("[\u0300-\u036f]+")


# ── Words ─────────────────────────────────────────────────────────────

def split_words(text: str) -> list[str]:
    """The entries of a list typed by the user, one per line or between commas.

    Examples
    --------
    >>> split_words("RFID, fonds anciens\\nBiblioth*;RFID")
    ['RFID', 'fonds anciens', 'Biblioth*']
    """
    found = (" ".join(part.split()) for part in re.split(r"[,;\n]", text))
    return list(dict.fromkeys(part for part in found if part))


# The same texts are searched each time the list is shown.
@functools.lru_cache(maxsize=30_000)
def fold(text: str) -> str:
    """A text without capitals and accents.

    Examples
    --------
    >>> fold("Évaluer les Böden")
    'evaluer les boden'
    """
    return _ACCENTS.sub("", unicodedata.normalize("NFKD", text.casefold()))


@functools.lru_cache(maxsize=2000)
def pattern(word: str) -> re.Pattern | None:
    """What finds a word of the user in a text treated by :func:`fold`.

    Parameters
    ----------
    word : str
        A word or an expression; a star stands for any ending or beginning.

    Returns
    -------
    re.Pattern or None
        None if the word holds neither a letter nor a digit.

    Examples
    --------
    >>> bool(pattern("OFEV").search(fold("OFEN")))
    False
    >>> bool(pattern("Biblioth*").search(fold("Leitung von Bibliotheken")))
    True
    """
    # Addresses write "ä" as "ae", and some titles are only known from an address.
    long = functools.reduce(lambda t, pair: t.replace(*pair),
                            (("ä", "ae"), ("ö", "oe"), ("ü", "ue")), word.casefold())
    variants = []
    for text in dict.fromkeys((fold(word), fold(long))):
        # Hyphens and spaces are the same: "80-100", "data-scientist".
        parts = [p for p in re.split(r"[^\w*]+", text) if p.strip("*_")]
        if parts:
            variants.append(r"\W+".join(re.escape(p).replace(r"\*", r"\w*") for p in parts))
    return re.compile(rf"(?<!\w)(?:{'|'.join(variants)})(?!\w)") if variants else None


@functools.lru_cache(maxsize=2000)
def _pieces(word: str) -> tuple[str, ...]:
    """The longest letters in a row of each spelling of a word."""
    spellings = pattern(word).pattern[len(r"(?<!\w)(?:"):-len(r")(?!\w)")].split("|")
    return tuple(max(re.findall(r"\w+", re.sub(r"\\[wW][*+]", " ", s)), key=len)
                 for s in spellings)


def found_in(words: list[str], text: str) -> list[str]:
    """The words that are in a text, in the order of the list."""
    folded = fold(text)
    # Thousands of texts are compared, and nearly all hold none of the words. Looking for
    # the bare letters first is about fifty times faster than the pattern.
    return [w for w in words if (p := pattern(w)) and any(x in folded for x in _pieces(w))
            and p.search(folded)]


def spans(words: list[str], text: str) -> list[tuple[int, int]]:
    """Where the words are in a text, to show them in colour.

    Returns
    -------
    list of (int, int)
        First and last position of each place, the last one excluded.

    Examples
    --------
    >>> spans(["böden"], "Hüte in Böden")
    [(8, 13)]
    """
    # Folding may change the length, so each folded character remembers its origin.
    folded, origin = [], []
    for i, char in enumerate(text):
        for c in fold(char):
            folded.append(c)
            origin.append(i)
    joined = "".join(folded)
    out = [(origin[m.start()], origin[m.end() - 1] + 1)
           for w in words if (p := pattern(w)) for m in p.finditer(joined) if m.end() > m.start()]
    return sorted(set(out))


#: Headings that JobMarmot writes itself between the parts of a post, by language.
HEADINGS: dict[str, tuple[str, str]] = {
    "de": ("Aufgaben", "Anforderungen"), "fr": ("Tâches", "Profil demandé"),
    "it": ("Compiti", "Requisiti"), "en": ("Tasks", "Requirements")}

_BULLET = re.compile(r"\s*[•·▪●◦‣–—*-]\s+(?=\S)")


def layout(text: str) -> list[tuple[str, str]]:
    """The lines of a description with what they are, to show them clearly.

    Sites only leave plain text. A heading is recognised by its form: a short line without a
    full stop at the start of a paragraph, before a list or a longer text.

    Returns
    -------
    list of (str, str)
        Kind, "head", "bullet" or "text", and the line without its bullet.

    Examples
    --------
    >>> layout("Votre profil\\n• Latin\\n\\nLieu: Berne.")
    [('head', 'Votre profil'), ('bullet', 'Latin'), ('text', 'Lieu: Berne.')]
    """
    return [(kind, line) for _number, kind, line in numbered(text)]


def numbered(text: str) -> list[tuple[int, str, str]]:
    """The same as :func:`layout`, with the number of each line in the text, from 0."""
    lines = [line.strip() for line in text.split("\n")]
    own = {h for pair in HEADINGS.values() for h in pair}
    out: list[tuple[int, str, str]] = []
    for i, line in enumerate(lines):
        bullet = _BULLET.match(line)
        if not line:
            continue
        if bullet:
            out.append((i, "bullet", line[bullet.end():]))
            continue
        following = next((x for x in lines[i + 1:] if x), "")
        starts = i == 0 or not lines[i - 1] or bool(_BULLET.match(lines[i - 1]))
        short = len(line) <= 80 and len(line.split()) <= 10 and re.search(r"[^\W\d_]", line) \
            and not re.search(r"[.,;!]$|https?:|@", line)
        head = line in own or (following and starts and short and (
            _BULLET.match(following) or line[-1] in ":?"
            or (len(following) > 40 and len(following) > 2 * len(line))))
        out.append((i, "head" if head else "text", line))
    return out


# ── Comparison ────────────────────────────────────────────────────────

def own_country(post: Post) -> str:
    """The ISO code of the country of a post; "" if it is not known.

    The sites that JobMarmot proposes are Swiss, those of the user may be anywhere.
    """
    return post.country or ("" if post.abroad or post.source.startswith("http") else "CH")


def is_near(post: Post, search: Search) -> bool:
    """Whether a post is in one of the cantons or places wanted.

    Examples
    --------
    >>> post = Post("x:1", "x", {"fr": Version("Chimiste", location="69000 Lyon")}, abroad=True)
    >>> is_near(post, Search(places=["Lyon"])), is_near(post, Search(places=["Alsace"]))
    (True, False)
    >>> post = Post("x:1", "x", {"de": Version("Chemie", location="Zürich")}, cantons=["AG", "ZH"])
    >>> is_near(post, Search(cantons=["AG"])), is_near(post, Search(cantons=["ZH"]))
    (False, True)
    """
    where = [v.location for v in post.versions.values() if v.location]
    cantons = set(search.cantons)
    for place in search.places:
        cantons.update(cantons_of(place))
        country = country_of(place)
        if country and country == ("CH" if post.cantons else own_country(post)):
            return True
        if any(found_in([place, *COUNTRIES.get(country, ())], text) for text in where):
            return True
    if post.abroad or (not post.cantons and any(abroad_in(text) for text in where)):
        return search.abroad and not search.places and not search.cantons
    # The town is more precise than the region: for the SBB, Zürich is in "ZH/AG/SH/ZG".
    named = {code for text in where for code in cantons_in(text, own_country(post) == "CH")}
    at = named & set(post.cantons) or named or set(post.cantons)
    if at:
        return not (cantons or search.places) or bool(cantons & at)
    # Without a canton, only a place that is named and is none of those wanted is wrong.
    return bool(cantons or not search.places or not where)


def match(post: Post, search: Search, language: str = "fr", today: dt.date | None = None,
          suits: Callable[[Post], bool] | None = None) -> Match | None:
    """Compare a post with the criteria.

    Parameters
    ----------
    post : Post
        The post, in every language known.
    search : Search
        The criteria.
    language : str, default "fr"
        Language to prefer when several versions hold the words.
    today : datetime.date, optional
        Day used to leave out closed posts.
    suits : callable, optional
        Says whether a post without any of the words fits all the same.

    Returns
    -------
    Match or None
        None if the post does not fit. What a post does not say never hides it.

    Examples
    --------
    >>> post = Post("x:1", "x", {"de": Version("Fachperson Bibliotheken")}, cantons=["TG"])
    >>> match(post, Search(words=["Biblioth*"])).score
    3
    >>> match(post, Search(words=["Biblioth*"], cantons=["JU"])) is None
    True
    """
    today = today or dt.date.today()
    if post.closes and post.closes < today.isoformat():
        return None
    if not is_near(post, search):
        return None
    if post.high and (post.high < search.low or post.low > search.high):
        return None
    if any(found_in(search.exclude, v.title) for v in post.versions.values()):
        return None
    best, titles, texts = None, set(), set()
    for code, version in post.versions.items():
        in_title = found_in(search.words, version.title)
        in_text = found_in(search.words, version.text)
        titles.update(in_title)
        texts.update(in_text)
        rank = (bool(in_title or in_text), code == language, len(in_title), len(in_text))
        if best is None or rank > best[0]:
            best = rank, code
    if not titles and not texts and not (suits and suits(post)):
        return None
    return Match(post, best[1], [w for w in search.words if w in titles],
                 [w for w in search.words if w in texts - titles])


def is_applied(post: Post, apps: list[Application]) -> bool:
    """Whether the workbook already holds an application for a post.

    It is recognised by its address, by its number or by its employer and title, since
    the same vacancy may have been found on another site. A row taken back with
    :meth:`jobmarmot.gui.App.keep_again` is no application any more.
    """
    uids = {canonical_uid(v.url) for v in post.versions.values() if v.url}
    names = {(fold(v.company), fold(v.title)) for v in post.versions.values()}
    number = re.search(r"\d{5,}$", post.ref)
    for a in apps:
        if not a.date and a.at_status == STATUSES["saved"][0]:
            continue
        if a.url and canonical_uid(a.url) in uids:
            return True
        if number and re.search(rf"(?<!\d){number[0]}(?!\d)", a.ref):
            return True
        if a.company and (fold(a.company), fold(a.title)) in names:
            return True
    return False


def as_application(post: Post, version: Version, day: dt.date | None = None) -> Application:
    """An application for a post, to be checked by the user before it is saved.

    Parameters
    ----------
    post : Post
        The post.
    version : Version
        The version the user has read.
    day : datetime.date, optional
        Day of the application; today by default.
    """
    day = day or dt.date.today()
    rate = "" if not post.high else str(post.high) if post.low in (0, post.high) \
        else f"{post.low}-{post.high}"
    return Application(
        date=day, added=day, company=version.company, address=version.location,
        contact=post.contact, phone=post.contact_info, title=version.title,
        activity="" if not post.high else "plein temps" if post.high == 100 else "temps partiel",
        rate=rate, url=version.url, description=version.description, ref=post.ref,
        source=post.source[:60])


def from_record(record: dict[str, str]) -> Post:
    """A post saved with the browser extension.

    Parameters
    ----------
    record : dict of str to str
        A record of the storage, see :data:`jobmarmot.models.RECORD_FIELDS`.
    """
    rate = re.findall(r"\d{2,3}", record.get("rate", ""))
    text = record.get("description", "")
    return Post(
        record["uid"], record.get("site") or "", {"": Version(
            record.get("title", ""), record.get("company", ""), record.get("location", ""),
            record.get("url", ""), text, text)},
        low=int(rate[0]) if rate else 0, high=int(rate[-1]) if rate else 0,
        published=record.get("date_saved", ""), ref=record.get("ref", ""),
        contact=record.get("contact", ""), contact_info=record.get("contact_info", ""))


def _uid(post: Post) -> str:
    return canonical_uid(next(iter(post.versions.values())).url)


# ── What is remembered ────────────────────────────────────────────────

class PostBox:
    """The posts last read, and what the user decided about them.

    Attributes
    ----------
    posts : dict of str to Post
        Posts last read, by key.
    kept : dict of str to Post
        Posts kept by the user. They are stored whole, since a site removes its post
        as soon as it is closed.
    preparing : dict of str to str
        Key → ISO date since when the user prepares the application. These posts are also in
        *kept* or *saved*.
    dismissed, seen : dict of str to str
        Key → ISO date of the decision, or of the day the post was first shown.
    last : str
        ISO date of the last search, or "".
    saved : dict of str to Post
        Posts saved in the browser without an application yet, see :func:`from_record`.
        They are written with the applications.
    """

    def __init__(self):
        self.posts: dict[str, Post] = {}
        self.kept: dict[str, Post] = {}
        self.preparing: dict[str, str] = {}
        self.dismissed: dict[str, str] = {}
        self.seen: dict[str, str] = {}
        self.last = ""
        self.saved: dict[str, Post] = {}

    def replace(self, posts: dict[str, Post], day: dt.date | None = None) -> None:
        """Take over the posts just read."""
        self.posts, self.last = posts, (day or dt.date.today()).isoformat()
        for key in self.kept.keys() & posts.keys():
            self.kept[key] = posts[key]  # the closing date may have changed

    def _taken(self) -> set[str]:
        """Addresses of the posts already saved in the browser."""
        return {_uid(p) for p in self.saved.values()}

    def forget(self, sources: set[str]) -> None:
        """Drop the posts of sites that were removed; those kept by the user stay."""
        self.posts = {k: p for k, p in self.posts.items() if p.source not in sources}

    def matches(self, search: Search, apps: list[Application], language: str = "fr",
                today: dt.date | None = None,
                suits: Callable[[Post], bool] | None = None) -> list[Match]:
        """The posts to look at: those that fit and need a decision, the best first.

        The same vacancy found on two sites is only listed once, from the site that
        comes first in the sources. For *suits*, see :func:`match`.
        """
        return self._compare(search, apps, language, today, suits)[0]

    def settled(self, search: Search, apps: list[Application], language: str = "fr",
                today: dt.date | None = None,
                suits: Callable[[Post], bool] | None = None) -> int:
        """How many posts fit but are not among :meth:`matches`, because they were applied to,
        kept or dismissed. Without this number an empty list looks like a failure.
        """
        return self._compare(search, apps, language, today, suits)[1]

    def _compare(self, search, apps, language, today, suits) -> tuple[list[Match], int]:
        """The posts to look at, and the number of those that need no decision any more."""
        found, names, taken, settled = [], set(), self._taken(), 0
        for key, post in self.posts.items():
            if post.source in search.off:
                continue
            hit = match(post, search, language, today, suits)
            if hit is None:
                continue
            if key in self.kept or key in self.dismissed or is_applied(post, apps) or taken & {
                    canonical_uid(v.url) for v in post.versions.values()}:
                settled += 1
                continue
            name = fold(hit.version.company), fold(hit.version.title)
            if name in names and name[0]:
                continue
            names.add(name)
            found.append(hit)
        found.sort(key=lambda m: m.post.published, reverse=True)
        return sorted(found, key=lambda m: -m.score), settled

    def chosen(self, which: str, search: Search, apps: list[Application],
               language: str = "fr") -> list[Match]:
        """The posts kept, in preparation or dismissed, the latest first.

        Parameters
        ----------
        which : {"kept", "preparing", "dismissed"}
            Which ones; a post in preparation is not among those kept. Posts saved in the
            browser count as kept. Those applied to are
            left out, and dismissed ones that a site no longer has are gone.
        search : Search
            Only used to name the words found.
        apps : list of Application
            The applications of the workbook.
        language : str, default "fr"
            Language to prefer.
        """
        if which != "dismissed":
            known = {_uid(p) for p in self.kept.values()}
            posts = {**self.kept, **{k: p for k, p in self.saved.items()
                                     if k not in self.dismissed and _uid(p) not in known}}
            posts = {k: p for k, p in posts.items()
                     if (k in self.preparing) == (which == "preparing")}
        else:
            available = {**self.posts, **self.saved}
            posts = {k: available[k] for k in self.dismissed if k in available}
        out = []
        for post in posts.values():
            if is_applied(post, apps):
                continue
            # What was chosen stays, even if the criteria have changed since.
            hit = match(post, Search(words=search.words), language, dt.date.min)
            code = next((c for c in (language, *LANGUAGE_ORDER) if c in post.versions),
                        next(iter(post.versions)))
            out.append(hit or Match(post, code, [], []))
        return sorted(out, key=lambda m: m.post.published, reverse=True)

    def keep(self, post: Post) -> None:
        """Put a post among those to apply to."""
        self.dismissed.pop(post.key, None)
        self.preparing.pop(post.key, None)
        if post.key not in self.saved:  # those are kept already, where the browser saved them
            self.kept[post.key] = post

    def prepare(self, post: Post) -> None:
        """Say that the application for a post is being prepared."""
        self.keep(post)
        self.preparing[post.key] = dt.date.today().isoformat()

    def keep_again(self, uid: str) -> None:
        """Take back what was decided about a post whose application was none.

        Parameters
        ----------
        uid : str
            Identity of the application, see :meth:`jobmarmot.models.Application.key`. The
            post may have been found on a site too, and then has another key there.
        """
        known = {**self.posts, **self.saved, **self.kept}
        # The post itself is only among those saved after the next synchronisation.
        for key in {uid, *(k for k, p in known.items() if _uid(p) == uid)}:
            self.dismissed.pop(key, None)
            self.preparing.pop(key, None)

    def dismiss(self, post: Post) -> None:
        """Never show a post again, unless the user takes it back."""
        self._release(post)
        self.dismissed[post.key] = dt.date.today().isoformat()

    def put_back(self, post: Post) -> None:
        """Forget the decision about a post."""
        self._release(post)
        self.dismissed.pop(post.key, None)

    def _release(self, post: Post) -> None:
        """Keep a post no more, but leave it in reach until the next search.

        Its site may have removed it meanwhile. Without this copy, a wrong click on a post that
        was kept would lose it.
        """
        self.preparing.pop(post.key, None)
        kept = self.kept.pop(post.key, None)
        if kept:
            self.posts.setdefault(post.key, kept)

    def unseen(self, found: list[Match]) -> list[Match]:
        """Those that were never shown."""
        return [m for m in found if m.post.key not in self.seen]


def shown_deadline(post: Post, today: dt.date | None = None) -> dt.date | None:
    """The closing date, if it means something.

    Posts without closing date get one years ahead on the federal portal.
    """
    day = parse_date(post.closes)
    limit = (today or dt.date.today()) + dt.timedelta(days=180)
    return day if day and day <= limit else None
