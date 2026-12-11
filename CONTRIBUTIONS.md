# Contributions

Group: Pole MULEYA, UFITINEMA Fidelia, RANDRIAMAMONJY Tokiniaina, ISHIMWE Yvette,
IGIRIMPUHWE Dositha. Course: Big Data Analysis with Python, Assignment 2, Project 3
("What Africa reads on Wikipedia"). Each stage had one lead; everyone took part in the
decisions, the checks and the report, and any of us can explain any part.

| Person | Stage led | Code and outputs |
|---|---|---|
| **Pole MULEYA** | Stage 1: Collect | `src/collect.py` (polite downloader from the starter fetcher: robots.txt, User-Agent, one file at a time, resume of broken downloads, gzip check, coarse-first order), `src/editions.json` (main page and namespace names from the dumps siteinfo files), `data/README.md`, `notebooks/01_collect.ipynb`. Downloaded 6 to 10 December 2026 (117 hourly files, 6.0 GB). |
| **UFITINEMA Fidelia** | Stage 2: Process at scale with Spark | `src/process.py` (ingest to hourly Parquet partitioned by date and edition, daily totals, trending score with a window function and the edition-size floor, bot filter, top 20, hour-of-day shares, small top-article tables), `src/spark_session.py`, `src/metrics.py`, `notebooks/02_spark_processing.ipynb`, Spark UI screenshots (`reports/figures/spark_ui/`). Found and fixed the disk-full crash (two shuffles → one). |
| **RANDRIAMAMONJY Tokiniaina** | Stage 3: Scrape | `src/scrape.py` (200 articles, 67 en / 67 fr / 66 sw, robots.txt, one request per second, raw HTML saved first; lead and categories with the starter `lead_and_categories`, language links, Wikidata id), `src/topics.py` (keyword lists per language and the labeller), `notebooks/03_scrape_topics.ipynb`, hand check of 30 labels (`reports/tables/topic_hand_check.md`). |
| **ISHIMWE Yvette** | Stage 4: Answer the three questions | `src/analysis.py` (Q1 topics per edition, Q2 subjects trending in several editions through language links, Q3 hour of day and local time), figures in `reports/figures/`, tables in `reports/tables/`, `notebooks/04_three_questions.ipynb`, raw file vs Spark check (`reports/tables/check_raw_vs_spark.md`). |
| **IGIRIMPUHWE Dositha** | Stage 5: Build the trending-topics explorer | `src/explorer.py` (`trending(edition, date, k)` and `related(article)` in Spark, with its pandas check), the Streamlit dashboard in `app/` (7 pages: Today, Edition explorer, Read together, Topics, Across editions, Reading hours, About the data), the online snapshot (`src/snapshot.py`, `app/snapshot/`), `notebooks/05_explorer.ipynb`, `tests/smoke_test.py`. |

## Shared work

- Choice of editions (English, Swahili, French) and dates, and the decisions recorded in
  `README.md`: trending floor, bot rule, comparable hours.
- Checks: smoke test, top 20 recomputed in pandas (120 of 120), raw file vs Spark (difference
  0), `related()` vs pandas (r = 0.984), hand check of topic labels (23 of 30 correct).
- Report and presentation: written together; each lead wrote the section of their stage.

## Language help

The Swahili and French topic keywords were read by members of the group; the hand check of
labels is in `reports/tables/topic_hand_check.md`.

## AI assistants

We used an AI assistant (Claude) to help write and debug code, to explain Spark errors and to
draft parts of the documentation, as allowed by the assignment. Every part was reviewed by
the group; see `README.md`.
