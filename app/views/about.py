"""About the data: what is loaded, how big it is, how long Spark took, and the method."""
import pandas as pd
import streamlit as st

from app import data as D
from app import ui


def render():
    st.title("About the data")
    m = D.metrics()
    cov = D.coverage()
    size = m.get("sizes", {})
    clean = m.get("cleaning", {})
    ui.kpis([
        ("Hourly files read", size.get("raw_files", "—"), "from dumps.wikimedia.org"),
        ("Raw size", f"{size.get('raw_gz_mb', 0):,.0f} MB" if size else "—", "gzip, every wiki"),
        ("Our editions as Parquet", f"{size.get('hourly_parquet_mb', 0):,.2f} MB" if size else "—",
         f"{size.get('hourly_rows', 0):,} article-hours" if size else ""),
        ("Removed in cleaning", f"{clean.get('share_removed', 0):.0%}" if clean else "—",
         "special pages, other namespaces, main pages"),
        ("Days", len(cov) if cov is not None else "—",
         f"{cov['hours'].min()} to {cov['hours'].max()} hours each" if cov is not None else ""),
    ])

    ui.section("Hours downloaded")
    if cov is not None:
        grid = (cov.assign(hour=cov["hours_utc"].str.split(", ")).explode("hour")
                .assign(have=1).pivot_table(index="date", columns="hour", values="have", fill_value=0))
        grid = grid.reindex(columns=[f"{h:02d}" for h in range(24)], fill_value=0)
        st.dataframe(grid.replace({1: "Yes", 0: ""}), width="stretch")
        st.caption("Yes = the hourly file for that day and hour (UTC) is in the data. Daily totals "
                   "use only the hours every day has, so days stay comparable.")

    ui.section("Spark steps")
    steps = [r for r in m.values() if "seconds" in r]
    if steps:
        st.dataframe(pd.DataFrame(steps)[["step", "seconds", "at"]], hide_index=True, width="stretch")
    st.caption("From reports/metrics/metrics.jsonl; query plans are in reports/metrics/plans/.")

    ui.section("Method")
    st.markdown(f"""
- **Trending score**: views that day ÷ mean views of the {D.C.BASELINE_DAYS} days before
  (a day without views counts as 0). At least {D.C.MIN_VIEWS} views per full day are needed.
- **Bots**: an article with more than {D.C.MAX_PEAK_SHARE:.0%} of a day's views in a single
  hour is left out of the top 20.
- **Cleaning**: desktop (`sw`) and mobile (`sw.m`) of each edition; titles percent-decoded;
  pages in any namespace of that edition (`Special:`, `Maalum:`, `ልዩ:` …) and its main page
  removed.
- **Topics**: keywords per language matched against the article's categories, the lead
  paragraph as a fallback.
- **Related articles**: Pearson correlation of hourly shares of the edition's views, computed
  from sums so that missing hours never need filling in.

Sources: Wikimedia page views (CC0) and Wikipedia articles (CC BY-SA 4.0), collected with a
User-Agent that names the group, one request at a time.
""")
