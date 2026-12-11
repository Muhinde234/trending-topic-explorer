"""Stage 3: fetch the top trending articles from their own edition and extract what we need.

    python -m src.scrape --n 200         # choose, fetch (skips pages already saved), parse
    python -m src.scrape --parse-only    # re-parse the saved pages, no network

Raw HTML is kept in data/bronze/source=wikipedia/ (one .json.gz per page), so parsing can be
changed and re-run without fetching again.
"""
import argparse
import gzip
import hashlib
import json
import re
from urllib.parse import quote, unquote, urlparse

import pandas as pd
from bs4 import BeautifulSoup

from src import config as C
from src.polite import fetch, lead_and_categories, save_raw
from src.topics import label

RAW = C.BRONZE_ARTICLES / "source=wikipedia"


def page_name(edition, title):
    """File name for one saved page: readable and safe on every file system."""
    h = hashlib.md5(f"{edition}:{title}".encode()).hexdigest()[:10]
    safe = re.sub(r"[^\w\-]+", "_", title)[:60]
    return f"{edition}__{safe}__{h}"


def article_url(edition, title):
    return f"https://{edition}.wikipedia.org/wiki/{quote(title, safe='')}"


def choose(n=200):
    """About n articles spread over editions: per edition, the best-ranked trending titles.

    The top 20 lists hold at most 3 editions x 2 days x 20 = 120 titles, fewer once a title
    trends on both days, so we rank further down the same scores (same bot filter and
    minimum views as the top 20) until there are n.
    """
    top = ranked_candidates(depth=60)
    best = (top.groupby(["edition", "title"], observed=True)
               .agg(best_rank=("rank", "min"), views=("views", "max"), days=("date", "nunique"))
               .reset_index()
               .sort_values(["best_rank", "views"], ascending=[True, False]))
    best["order"] = best.groupby("edition", observed=True).cumcount()
    # take round by round (every edition's #1, then every #2 ...) so small editions get a share
    return best.sort_values(["order", "best_rank", "views"], ascending=[True, True, False]).head(n)


def min_views_used():
    """The minimum views the last Spark run used for the top 20 (from its metrics)."""
    path = C.METRICS / "metrics.jsonl"
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    used = [r["min_views"] for r in rows if r.get("step") == "minimum views"]
    return used[-1] if used else C.MIN_VIEWS


def ranked_candidates(depth):
    """The `depth` best trending articles per edition and day, ranked like the top 20."""
    cols = ["edition", "date", "title", "views", "score"]
    df = pd.read_parquet(C.TRENDING, columns=cols, filters=[
        ("suspected_bot", "=", False), ("views", ">=", min_views_used())])
    df = df[df["edition"].astype(str).isin(list(C.EDITIONS))]
    df = df.sort_values(["score", "views"], ascending=False)
    df["rank"] = df.groupby(["edition", "date"], observed=True).cumcount() + 1
    return df[df["rank"] <= depth]


def saved_pages():
    """{name: path} of the pages already in bronze, from any collection day."""
    return {p.name[:-len(".json.gz")]: p for p in RAW.glob("ingest_date=*/*.json.gz")}


def fetch_all(chosen):
    have = saved_pages()
    for i, (ed, title) in enumerate(zip(chosen["edition"], chosen["title"]), 1):
        name = page_name(ed, title)
        if name in have:
            continue
        url = article_url(ed, title)
        try:
            r = fetch(url)
            payload = {"edition": ed, "title": title, "url": url, "status": r.status_code,
                       "html": r.text}
        except Exception as e:                 # keep the failure too, so we do not retry it blindly
            payload = {"edition": ed, "title": title, "url": url, "status": None, "error": str(e)}
        save_raw("wikipedia", name, payload)
        print(f"{i:4d}/{len(chosen)} {ed} {title} {payload.get('status') or payload['error'][:60]}")


def language_links(soup):
    """{language code: title} from the page's language menu (links with hreflang)."""
    links = soup.select("li.interlanguage-link a[hreflang]") or soup.select("a[hreflang]")
    out = {}
    for a in links:
        href = a.get("href", "")
        if "/wiki/" in href:
            out[a["hreflang"]] = unquote(urlparse(href).path.split("/wiki/", 1)[1])
    return out


def wikidata_id(soup):
    a = soup.select_one("#t-wikibase a[href]")
    m = re.search(r"(Q\d+)", a["href"]) if a else None
    return m.group(1) if m else None


def canonical_title(soup):
    link = soup.select_one('link[rel="canonical"]')
    if link and "/wiki/" in link.get("href", ""):
        return unquote(link["href"].split("/wiki/", 1)[1])
    return None


def parse(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        rec = json.load(f)
    p = rec["payload"]
    row = {"edition": p["edition"], "title": p["title"], "url": p["url"], "status": p["status"],
           "collected_at": rec["collected_at"]}
    if "html" not in p:
        return {**row, "error": p.get("error")}
    lead, categories = lead_and_categories(p["html"])
    soup = BeautifulSoup(p["html"], "html.parser")
    langs = language_links(soup)
    return {**row, "error": None, "canonical_title": canonical_title(soup), "lead": lead,
            "categories": categories, "qid": wikidata_id(soup), "n_languages": len(langs),
            "en_title": langs.get("en"), "language_links": json.dumps(langs, ensure_ascii=False)}


def parse_all():
    rows = [parse(p) for p in sorted(saved_pages().values())]
    df = pd.DataFrame(rows)
    ok = df["error"].isna()
    labels = [label(ed, cats or [], lead or "") if good else (None, None)
              for ed, cats, lead, good in zip(df["edition"], df.get("categories"), df.get("lead"), ok)]
    df["topic"] = [t for t, _ in labels]
    df["topic_source"] = [s for _, s in labels]
    df["categories"] = df["categories"].apply(lambda c: list(c) if isinstance(c, list) else [])
    C.ARTICLES.mkdir(parents=True, exist_ok=True)
    df.to_parquet(C.ARTICLES / "articles.parquet", index=False)
    print(f"{ok.sum()} pages parsed, {(~ok).sum()} failed; topics:")
    print(df.loc[ok, "topic"].value_counts().to_string())
    return df


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--n", type=int, default=200)
    p.add_argument("--parse-only", action="store_true")
    a = p.parse_args()
    if not a.parse_only:
        fetch_all(choose(a.n))
    parse_all()
