"""Addresses for the form of the Job-Room, tried in both browsers with the function that fills it."""

import json
import re
from pathlib import Path

from jobmarmot import addresses

LIB = Path(__file__).parent.parent / "extension" / "lib" / "jobroom.js"

#: Address, fields left to the user, and what the form must hold then.
CASES = [
    ("Rue du Marché 1, 1700 Fribourg", [], {"town": "1700 Fribourg"}),
    # The name of the town is written in another language: the postcode decides.
    ("Marktgasse 1, 1700 Freiburg", [], {"town": "1700 Fribourg"}),
    ("Chur, Graubünden, Schweiz", [], {"town": "7000 Chur"}),
    ("8001 Zurich", [], {"town": "8001 Zürich"}),
    ("1262 Eysins", [], {"town": "1262 Eysins"}),
    # The list adds the canton where two towns have the same name.
    ("5033 Buchs", [], {"town": "5033 Buchs AG"}),
    ("Buchs", ["city"], {"town": ""}),
    # Several postcodes: only the user knows which one it is.
    ("Zürich", ["city"], {"town": ""}),
    # The Confederation has a postcode of its own, which the list does not know.
    ("Bundesgasse 3, 3003 Bern", ["city"], {"town": "3000 Bern"}),
    ("9999 Nirgendwo", ["city"], {"town": ""}),
    ("Hauptstrasse 5, Postfach 12, 79100 Freiburg, Deutschland", [],
     {"country": "2: DE", "zip": "79100", "city": "Freiburg",
      "alv-input-field-home.tools.job-publication.company.postbox-number-0": "12"}),
    ("Landstrasse 7, 9490 Vaduz, Liechtenstein", [],
     {"country": "1: LI", "zip": "9490", "city": "Vaduz"}),
]


def script(address: str) -> str:
    """JavaScript that fills the form of the page; ``window.answer`` holds the result later."""
    source = re.search(r"export (async function fillPage\(.*?\n})\n", LIB.read_text("utf-8"), re.S)[1]
    parts = addresses.split(address)
    data = {
        "date": "04.12.2026", "mode": "electronic", "company": "Exemple SA", "title": "Texter",
        "street": parts["street"], "number": parts["house_number"], "box": parts["po_box"],
        "postal": parts["postcode"], "city": parts["town"], "country": parts["country"],
        "countryNames": addresses.names().get(parts["country"], []), "contact": "", "email": "",
        "phone": "", "url": "https://example.org/1", "assigned": False, "workload": "PARTTIME",
        "result": "PENDING", "interview": False, "reason": ""}
    return f"{source}\nfillPage({json.dumps(data)}).then((left) => {{ window.answer = left; }});"


def check(answer: str, left: list[str], values: dict[str, str]) -> None:
    """Compare what was left to the user and what the form holds."""
    fields, model = json.loads(answer)
    assert fields == left
    assert {key: model.get(key) for key in values} == values
    assert model["r1"] == "PARTTIME"
