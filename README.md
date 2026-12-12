# What Africa reads on Wikipedia

Assignment 2, project 3, group 10 (Big Data Analysis with Python): Pole MULEYA, UFITINEMA
Fidelia, RANDRIAMAMONJY Tokiniaina, ISHIMWE Yvette, IGIRIMPUHWE Dositha. Who did what:
[CONTRIBUTIONS.md](CONTRIBUTIONS.md).

We read five days of hourly Wikipedia page views (Sunday 6 to Thursday 10 December 2026) for
**English `en`, Swahili `sw` and French `fr`**, desktop and mobile, find what trends each day
with Spark, scrape those articles, label their topics, answer three questions and build a
trending-topics explorer (a Streamlit app).

**Scope.** The brief asks for at least 6 African-language editions. For time we chose Swahili,
the largest African-language Wikipedia, and the two languages most read across Africa, English
and French. The code handles the others unchanged (`WIKI_EDITIONS=en,sw,fr,rw,ha,yo,am,so,zu,ig,ln,rn`).
We downloaded the hourly files ourselves (117 files, 6.0 GB) instead of using a shared week.
Trending lists exist for **9 and 10 December** (each day needs the 3 days before it).

## Main findings

- **Q1, topics.** English trending was **59% entertainment**, mostly the death of UK
  broadcaster Eamonn Holmes (361,518 views on 10 December, 631 times his usual level).
  Swahili was **37% education** (Tanzania's secondary exam results) and 20% politics around
  independence day, 9 December. French was mixed: entertainment 26%, people 19%, politics 17%.
- **Q2, events across editions.** Only **2 subjects** were in the top 20 of two editions at
  once (Neuralese and Jeremy Leven, English and French, 9 December). Nothing Swahili readers
  followed trended in English or French: each edition follows its own, mostly local, news.
- **Q3, time of day.** Swahili peaks at 18:00 UTC, **21:00 in East Africa**; French at
  21:00 UTC, **22:00 in France**, with a deep night dip (busiest hour 6.9 times the quietest),
  so one region dominates; English is almost flat (1.7 times) because it is read worldwide.

Tables: `reports/tables/`. Figures: `reports/figures/`. Spark UI: `reports/figures/spark_ui/`.

## How to run

Python 3.10 or newer, Java 17 or 21 (for Spark), about **15 GB of free disk** (6 GB of raw
files, 3.5 GB of Parquet, temporary Spark files). On Windows, Spark also needs `winutils.exe`
and `hadoop.dll`: see [Spark on Windows](#spark-on-windows).

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows   (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
```

Then, from the repository folder (PowerShell shown; `export` instead of `$env:` on Linux/macOS):

```powershell
# 0. check everything works on a small made-up week with known answers (2 min, no network)
python -m tests.smoke_test

# 1. collect: 6-10 December, one file at a time; files already on disk are skipped
python -m src.collect --start 2026-12-06T00 --until 2026-12-11T00

# 2. Spark: hourly Parquet, daily totals, trending scores, top 20, top-article series,
#    hour-of-day shares (about 25 min on a 12-core laptop)
python -m src.process

# 3. scrape 200 trending articles politely (about 10 min); a real contact email is required
$env:WIKI_CONTACT = "your.group.email@example.org"
python -m src.scrape --n 200

# 4. the three questions: figures in reports/figures, tables in reports/tables
python -m src.analysis

# 5. the explorer
streamlit run app/dashboard.py
```

On a laptop with little free disk, run the Spark steps one at a time so each step's
temporary files are deleted before the next: `python -m src.process --steps ingest`, then
`daily`, `trending`, `top_hourly`, `hours`.

The notebooks in `notebooks/` (one per stage) run the same code step by step and show the
outputs. The explorer functions can also be used directly:

```python
from src.explorer import Explorer
ex = Explorer()
ex.trending("en", "2026-12-10", k=10)     # top articles with topic, lead and views
ex.related("en", "Eamonn_Holmes")         # articles whose hourly views rise and fall with it
```

Settings (environment variables, all optional): `WIKI_EDITIONS` (default `en,sw,fr`),
`WIKI_CONTACT` (email in our User-Agent), `PAGEVIEWS_DIR` (where the hourly files are),
`WIKI_DATA` (data folder), `SPARK_MEMORY` (default `6g`), `SPARK_SHUFFLE` (shuffle
partitions), `MIN_VIEWS` (default 30 per full day), `BDA_LABS` (the course `labs` folder, to
use `bda.spark()`).

## The explorer (Streamlit)

`streamlit run app/dashboard.py`, then open <http://localhost:8501>. Seven pages:

- **Today**: each edition's number one with its week of daily views, numbers 2 to 5, and the
  stories shared across languages.
- **Edition explorer**: `trending(edition, date, k)` for English, Swahili or French on 9 or
  10 December: the top 3, the full list with a week sparkline per article, and one article in
  detail (lead, categories, each day against its usual level, hour by hour).
- **Read together**: `related(article)`, computed in Spark on demand. The first click per
  edition reads that edition's hourly data (about 1.5 min for Swahili, 3 min for English);
  later clicks take about 10 s.
- **Topics** (Q1), **Across editions** (Q2), **Reading hours** (Q3).
- **About the data**: files, sizes, hours downloaded, Spark timings, method.

Pages read small gold tables with pandas, so they open in about a second even though the
hourly data are 3.5 GB.

**Online copy.** The data never go into git, so the deployed app (Streamlit Community Cloud)
reads a 300 KB snapshot of the results in `app/snapshot/`. After every pipeline run:
`python -m src.snapshot`, then commit `app/snapshot/`. Everything works online except
Read together, which needs the full hourly data  and runs locally.

## Method in short

**Cleaning.** We keep exactly the codes `xx` and `xx.m` of our editions (not `sw.b`,
Wikibooks). Titles are percent-decoded (a literal `+` is protected first) and spaces become
underscores; views of titles that become the same are added up. We remove every title whose
prefix before `:` is a namespace of that edition, in English or the local language
(`Special:`, `Maalum:`, `Spécial:` ...), and each edition's main page (`Main_Page`, `Mwanzo`,
`Wikipédia:Accueil_principal`). The names come from the siteinfo file published with each dump,
not from the MediaWiki API, because Wikipedia's robots.txt disallows `/w/`.

**Trending score.** Desktop and mobile are added. For each article and day:
`score = views that day / max(floor, mean views of the 3 days before)`. The window is over day
numbers (`rangeBetween(-3, -1)`), so a day without views counts as 0. The **floor is 1 view per
million of the edition's views that day** (about 140 for English, 11 for French, 1 for
Swahili): without it English was topped by pages going from 0 to 3,000 views. Daily totals use
only the hours of the day present on every day (21 here), so days stay comparable; an article
needs 30 views per full day (26 for 21 hours).

**Bots.** If more than 60% of an article's views in a day fall in one hour, it is a suspected
bot and kept out of the top 20 (4,141 candidates dropped).

**Topics.** Keyword lists per language matched against the article's categories (the lead only
if the categories match nothing); "people" votes count half, so a footballer is sport.

**Related articles.** Every edition is busier in the evening, so raw hourly series all
correlate. We correlate each article's share of its edition's views in that hour (log scale).
Pearson's r is computed from sums (Σx, Σx², Σxy), so hours without views never need filling
in; series are built per edition for articles with at least 2,000 (English), 500 (French) or
100 (Swahili) views.

**Scale.** 117 files, 6.0 GB gzip → 3.5 GB Parquet, 259.5 million article-hours; ingest
16 min. The first full run crashed (13 GB of shuffle spill filled the disk) because it shuffled
every row twice; repartitioning by (date, edition, hour) before the sum made it one shuffle.
Parquet files are written one per hour and sorted by title; small tables with the hourly and
daily series of the ~300 best trending articles (93 KB and 30 KB) let the dashboard avoid
scanning gigabytes. Measurements: `reports/metrics/metrics.jsonl`, query plans in
`reports/metrics/plans/`, Spark UI in `reports/figures/spark_ui/`.

## Checks

- **Smoke test** (`tests/smoke_test.py`): a made-up week with known answers (non-articles
  removed, encodings merged, a planted story first, a planted bot spike excluded): passes.
- **Spark's top 20 recomputed in pandas**: 120 of 120 titles, same ranks.
- **One raw file counted without Spark** (9 December, 18:00 UTC): English 7,998,520 views,
  French 719,428, Swahili 1,776, the same as Spark (difference 0).
- **`related()` vs pandas**: r = 0.984 in both (Eamonn Holmes and Ruth Langsford).
- **Topic labels by hand**: 30 labels, 23 correct, 4 debatable, 3 wrong; Swahili 10 of 10
  (`reports/tables/topic_hand_check.md`).

## What each file does

| File | Stage | What it does |
|---|---|---|
| `src/config.py` | all | paths, editions, User-Agent, trending thresholds |
| `src/editions.json` | 1, 2 | main page and namespace names of 12 editions, from the dumps siteinfo files |
| `src/polite.py` | 1, 3 | the course starter code: polite fetcher, `save_raw`, `lead_and_categories` |
| `src/collect.py` | 1 | download hourly files (resumes broken downloads, checks gzip); refresh `editions.json` |
| `src/spark_session.py` | 2, 5 | a SparkSession (the course `bda.spark()` if available) |
| `src/process.py` | 2 | hourly Parquet, daily totals, trending scores, top 20, top-article series, hour shares |
| `src/metrics.py` | 2 | timings, sizes and query plans, saved to `reports/metrics/` |
| `src/scrape.py` | 3 | choose 200 articles, fetch them, extract lead, categories, language links, Wikidata id |
| `src/topics.py` | 3 | keyword lists per language and the topic labeller |
| `src/analysis.py` | 4 | figures and tables for the three questions |
| `src/explorer.py` | 5 | `trending()` and `related()` |
| `src/snapshot.py` | 5 | copy the small result tables into `app/snapshot/` for the online app |
| `app/` | 5 | the Streamlit explorer: `dashboard.py` (navigation), `data.py`, `ui.py`, `views/` (one module per page) |
| `notebooks/01…05` | all | one notebook per stage, run top to bottom |
| `tests/smoke_test.py` | all | end-to-end check on a made-up week with known answers |
| `reports/` | 2, 4 | figures, tables, metrics, query plans, Spark UI screenshots |
| `data/README.md` | 1 | how to get the data (the data itself is not in the repository) |

## Spark on Windows

Spark 4 does not start on Windows without `winutils.exe`, and cannot read or write files
without `hadoop.dll`. Apache does not publish them; we use the community build for Hadoop
3.3.6 from github.com/cdarlint/winutils (PySpark 4.3 bundles Hadoop 3.5; the 3.3.6 build
works with it, tested with `python -m tests.smoke_test`).

```powershell
New-Item -ItemType Directory -Force C:\hadoop\bin
$base = "https://raw.githubusercontent.com/cdarlint/winutils/master/hadoop-3.3.6/bin"
Invoke-WebRequest "$base/winutils.exe" -OutFile C:\hadoop\bin\winutils.exe
Invoke-WebRequest "$base/hadoop.dll" -OutFile C:\hadoop\bin\hadoop.dll
[Environment]::SetEnvironmentVariable("HADOOP_HOME", "C:\hadoop", "User")
```

`src/spark_session.py` adds `%HADOOP_HOME%\bin` to the PATH itself (default `C:\hadoop`) and
keeps Spark's temporary files in `spark-tmp/` inside the project. Linux and macOS need none
of this.

## Use of AI assistants

We used an AI assistant (Claude) to help write and debug code, to explain Spark and Windows
errors, to review results and to draft documentation. The design choices, the checks and the
interpretation of the results were discussed and reviewed by the group, and each of us can
explain the part they led (see [CONTRIBUTIONS.md](CONTRIBUTIONS.md)).

## Credits

Page views: Wikimedia Foundation, CC0. Article text: Wikipedia contributors, CC BY-SA 4.0.
Collected with a User-Agent naming the group, robots.txt respected, one request at a time.
