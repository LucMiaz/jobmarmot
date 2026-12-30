"""
Job descriptions from LinkedIn's public pages.

The Firefox extension already saves the description. This module completes
rows that came from a CSV export without one, by reading the page LinkedIn
shows to visitors who are not logged in. Closed posts usually give nothing.
"""

from __future__ import annotations

import html
import json
import re
import urllib.request
from html.parser import HTMLParser

from .models import Application, guess_activity, linkedin_job_id, without_icons

#: Classes of the elements that hold the name of an icon, see jobmarmot.models.ICONS.
_ICON_CLASS = re.compile(r"\b(?:material-(?:icons|symbols)|mat-icon)")


class _ClassText(HTMLParser):
    """Collect the text of the first element carrying a given CSS class, without its icons."""

    BLOCK = {"p", "br", "li", "div", "ul", "ol", "h1", "h2", "h3", "h4", "tr"}

    def __init__(self, css_class: str):
        super().__init__(convert_charrefs=True)
        self.css, self.depth, self.tag, self.done = css_class, 0, None, False
        self.parts: list[str] = []
        self.icon: tuple[str, int] | None = None  # the element of an icon, and its depth

    def handle_starttag(self, tag, attrs):
        if self.done:
            return
        if self.depth:
            if tag == self.tag:
                self.depth += 1
            if self.icon:
                self.icon = self.icon[0], self.icon[1] + (tag == self.icon[0])
                return
            if tag == "mat-icon" or _ICON_CLASS.search(dict(attrs).get("class") or ""):
                self.icon = tag, 1
                return
            if tag in self.BLOCK:
                self.parts.append("\n")
            if tag == "li":
                self.parts.append("• ")
            return
        classes = dict(attrs).get("class") or ""
        if self.css in classes.split():
            self.tag, self.depth = tag, 1

    def handle_startendtag(self, tag, attrs):
        if self.depth and tag == "br":
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.icon and tag == self.icon[0]:
            self.icon = (tag, self.icon[1] - 1) if self.icon[1] > 1 else None
        if self.depth and tag == self.tag:
            self.depth -= 1
            if not self.depth:
                self.done = True
        elif self.depth and tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.depth and not self.icon:
            self.parts.append(data)

    def text(self) -> str:
        t = "".join(self.parts)
        t = re.sub(r"[ \t\xa0]+", " ", t)
        t = re.sub(r"\n\s*\n\s*(\n\s*)+", "\n\n", t)
        return without_icons("\n".join(line.strip() for line in t.strip().splitlines()))


def _class_text(page: str, css: str) -> str:
    p = _ClassText(css)
    p.feed(page)
    return p.text()


def html_to_text(fragment: str) -> str:
    """The text of a piece of HTML, with its paragraphs and lists."""
    p = _ClassText("__root__")
    p.feed(f'<div class="__root__">{fragment}</div>')
    return p.text()


def fetch_linkedin_job(url: str, timeout: int = 20) -> dict:
    """Fetch title, company, location and description of a LinkedIn job.

    Uses LinkedIn's public (logged-out) job page, which works without a
    session for most postings. Returns an empty dict if nothing was found.
    """
    jid = linkedin_job_id(url)
    if not jid:
        return {}
    headers = {
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"),
        "Accept-Language": "fr-CH,fr;q=0.9,de;q=0.8,en;q=0.7",
    }
    out: dict = {}
    for u in (f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{jid}",
              f"https://www.linkedin.com/jobs/view/{jid}/"):
        try:
            req = urllib.request.Request(u, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                page = r.read().decode("utf-8", "replace")
        except Exception:
            continue
        # Structured data first (job page), then the visible markup.
        for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', page, re.S):
            try:
                ld = json.loads(html.unescape(m.group(1)))
            except ValueError:
                continue
            if isinstance(ld, dict) and ld.get("@type") == "JobPosting":
                out.setdefault("title", ld.get("title", ""))
                out.setdefault("description", html_to_text(html.unescape(ld.get("description", ""))))
                org = ld.get("hiringOrganization") or {}
                out.setdefault("company", org.get("name", "") if isinstance(org, dict) else "")
                loc = ld.get("jobLocation") or {}
                if isinstance(loc, list):
                    loc = loc[0] if loc else {}
                addr = (loc.get("address") or {}) if isinstance(loc, dict) else {}
                if isinstance(addr, dict):
                    bits = [addr.get("streetAddress"), addr.get("postalCode"),
                            addr.get("addressLocality"), addr.get("addressCountry")]
                    out.setdefault("location", ", ".join(str(b) for b in bits if b))
                et = ld.get("employmentType")
                out.setdefault("employment", ", ".join(et) if isinstance(et, list) else (et or ""))
        desc = _class_text(page, "show-more-less-html__markup") or _class_text(page, "description__text")
        if desc and not out.get("description"):
            out["description"] = desc
        for key, css in (("title", "top-card-layout__title"), ("title", "topcard__title"),
                         ("company", "topcard__org-name-link"), ("location", "topcard__flavor--bullet")):
            if not out.get(key):
                val = _class_text(page, css)
                if val:
                    out[key] = val.split("\n")[0].strip()
        if not out.get("employment"):
            crit = _class_text(page, "description__job-criteria-list")
            m = re.search(r"(?:Employment type|Type d.emploi|Anstellungsart)\s*\n+\s*([^\n]+)", crit)
            if m:
                out["employment"] = m.group(1).strip()
        if out.get("description"):
            break
    return {k: v for k, v in out.items() if v}


def enrich_from_linkedin(app: Application) -> bool:
    """Complete an application with LinkedIn data. Returns True if changed."""
    info = fetch_linkedin_job(app.url)
    if not info:
        return False
    changed = False
    for attr, key in (("description", "description"), ("company", "company"),
                      ("title", "title"), ("address", "location")):
        if not getattr(app, attr) and info.get(key):
            setattr(app, attr, info[key][:32000])
            if attr == "address":
                app.locate(app.address)
            changed = True
    if not app.activity:
        emp = info.get("employment", "")
        act, rate = guess_activity(app.title + "\n" + app.description[:3000])
        if not act and emp:
            act = "temps partiel" if re.search(r"part|partiel|teil", emp, re.I) else (
                "plein temps" if re.search(r"full|plein|voll", emp, re.I) else "")
        if act:
            app.activity, app.rate = act, app.rate or rate
            changed = True
    return changed
