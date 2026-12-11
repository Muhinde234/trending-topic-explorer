"""Stage 2: from raw hourly files to hourly Parquet, daily totals, trending scores and
hour-of-day shares.

    python -m src.process                      # every step
    python -m src.process --steps trending     # one step, reading the previous outputs

Each step reads its input from disk, so a step can be re-run alone after a failure.
"""
import argparse

from pyspark.sql import Window
from pyspark.sql import functions as F

from src import config as C
from src.metrics import folder_size, record, save_plan, timed
from src.spark_session import get_spark


def edition_codes(editions=None):
    """Page-view codes to keep: desktop (sw) and mobile (sw.m) for each edition."""
    editions = editions or list(C.EDITIONS)
    return [e for e in editions] + [f"{e}.m" for e in editions]


def decode_title(col):
    """Percent-decode a title and use underscores for spaces.

    A literal '+' in a title (C++) must stay a '+', so it is protected before decoding.
    A badly encoded title (a lone %) stays as it was instead of failing the job.
    """
    protected = F.regexp_replace(col, r"\+", "%2B")
    decoded = F.coalesce(F.try_url_decode(protected), col)
    return F.regexp_replace(decoded, " ", "_")


def not_articles(spark):
    """One row per (edition, lowercase prefix) for pages that are not articles."""
    rows = []
    for ed, info in C.EDITIONS.items():
        rows += [(ed, ns.lower()) for ns in info["namespaces"]]
    return spark.createDataFrame(rows, "edition string, prefix string")


def main_pages(spark):
    rows = [(ed, info["main_page"].replace(" ", "_")) for ed, info in C.EDITIONS.items()]
    return spark.createDataFrame(rows, "edition string, title string")


def read_raw(spark, folder=C.PAGEVIEWS_DIR, editions=None):
    """Raw lines -> (date, hour, edition, platform, title, views) for our editions only."""
    # only finished files: a download in progress is a .gz.part in the same folder
    lines = (spark.read.option("pathGlobFilter", "pageviews-*.gz").text(str(folder))
             .select("value", F.col("_metadata.file_path").alias("file")))
    parts = F.split("value", " ")
    stamp = F.regexp_extract("file", r"pageviews-(\d{8})-(\d{2})\d{4}\.gz", 0)
    df = (lines
          .select(parts[0].alias("code"), parts[1].alias("raw_title"),
                  parts[2].cast("int").alias("views"),          # 4th column (size) dropped
                  F.regexp_extract("file", r"pageviews-(\d{8})-", 1).alias("ymd"),
                  F.regexp_extract("file", r"pageviews-\d{8}-(\d{2})", 1).cast("int").alias("hour"))
          .where(F.col("code").isin(edition_codes(editions)))
          .where(F.col("views").isNotNull()))
    return df.select(
        F.to_date("ymd", "yyyyMMdd").alias("date"),
        "hour",
        F.regexp_replace("code", r"\.m$", "").alias("edition"),
        F.when(F.col("code").endswith(".m"), "mobile").otherwise("desktop").alias("platform"),
        decode_title(F.col("raw_title")).alias("title"),
        "views")


def drop_non_articles(spark, df):
    """Drop special pages, files, talk pages etc. and each edition's main page."""
    prefix = F.lower(F.substring_index("title", ":", 1))
    df = df.withColumn("prefix", F.when(F.col("title").contains(":"), prefix))
    return (df.join(F.broadcast(not_articles(spark)), ["edition", "prefix"], "left_anti")
              .join(F.broadcast(main_pages(spark)), ["edition", "title"], "left_anti")
              .where((F.col("title") != "") & (F.col("title") != "-"))
              .drop("prefix"))


def clean(spark, df):
    """Articles only, and "A%20B" and "A_B" (the same article once decoded) added up."""
    return (drop_non_articles(spark, df)
            .groupBy("date", "hour", "edition", "platform", "title").agg(F.sum("views").alias("views")))


def hourly_table(spark, raw, n_partitions):
    """Clean, then add up duplicate titles, with a single shuffle of the data.

    Rows are first spread by (date, edition, hour): every group of the sum lies inside one
    of those, so Spark adds them up without shuffling again. (Grouping first, then
    repartitioning for the write, shuffled ~280 million English rows twice and filled the
    disk with 13 GB of spill.) One partition per hour also gives Parquet files of tens of
    MB, and sorting each by title lets a reader looking for one article (the dashboard)
    skip almost every row group using the min/max statistics.
    """
    df = drop_non_articles(spark, raw)
    return (df.repartition(n_partitions, "date", "edition", "hour")
              .groupBy("date", "hour", "edition", "platform", "title")
              .agg(F.sum("views").alias("views"))
              .sortWithinPartitions("title"))


