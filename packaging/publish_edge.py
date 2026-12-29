#!/usr/bin/env python3
"""
publish_edge.py
===============
Send a new version of the extension to the store of Edge.

The first publication and the texts of the listing are made by hand in Partner
Center, because the interface of the store offers neither.
See https://learn.microsoft.com/microsoft-edge/extensions/update/api/using-addons-api

Usage
-----
  python packaging/publish_edge.py dist/jobmarmot-v<version>-edge.zip

Inputs
------
  EDGE_PRODUCT_ID, EDGE_CLIENT_ID, EDGE_API_KEY   environment variables, see
                                                  docs/source/publishing.md

Outputs
-------
  None; the store reviews the new version, which takes up to seven business days.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

SERVER = "https://api.addons.microsoftedge.microsoft.com"

#: Seconds between two questions, and how often to ask before giving up.
PAUSE, TRIES = 10, 60


class StoreError(Exception):
    """The store refused the new version."""


class Store:
    """The extension in the store of Edge.

    Parameters
    ----------
    product, client, key : str
        The three values of Partner Center.
    server : str, default SERVER
        Address of the interface; another one in the tests.
    pause : float, default PAUSE
        Seconds between two questions about a running operation.
    """

    def __init__(self, product: str, client: str, key: str, server: str = SERVER,
                 pause: float = PAUSE):
        self.submissions = f"{server}/v1/products/{product}/submissions"
        self.headers = {"Authorization": f"ApiKey {key}", "X-ClientID": client}
        self.pause = pause

    def _request(self, address: str, data: bytes | None = None, kind: str = ""):
        """Ask the store; returns the headers and the text of its answer."""
        headers = {**self.headers, **({"Content-Type": kind} if kind else {})}
        request = urllib.request.Request(address, data=data, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=120) as answer:
                return answer.headers, answer.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            hint = " The API key may have expired." if exc.code == 401 else ""
            text = exc.read().decode("utf-8", "replace")
            raise StoreError(f"The store answered {exc.code}.{hint} {text}".strip()) from exc

    def _run(self, address: str, data: bytes, kind: str) -> None:
        """Start an operation and wait for its end.

        Raises
        ------
        StoreError
            If it fails or does not end.
        """
        headers, _ = self._request(address, data, kind)
        # The header holds the id of the operation, alone or at the end of an address.
        operation = (headers["Location"] or "").rstrip("/").rpartition("/")[2]
        if not operation:
            raise StoreError("The store gave no operation to follow.")
        for _ in range(TRIES):
            state = json.loads(self._request(f"{address}/operations/{operation}")[1])
            if state.get("status") == "Succeeded":
                return
            if state.get("status") != "InProgress":
                raise StoreError(f"{state.get('errorCode')}: {state.get('message')} "
                                 f"{state.get('errors') or ''}".strip())
            time.sleep(self.pause)
        raise StoreError("The store did not finish in time; look at Partner Center.")

    def upload(self, file: Path) -> None:
        """Replace the draft by this file."""
        self._run(f"{self.submissions}/draft/package", file.read_bytes(), "application/zip")

    def publish(self, notes: str) -> None:
        """Submit the draft for review, with *notes* for the reviewers."""
        self._run(self.submissions, json.dumps({"notes": notes}).encode("utf-8"),
                  "application/json")


def certification_notes() -> str:
    """The notes for the reviewers, from the texts of the listing."""
    listing = Path(__file__).parent / "edge" / "listing.md"
    return listing.read_text(encoding="utf-8").partition("## Notes for certification")[2].strip()


def main(argv: list[str] | None = None) -> int:
    """Command line."""
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__)
        return 2
    try:
        store = Store(*(os.environ[f"EDGE_{name}"] for name in ("PRODUCT_ID", "CLIENT_ID", "API_KEY")))
        store.upload(Path(args[0]))
        print("Uploaded.")
        store.publish(certification_notes())
    except KeyError as exc:
        print(f"The variable {exc} is missing.", file=sys.stderr)
        return 1
    except StoreError as exc:
        print(exc, file=sys.stderr)
        return 1
    print("Submitted for review.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
