"""Stage 5: the trending-topics explorer.

    from src.explorer import Explorer
    ex = Explorer()
    ex.trending("sw", "2026-12-05", k=10)
    ex.related("sw", "Simba_S.C.", k=10)

trending() reads small gold tables with pandas (a few thousand rows: Spark would only add
start-up time). related() runs in Spark over every hourly series.
"""
import math

import pandas as pd

from src import config as C
from src.spark_session import get_spark


# Views in the whole data for an article to get an hourly series. English has about a
# million articles above 100 views a week; none of them can be meaningfully "read together"
# with a top story, and building all their series takes minutes and gigabytes of spill.
SERIES_MIN_VIEWS = {"en": 2000, "fr": 500}
SERIES_MIN_VIEWS_DEFAULT = 100


class Explorer:
    def __init__(self, spark=None):
        self._spark = spark          # started only when related() needs it
        self.top = pd.read_parquet(C.TOP20)
        self.top["date"] = pd.to_datetime(self.top["date"]).dt.date.astype(str)
        path = C.ARTICLES / "articles.parquet"
        self.articles = pd.read_parquet(path) if path.exists() else pd.DataFrame(
            columns=["edition", "title", "topic", "lead", "qid", "en_title"])
        self._series = {}            # one cached Spark DataFrame per edition
        self._hours = None

    @property
    def spark(self):
        if self._spark is None:
            self._spark = get_spark("a2-group3-explorer")
        return self._spark

    # trending ----------------------------------------------------------------------------

    def trending(self, edition, date, k=10):
        """Top k trending articles of one edition on one day, with topic, lead and views."""
        top = self.top[(self.top["edition"] == edition) & (self.top["date"] == str(date))]
        if top.empty:
            days = sorted(self.top.loc[self.top["edition"] == edition, "date"].unique())
            raise ValueError(f"no trending data for {edition} on {date}; dates: {days}")
        cols = ["edition", "title", "topic", "lead", "en_title"]
        out = (top.sort_values("rank").head(k)
               .merge(self.articles[cols], on=["edition", "title"], how="left"))
        out["baseline"] = out["baseline"].round(1)
        out["score"] = out["score"].round(1)
        out["lead"] = out["lead"].fillna("").str.slice(0, 200)
        out["topic"] = out["topic"].fillna("(not scraped)")
        return out[["rank", "title", "topic", "views", "baseline", "score", "mobile_views",
                    "en_title", "lead"]].reset_index(drop=True)

    # related -----------------------------------------------------------------------------

    def series(self, edition):
        """Hourly series of an edition's articles, as their share of its views in that hour.

        Raw views rise and fall with the daily rhythm of the whole edition, so raw series
        all correlate. Dividing by the edition's total for the hour removes that rhythm;
        log1p keeps one huge hour from deciding everything. A missing hour stays 0, so the
        series never needs to be filled in.

        Only articles with at least SERIES_MIN_VIEWS views in the data are kept, and only
        the edition asked for is read (its partition folders), so English is not paid for
        when exploring Swahili. The edition totals use every article.
        """
        from pyspark.sql import functions as F
        if edition not in self._series:
            hourly = self.spark.read.parquet(str(C.HOURLY)).where(F.col("edition") == edition)
            floor = SERIES_MIN_VIEWS.get(edition, SERIES_MIN_VIEWS_DEFAULT)
            busy = (self.spark.read.parquet(str(C.DAILY)).where(F.col("edition") == edition)
                    .groupBy("title").agg(F.sum("views").alias("week"))
                    .where(F.col("week") >= floor).select("title"))
            per = (hourly.join(F.broadcast(busy), "title")     # a few thousand titles
                   .groupBy("edition", "title", "date", "hour").agg(F.sum("views").alias("v")))
            tot = hourly.groupBy("edition", "date", "hour").agg(F.sum("views").alias("total"))
            self._series[edition] = (
                per.join(F.broadcast(tot), ["edition", "date", "hour"])
                .select("edition", "title", "date", "hour", "v",
                        F.log1p(F.col("v") / F.col("total") * 1e6).alias("x"))
                .cache())
            if self._hours is None:
                # every hour in the data, counted on the edition already being read (every
                # downloaded hour has views in each edition); counting over the whole table
                # scanned all 259 million rows
                self._hours = hourly.select("date", "hour").distinct().count()
        return self._series[edition]

    def related(self, edition, title, k=10, min_views=100, same_edition=True):
        """Articles whose hourly series rise and fall with this one (Pearson correlation).

        Pearson's r from sums: r = (n·Σxy − Σx·Σy) / sqrt((n·Σx² − (Σx)²)(n·Σy² − (Σy)²)),
        with n = every hour in the data. Hours where either article has no views add
        nothing to Σxy, so only the hours the target was read are joined.
        """
        from pyspark.sql import functions as F
        s = self.series(edition)
        n = self._hours
        target = s.where(F.col("title") == title)
        t = target.agg(F.sum("x").alias("sy"), F.sum(F.col("x") ** 2).alias("syy"),
                       F.sum("v").alias("views")).first()
        if t["views"] is None:
            floor = SERIES_MIN_VIEWS.get(edition, SERIES_MIN_VIEWS_DEFAULT)
            raise ValueError(f"{edition}:{title} has fewer than {floor} views in the data")
        cand = s
        if not same_edition:
            for other in C.EDITIONS:
                if other != edition:
                    cand = cand.unionByName(self.series(other))
        stats = (cand.groupBy("edition", "title")
                 .agg(F.sum("x").alias("sx"), F.sum(F.col("x") ** 2).alias("sxx"),
                      F.sum("v").alias("views"))
                 .where(F.col("views") >= min_views))
        y = target.select("date", "hour", F.col("x").alias("y"))
        sxy = (cand.join(F.broadcast(y), ["date", "hour"])       # target: at most 168 rows
               .groupBy("edition", "title").agg(F.sum(F.col("x") * F.col("y")).alias("sxy")))
        den_y = n * t["syy"] - t["sy"] ** 2
        r = (stats.join(sxy, ["edition", "title"])
             .where(~((F.col("edition") == edition) & (F.col("title") == title)))
             .withColumn("r", (n * F.col("sxy") - F.col("sx") * t["sy"])
                         / F.sqrt((n * F.col("sxx") - F.col("sx") ** 2) * F.lit(den_y)))
             .orderBy(F.desc("r")).limit(k))
        out = r.select("edition", "title", "views", F.round("r", 3).alias("r")).toPandas()
        cols = ["edition", "title", "topic", "en_title"]
        out = out.merge(self.articles[cols], on=["edition", "title"], how="left")
        out.attrs["target_views"] = t["views"]
        out.attrs["hours"] = n
        return out

    def hourly(self, edition, titles):
        """Hourly views of a few articles, one column each, for plots."""
        from pyspark.sql import functions as F
        s = self.series(edition).where(F.col("title").isin(list(titles)))
        df = s.select("title", "date", "hour", "v").toPandas()
        df["time"] = pd.to_datetime(df["date"].astype(str)) + pd.to_timedelta(df["hour"], unit="h")
        return df.pivot_table(index="time", columns="title", values="v", fill_value=0)


def article_hourly(edition, title):
    """Hourly views of one article (desktop + mobile), read from Parquet without Spark.

    The edition filter reads only that edition's partition folders.
    """
    df = pd.read_parquet(C.HOURLY, columns=["date", "hour", "title", "views"],
                         filters=[("edition", "=", edition), ("title", "=", title)])
    if df.empty:
        return pd.Series(dtype="int64")
    df["time"] = pd.to_datetime(df["date"].astype(str)) + pd.to_timedelta(df["hour"], unit="h")
    return df.groupby("time")["views"].sum()


def check_correlation(explorer, edition, a, b):
    """Independent check of related(): r of two articles from dense pandas series."""
    from pyspark.sql import functions as F
    s = explorer.series(edition)
    # every hour in the data, as related() uses: an hour without views is a 0, not missing
    all_hours = explorer.spark.read.parquet(str(C.HOURLY)).select("date", "hour").distinct().toPandas()
    vals = {}
    for title in (a, b):
        d = s.where(F.col("title") == title).select("date", "hour", "x").toPandas()
        vals[title] = all_hours.merge(d, on=["date", "hour"], how="left")["x"].fillna(0)
    r = vals[a].corr(vals[b])
    return None if math.isnan(r) else round(r, 3)