def step_ingest(spark, editions=None):
    files = sorted(C.PAGEVIEWS_DIR.glob("pageviews-*.gz"))
    raw = read_raw(spark, editions=editions)
    hourly = hourly_table(spark, raw, n_partitions=max(48, 2 * len(files)))
    save_plan(hourly, "ingest")
    with timed("ingest: raw text -> hourly parquet"):
        hourly.write.mode("overwrite").partitionBy("date", "edition").parquet(str(C.HOURLY))
    out = spark.read.parquet(str(C.HOURLY))
    record("sizes",
           raw_files=len(files),
           raw_gz_mb=round(sum(f.stat().st_size for f in files) / 1e6, 1),
           hourly_parquet_mb=round(folder_size(C.HOURLY) / 1e6, 2),
           hourly_rows=out.count())
    # an independent check on one hour (a second pass over every raw file would double the
    # run time): views of our codes before and after cleaning
    one = read_raw(spark, folder=files[0], editions=editions)
    stamp = one.select("date", "hour").first()
    allv = one.agg(F.sum("views")).first()[0]
    kept = (out.where((F.col("date") == stamp.date) & (F.col("hour") == stamp.hour))
            .agg(F.sum("views")).first()[0])
    record("cleaning", hour_checked=f"{stamp.date} {stamp.hour:02d}h", views_all_codes=allv,
           views_kept=kept, share_removed=round(1 - kept / allv, 4))


def common_hours(hourly):
    """Hours of the day present on every day of the data.

    With a full week this is all 24. When some hours are missing (a partial download, today
    not over yet), a day's total over fewer hours would look like a fall in readers, so
    every day is counted over the same hours.
    """
    seen = hourly.select("date", "hour").distinct()
    n_days = seen.select("date").distinct().count()
    hours = [r.hour for r in seen.groupBy("hour").count().where(F.col("count") == n_days).collect()]
    return sorted(hours)


def step_daily(spark):
    hourly = spark.read.parquet(str(C.HOURLY))
    hours = common_hours(hourly)
    record("hours used for daily totals", n_hours=len(hours), hours=hours)
    hourly = hourly.where(F.col("hour").isin(hours))
    # One shuffle: rows spread by (edition, date, title), so the per-hour sum (desktop +
    # mobile, to find the biggest hour and spot bots) and the per-day sum both run inside a
    # partition. Mobile views are counted in the same pass instead of a separate join.
    mobile = F.when(F.col("platform") == "mobile", F.col("views")).otherwise(0)
    n = int(spark.conf.get("spark.sql.shuffle.partitions"))
    daily = (hourly.repartition(n, "edition", "date", "title")
             .groupBy("edition", "date", "title", "hour")
             .agg(F.sum("views").alias("v"), F.sum(mobile).alias("m"))
             .groupBy("edition", "date", "title")
             .agg(F.sum("v").alias("views"), F.max("v").alias("peak_hour_views"),
                  F.count("hour").alias("hours_seen"), F.sum("m").alias("mobile_views"))
             .withColumn("peak_share", F.col("peak_hour_views") / F.col("views")))
    save_plan(daily, "daily")
    with timed("daily totals"):
        (daily.sortWithinPartitions("title")
              .write.mode("overwrite").partitionBy("edition").parquet(str(C.DAILY)))


def trending_scores(daily):
    """Today's views / mean of the 3 days before (a missing day counts as 0 views).

    The mean is never taken below FLOOR_PER_MILLION views per million of the edition's
    views that day: on English (~140 million a day) an article going from 0 to 3,000 views
    is not news, while on Swahili (~25,000 a day) the floor stays at 1 view.
    """
    day = F.datediff("date", F.lit("1970-01-01"))
    w = (Window.partitionBy("edition", "title").orderBy(day)
         .rangeBetween(-C.BASELINE_DAYS, -1))       # by date, so gaps are handled correctly
    edition_day = Window.partitionBy("edition", "date")
    first_day = daily.agg(F.min("date")).first()[0]
    floor = F.greatest(F.lit(1.0), F.sum("views").over(edition_day) * C.FLOOR_PER_MILLION / 1e6)
    return (daily
            .withColumn("baseline", F.coalesce(F.sum("views").over(w), F.lit(0)) / C.BASELINE_DAYS)
            .withColumn("floor", floor)
            # a baseline needs 3 full days of history
            .where(F.datediff("date", F.lit(first_day)) >= C.BASELINE_DAYS)
            .withColumn("score", F.col("views") / F.greatest("baseline", "floor"))
            .withColumn("suspected_bot", F.col("peak_share") > C.MAX_PEAK_SHARE))


