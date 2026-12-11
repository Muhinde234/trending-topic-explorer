"""Polite fetcher, raw storage and Wikipedia parsing, from the course starter code.

Changes from the starter: USER_AGENT comes from config (contact email from an environment
variable), and fetch() retries once after a 429/503 with the server's Retry-After.
"""
import gzip
import json
import re
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

from src.config import BRONZE_ARTICLES, USER_AGENT

# 1. A polite fetcher

session = requests.Session()
session.headers["User-Agent"] = USER_AGENT
_robots = {}           # one robots.txt per website, read once


def allowed(url):
    """True if the website's robots.txt lets our User-Agent fetch this url."""
    parts = urlparse(url)
    root = f"{parts.scheme}://{parts.netloc}"
    if root not in _robots:
        parser = RobotFileParser()
        # read robots.txt with our own User-Agent (Python's default one may be refused)
        r = session.get(root + "/robots.txt", timeout=30)
        if r.status_code in (401, 403):
            parser.disallow_all = True          # the site refuses us: fetch nothing
        elif r.status_code >= 400:
            parser.allow_all = True             # no robots.txt: no rules
        else:
            parser.parse(r.text.splitlines())
        _robots[root] = parser
    return _robots[root].can_fetch(USER_AGENT, url)


def fetch(url, pause=1.0, **kwargs):
    """Fetch one page politely: check robots.txt, say who we are, then pause."""
    if not allowed(url):
        raise PermissionError(f"robots.txt does not allow {url}")
    response = session.get(url, timeout=60, **kwargs)
    if response.status_code in (429, 503):     # asked to slow down: wait, then try once more
        time.sleep(int(response.headers.get("Retry-After", 30)))
        response = session.get(url, timeout=60, **kwargs)
    response.raise_for_status()
    time.sleep(pause)      # one request at a time, with a pause
    return response


# 2. Save what you collect, as it came

def save_raw(source, name, payload, root=BRONZE_ARTICLES):
    """Keep the raw answer, with the date you collected it, before any cleaning."""
    folder = Path(root) / f"source={source}" / f"ingest_date={date.today()}"
    folder.mkdir(parents=True, exist_ok=True)
    record = {"collected_at": datetime.now(timezone.utc).isoformat(), "payload": payload}
    path = folder / f"{name}.json.gz"
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(record, f)
    return path


# 3. The lead and categories of a Wikipedia article

def lead_and_categories(html):
    """Return (first paragraph, list of categories) of a Wikipedia article page."""
    soup = BeautifulSoup(html, "html.parser")
    body = soup.select_one("div.mw-parser-output")
    lead = ""
    if body is not None:
        for p in body.find_all("p"):
            if p.find_parent("table"):          # skip text inside the infobox
                continue
            text = re.sub(r"\s+([.,;:)])", r"\1", p.get_text(" ", strip=True))
            if text:
                lead = text
                break
    links = soup.select("#mw-normal-catlinks ul li a")
    categories = [a.get_text(strip=True) for a in links]
    return lead, categories
