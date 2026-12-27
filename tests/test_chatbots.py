"""What waits for the chat of an AI, and how the bridge hands it over."""

import pytest

from jobmarmot import chatbots, native_host
from jobmarmot.chatbots import CHATBOTS, Chatbot

BOT = CHATBOTS[0]


def test_the_order_and_the_choice():
    assert [b.name for b in chatbots.known({})] == ["Euria", "Claude", "ChatGPT", "Mistral"]
    assert chatbots.chosen({}).name == "Euria"
    cfg = {"chatbots": ["https://ai.example.org/new", "nothing at all", CHATBOTS[1].url, 3],
           "chatbot": "https://ai.example.org/new"}
    assert chatbots.known(cfg)[-1] == chatbots.chosen(cfg) == Chatbot(
        "ai.example.org", "https://ai.example.org/new")
    assert chatbots.chosen({"chatbot": "https://gone.example.org/"}) == BOT
    assert chatbots.known({"chatbots": "damaged"}) == list(CHATBOTS)


@pytest.mark.parametrize("text, url", [
    (" ai.example.org ", "https://ai.example.org"),
    ("http://localhost:3000/", "http://localhost:3000/"),
    ("https://www.example.org/a?b=c", "https://www.example.org/a?b=c")])
def test_addresses_of_the_user(text, url):
    assert chatbots.from_url(text).url == url


@pytest.mark.parametrize("text", ["", "euria", "file:///etc/passwd", "javascript:alert(1)",
                                  "https://[x", "two words.org", "ftp://example.org"])
def test_what_is_no_address(text):
    with pytest.raises(ValueError):
        chatbots.from_url(text)


def test_the_bridge_gives_the_text(home, tmp_path):
    assert native_host.handle({"cmd": "chat"}) == {"chat": None}
    chatbots.leave(BOT, "Bonjour")
    first = native_host.handle({"cmd": "chat"})["chat"]
    assert (first["url"], first["name"], first["text"]) == (BOT.url, "Euria", "Bonjour")
    assert (first["folder"], first["files"]) == ("", [])
    chatbots.leave(BOT, "Bonsoir", tmp_path, ("a.json", "b.md"))
    second = native_host.handle({"cmd": "chat"})["chat"]
    assert (second["folder"], second["files"]) == (str(tmp_path), ["a.json", "b.md"])
    assert second["id"] != first["id"]


def test_nothing_waits_for_long(home, monkeypatch):
    assert chatbots.waiting() is None
    chatbots.leave(BOT, "x")
    now = chatbots.time.time()
    monkeypatch.setattr(chatbots.time, "time", lambda: now + chatbots.WAIT + 1)
    assert chatbots.waiting() is None
    assert not (home / "chat.json").exists()
