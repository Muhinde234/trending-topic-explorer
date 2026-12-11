# Data

Nothing in this folder is committed: every file here can be downloaded again or rebuilt.

## Layout

```
data/
  bronze/                         exactly as downloaded
    pageviews/                    hourly files, pageviews-YYYYMMDD-HH0000.gz
    source=wikipedia/
      ingest_date=YYYY-MM-DD/     one scraped article per .json.gz (raw HTML + time)
  silver/
    hourly_views/                 Parquet, partitioned by date= and edition=
    daily_views/                  Parquet, partitioned by edition=
    articles/articles.parquet     lead, categories, language links, Wikidata id, topic
  gold/
    trending_scores/              every article-day with its score
    top20_trending/               top 20 per edition per day
    hour_of_day_share/            share of views per hour (UTC), per edition and platform
```

## 1. Hourly page-view files

Source: Wikimedia Foundation, <https://dumps.wikimedia.org/other/pageviews/>, released under
CC0. Each line is `edition title views response_size`, for example `sw.m Simba_S.C. 41 0`.
`sw` is desktop and `sw.m` is mobile.

**The shared week (168 files).** Copy the instructor's files from the course drive into
`data/bronze/pageviews/`, or leave them where they are and point to them:

```powershell
$env:PAGEVIEWS_DIR = "D:\course-drive\pageviews"      # Windows PowerShell
```
```bash
export PAGEVIEWS_DIR=/path/to/course-drive/pageviews  # Linux / macOS
```

**Our own 3 hours.** Downloaded with our fetcher (one file at a time, with our User-Agent,
after checking robots.txt). A file already on disk is never downloaded again.

```bash
python -m src.collect --start 2026-12-09T17 --hours 3
```

**A range of days, without the shared files.** `--until` downloads every hour from `--start`
up to that hour (or `now`), coarse first: hours 00, 06, 12, 18 of every day, then every 3rd
hour, then the rest. If the download is cut off, the hours on disk are still spread evenly
over the days, and the daily totals use only the hours of the day that every day has
(`common_hours` in `src/process.py`). Re-running continues where it stopped.

```bash
python -m src.collect --start 2026-12-07T00 --until now
```

Each file is 50 to 80 MB. On a slow connection (we measured about 150 KB/s) one file takes
5 to 10 minutes, which is why the week is shared.

## 2. Wikipedia articles

Scraped by `python -m src.scrape` from each article's own edition, for example
`https://sw.wikipedia.org/wiki/Simba_S.C.`, following the
[Wikimedia robot policy](https://wikitech.wikimedia.org/wiki/Robot_policy): robots.txt
checked, User-Agent with a contact email, one request at a time, one second apart. Text is
CC BY-SA 4.0. Credit: Wikipedia contributors.

Set the contact email before scraping:

```powershell
$env:WIKI_CONTACT = "group3.email@aims.ac.rw"
```

## 3. Edition metadata

`src/editions.json` (in the repository, it is small) holds each edition's main page name and
namespace names, read from the siteinfo file published with each dump
(`https://dumps.wikimedia.org/swwiki/latest/swwiki-latest-siteinfo-namespaces.json.gz`). The
MediaWiki API has the same information, but Wikipedia's robots.txt disallows `/w/`, so our
fetcher refuses it. For Amharic we also remove Armenian (`hy`) namespace names: the `am`
page views contain Armenian special pages such as `Սպասարկող:Մասնակցիմուտք`
(Special:Login). Rebuild it with `python -m src.collect --refresh-editions`.
