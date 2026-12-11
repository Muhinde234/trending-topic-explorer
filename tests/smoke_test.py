"""End-to-end check of Stage 2 on a small synthetic week whose right answers we know.

    python -m tests.smoke_test

It writes 7 days x 24 hourly files in the real format to a temporary folder, runs every
Spark step on them, and checks:
- special pages, other namespaces and main pages are removed;
- "A%20B", "A_B" and "A B" are counted as one article, and "C++" keeps its '+';
- a planted story that jumps on day 5 is the #1 trending article on day 5;
- a planted one-hour spike (a bot) is not in the top 20;
- the hour-of-day shares add up to 1.
The data are made up: they test the code, not Wikipedia.
"""
import gzip
import os
import random
import shutil
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

WORK = Path(tempfile.mkdtemp(prefix="wiki-smoke-"))
os.environ["WIKI_DATA"] = str(WORK / "data")
os.environ["PAGEVIEWS_DIR"] = str(WORK / "data" / "bronze" / "pageviews")
os.environ["WIKI_REPORTS"] = str(WORK / "reports")
os.environ["WIKI_EDITIONS"] = "sw,ha"
os.environ["SPARK_SHUFFLE"] = "4"
os.environ["MIN_VIEWS"] = "30"

from src import config as C  # noqa: E402  (after the environment is set)

START = datetime(2026, 1, 1)
STORY_DAY = 4                   # day index 4 = 2026-01-05


def make_week():
    rnd = random.Random(42)
    C.PAGEVIEWS_DIR.mkdir(parents=True)
    for h in range(7 * 24):
        when = START + timedelta(hours=h)
        day, hour = divmod(h, 24)
        rhythm = 1 + (hour in range(15, 21))            # busier in the evening
        lines = []
        for ed in ("sw", "ha"):
            for m in ("", ".m"):
                code = ed + m
                lines += [f"{code} Article_{i} {rnd.randint(1, 4) * rhythm} 0" for i in range(50)]
                lines.append(f"{code} {C.EDITIONS[ed]['main_page'].replace(' ', '_')} 500 0")
                lines.append(f"{code} Special:Search 300 0")
                lines.append(f"{code} File:Logo.png 200 0")
                local = {"sw": ["Maalum:Search", "Picha:Logo.png", "Majadiliano:Article_1"],
                         "ha": ["Musamman:Search", "Fayil:Logo.png", "Tattaunawa:Article_1"]}
                lines += [f"{code} {t} 200 0" for t in local[ed]]
        # the same article written three ways, and a title with '+'
        lines.append(f"sw Dar%20es%20Salaam {2 * rhythm} 0")
        lines.append(f"sw.m Dar_es_Salaam {2 * rhythm} 0")
        lines.append(f"sw.m Dar%20es_Salaam {1 * rhythm} 0")
        lines.append(f"sw C++ {rhythm} 0")
        # a story: quiet, then many readers from day 4 on
        if day >= STORY_DAY:
            lines.append(f"sw.m Uchaguzi_mkuu {40 * rhythm} 0")
        else:
            lines.append("sw.m Uchaguzi_mkuu 1 0")
        # a bot: 5000 views in one single hour of day 4
        if day == STORY_DAY and hour == 3:
            lines.append("sw Spike_page 5000 0")
        lines.append("en Main_Page 99999 0")        # another wiki: must be ignored
        lines.append("sw.b Kitabu 50 0")            # Swahili Wikibooks: must be ignored
        path = C.PAGEVIEWS_DIR / f"pageviews-{when:%Y%m%d-%H}0000.gz"
        with gzip.open(path, "wt", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


def main():
    make_week()
    from pyspark.sql import functions as F
    from src import process
    from src.spark_session import get_spark
    spark = get_spark("smoke-test", memory="2g")
    for step in process.STEPS.values():
        step(spark)

    hourly = spark.read.parquet(str(C.HOURLY))
    titles = {r.title for r in hourly.select("title").distinct().collect()}
    assert not any(":" in t for t in titles), "namespaced pages left"
    assert "Mwanzo" not in titles and "Babban_shafi" not in titles, "main page left"
    assert "Dar_es_Salaam" in titles and "Dar%20es%20Salaam" not in titles, "decoding"
    assert "C++" in titles, "'+' was decoded to a space"
    assert set(r.edition for r in hourly.select("edition").distinct().collect()) == {"sw", "ha"}
    dar = hourly.where("title = 'Dar_es_Salaam'").agg(F.sum("views")).first()[0]
    assert dar == sum(5 * (1 + (h % 24 in range(15, 21))) for h in range(168)), dar

    top = spark.read.parquet(str(C.TOP20))
    day = (START + timedelta(days=STORY_DAY)).date()
    first = top.where((F.col("edition") == "sw") & (F.col("date") == day) & (F.col("rank") == 1)).first()
    assert first.title == "Uchaguzi_mkuu", first
    assert top.where("title = 'Spike_page'").count() == 0, "bot spike in the top 20"
    assert top.select("date").distinct().count() == 7 - C.BASELINE_DAYS

    shares = spark.read.parquet(str(C.HOUR_SHARE)).groupBy("edition", "platform").agg(F.sum("share").alias("s"))
    assert all(abs(r.s - 1) < 1e-9 for r in shares.collect())

    from src.explorer import Explorer
    ex = Explorer(spark)
    print(ex.trending("sw", str(day), k=3).to_string())
    rel = ex.related("sw", "Uchaguzi_mkuu", k=3, min_views=10)
    print(rel.to_string())
    spark.stop()
    print("smoke test passed")


if __name__ == "__main__":
    try:
        main()
    finally:
        shutil.rmtree(WORK, ignore_errors=True)
        sys.stdout.flush()