def step_trending(spark):
    daily = spark.read.parquet(str(C.DAILY))
    scores = trending_scores(daily)
    save_plan(scores, "trending_window")
    with timed("trending scores (window function)"):
        (scores.repartition("edition", "date").sortWithinPartitions("title")
               .write.mode("overwrite").partitionBy("edition").parquet(str(C.TRENDING)))
    # with the schema given, an empty result (no day has 3 days of history) still reads back
    scores = spark.read.schema(scores.schema).parquet(str(C.TRENDING))
    days = scores.select("date").distinct().count()
    record("days with a trending score", days=days)
    if days == 0:
        print(f"No day has {C.BASELINE_DAYS} days of history yet: the top 20 will be empty. "
              "Download more days and run again.")
    # MIN_VIEWS is per full day: with fewer hours per day, ask for the same rate of views
    n_hours = len(common_hours(spark.read.parquet(str(C.HOURLY))))
    min_views = max(5, round(C.MIN_VIEWS * n_hours / 24))
    record("minimum views", hours_per_day=n_hours, min_views=min_views)
    rank = Window.partitionBy("edition", "date").orderBy(F.desc("score"), F.desc("views"))
    top = (scores.where(F.col("views") >= min_views)
           .where(~F.col("suspected_bot"))
           .withColumn("rank", F.row_number().over(rank))
           .where(F.col("rank") <= C.TOP_N))
    with timed("top 20 per edition per day"):
        top.coalesce(1).write.mode("overwrite").parquet(str(C.TOP20))
    dropped = scores.where((F.col("views") >= min_views) & F.col("suspected_bot")).count()
    record("bot filter", candidates_dropped_as_bot=dropped)


def step_hours(spark):
    hourly = spark.read.parquet(str(C.HOURLY))
    both = hourly.withColumn("platform", F.lit("all")).unionByName(hourly)
    # mean views of each hour of the day over the days that have that hour, so a missing
    # hour on some day does not make that hour look quiet
    per = (both.groupBy("edition", "platform", "hour")
           .agg(F.sum("views").alias("views"), F.countDistinct("date").alias("days"))
           .withColumn("mean_views", F.col("views") / F.col("days")))
    total = Window.partitionBy("edition", "platform")
    share = per.withColumn("share", F.col("mean_views") / F.sum("mean_views").over(total))
    with timed("hour-of-day shares"):
        share.coalesce(1).write.mode("overwrite").parquet(str(C.HOUR_SHARE))


def step_top_hourly(spark, depth=60):
    """Hourly views (desktop + mobile) of the best `depth` trending articles per edition and
    day: a small table for the dashboard and related() plots.

    Looking one English article up in the hourly table reads ~3 GB (each hour file is a
    single Parquet row group, so its min/max statistics cannot skip anything); this table
    holds a few hundred articles and reads instantly.
    """
    scores = spark.read.parquet(str(C.TRENDING))
    n_hours = len(common_hours(spark.read.parquet(str(C.HOURLY))))
    min_views = max(5, round(C.MIN_VIEWS * n_hours / 24))
    rank = Window.partitionBy("edition", "date").orderBy(F.desc("score"), F.desc("views"))
    wanted = (scores.where((F.col("views") >= min_views) & ~F.col("suspected_bot"))
              .withColumn("rank", F.row_number().over(rank)).where(F.col("rank") <= depth)
              .select("edition", "title").distinct())
    hourly = spark.read.parquet(str(C.HOURLY))
    series = (hourly.join(F.broadcast(wanted), ["edition", "title"])
              .groupBy("edition", "title", "date", "hour").agg(F.sum("views").alias("views")))
    with timed("hourly series of the top articles"):
        series.coalesce(1).write.mode("overwrite").parquet(str(C.TOP_HOURLY))
    # their daily views on every day too (the baseline days have no score), for sparklines
    daily = (spark.read.parquet(str(C.DAILY)).join(F.broadcast(wanted), ["edition", "title"])
             .join(scores.select("edition", "date", "title", "baseline", "score"),
                   ["edition", "date", "title"], "left")
             .select("edition", "date", "title", "views", "baseline", "score"))
    with timed("daily series of the top articles"):
        daily.coalesce(1).write.mode("overwrite").parquet(str(C.TOP_DAILY))
    record("top hourly", articles=wanted.count(), rows=spark.read.parquet(str(C.TOP_HOURLY)).count())


STEPS = {"ingest": step_ingest, "daily": step_daily, "trending": step_trending,
         "top_hourly": step_top_hourly, "hours": step_hours}

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--steps", default=",".join(STEPS), help="comma list of: " + ", ".join(STEPS))
    a = p.parse_args()
    spark = get_spark()
    for name in a.steps.split(","):
        STEPS[name](spark)
    spark.stop()
