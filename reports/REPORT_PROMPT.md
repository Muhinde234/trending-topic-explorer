# Prompt: help us write the project report

Copy everything below the line into the AI assistant.

---

You are helping our group write the **report (4 to 6 pages, PDF)** for a university group
project. Everything you need is below: the assignment, what we built, every result with exact
numbers, how we checked them, and the limits. **Use only these facts and numbers. Do not
invent results, numbers, quotes or sources.** Where you need something we have not given you
(group member names, screenshots), leave a clearly marked placeholder like `[NAMES]`.

## 1. The assignment

AIMS, Big Data Analytics, Assignment 2, **Project 3: "What Africa reads on Wikipedia"**:
what readers of African-language Wikipedias read, and what trends together. Deliverables: a
GitHub repository, notebooks, a 4 to 6 page report, CONTRIBUTIONS.md, and a product (a
trending-topics explorer).

Five stages from the brief:
1. **Collect**: hourly page-view files from dumps.wikimedia.org (download some ourselves);
   choose editions; keep desktop (`sw`) and mobile (`sw.m`) codes.
2. **Process at scale with Spark**: read the files, keep our editions, remove non-articles
   (`Special:`, `File:` etc. and each edition's main page); hourly views as Parquet
   partitioned by date and edition, size compared with raw; daily totals; trending score with
   window functions = today's views / mean of the 3 days before, ignoring articles with very
   few views; top 20 per edition per day; share of views per hour of the day (UTC).
3. **Scrape** about 200 top trending articles from their own edition (robots.txt, our
   User-Agent, one request at a time with a pause); lead paragraph and categories with the
   starter function `lead_and_categories`; language links (`hreflang`); label each article
   with a topic (sport, politics, health, education, entertainment, religion, science, people,
   other) from keyword lists per language built from category names.
4. **Answer three questions**, each with a chart or table, a few sentences, and how sure we
   are: Q1 what each edition reads most, by topic; Q2 which events trended and in how many
   editions at once; Q3 at what time of day each edition is read and what that says about
   where its readers are.
5. **Build a trending-topics explorer**: `trending(edition, date, k=10)` returning top
   articles with topic, lead and views; `related(article)` = articles whose hourly views rise
   and fall together (correlation of hourly series), computed in Spark; show it for 3
   editions and 2 dates.

Watch-outs from the brief: automated traffic (one-hour spikes), underscores and
percent-encoded titles, small numbers on small editions ("a jump from 3 to 12 views is not
news"), Wikimedia's robot policy.

**Marking**: correct results 35% (including checking results in an independent way), thinking
about scale 25% (choices backed by measurements: time, memory, file sizes, query plans, Spark
UI; what would change with 100× more data), clean re-runnable code 20%, communication 20%
(clear report, good figures, honest about limitations, usable conclusions).

Report contents required: our data, our method for each stage, answers to the three
questions, the product with examples, and its limits.

## 2. Scope we chose (state this openly in the report)

- **Editions: English (`en`), Swahili (`sw`), French (`fr`)**, desktop and mobile.
  **The brief asks for at least 6 African-language editions; we deviated** because of time
  (presentation the next morning). Our reasoning: Swahili is the largest African-language
  Wikipedia, and English and French are the two languages most read across Africa. The code
  supports all of them through one setting (`WIKI_EDITIONS=en,sw,fr,rw,ha,yo,am,so,zu,ig,ln,rn`);
  metadata for 12 editions is in `src/editions.json`. An early test run on the 10 African
  editions showed how small most are (Kirundi: 43 views in 5 hours; Lingala: 181).
- **Data: we downloaded the hourly files ourselves** (no shared instructor files):
  Sunday 6 to Thursday 10 December 2026, about 6 GB, from dumps.wikimedia.org.
- **Trending days: Wednesday 9 and Thursday 10 December** (each needs the 3 days before).
- No optional extras.

## 3. Stage 1: Collect

- Downloader `src/collect.py`, built on the course starter fetcher: robots.txt checked, our
  User-Agent with a contact email (from an environment variable, never in the code), one file
  at a time with a pause; never downloads a file already on disk.
- The connection was slow (about 100 to 150 KB/s at times; one 60 MB file took 6 minutes) and
  dropped several times. We added: resume of a broken download from where it stopped (HTTP
  Range request), a check that every file is a valid gzip before it is kept, and a
  "coarse-first" download order (hours 00, 06, 12, 18 of every day first, then every 3rd
  hour, then the rest) so that a cut-off download is still spread evenly over the days.
- 117 hourly files were processed (Thursday 10 Dec 20:00, 22:00 and 23:00 UTC were still
  downloading when Spark ran). Raw: **5,994 MB gzip**.
- Main page and namespace names of each edition come from the siteinfo file published with
  each dump (`…wiki-latest-siteinfo-namespaces.json.gz`), **not** the MediaWiki API, because
  Wikipedia's robots.txt disallows `/w/` (our fetcher refused it). English: main page
  "Main Page", 36 namespace names; French: "Wikipédia:Accueil principal", 65 names; Swahili:
  "Mwanzo", 55 names (local names like `Maalum:` for Special, `Picha:` for File).

## 4. Stage 2: Spark processing (`src/process.py`)

Environment: one laptop, Windows 11, 12 cores, 16 GB RAM, PySpark 4.3.0 local mode, 6 GB
driver memory, Java 21. (Spark on Windows needed `winutils.exe` and `hadoop.dll`.)

Steps, each reading its input from disk so it can be re-run alone:
1. **Ingest**: read the text files, split into columns, keep exactly the codes `en, en.m, sw,
   sw.m, fr, fr.m` (not e.g. `sw.b` Wikibooks), percent-decode titles (a literal `+` is
   protected first so `C++` stays `C++`), spaces to underscores, drop titles whose prefix
   before `:` is a namespace of that edition (local or English name) and each main page (two
   broadcast anti-joins with small lookup tables), add up views of titles that become the same
   after decoding. Write hourly views as Parquet **partitioned by date and edition**.
2. **Daily totals** per article (desktop + mobile), with the biggest hour of the day and the
   mobile views.
3. **Trending score** with a window function: `Window.partitionBy(edition, title)
   .orderBy(day number).rangeBetween(-3, -1)`. Range over day numbers, not rows, so a day
   without views counts as 0. The first 3 days get no score.
4. **Top 20** per edition per day: `row_number()` over (edition, date) by score.
5. **Hour-of-day share** per edition and platform (all, desktop, mobile), using the mean of
   each hour over the days that have it.

Rules and their reasons:
- **Minimum views**: 30 per full day, scaled to the hours used (21 hours → 26 views).
- **Bot filter**: an article with more than 60% of a day's views in one hour is a suspected
  bot and kept out of the top 20. **4,141 candidates were dropped.** We also checked the
  zero-baseline English spikes: they were 53 to 89% mobile and spread over the day, so not
  bot-like; only 0.3% of all 1.48 million candidates had a mobile share below 5%.
- **Comparable days**: daily totals use only the hours of the day present on every day
  (21 hours here), so a partial day is not compared with full days.
- **Floor on the baseline (important finding)**: with `score = views / max(1, baseline)`,
  English was topped by pages going from 0 to about 3,000 views (×3,000), such as
  "Frank_Miller_bibliography" and "IZOSTAT", while real stories ranked lower. On an edition
  with about 140 million views a day, a usual level of 0 means nothing. We set the baseline
  floor to **1 view per million of the edition's views that day**: about 140 views for
  English, 11 for French, still 1 for Swahili. After that, English was led by Eamonn Holmes
  (361,518 views against 573 usual, ×631). This is the brief's "3 to 12 views is not news",
  applied in proportion to each edition's size.

Results of the run:

| Measure | Value |
|---|---|
| Hourly files | 117 |
| Raw size (gzip, all wikis) | 5,994 MB |
| Hourly Parquet, en+sw+fr | **3,469 MB, 259,529,009 rows (article-hours)** |
| Daily views Parquet | 781 MB |
| Trending scores (gold) | 344 MB |
| Top 20 table (gold) | 18 KB |
| Ingest time | 970 s (16 min) |
| Daily totals | 233 s |
| Trending window | 81 to 99 s |
| Top 20 | 9 s |
| Hour shares | 29 s |
| Views removed by cleaning (checked hour, 6 Dec 00h) | 3.7% (9,114,669 → 8,778,777) |
| Daily views of articles | English ~139–142 million; French ~11 million; Swahili ~23,000–28,000 |
| One hour of data (test) | English 2,122,543 rows; French 316,690; Swahili 1,225 (English ≈ 1,700× Swahili) |

Query plans are saved in `reports/metrics/plans/` (`ingest.txt`, `daily.txt`,
`trending_window.txt`); every timing and size in `reports/metrics/metrics.jsonl`; Spark event
logs in `spark-events/`. **Spark UI screenshots** (from the History Server, which replays the
event logs) are in `reports/figures/spark_ui/`, with captions in its README. Key facts from
them: the successful ingest's text scan read **666,197,446 lines**, the filter kept
**272,709,889** for our 6 codes, the broadcast anti-joins left **259,529,055**, then a single
Exchange and **259,529,009** rows written; its stage 2 read **5.6 GiB** in 57 tasks (11 min)
and wrote **one 5.9 GiB shuffle**. The crashed run wrote **two 6.2 GiB shuffles** (stages 2
and 4) and failed in stage 7 with `TASK_WRITE_FAILED` (disk full). Suggested figures for the
report: `04_ingest_sql_plan.png` and the pair `08_crashed_run_stages.png` / `03_ingest_stages.png`.

**Scale story (use it in the "thinking about scale" section):**
- The **first full run crashed: the disk filled with 13 GB of shuffle spill** ("There is not
  enough space on the disk", `SPILL_OUT_OF_MEMORY`). Cause: the ingest grouped the ~280 million
  rows (a shuffle) and then repartitioned them for writing (a second shuffle of all rows).
  Fix: **repartition by (date, edition, hour) first, then group**: every group lies inside
  one partition, so Spark adds up without a second shuffle. The query plan now shows a single
  `Exchange`. Same fix for daily totals: one repartition by (edition, date, title), then the
  per-hour and per-day sums inside partitions, and mobile views counted in the same pass
  instead of a separate join (3 shuffles → 1). We also ran the steps as separate processes so
  each step's spill files are deleted before the next.
- Files: one partition per hour gives Parquet files of tens of MB (not one huge file per
  day and edition written by a single task), and each file is **sorted by title** so that a
  reader looking for one article (the dashboard) skips almost every row group using Parquet's
  min/max statistics.
- Size: raw 6.0 GB gzip (all wikis) → 3.5 GB Parquet for our three editions.
- `related()` (stage 5) originally cached hourly series of every article with ≥ 100 views;
  for English that is about a million articles. We now build series per edition, only for
  articles with ≥ 2,000 views in the data (English), 500 (French), 100 (others).
- The dashboard's "which hours do we have" lookup read the hour column of all 259 million rows
  (> 20 s); it now reads the smallest edition only (< 4 s).
- What would change with 100× more data (to discuss): this laptop's disk and single machine
  are the limit (spill already filled it at 1×); a cluster with distributed storage
  (HDFS/S3-like) and more executors; the same one-shuffle design; pre-aggregating desktop +
  mobile at ingest; possibly dropping articles with very few views before the shuffle;
  incremental daily processing instead of reprocessing the whole week; the small gold tables
  would stay small (top 20 is 18 KB).

## 5. Stage 3: Scraping and topics (`src/scrape.py`, `src/topics.py`)

- **200 articles: 67 English, 67 French, 66 Swahili**, chosen round by round over editions
  (each edition's best, then second best…). The top-20 lists hold at most 120 titles, so we
  continued down the same ranking (same bot filter and minimum views).
- Each page fetched from its own edition (`https://sw.wikipedia.org/wiki/…`), robots.txt
  checked, User-Agent `AIMS-BDA-2026-A2-group3/1.0 (contact: …)`, one request at a time with
  1 s pause, raw HTML saved first in a bronze folder (collect once, parse many times).
  **200 parsed, 0 failed.**
- Extracted: lead paragraph and categories (starter `lead_and_categories`), language links
  (`a[hreflang]` in the language menu), Wikidata id, canonical title.
- Topic labelling: keyword lists per language (English, French, Swahili, plus English words
  used by all), matched at the start of words on accent-free lower-case text. Each category
  votes; "people" votes count half (a footballer is "sport", not "people"); the lead
  paragraph is used only if categories match nothing. We improved the lists by reading the
  "other" articles' categories (added navy/battle → politics, integers/psychology → science)
  and fixed a false match ("parti" also matched "partition" → now "parti politique").
- Topic counts (articles): English: sport 17, entertainment 16, people 9, other 8, science 8,
  politics 7, education 5, health 2, religion 2. French: people 20, politics 13, other 12,
  sport 10, entertainment 9, science 4, education 3, religion 2, health 0. Swahili: other 11,
  politics 11, entertainment 9, science 5, health 4, religion 4, sport 4, education 3,
  people 2.
- "Other" is mostly places, buildings, vehicles and calendar dates (Arusha, Dar es Salaam,
  Stari Most, Toyota Isis, "17 Julai"): geography is a big part of reading but is not one of
  the nine topics.
- `[CHECK BY HAND]`: we have not yet hand-checked a sample of labels; the report should either
  include that check (e.g. 10 per edition, how many were right) or say it was not done.

## 6. Results: the three questions

Figures: `reports/figures/q1_topics.png`, `q2_editions_per_subject.png`, `q3_hour_of_day.png`.
Tables: `reports/tables/*.md`.

**Q1. What each edition reads, by topic** (share of the views of trending articles, both days;
all top-20 articles were scraped, so 100% of views are labelled; 40 articles en, 40 fr, 34 sw):

| Edition | sport | politics | health | education | entertainment | religion | science | people | other |
|---|---|---|---|---|---|---|---|---|---|
| English | 11.0% | 6.0% | 5.0% | 1.1% | **58.5%** | 0.6% | 9.5% | 2.3% | 6.0% |
| French | 12.1% | 16.6% | 0% | 3.5% | **25.7%** | 1.2% | 5.8% | **19.0%** | 16.1% |
| Swahili | 1.5% | **20.4%** | 6.7% | **36.6%** | 9.2% | 4.8% | 7.9% | 1.4% | 11.5% |

Top trending articles (views that day, ×score):
- English, Wed 9 Dec: Ben Cleveland (72,702, ×512, sport), Sicilian Baroque (21,978, ×155),
  Toyota Isis (15,163, ×107), Jalen Kitna (14,200, ×100, sport), Life Stinks (13,445, ×95).
- English, Thu 10 Dec: **Eamonn Holmes (361,518, ×631; the lead says he died on 10 December
  2026)**, Laljit Singh Bhullar (35,494, ×256, politics), Graneledone boreopacifica (an
  octopus; 32,875, ×237), Ruth Langsford (his former wife; 68,028, ×195), Greg Dickerson
  (21,064, ×152).
- French, Wed 9 Dec: HMAS Melbourne (R21) (4,647, ×426), Givry (Bastogne) (3,601, ×330),
  Le Diable noir (film, 2027) (2,204, ×202), Cosworth 4WD, Jeremy Leven.
- French, Thu 10 Dec: Georges Lech (4,578, ×414), Rennes nageant (4,193, ×379),
  Neuilly-Saint-Front, Institution nationale des invalides, Gaspard de Fieubet. French top
  articles often have a usual level near 0 and a few thousand views: a pattern consistent
  with articles featured on the French main page (a hypothesis to state carefully, not a
  checked fact).
- Swahili, Wed 9 Dec (Tanzania's independence day, 9 December): 17 Julai (32 views),
  Jenerali Ulimwengu (56), Mapambano ya uhuru Tanganyika ("Tanganyika's independence
  struggle", 36), Adamu, Wilaya ya Lisoko.
- Swahili, Thu 10 Dec: Jenerali Ulimwengu (104), Bibi Titi Mohammed (independence figure, 28),
  Certificate of Secondary Education Examination (Tanzania) (29), Baraza la Mitihani la
  Tanzania (National Examinations Council; 587 views, ×2.6), Arusha (mji).

How sure: English and French numbers are large; Swahili's are small (tens of views), so its
shares rest on few articles and one story moves a bar a lot. Topics come from keyword matching
on categories, not checked by a speaker for every article.

**Q2. Events across editions**: subjects matched through language links and Wikidata ids.
**Only 2 subjects** were in the top 20 of more than one edition, both English + French on
Wed 9 Dec: **Neuralese** (French "Neuralais (langue artificielle)"; 24,045 views in the top
20s) and **Jeremy Leven** (9,470). No Swahili top-20 subject trended in English or French.
112 scraped subjects were checked. How sure: matching needs at least one scraped page per
subject, so this is a lower bound; two days and three editions is a small window; but the
editions clearly follow mostly different, local stories.

**Q3. Time of day** (share of each edition's views per hour, averaged over the days; local
time = UTC offset of the main country):

| Edition | Peak (UTC) | Peak (local) | Quietest (UTC) | Quietest (local) | Peak ÷ quietest | Mobile share | Views (all hours) |
|---|---|---|---|---|---|---|---|
| Swahili | 18:00 | **21:00** (East Africa, UTC+3) | 01:00 | 04:00 | ×3.3 | 50.7% | 144,034 |
| English | 21:00 | — (worldwide) | 09:00 | — | **×1.7** | 64.9% | 838,162,108 |
| French | 21:00 | **22:00** (France, UTC+1) | 05:00 | 06:00 | **×6.9** | 65.5% | 69,119,089 |

Interpretation: Swahili readers follow an East African evening; French has a strong day/night
rhythm centred on Europe (France, with West/Central Africa in similar time zones), so one
region dominates; English is almost flat because readers are spread over every time zone.
How sure: very sure about the curves (hundreds of millions of views for en/fr), less for
Swahili's exact peak hour (small numbers); local time assumes the main country.

## 7. Stage 5: the product

- `src/explorer.py`: `Explorer.trending(edition, date, k=10)` (pandas over the small gold
  table, joined with topic, lead, English title) and `Explorer.related(edition, title)`
  (Spark). `related()` correlates each article's **share of its edition's views in that
  hour** (log1p), not raw views: every article rises and falls with the edition's daily
  rhythm, so raw series would all correlate. Pearson's r is computed from sums
  (Σx, Σx², Σxy) with n = all hours, so hours without views never need filling in, and only
  the hours when the target was read are joined (a broadcast of at most ~120 rows).
- **Streamlit dashboard** (`streamlit run app/dashboard.py`), 7 pages:
  - **Today**: each edition's #1 story with a week sparkline and numbers 2 to 5, and the
    stories shared across languages.
  - **Edition explorer**: `trending()` for any edition and day, with a top-3 podium, a table
    with week sparklines, and article details (lead, categories, daily views vs usual level,
    hour by hour).
  - **Read together**: `related()`.
  - **Topics** (Q1), **Across editions** (Q2), **Reading hours** (Q3).
  - **About the data**: sizes, timings, hours downloaded, method.

  The look: light and dark themes, and one colour per edition everywhere.
- **`related()` examples** (117 hours): English, **Eamonn Holmes** → Ruth Langsford (his
  former wife, r = 0.984), Burwood Park (0.960), Isabel Webster (GB News presenter, 0.954),
  St Malachy's College (his school, 0.954), Fiona Phillips (former co-presenter, 0.937),
  Gloria Hunniford (0.895): readers moved from his page to the people and places in his life.
  Swahili, **Jenerali Ulimwengu** → Baraza la Mitihani la Tanzania (exam council, 0.439),
  Agape Gospel Band (0.408), Nembo ya Tanzania (national emblem, 0.321), Dar es Salaam
  (0.305), Samia Suluhu Hassan (0.233): weaker, as expected with small numbers.
  Time: first call per edition 95 s (Swahili) to 177 s (English), because Spark reads that
  edition's hourly data and builds the series; later calls in the same edition ~10 s.
- **Dashboard performance**: looking up one English article in the hourly table read ~3 GB
  (each hour file is one Parquet row group, so min/max statistics cannot skip anything). A
  Spark step now writes small tables with the hourly and daily series of the ~300 best
  trending articles (93 KB and 30 KB, built in about 2.5 min): article pages load in under a
  second. A 296 KB snapshot of the small result tables is committed to git so that the
  online (Streamlit Cloud) copy works without the 6 GB of data; only `related()` needs the
  full data and runs locally.
- Shown for **3 editions × 2 dates** as the brief asks (en, sw, fr × 9 and 10 Dec), also in
  `notebooks/05_explorer.ipynb`. `[ADD 1–2 DASHBOARD SCREENSHOTS AND A related() EXAMPLE]`

## 8. Checks (for "correct results": checked in an independent way)

- **Smoke test** (`python -m tests.smoke_test`): a made-up week in the real file format with
  known answers. It checks that special pages, other namespaces and main pages are removed,
  that "A%20B" and "A_B" merge, that `C++` keeps its `+`, that a planted story is #1 on its
  day (×50), that a planted one-hour 5,000-view spike is kept out of the top 20, and that
  hour shares sum to 1. It passes.
- **Same ranking two ways**: re-ranking the trending scores in pandas reproduces Spark's top
  20 exactly (120 of 120 titles, same ranks).
- **Cleaning checked on one hour**: views of our codes before and after cleaning
  (9,114,669 → 8,778,777, −3.7%).
- Notebook 02 counts one edition-hour's views in plain Python straight from the raw file and
  compares with Spark. `[RESULT TO ADD AFTER RUNNING THE NOTEBOOK]`
- `related()` has an independent check: the same correlation recomputed in pandas from dense
  series (every hour filled in): **r = 0.984 in both** for Eamonn Holmes vs Ruth Langsford.
- Data checks by eye that led to fixes: Armenian special pages showing up on the Amharic
  wiki in an early test (now filtered); the zero-baseline problem on English (now the floor);
  "Peak ÷ quietest" was ×298 million because missing hours counted as 0 views (fixed: only
  hours in the data are used).

## 9. Limits (be honest)

- 3 editions instead of 6+ African ones; only Swahili is an African language.
- 5 days of data and only 2 trending days; Thursday 10 Dec has 21 of 24 hours; daily totals
  use 21 hours for every day.
- Swahili numbers are small (top articles have 28 to 600 views): its trending list is
  sensitive to a few readers.
- Topic keyword lists are ours, not checked by a native speaker for every article; "other"
  (~16% of articles) is mostly geography, which the nine topics do not cover.
- Q2 only finds shared stories when at least one page of the subject was scraped (lower
  bound).
- Bot filter is a simple rule (> 60% of a day in one hour); spread-out automated traffic
  would pass. Wikimedia's page-view files already exclude most known spiders.
- Local time assumes one main country per language (English has none).
- One laptop: the full pipeline needs ~15 GB of free disk for temporary files.
- Sources and licences: page views, Wikimedia Foundation, CC0; article text, Wikipedia
  contributors, CC BY-SA 4.0. No personal data collected (only article titles and public
  article text).

## 10. Repository (for the "how to run" and code-quality parts)

`src/` (config, polite fetcher from the starter code, collect, process, scrape, topics,
analysis, explorer, metrics, spark_session), `app/` (Streamlit dashboard: data layer, UI
components, one module per page), `notebooks/01…05` (one per stage), `tests/smoke_test.py`,
`reports/` (figures, tables, metrics, query plans), `data/README.md` (how to get the data;
data never committed), `README.md`, `CLAUDE.md`, `requirements.txt` (pyspark 4.3.0, pandas,
pyarrow, requests, beautifulsoup4, matplotlib, streamlit, altair…). Settings by environment
variable (`WIKI_EDITIONS`, `WIKI_CONTACT`, `PAGEVIEWS_DIR`, `SPARK_MEMORY`…); no secrets in
the code.

## 11. What we want from you

Write the report in clear, plain English, **4 to 6 pages**, with this structure:

1. **Introduction**: question, editions chosen and why (including the deviation from the brief).
2. **Data**: sources, dates, sizes, licences, polite collection.
3. **Method**: one short subsection per stage (collect, Spark, scrape and topics), with the
   key decisions and why (baseline floor, bot rule, comparable hours, one-shuffle design).
4. **Thinking about scale**: measurements (table of sizes and timings), the disk-full crash and
   its fix, file layout, what changes with 100× more data.
5. **Results**: Q1, Q2, Q3, each with a figure or table reference, 3 to 5 sentences, and
   "how sure we are and why".
6. **The product**: what the explorer does, `trending()` and `related()` with one example each,
   3 editions × 2 dates; placeholders for screenshots.
7. **Checks**: how we verified results independently.
8. **Limits and what we would do next**.
9. **Credits** (data licences) and a one-line note that AI assistants were used for code,
   debugging and drafting, as the assignment requires us to say. `[WE WILL EDIT THIS LINE]`

Style: short sentences, numbers with units, tables where they help, no filler, no
exaggeration. Mark every placeholder in `[BRACKETS]`. After the report, give us a list of the
placeholders we must fill and any claim you think we should double-check.
