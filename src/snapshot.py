"""Copy the small result tables the dashboard needs into app/snapshot/ (committed to git).

    python -m src.snapshot

The full data (6 GB of raw files, 3.5 GB of Parquet) never goes in the repository, so a
deployed copy of the dashboard (Streamlit Community Cloud) has no data/ folder. It reads
this snapshot instead: about 350 KB of gold tables and scraped articles. Re-run this after
every pipeline run, then commit app/snapshot/.
"""
import shutil

import pandas as pd

from src import config as C

SNAPSHOT = C.ROOT / "app" / "snapshot"


def coverage():
    """Which hours of each day are in the data, read from the smallest edition's folders."""
    sizes = {e: sum(f.stat().st_size for f in C.HOURLY.glob(f"date=*/edition={e}/*.parquet"))
             for e in C.EDITIONS}
    smallest = min((e for e in sizes if sizes[e] > 0), key=sizes.get)
    dh = pd.read_parquet(C.HOURLY, columns=["date", "hour"],
                         filters=[("edition", "=", smallest)]).drop_duplicates()
    dh["date"] = dh["date"].astype(str)
    return dh.sort_values(["date", "hour"]).reset_index(drop=True)


def main():
    SNAPSHOT.mkdir(parents=True, exist_ok=True)
    tables = {
        "top20.parquet": C.TOP20,
        "hour_share.parquet": C.HOUR_SHARE,
        "top_hourly.parquet": C.TOP_HOURLY,
        "top_daily.parquet": C.TOP_DAILY,
        "articles.parquet": C.ARTICLES / "articles.parquet",
    }
    for name, source in tables.items():
        df = pd.read_parquet(source)
        if "edition" in df:
            df["edition"] = df["edition"].astype(str)
            df = df[df["edition"].isin(list(C.EDITIONS))]
        df.to_parquet(SNAPSHOT / name, index=False)
    coverage().to_parquet(SNAPSHOT / "coverage.parquet", index=False)
    shutil.copy(C.METRICS / "metrics.jsonl", SNAPSHOT / "metrics.jsonl")
    total = sum(f.stat().st_size for f in SNAPSHOT.iterdir())
    print(f"snapshot written to {SNAPSHOT}: {total / 1024:.0f} KB")
    for f in sorted(SNAPSHOT.iterdir()):
        print(f"  {f.name:22s} {f.stat().st_size / 1024:7.1f} KB")


if __name__ == "__main__":
    main()
