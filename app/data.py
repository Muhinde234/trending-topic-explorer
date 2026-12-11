"""Cached access to the pipeline outputs. Every page reads data through here.

Small gold tables are read with pandas; Spark is only started for related articles.
"""
import json
from urllib.parse import quote

import pandas as pd
import streamlit as st

from src import config as C
from src.analysis import COLORS, HOME, TOPIC_ORDER

NOT_SCRAPED = "(not scraped)"
# the columns of the gold top-20 table itself, before topics and leads are joined to it
TOP_COLUMNS = ["edition", "date", "rank", "title", "views", "baseline", "score", "mobile_views"]
TOPIC_COLORS = {**COLORS, NOT_SCRAPED: "#b8b8b8"}


def language(edition):
    return C.EDITIONS[edition]["language"]


def label(edition):
    return f"{language(edition)} ({edition})"


def region(edition):
    return HOME.get(edition, ("", 0))[0]


EDITION_COLORS = {"en": "#2563eb", "sw": "#0f766e", "fr": "#7c3aed", "rw": "#16a34a",
                  "ha": "#ea580c", "yo": "#db2777", "am": "#ca8a04", "so": "#0891b2",
                  "zu": "#9333ea", "ig": "#dc2626", "ln": "#4f46e5", "rn": "#65a30d"}


def edition_color(edition):
    return EDITION_COLORS.get(edition, "#64748b")


def nice_date(iso):
    """'2026-12-09' -> 'Wed 9 Dec'"""
    d = pd.Timestamp(iso)
    return f"{d:%a} {d.day} {d:%b}"


def wiki_url(edition, title):
    return f"https://{edition}.wikipedia.org/wiki/{quote(title, safe='')}"


def pretty(title):
    return title.replace("_", " ")


def ours(df):
    """Only the editions we study (WIKI_EDITIONS): older outputs may hold others."""
    return df[df["edition"].astype(str).isin(list(C.EDITIONS))]


def missing_note(edition):
    """Text for an edition with no rows yet."""
    return (f"{language(edition)} has not been processed yet. When the Spark job "
            "(python -m src.process) has finished, press Reload data in the sidebar.")


# tables ----------------------------------------------------------------------------------

@st.cache_data(ttl=600)
def top20():
    """Top 20 trending per edition per day, with topic and lead when scraped (None if none)."""
    if not C.TOP20.exists():
        return None
    top = ours(pd.read_parquet(C.TOP20))
    if top.empty:
        return None
    top["date"] = pd.to_datetime(top["date"]).dt.date.astype(str)
    arts = articles()
    cols = ["edition", "title", "topic", "lead", "en_title", "categories", "n_languages", "qid"]
    if arts is not None:
        top = top.merge(arts[cols], on=["edition", "title"], how="left")
    else:
        top = top.assign(**{c: None for c in cols[2:]})
    top["topic"] = top["topic"].fillna(NOT_SCRAPED)
    return top


@st.cache_data(ttl=600)
def articles():
    path = C.ARTICLES / "articles.parquet"
    if not path.exists():
        return None
    arts = pd.read_parquet(path)
    return ours(arts[arts["error"].isna()]).copy()


@st.cache_data(ttl=600)
def hour_shares():
    if not C.HOUR_SHARE.exists():
        return None
    shares = ours(pd.read_parquet(C.HOUR_SHARE))
    return shares if not shares.empty else None


@st.cache_data(ttl=600)
def coverage():
    """One row per day: which hours of the day are in the hourly Parquet.

    Read from the smallest edition only: every downloaded hour has Swahili views too, and
    reading the hour column of all 259 million rows (English) took over 20 seconds.
    """
    if not C.HOURLY.exists():
        return None
    sizes = {e: sum(f.stat().st_size for f in C.HOURLY.glob(f"date=*/edition={e}/*.parquet"))
             for e in C.EDITIONS}
    sizes = {e: s for e, s in sizes.items() if s > 0}
    if not sizes:
        return None
    smallest = min(sizes, key=sizes.get)
    dh = pd.read_parquet(C.HOURLY, columns=["date", "hour"],
                         filters=[("edition", "=", smallest)]).drop_duplicates()
    dh["date"] = dh["date"].astype(str)
    return (dh.groupby("date")["hour"]
            .agg(hours="count", hours_utc=lambda s: ", ".join(f"{h:02d}" for h in sorted(s)))
            .reset_index())


@st.cache_data(ttl=600)
def daily_series(edition, titles):
    """{title: [views per day]} over every day in the data, for sparklines."""
    titles = list(titles)
    if not titles or not C.DAILY.exists():
        return {}
    df = pd.read_parquet(C.DAILY, columns=["date", "title", "views"],
                         filters=[("edition", "=", edition), ("title", "in", titles)])
    days = coverage()["date"].tolist() if coverage() is not None else sorted(df["date"].astype(str).unique())
    df["date"] = pd.to_datetime(df["date"]).dt.date.astype(str)
    wide = df.pivot_table(index="title", columns="date", values="views", aggfunc="sum")
    wide = wide.reindex(columns=days).fillna(0)
    return {t: [int(v) for v in row] for t, row in wide.iterrows()}


@st.cache_data(ttl=600)
def article_days(edition, title):
    df = pd.read_parquet(C.TRENDING, columns=["date", "title", "views", "baseline", "score"],
                         filters=[("edition", "=", edition), ("title", "=", title)])
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date")


@st.cache_data(ttl=600)
def article_hours(edition, title):
    from src.explorer import article_hourly
    return article_hourly(edition, title).rename("views").reset_index()


@st.cache_data(ttl=600)
def metrics():
    """Latest value of each pipeline measurement (reports/metrics/metrics.jsonl)."""
    path = C.METRICS / "metrics.jsonl"
    if not path.exists():
        return {}
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    latest = {}
    for r in rows:
        latest[r["step"]] = r
    return latest


# Spark -----------------------------------------------------------------------------------

@st.cache_resource
def explorer():
    from src.explorer import Explorer
    return Explorer()


@st.cache_data(show_spinner=False)
def related(edition, title, k, min_views, same_edition):
    return explorer().related(edition, title, k=k, min_views=min_views, same_edition=same_edition)


__all__ = ["C", "TOPIC_ORDER", "TOPIC_COLORS", "NOT_SCRAPED"]
