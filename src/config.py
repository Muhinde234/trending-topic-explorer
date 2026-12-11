"""Settings shared by every stage. Change paths with environment variables, not in code."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("WIKI_DATA", ROOT / "data"))

# Bronze: files exactly as they came. The instructor's 168 shared files can live anywhere:
# point PAGEVIEWS_DIR at that folder.
PAGEVIEWS_DIR = Path(os.environ.get("PAGEVIEWS_DIR", DATA / "bronze" / "pageviews"))
BRONZE_ARTICLES = DATA / "bronze"            # starter save_raw() adds source=wikipedia/...

# Silver and gold: what Spark writes.
SILVER = DATA / "silver"
GOLD = DATA / "gold"
HOURLY = SILVER / "hourly_views"             # partitioned by date and edition
DAILY = SILVER / "daily_views"
TRENDING = GOLD / "trending_scores"
TOP20 = GOLD / "top20_trending"
TOP_HOURLY = GOLD / "top_hourly"             # hourly series of the best trending articles
TOP_DAILY = GOLD / "top_daily"               # and their daily views, baseline and score
HOUR_SHARE = GOLD / "hour_of_day_share"
ARTICLES = SILVER / "articles"               # scraped lead, categories, language links, topic

REPORTS = Path(os.environ.get("WIKI_REPORTS", ROOT / "reports"))
FIGURES = REPORTS / "figures"
TABLES = REPORTS / "tables"
METRICS = REPORTS / "metrics"                # timings, sizes, query plans

# Say who we are. Set WIKI_CONTACT to a real group email before scraping.
CONTACT = os.environ.get("WIKI_CONTACT", "your.name@aims.ac.rw")
USER_AGENT = f"AIMS-BDA-2026-A2-group3/1.0 (contact: {CONTACT})"

# Editions: main page name and namespace prefixes, read once from each edition's API
# (src/collect.py refresh_editions). Keys are the codes used in the page-view files.
EDITIONS_FILE = Path(__file__).with_name("editions.json")
ALL_EDITIONS = json.loads(EDITIONS_FILE.read_text(encoding="utf-8"))
# The editions we study. editions.json also knows rw, ha, yo, am, so, zu, ig, ln, rn: add
# them here (WIKI_EDITIONS=en,sw,fr,rw,...) to study them too.
EDITIONS = {e: ALL_EDITIONS[e]
            for e in os.environ.get("WIKI_EDITIONS", "en,sw,fr").split(",")}

# Trending rules (see Stage 2 in the README for why these values).
MIN_VIEWS = int(os.environ.get("MIN_VIEWS", 30))        # today's views needed to be considered
BASELINE_DAYS = 3                                       # days before today in the baseline
FLOOR_PER_MILLION = 1       # baseline never below 1 view per million of the edition's day
MAX_PEAK_SHARE = 0.6        # more than 60% of a day's views in one hour looks like a bot
TOP_N = 20
