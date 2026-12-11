"""Stage 1: download hourly page-view files, and read each edition's main page and namespaces.

    python -m src.collect --start 2026-12-01T10 --hours 3      # our own 3 hours
    python -m src.collect --refresh-editions                   # rebuild src/editions.json

Files are saved exactly as Wikimedia serves them (bronze). A file already on disk is never
downloaded again.
"""
import argparse
import gzip
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from src.config import ALL_EDITIONS, EDITIONS, EDITIONS_FILE, PAGEVIEWS_DIR
from src.polite import allowed, fetch, session

DUMPS = "https://dumps.wikimedia.org/other/pageviews"


def hourly_url(when):
    """URL of the page-view file that covers the hour starting at `when` (UTC)."""
    return f"{DUMPS}/{when:%Y}/{when:%Y-%m}/pageviews-{when:%Y%m%d-%H}0000.gz"


def download_hour(when, folder=PAGEVIEWS_DIR, pause=1.0, retries=5):
    """Download one hourly file into `folder` unless it is already there. Returns the path.

    A dropped connection is retried, continuing the file where it stopped.
    """
    url = hourly_url(when)
    path = folder / url.rsplit("/", 1)[1]
    if path.exists():
        return path
    if not allowed(url):
        raise PermissionError(f"robots.txt does not allow {url}")
    if not Path(folder.anchor).exists():
        raise SystemExit(f"Folder {folder} is on a drive that does not exist. Check "
                         "PAGEVIEWS_DIR (PowerShell: $env:PAGEVIEWS_DIR), or remove it to use "
                         "data/bronze/pageviews: Remove-Item Env:PAGEVIEWS_DIR")
    folder.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".gz.part")       # a cut connection leaves no half file behind
    for attempt in range(1, retries + 1):
        try:
            _get_resuming(url, part)
            break
        except (requests.ConnectionError, requests.Timeout,
                requests.exceptions.ChunkedEncodingError) as e:
            if attempt == retries:
                raise
            wait = 30 * attempt
            print(f"   connection lost at {part.stat().st_size / 1e6:.1f} MB ({type(e).__name__}); "
                  f"resuming in {wait} s, try {attempt + 1}/{retries}", flush=True)
            time.sleep(wait)
    try:                                      # a resumed file must still be one valid gzip
        with gzip.open(part, "rb") as f:
            while f.read(1 << 24):
                pass
    except (OSError, EOFError):
        part.unlink()
        raise RuntimeError(f"{path.name} was corrupt after download and was deleted; run again")
    for attempt in range(10):                 # Windows: antivirus may hold a new file briefly
        try:
            part.rename(path)
            break
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(3)
    time.sleep(pause)
    return path


def _get_resuming(url, part):
    """Download url into part, continuing from the bytes already in part (HTTP Range)."""
    have = part.stat().st_size if part.exists() else 0
    headers = {"Range": f"bytes={have}-"} if have else {}
    with session.get(url, stream=True, timeout=120, headers=headers) as r:
        if r.status_code == 416:               # nothing left to fetch: the file is complete
            return
        r.raise_for_status()
        mode = "ab" if r.status_code == 206 else "wb"     # 200: server sent the whole file
        with open(part, mode) as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)


def download_hours(start, hours, folder=PAGEVIEWS_DIR):
    """Download `hours` consecutive hourly files from `start`, one at a time."""
    paths = []
    for i in range(hours):
        when = start + timedelta(hours=i)
        t0 = time.time()
        path = download_hour(when, folder)
        print(f"{path.name}  {path.stat().st_size / 1e6:6.1f} MB  {time.time() - t0:5.1f} s")
        paths.append(path)
    return paths


def coarse_first(start, end, strides=(6, 3, 1)):
    """Every hour from start to end (exclusive), ordered so that a cut-off run is still useful:
    first hours 00, 06, 12, 18 of every day, then every 3rd hour, then the rest."""
    hours = []
    t = start
    while t < end:
        hours.append(t)
        t += timedelta(hours=1)
    order = []
    for stride in strides:
        order += [h for h in hours if h.hour % stride == 0 and h not in order]
    return order


def download_range(start, end, folder=PAGEVIEWS_DIR):
    """Download every hour in [start, end) in coarse-first order, one file at a time.

    An hour Wikimedia has not published yet (404) is skipped; files on disk are kept.
    """
    plan = coarse_first(start, end)
    for i, when in enumerate(plan, 1):
        t0 = time.time()
        try:
            path = download_hour(when, folder)
        except requests.HTTPError as e:
            if e.response is not None and e.response.status_code == 404:
                print(f"{i:3d}/{len(plan)} {when:%Y-%m-%d %H}h not published yet, skipped")
                continue
            raise
        print(f"{i:3d}/{len(plan)} {path.name}  {path.stat().st_size / 1e6:6.1f} MB  "
              f"{time.time() - t0:5.1f} s", flush=True)


# Namespace names of another wiki that also show up in an edition's page views. On "am"
# (Amharic) we see Armenian special pages such as Սպասարկող:Մասնակցիմուտք (Special:Login):
# someone mixes up am with hy (Armenian).
ALSO_FILTER = {"am": ["hy"]}


def siteinfo(code):
    """Main page and namespace names of one wiki, from the dumps site.

    The API (/w/api.php) has the same information, but Wikipedia's robots.txt disallows /w/,
    so we use the siteinfo file published with every dump.
    """
    url = f"https://dumps.wikimedia.org/{code}wiki/latest/{code}wiki-latest-siteinfo-namespaces.json.gz"
    r = fetch(url)
    gzipped = r.content[:2] == bytes([0x1F, 0x8B])    # served gzipped, or already decoded
    q = json.loads(gzip.decompress(r.content) if gzipped else r.content)["query"]
    names = set()
    for ns in q["namespaces"].values():
        if ns["id"] != 0:                         # 0 is the article namespace
            names.update(n for n in (ns.get("name", ns.get("*")), ns.get("canonical")) if n)
    names.update(a.get("alias", a.get("*")) for a in q["namespacealiases"])
    return q["general"]["mainpage"], names


def refresh_editions(codes=None):
    """Read each edition's main page and namespace names; save editions.json."""
    codes = codes or list(EDITIONS)
    out = dict(ALL_EDITIONS)                  # keep the editions we do not refresh
    for code in codes:
        main_page, names = siteinfo(code)
        for other in ALSO_FILTER.get(code, []):
            names |= siteinfo(other)[1]
        out[code] = {
            "language": ALL_EDITIONS.get(code, {}).get("language", code),
            "main_page": main_page,
            "namespaces": sorted(n.replace(" ", "_") for n in names),
        }
    EDITIONS_FILE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--start", help="first hour, UTC, as YYYY-MM-DDTHH")
    p.add_argument("--hours", type=int, default=3)
    p.add_argument("--until", help="with --start: download every hour up to this one (excluded), "
                                   "coarse first; 'now' for the latest published hour")
    p.add_argument("--refresh-editions", action="store_true")
    a = p.parse_args()
    if a.refresh_editions:
        print(json.dumps(refresh_editions(), ensure_ascii=False, indent=1))
    if a.start and a.until:
        end = (datetime.now(timezone.utc).replace(tzinfo=None, minute=0, second=0, microsecond=0)
               if a.until == "now" else datetime.strptime(a.until, "%Y-%m-%dT%H"))
        download_range(datetime.strptime(a.start, "%Y-%m-%dT%H"), end)
    elif a.start:
        download_hours(datetime.strptime(a.start, "%Y-%m-%dT%H"), a.hours)
