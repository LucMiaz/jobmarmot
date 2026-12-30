"""
Addresses of employers from public registers, if the user wants them asked.

A post of a big company often names a town but no street. Two services can tell it:

- *Zefix*, the index of the Swiss commercial registers, as open data of the Confederation
  (LINDAS, a SPARQL service without account). It has the seat of each company and its registered
  branches, but no ordinary office.
- *OpenStreetMap*, through its search Nominatim. It also knows offices and shops, also abroad.
  Its rules allow one request per second, and ask that answers are kept.

Both receive the name of the employer and the town, and nothing else. An address is only taken if
the name is the same but for the legal form, the town is the one of the post, and no second
address fits as well. Otherwise the user fills it in.
"""

from __future__ import annotations

import csv
import functools
import json
import re
import time
import urllib.parse
from collections.abc import Callable, Iterable
from pathlib import Path

from . import addresses, config, sources
from .i18n import mark
from .places import plain

#: What the user can choose. "none" asks nobody.
CHOICES = ("none", "zefix", "both")

#: Name of each service in the messages. OpenStreetMap asks to be named with its contributors.
NAMES = {"zefix": "Zefix", "osm": mark("© les contributeurs d'OpenStreetMap")}

ZEFIX = "https://lindas.admin.ch/query"
OSM = "https://nominatim.openstreetmap.org/search"

#: Seconds between two requests to the same service; Nominatim allows one per second.
PAUSE = 1.1

#: Requests to one service at most each time the user asks, as Nominatim refuses bulk use.
MOST = 50

#: Seconds an answer is kept, also one without result.
KEPT = 60 * 24 * 3600

#: Legal forms and words that a post leaves out of the name, in the form of :func:`plain`.
_FORMS = frozenset(
    "ag sa gmbh sarl sagl ltd limited inc llc plc se kg cie co company holding genossenschaft "
    "cooperative cooperativa societa stiftung fondation fondazione verein association "
    "schweiz suisse svizzera switzerland swiss".split())

_BRANCH = re.compile(
    r"\s*[,(]?\s*\b(?:zweigniederlassung|niederlassung|succursale|filiale|branch)\b.*$", re.I)

_QUERY = """PREFIX schema: <http://schema.org/>
PREFIX admin: <https://schema.ld.admin.ch/>
SELECT DISTINCT ?name ?street ?postcode ?town WHERE {{
  VALUES ?town {{ {towns} }}
  ?address schema:addressLocality ?town ;
           schema:streetAddress ?street ;
           schema:postalCode ?postcode .
  ?company schema:address ?address ;
           a admin:ZefixOrganisation ;
           schema:legalName ?name .
  FILTER(CONTAINS(LCASE(STR(?name)), {word}))
}} LIMIT 200"""


def name_key(name: str) -> str:
    """The name of a company without its legal form, to compare two spellings.

    Examples
    --------
    >>> name_key("Muster & Söhne (Schweiz) AG"), name_key("Muster & Söhne")
    ('muster-soehne', 'muster-soehne')
    >>> name_key("Muster SA, succursale de Lausanne")
    'muster'
    >>> name_key("Swiss AG")
    'swiss-ag'
    """
    # Digits count, unlike in the names of towns: "Radio 1" is not "Radio 24".
    words = [w for part in re.split(r"(\d+)", _BRANCH.sub("", name))
             for w in ([part] if part.isdecimal() else plain(part.replace("à", "a")).split("-")) if w]
    # "S.A." and "S.à r.l." fall into letters.
    text = re.sub(r"-s-a(?=-|$)", "-sa", "-".join(words))
    text = re.sub(r"-s-a-r-l(?=-|$)|-sa-r-l(?=-|$)", "-sarl", text)
    kept = [w for w in text.split("-") if w not in _FORMS]
    return "-".join(kept) or text


@functools.lru_cache(maxsize=1)
def _spellings() -> dict[str, tuple[str, ...]]:
    """The official names of each town, by the name in the form of :func:`plain`."""
    names: dict[str, set[str]] = {}
    with open(Path(__file__).parent / "data" / "towns.txt", encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file, delimiter=";"):
            whole = row["town"]
            for name in {whole, *whole.partition(" (")[0].split("/")}:
                names.setdefault(plain(name), set()).update((whole, name))
    return {key: tuple(sorted(value)) for key, value in names.items()}


def _choose(found: Iterable[dict[str, str]], record: dict[str, str]) -> str:
    """The only address among *found* that fits a record, as a line, or ""."""
    lines = {}
    for there in found:
        # "Biel/Bienne" has two names.
        same_town = plain(record["town"]) in {plain(t) for t in (there["town"], *there["town"].split("/"))}
        if record["postcode"]:
            same_town = there["postcode"] == record["postcode"]
        if name_key(there["name"]) == name_key(record["company"]) and same_town \
                and there["street"] and there["postcode"]:
            line = addresses.compose({key: there.get(key, "") for key in addresses.PARTS})
            lines[plain(line) + there["house_number"].lower()] = line
    return next(iter(lines.values())) if len(lines) == 1 else ""


