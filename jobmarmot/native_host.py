"""
Bridge between the browser extension and the storage back ends.

The browser starts this program and exchanges messages with it over the standard
streams. Each message is UTF-8 JSON preceded by its length as a 32-bit
unsigned integer in native byte order. A request and its answer look like

    {"id": 7, "cmd": "upsert", "record": {"url": "https://…", …}}
    {"id": 7, "ok": true, "record": {…}}
    {"id": 7, "ok": false, "error": "PostgreSQL — …: connection refused"}

Commands
--------
``hello``
    Version, back end and whether the store answers.
``upsert``
    Save ``record``; returns it as stored.
``get``
    The record ``uid``, or null.
``list``
    Every record without its long texts, the latest first.
``delete``
    Remove ``uid``.
``merge``
    Save ``record``, made of two, and remove ``drop``, the one of them that goes away.
``employer``
    What the employer's page adds to ``record``, see :func:`jobmarmot.completion.from_employer`.
``jobroom``
    The month prepared for the Job-Room and the choices of the user, see :mod:`jobmarmot.jobroom`.
``chat``
    What waits for the chat of an AI, or null, see :mod:`jobmarmot.chatbots`.

The program ends when the browser closes the stream. It never writes anything else
to standard output, since one stray character would break the protocol.
"""

from __future__ import annotations

import json
import logging
import struct
import sys
from logging.handlers import RotatingFileHandler
from typing import BinaryIO

from . import __version__, chatbots, completion, i18n, jobroom, sync
from .config import config_dir, load_config, signal_change
from .storage import StoreError, open_store

logger = logging.getLogger(__name__)

#: Version of the messages. The extension refuses to talk to another one.
PROTOCOL = 1

#: Largest answer in bytes. Browsers close the connection above 1 MB.
MAX_ANSWER = 1_000_000

#: Largest request accepted, in bytes. A record with a full description is
#: below 200 KB, so anything larger is not one of our messages.
MAX_REQUEST = 4_000_000

#: Commands that change the storage. An open window of the application is told about them.
CHANGES = ("upsert", "merge", "delete")

#: Fields left out of ``list``, to stay far below :data:`MAX_ANSWER`.
LONG_FIELDS = ("description", "notes")


def read_message(stream: BinaryIO) -> dict | None:
    """Read one request.

    Parameters
    ----------
    stream : file-like
        Binary input stream.

    Returns
    -------
    dict or None
        None at the end of the stream.

    Raises
    ------
    ValueError
        If the message is too large or is not a JSON object.
    """
    head = stream.read(4)
    if len(head) < 4:
        return None
    size = struct.unpack("=I", head)[0]
    if size > MAX_REQUEST:
        raise ValueError(f"message of {size} bytes, at most {MAX_REQUEST} expected")
    message = json.loads(stream.read(size).decode("utf-8"))
    if not isinstance(message, dict):
        raise ValueError("the message is not a JSON object")
    return message


def write_message(stream: BinaryIO, message: dict) -> None:
    """Write one answer and flush the stream."""
    data = json.dumps(message, ensure_ascii=False).encode("utf-8")
    stream.write(struct.pack("=I", len(data)) + data)
    stream.flush()


def _summaries() -> dict:
    """The answer to ``list``, shortened if it would exceed the browser's limit."""
    with open_store() as store:
        # The description stays here, so what the Job-Room needs of it is read here too.
        records = [{**{k: v for k, v in r.items() if k not in LONG_FIELDS},
                    **({} if r["rate"] or not r["date_applied"] else
                       {"guessed_rate": jobroom.guess_rate(r["title"], r["description"])})}
                   for r in store.list()]
    total = len(records)
    size = 0
    for i, rec in enumerate(records):
        size += len(json.dumps(rec, ensure_ascii=False).encode("utf-8")) + 2
        if size > MAX_ANSWER - 1000:  # room for the envelope
            records = records[:i]
            break
    return {"records": records, "total": total}


def handle(message: dict) -> dict:
    """Execute one command.

    Parameters
    ----------
    message : dict
        The request; ``cmd`` names the command (see the module docstring).

    Returns
    -------
    dict
        The answer, without ``id`` and ``ok``.

    Raises
    ------
    ValueError
        If the command or the record is not valid.
    StoreError
        If the store fails.
    """
    cmd = message.get("cmd")
    if cmd == "hello":
        answer = {"version": __version__, "protocol": PROTOCOL, "backend": "", "store_error": ""}
        # The connection to the application works even if the database is
        # down, and the extension shows the two states separately.
        try:
            with open_store() as store:
                answer["backend"] = store.label
        except StoreError as exc:
            answer["store_error"] = str(exc)
        return answer
    if cmd == "list":
        return _summaries()
    if cmd == "jobroom":
        return jobroom.prepared()
    if cmd == "chat":
        return {"chat": chatbots.waiting()}
    if cmd == "upsert":
        if not isinstance(message.get("record"), dict):
            raise ValueError("record manquant")
        with open_store() as store:
            return {"record": store.upsert(message["record"])}
    if cmd == "merge":
        record, drop = message.get("record"), message.get("drop")
        if not isinstance(record, dict) or not isinstance(drop, str) or not drop:
            raise ValueError("record ou uid manquant")
        with open_store() as store:
            return {"record": sync.merge_records(store, record, drop)}
    if cmd == "employer":
        if not isinstance(message.get("record"), dict):
            raise ValueError("record manquant")
        found, error = completion.from_employer(message["record"])
        return {"found": found, "error": error}
    if cmd in ("get", "delete"):
        uid = message.get("uid")
        if not isinstance(uid, str) or not uid:
            raise ValueError("uid manquant")
        with open_store() as store:
            return {"record": store.get(uid)} if cmd == "get" else {"deleted": store.delete(uid)}
    raise ValueError(f"commande inconnue: {cmd!r}")


def serve(inp: BinaryIO, out: BinaryIO) -> None:
    """Answer requests until the input stream ends."""
    while True:
        message = read_message(inp)
        if message is None:
            return
        try:
            answer = {"ok": True, **handle(message)}
            if message.get("cmd") in CHANGES:
                signal_change()
        except (ValueError, StoreError) as exc:
            answer = {"ok": False, "error": str(exc)}
        except Exception as exc:  # noqa: BLE001 - one bad request must not end the bridge
            logger.exception("command %r failed", message.get("cmd"))
            answer = {"ok": False, "error": f"Erreur interne: {exc}"}
        write_message(out, {"id": message.get("id"), **answer})


def main() -> int:
    """Entry point of ``jobmarmot-host``, started by the browser. Its arguments are ignored:
    Chromium passes the origin of the extension, Firefox the path of the manifest.

    Returns
    -------
    int
        0 at the normal end of the stream, 1 after a protocol error.
    """
    config_dir().mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        handlers=[RotatingFileHandler(config_dir() / "bridge.log", maxBytes=200_000,
                                      backupCount=1, encoding="utf-8")],
        level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")
    # The extension shows the messages of the storage to the user.
    i18n.use(i18n.preferred(load_config()))
    inp, out = sys.stdin.buffer, sys.stdout.buffer
    # A library that prints would corrupt the protocol; send prints to stderr.
    sys.stdout = sys.stderr
    try:
        serve(inp, out)
    except ValueError:
        logger.exception("unreadable message")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
