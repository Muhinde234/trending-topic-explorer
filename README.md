# What Africa reads on Wikipedia

Assignment 2, project 3, group 3. We read five days of hourly page views (6 to 10 December
2026) for English `en`, Swahili `sw` and French `fr` Wikipedia, desktop and mobile, find what
trends each day, scrape those articles, label their topics and build a trending-topics
explorer (a Streamlit app).

**Scope.** The brief asks for at least 6 African-language editions; for time we chose
Swahili plus the two languages most read across Africa, English and French. The code handles
the others unchanged: `WIKI_EDITIONS=en,sw,fr,rw,ha,yo,am,so,zu,ig,ln,rn`. We downloaded the
hourly files ourselves (about 6 GB) instead of using a shared week.

## Main findings

_To fill in after the full run on the shared week (see `reports/tables/`)._

- Q1 (topics):
- Q2 (events across editions):
- Q3 (time of day):

## How to run

Python 3.10 or newer, Java 17 or 21 (for Spark).

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows   (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
```

On Windows, Spark also needs `winutils.exe` and `hadoop.dll` to write files: see
[Spark on Windows](#spark-on-windows) below.

Then, from the repository folder:

```bash
# 0. check that everything works, on a small made-up week (about 2 minutes, no network)
python -m tests.smoke_test

# 1. collect: 6-10 December, one file at a time (files on disk are skipped)
python -m src.collect --start 2026-12-06T00 --until 2026-12-11T00

# 2. Spark: hourly Parquet, daily totals, trending scores, top 20, hour-of-day shares
python -m src.process

# 3. scrape about 200 trending articles (about 5 minutes at 1 request per second)
set WIKI_CONTACT=your.group.email@aims.ac.rw      # PowerShell: $env:WIKI_CONTACT="..."
python -m src.scrape --n 200

# 4. the three questions: figures in reports/figures, tables in reports/tables
python -m src.analysis
```

The notebooks in `notebooks/` run the same code step by step and show the outputs; run them in
order. Stage 5, the explorer, is used from `notebooks/05_explorer.ipynb`:

```python
from src.explorer import Explorer
ex = Explorer()
ex.trending("sw", "2026-12-05", k=10)     # top articles with topic, lead and views
ex.related("sw", "Simba_S.C.")            # articles whose hourly views move with it
```

### The deployed dashboard

The data never goes in git, so the online copy (Streamlit Community Cloud) reads a small
snapshot of the results in `app/snapshot/` (about 300 KB: top 20 lists, the 200 scraped
articles, hour shares, hourly and daily series of the best trending articles). After every
pipeline run:

```bash
python -m src.snapshot
git add app/snapshot && git commit -m "Update dashboard snapshot" && git push
```

Everything works online except "Read together", which runs Spark over the full hourly data
and therefore only runs locally.

### The dashboard

```bash
streamlit run app/dashboard.py
```

It opens at <http://localhost:8501>. Pick an edition and a day in the sidebar. The tabs:

- **Trending**: the top articles with topic, lead, score and a link, then one article's daily
  views against its usual level, and its hourly views.
- **Topics**: Q1, topic shares per edition and day by day.
- **Across editions**: Q2, subjects in the top 20 of several editions, and who noticed first.
- **Time of day**: Q3, hour-of-day curves in UTC or local time, by platform.
- **Related articles**: `related()`, run in Spark on demand (the first click starts Spark).

Everything except Related reads the small gold tables with pandas, so the app opens in
seconds even when the hourly data are large.

Settings (environment variables, all optional): `WIKI_EDITIONS` (default `en,sw,fr`), `PAGEVIEWS_DIR` (where the hourly files are),
`WIKI_DATA` (data folder), `WIKI_CONTACT` (email in our User-Agent), `SPARK_MEMORY` (default
`6g`), `MIN_VIEWS` (default 30), `BDA_LABS` (the course `labs` folder, to use `bda.spark()`).

## What each file does

| File | Stage | What it does |
|---|---|---|
| `src/config.py` | all | paths, editions, User-Agent, trending thresholds |
| `src/editions.json` | 1, 2 | main page and namespace names of each edition, from the MediaWiki API |
| `src/polite.py` | 1, 3 | the course starter code: polite fetcher, `save_raw`, `lead_and_categories` |
| `src/collect.py` | 1 | download hourly files; refresh `editions.json` |
| `src/spark_session.py` | 2, 5 | a SparkSession (the course `bda.spark()` if available) |
| `src/process.py` | 2 | raw files to hourly Parquet, daily totals, trending scores, top 20, hour shares |
| `src/metrics.py` | 2 | timings, sizes and query plans, saved to `reports/metrics/` |
| `src/scrape.py` | 3 | choose about 200 articles, fetch them, extract lead, categories, language links |
| `src/topics.py` | 3 | keyword lists per language and the topic labeller |
| `src/analysis.py` | 4 | figures and tables for the three questions |
| `src/explorer.py` | 5 | `trending()` and `related()` |
| `app/dashboard.py` | 5 | Streamlit dashboard over the gold tables and the explorer |
| `tests/smoke_test.py` | all | end-to-end check on a made-up week with known answers |

## Method in short

**Cleaning.** We keep exactly the codes `xx` and `xx.m` of our editions (not `sw.b`, Wikibooks).
Titles are percent-decoded (a literal `+` is protected first) and spaces become underscores,
then views of the same title are added up. We remove every title whose prefix before `:` is
a namespace of that edition, in English or in the local language (`Special:`, `Maalum:`,
`ልዩ:` ...), and each edition's main page (`Mwanzo`, `Intangiriro`, `ዋናው ገጽ` ...). The names
come from each edition's API, not from a hand-made list.

**Trending score.** Desktop and mobile are added. For each article and day:
`score = views today / max(1, mean views of the 3 days before)`. A day without views counts
as 0. The window is over dates (`rangeBetween(-3, -1)`), not rows, so missing days are
handled correctly. The first 3 days have no full baseline and get no score. An article needs
at least 30 views that day (`MIN_VIEWS`): on small editions, 3 to 12 views is not news.

**Bots.** If more than 60% of an article's views in a day fall in a single hour, we flag it
as a suspected bot and keep it out of the top 20.

**Related articles.** Every edition is busier in the evening, so the raw hourly series of
almost any two articles correlate. We correlate each article's share of its edition's views
in that hour (log scale) instead. Pearson's r is computed from sums (Σx, Σx², Σxy), so hours
without views never need to be filled in, and only the hours when the target article was read
are joined.

**Topics.** From category names with keyword lists per language (see `src/topics.py`); the
lead paragraph is used only when the categories give nothing.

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

`src/spark_session.py` adds `%HADOOP_HOME%\bin` to the PATH itself (default `C:\hadoop`).
Linux and macOS need none of this.

## Use of AI assistants

_Say here what you used AI assistants for (the brief asks for it), and be ready to explain
every line._

## Credits

Page views: Wikimedia Foundation, CC0. Article text: Wikipedia contributors, CC BY-SA 4.0.
