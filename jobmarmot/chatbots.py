"""
The chat of an AI, opened with a text that waits for the extension.

JobMarmot does not talk to an AI. It opens the page of the one the user has chosen and
notes in ``chat.json`` which text belongs there. When the user clicks the button of the extension
on that page, the extension asks for it through :mod:`jobmarmot.native_host`, puts it into
the chat and says which files the user should add. It adds no file and sends nothing.

Claude Desktop, an application, is opened with a link instead (:func:`app_link`). It fills in the
text itself and asks whether it may use the folder with the files.
"""

from __future__ import annotations

import dataclasses
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from collections.abc import Iterable
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

from .config import config_dir
from .i18n import tr

#: How long the text waits, in seconds. A page of a chat opened later is for something else.
WAIT = 3600


@dataclasses.dataclass(frozen=True)
class Chatbot:
    """A chat with an AI.

    Parameters
    ----------
    name : str
        Name for the user.
    url : str
        Page where a new conversation starts.
    """

    name: str
    url: str

    @property
    def desktop(self) -> bool:
        """Whether it is an application on this computer and no web page."""
        return self.url.startswith("claude:")

    @property
    def takes_folder(self) -> bool:
        """Whether the link can bring a text and a folder. That of a project cannot."""
        return self.url == COWORK


#: Starts a task of Cowork in Claude Desktop, see https://claude.com/docs/desktop/deep-links.
COWORK = "claude://cowork/new"

#: The address of a project of Claude, in the browser or as a link.
_PROJECT = re.compile(r"(https|claude)://claude\.ai/project/([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})/?",
                      re.I)

#: The ones proposed, in this order. The first one is chosen until the user takes another.
CHATBOTS: tuple[Chatbot, ...] = (
    Chatbot("Euria", "https://euria.infomaniak.com/"),
    Chatbot("Claude", "https://claude.ai/new"),
    Chatbot("Claude Desktop", COWORK),
    Chatbot("ChatGPT", "https://chatgpt.com/"),
    Chatbot("Mistral", "https://chat.mistral.ai/chat"),
)


def from_url(text: str, desktop: bool = False) -> Chatbot:
    """The chat at an address typed by the user, named after its host.

    Parameters
    ----------
    text : str
        The address; ``https://`` may be missing.
    desktop : bool, default False
        Whether to open a project of claude.ai in Claude Desktop and not in the browser.

    Returns
    -------
    Chatbot
        The chat.

    Raises
    ------
    ValueError
        If it is no address of a web page; the message is for the user.

    Examples
    --------
    >>> from_url("www.example.org/chat")
    Chatbot(name='example.org', url='https://www.example.org/chat')
    """
    text = text.strip()
    project = _PROJECT.fullmatch(text if "://" in text else f"https://{text}")
    if project and (desktop or project[1].lower() == "claude"):
        return Chatbot(tr("Claude Desktop, projet"), f"claude://claude.ai/project/{project[2].lower()}")
    url = text if "://" in text else f"https://{text}"
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
    except ValueError:  # such as "https://[x"
        parts, host = None, ""
    # An AI on the own computer is at "localhost", which has no dot.
    if not host or parts.scheme not in ("http", "https") or any(c.isspace() for c in url) \
            or ("." not in host and host != "localhost"):
        raise ValueError(tr("Ce n'est pas l'adresse d'une page web."))
    return Chatbot(host.removeprefix("www."), url)


def known(cfg: dict) -> list[Chatbot]:
    """The chats proposed, then those the user has added (``chatbots`` of the settings)."""
    bots = list(CHATBOTS)
    added = cfg.get("chatbots")
    for url in added if isinstance(added, list) else []:
        try:
            bot = from_url(str(url))
        except ValueError:
            continue  # the file was changed by hand
        if bot.url not in [b.url for b in bots]:
            bots.append(bot)
    return bots


def chosen(cfg: dict) -> Chatbot:
    """The chat the user has chosen (``chatbot`` of the settings), else the first one."""
    return next((bot for bot in known(cfg) if bot.url == cfg.get("chatbot")), CHATBOTS[0])


# ---------------------------------------------------------------- an application
def app_link(bot: Chatbot, text: str, folder: Path | None = None) -> str:
    """The link that opens an application; with the text and the folder, if it can take them.

    Examples
    --------
    >>> app_link(Chatbot("Claude Desktop", COWORK), "Lis ça", Path("/a b"))
    'claude://cowork/new?q=Lis%20%C3%A7a&folder=%2Fa%20b'
    """
    if not bot.takes_folder:
        return bot.url
    values = [("q", text)] + ([("folder", str(folder))] if folder else [])
    return f"{bot.url}?{urlencode(values, quote_via=quote, safe='')}"


def open_app(link: str) -> bool:
    """Open a link to an application. Returns False if it is surely not installed."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(link)  # noqa: S606 - exists on Windows only; the link is made here
            return True
        if sys.platform == "darwin":
            return subprocess.run(["open", link], capture_output=True, timeout=15).returncode == 0
        if not shutil.which("xdg-open") or not shutil.which("xdg-mime"):
            return False
        handler = subprocess.run(["xdg-mime", "query", "default", "x-scheme-handler/claude"],
                                 capture_output=True, text=True, timeout=15).stdout.strip()
        if handler:
            subprocess.Popen(["xdg-open", link])
        return bool(handler)
    except (OSError, subprocess.SubprocessError):
        return False


# ---------------------------------------------------------------- what waits
def _path() -> Path:
    return config_dir() / "chat.json"


def leave(bot: Chatbot, text: str, folder: Path | None = None, files: Iterable[str] = (),
          letter: bool = False) -> None:
    """Note what the extension is to put into the chat, in place of what waited before.

    Parameters
    ----------
    bot : Chatbot
        The chat; the extension offers the text on its site only.
    text : str
        The message.
    folder : pathlib.Path, optional
        Where the files are that the user should add. Without it, the extension asks for the
        CV and cover letters.
    files : iterable of str
        Their names, to show them.
    letter : bool, default False
        Whether the user should also add the cover letter to adapt.

    Raises
    ------
    OSError
        If the note cannot be written.
    """
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({
        "id": uuid.uuid4().hex, "time": time.time(), "url": bot.url, "name": bot.name,
        "text": text, "folder": str(folder) if folder else "", "files": list(files),
        "letter": letter},
        ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def waiting() -> dict | None:
    """What waits for the extension, unless it is too old; an old note is deleted.

    Returns
    -------
    dict or None
        ``id``, ``time``, ``url``, ``name``, ``text``, ``folder``, ``files`` and
        ``letter``, see :func:`leave`.
    """
    try:
        note = json.loads(_path().read_text(encoding="utf-8"))
        if 0 <= time.time() - note["time"] < WAIT:
            return note
        _path().unlink()
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None
