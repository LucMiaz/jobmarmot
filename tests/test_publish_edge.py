"""Sending the extension to the store of Edge, with a stand-in for the store."""

import http.server
import importlib.util
import json
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("publish_edge", ROOT / "packaging" / "publish_edge.py")
publish_edge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publish_edge)

DONE = {"status": "Succeeded", "message": "", "errorCode": "", "errors": None}


@pytest.fixture
def server():
    """A store that needs a moment; ``states`` are its next answers on an operation."""
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            store.seen.append((self.path, self.headers, body))
            self.send_response(store.code)
            self.send_header("Location", "operation-1")
            self.end_headers()

        def do_GET(self):
            store.asked.append(self.path)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(store.states.pop(0)).encode())

        def log_message(self, *_args):
            pass

    store = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    store.seen, store.asked, store.states, store.code = [], [], [], 202
    threading.Thread(target=store.serve_forever, daemon=True).start()
    yield store
    store.shutdown()


def client(server):
    return publish_edge.Store("product", "client", "key", f"http://127.0.0.1:{server.server_port}", 0)


def test_uploads_then_submits(server, tmp_path):
    file = tmp_path / "x-edge.zip"
    file.write_bytes(b"zip")
    server.states = [{"status": "InProgress"}, DONE, DONE]
    client(server).upload(file)
    client(server).publish("Notes é")
    (path, headers, body), (path2, _, body2) = server.seen
    assert path == "/v1/products/product/submissions/draft/package" and body == b"zip"
    assert headers["Authorization"] == "ApiKey key" and headers["X-ClientID"] == "client"
    assert headers["Content-Type"] == "application/zip"
    assert path2 == "/v1/products/product/submissions" and json.loads(body2) == {"notes": "Notes é"}
    assert server.asked[-1] == f"{path2}/operations/operation-1"


def test_says_why_the_store_refuses(server):
    server.states = [{"status": "Failed", "errorCode": "InProgressSubmission", "message": "In review"}]
    with pytest.raises(publish_edge.StoreError, match="InProgressSubmission: In review"):
        client(server).publish("")
    server.code = 401
    with pytest.raises(publish_edge.StoreError, match="expired"):
        client(server).publish("")


def test_listing_is_complete():
    """The store wants 250 characters or more in each language, and seven terms at most."""
    text = (ROOT / "packaging" / "edge" / "listing.md").read_text(encoding="utf-8")
    parts = dict(p.split("\n", 1) for p in text.split("\n## ")[1:])
    for language in ("Français", "Deutsch", "Italiano", "English"):
        description, _, last = parts[language].strip().rpartition("\n")
        assert 250 <= len(description) <= 10_000
        terms = [t.strip() for t in last.partition(":")[2].split(",")]
        assert len(terms) <= 7 and max(map(len, terms)) <= 30
        assert len(" ".join(terms).split()) <= 21
    assert publish_edge.certification_notes().startswith("The extension can be tested")
