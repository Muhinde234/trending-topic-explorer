# CLAUDE.md: context for Claude Code

AIMS Big Data Analytics, Assignment 2, **Project 3: What Africa reads on Wikipedia**
(trending-topics explorer). Group project, presented in class; marked on correct results
(35%), thinking about scale (25%), clean re-runnable code (20%), communication (20%).
Everyone in the group must be able to explain every line.

## Scope we chose (tell the reader this in the report)

- **Editions: English `en`, Swahili `sw`, French `fr`**, desktop and mobile (`sw`, `sw.m`).
  The brief asks for 6 African-language editions; we cut to these three for time. The code
  supports the others: `WIKI_EDITIONS=en,sw,fr,rw,ha,yo,am,so,zu,ig,ln,rn` (metadata for all is
  in `src/editions.json`). Say this openly in the report's limits section.
- **Data: Sunday 6 to Thursday 10 December 2026**, hourly files downloaded by us from
  dumps.wikimedia.org (no shared files from the instructor). About 6 GB; the limit we set
  is 10 GB. Trending days: **9 and 10 December** (each needs the 3 days before it).
- No optional extras (more weeks, etc.).

## Pipeline (run from the repository root)

```powershell
python -m tests.smoke_test                                  # 2 min, made-up data, must pass
python -m src.collect --start 2026-12-06T00 --until 2026-12-11T00   # skips files on disk
python -m src.process                                       # Spark: stage 2
$env:WIKI_CONTACT = "group email"; python -m src.scrape --n 200   # stage 3, ~5 min
python -m src.analysis                                      # stage 4: reports/figures, tables
streamlit run app/dashboard.py                              # stage 5: the product
```

| Stage | Code | Output |
|---|---|---|
| 1 Collect | `src/collect.py` (polite downloader, resumes broken downloads, checks gzip) | `data/bronze/pageviews/*.gz` |
| 2 Spark | `src/process.py` steps `ingest, daily, trending, hours` | `data/silver/hourly_views` (by date, edition), `data/silver/daily_views`, `data/gold/{trending_scores,top20_trending,hour_of_day_share}` |
| 3 Scrape | `src/scrape.py`, `src/topics.py`, starter code in `src/polite.py` | `data/bronze/source=wikipedia/...json.gz`, `data/silver/articles/articles.parquet` |
| 4 Questions | `src/analysis.py` | `reports/figures/*.png`, `reports/tables/*.csv/.md` |
| 5 Product | `src/explorer.py` (`trending()`, `related()`), `app/` (Streamlit) | dashboard |
| Evidence | `src/metrics.py` | `reports/metrics/metrics.jsonl`, `reports/metrics/plans/*.txt`, `spark-events/` |

Notebooks `notebooks/01..05` call the same `src/` code and must be run top to bottom with
outputs visible before hand-in.

## Decisions already made (do not undo without a reason)

- Trending score = views today / max(1, mean of the 3 days before); window `rangeBetween(-3,-1)`
  over day numbers, so missing days count as 0. First 3 days get no score.
- Daily totals use only hours of the day present on every day (`common_hours`), so a partial
  day is not compared with full days. `MIN_VIEWS` (30 per full day) scales with those hours.
- Bot filter: > 60% of a day's views in one hour = suspected bot, kept out of the top 20.
- Cleaning: exact codes `xx`/`xx.m` only; titles percent-decoded (`+` protected); every
  namespace name of the edition removed (names from the dumps siteinfo file, **not the API**:
  robots.txt disallows `/w/`); main page removed; Armenian namespaces also removed on `am`.
- `related()` correlates log1p(article views / edition views that hour), from sums
  (Σx, Σx², Σxy) so missing hours need no filling; only articles with ≥ 100 views in the data.
- Parquet files are sorted by title inside each file, so one-article lookups skip row groups.
- English is ~1,700× Swahili (2.1 M vs 1.2 k rows per hour). One hour of en+fr+sw: 2.4 M rows,
  39 MB Parquet, 81 s on this 12-core laptop.

## Rules we must follow (marked)

User-Agent with a real contact (`WIKI_CONTACT`, never hard-code it); robots.txt checked
(`polite.allowed`); one request at a time with ≥ 1 s pause; collect once, keep raw files in
bronze; no personal data; free sources only; credit Wikimedia (CC0) and Wikipedia
(CC BY-SA 4.0); no secrets in the repo. Data is never committed (`.gitignore`).

## Windows specifics (this laptop)

- Spark needs `C:\hadoop\bin\winutils.exe` and `hadoop.dll` (installed; `HADOOP_HOME` set for
  the user). `src/spark_session.py` adds them to PATH and fails with a clear message if missing.
- Python 3.14, PySpark 4.3.0, Java 21. Use `PYTHONIOENCODING=utf-8` in Git Bash when printing
  non-Latin titles.
- The repository is not yet a git repo: `git init`, then push to a private GitHub repo shared
  with the instructor.

## Still to do (as of 11 Dec 2026)

1. Run the full pipeline on 6-10 December (after the download finishes) and check results by
   hand: a sample of 10 topic labels per edition, one count done two ways (notebook 02).
2. Run notebooks 01 to 05 with outputs; take Spark UI screenshots (Jobs, SQL) during
   `python -m src.process` for the report.
3. Fill in README "Main findings" and "Use of AI assistants", CONTRIBUTIONS.md (who did what).
4. Report (4 to 6 pages, `report.pdf`) and the presentation.