def _zefix_url(record: dict[str, str]) -> str:
    # JSON writes a text as SPARQL does.
    towns = {record["town"], *_spellings().get(plain(record["town"]), ())}
    # The longest word of the name keeps the answer small. Accents stay, as in the register.
    words = [w for w in re.findall(r"\w+", _BRANCH.sub("", record["company"]).lower())
             if plain(w) not in _FORMS] or [record["company"].lower()]
    query = _QUERY.format(towns=" ".join(json.dumps(t, ensure_ascii=False) for t in sorted(towns)),
                          word=json.dumps(max(words, key=len), ensure_ascii=False))
    return ZEFIX + "?" + urllib.parse.urlencode({"query": query})


def _from_zefix(answer) -> list[dict[str, str]]:
    found = []
    for row in answer["results"]["bindings"]:
        row = {key: str(value["value"]) for key, value in row.items()}
        # Who is domiciled at a lawyer's or a trustee's does not work there.
        if re.search(r"\bc/o\b", row["street"], re.I):
            continue
        street = [s.strip() for s in row["street"].splitlines() if s.strip()][-1:]
        parts = addresses.split(f"{street[0] if street else ''}, {row['postcode']} {row['town']}")
        found.append({**parts, "postcode": row["postcode"], "town": row["town"], "country": "CH",
                      "name": row["name"]})
    return found


def _osm_url(record: dict[str, str]) -> str:
    # The address can be changed in config.json, as the rules of the service ask for a way to
    # leave it without a new version.
    base = config.load_config().get("nominatim_url") or OSM
    town = " ".join(filter(None, (record["postcode"], record["town"])))
    return base + "?" + urllib.parse.urlencode({
        "q": f"{_BRANCH.sub('', record['company'])}, {town}", "format": "jsonv2",
        "addressdetails": 1, "limit": 20, "countrycodes": (record["country"] or "CH").lower()})


def _from_osm(answer) -> list[dict[str, str]]:
    found = []
    for item in answer:
        where = item.get("address") or {}
        town = next((where[key] for key in ("city", "town", "village", "municipality", "hamlet")
                     if where.get(key)), "")
        # A street or a quarter may be named after the company.
        if item.get("category") not in ("highway", "place", "boundary", "landuse", "railway"):
            found.append({"name": str(item.get("name") or ""), "street": where.get("road", ""),
                          "house_number": where.get("house_number", ""), "po_box": "",
                          "postcode": where.get("postcode", ""), "town": town,
                          "country": where.get("country_code", "").upper()})
    return found


class Registers:
    """Asks the services the user has chosen, slowly, and keeps their answers.

    Parameters
    ----------
    choice : str
        One of :data:`CHOICES`.
    say : callable
        Receives a line when a service does not answer.
    """

    def __init__(self, choice: str, say: Callable[[str], None]):
        self.services = {"zefix": ["zefix"], "both": ["zefix", "osm"]}.get(choice, [])
        self.say = say
        self.path = config.config_dir() / "registers.json"
        self.asked = dict.fromkeys(self.services, 0)
        self._last = dict.fromkeys(self.services, 0.0)
        try:
            kept = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            kept = {}
        now = time.time()
        self.kept = {url: entry for url, entry in kept.items() if now - entry[0] < KEPT}

    def address(self, record: dict[str, str]) -> tuple[str, str]:
        """The address of an employer in the town of a record.

        Returns
        -------
        line, service : str
            The address and the name of the service, or two empty texts.
        """
        if not record["company"].strip() or not record["town"] or record["street"] \
                or record["po_box"]:
            return "", ""
        for service in list(self.services):
            if service == "zefix" and record["country"] not in ("", "CH"):
                continue
            url, read = {"zefix": (_zefix_url, _from_zefix), "osm": (_osm_url, _from_osm)}[service]
            try:
                line = _choose(self._ask(service, url(record), read), record)
            except sources.SourceError as exc:
                self.say(f"{NAMES[service]}: {exc}")
                self.services.remove(service)  # not once more for every application
                continue
            if line:
                return line, service
        return "", ""

    def _ask(self, service: str, url: str, read: Callable) -> list[dict[str, str]]:
        if url not in self.kept:
            if self.asked[service] >= MOST:
                return []
            self.asked[service] += 1
            time.sleep(max(0.0, self._last[service] + PAUSE - time.monotonic()))
            try:
                answer = sources.read_json(url, accept="application/sparql-results+json"
                                           if service == "zefix" else "application/json")
            finally:
                self._last[service] = time.monotonic()
            try:
                found = read(answer)
            except (KeyError, TypeError, AttributeError) as exc:
                raise sources.SourceError(str(exc)) from exc
            self.kept[url] = [time.time(), found]
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.kept, ensure_ascii=False), encoding="utf-8")
        return self.kept[url][1]
