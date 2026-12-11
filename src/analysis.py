"""Stage 4: the three questions, as figures (reports/figures) and tables (reports/tables).

    python -m src.analysis

The inputs are small gold tables (top 20 per edition per day, 24 hour shares per edition,
about 200 scraped articles), so pandas is enough here; Spark did the heavy work before.
"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src import config as C
from src.topics import TOPICS

TOPIC_ORDER = TOPICS + ["other"]
COLORS = dict(zip(TOPIC_ORDER, ["#2a9d8f", "#e76f51", "#e63946", "#457b9d", "#f4a261",
                                "#8d6cab", "#6a994e", "#a8a8a8", "#dcdcdc"]))

# Where each language is mostly spoken, and the UTC offset there (no daylight saving).
# English is read everywhere: we use UTC, so its "local" curve is the UTC one. French: France
# (UTC+1 in December) and West/Central Africa (mostly UTC+0 or +1).
HOME = {"en": ("worldwide", 0), "fr": ("France, West and Central Africa", 1),
        "sw": ("Tanzania, Kenya", 3), "rw": ("Rwanda", 2), "rn": ("Burundi", 2),
        "ha": ("Nigeria, Niger", 1), "yo": ("Nigeria", 1), "ig": ("Nigeria", 1),
        "am": ("Ethiopia", 3), "so": ("Somalia", 3), "zu": ("South Africa", 2),
        "ln": ("DR Congo, Congo", 1)}


def load():
    top = pd.read_parquet(C.TOP20)
    top["date"] = pd.to_datetime(top["date"]).dt.date.astype(str)
    arts = pd.read_parquet(C.ARTICLES / "articles.parquet")
    arts = arts[arts["error"].isna()]
    return top, arts


def save_table(df, name):
    C.TABLES.mkdir(parents=True, exist_ok=True)
    df.to_csv(C.TABLES / f"{name}.csv", index=False)
    (C.TABLES / f"{name}.md").write_text(df.to_markdown(index=False), encoding="utf-8")


def topic_share(top, arts):
    """(share of trending views by topic per edition, table with counts), scraped articles only."""
    t = top.merge(arts[["edition", "title", "topic"]], on=["edition", "title"])
    views = t.pivot_table(index="edition", columns="topic", values="views", aggfunc="sum",
                          fill_value=0)
    views = views[[c for c in TOPIC_ORDER if c in views]]
    share = views.div(views.sum(axis=1), axis=0)
    n = t.groupby("edition")["title"].nunique().rename("articles")
    coverage = (t.groupby("edition")["views"].sum() / top.groupby("edition")["views"].sum())
    table = (share.round(3).join(n).join(coverage.round(3).rename("share_of_top20_views_labelled"))
             .reset_index())
    return share, table


def q1_topics(top, arts):
    """Q1 figure and table."""
    share, table = topic_share(top, arts)
    save_table(table, "q1_topic_share_by_edition")

    fig, ax = plt.subplots(figsize=(8, 4.5))
    left = pd.Series(0.0, index=share.index)
    for topic in share.columns:
        ax.barh(share.index, share[topic], left=left, color=COLORS[topic], label=topic)
        left += share[topic]
    ax.set_xlabel("share of views of the labelled trending articles")
    ax.set_xlim(0, 1)
    ax.invert_yaxis()
    ax.legend(ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.14), frameon=False)
    ax.set_title("Q1. What trending articles are about, by edition")
    fig.tight_layout()
    fig.savefig(C.FIGURES / "q1_topics.png", dpi=150)
    plt.close(fig)
    return table


def shared_subjects(top, arts):
    """Every scraped subject with the editions whose top 20 it reached (via language links)."""
    ours = set(C.EDITIONS)
    rows = []
    for a in arts.itertuples():
        key = a.qid or f"{a.edition}:{a.title}"
        # an English page has no link to "en": it is the English title itself
        english = a.title if a.edition == "en" else a.en_title
        rows.append((key, english, a.edition, a.title))
        for lang, other in json.loads(a.language_links or "{}").items():
            if lang in ours:
                rows.append((key, english, lang, other.replace(" ", "_")))
    links = pd.DataFrame(rows, columns=["subject", "en_title", "edition", "title"]).drop_duplicates(
        ["subject", "edition", "title"])
    hits = top.merge(links, on=["edition", "title"])
    # one subject may be reached from two scraped pages: keep one row per subject/edition/day
    hits = hits.drop_duplicates(["subject", "edition", "date"])
    per_day = hits.groupby(["subject", "date"])["edition"].nunique()
    summary = (hits.groupby("subject")
               .agg(en_title=("en_title", "first"),
                    editions=("edition", lambda s: ", ".join(sorted(set(s)))),
                    n_editions=("edition", "nunique"),
                    first_day=("date", "min"), last_day=("date", "max"),
                    titles=("title", lambda s: " | ".join(sorted(set(s)))),
                    views=("views", "sum"))
               .join(per_day.groupby("subject").max().rename("max_editions_same_day"))
               .reset_index())
    # who noticed first: the edition(s) on the first day
    first = hits.merge(summary[["subject", "first_day"]], on="subject")
    first = (first[first["date"] == first["first_day"]].groupby("subject")["edition"]
             .agg(lambda s: ", ".join(sorted(set(s)))).rename("first_editions"))
    summary = (summary.join(first, on="subject")
               .sort_values(["n_editions", "views"], ascending=False))
    return summary


def q2_shared_events(top, arts):
    """Q2 figure and table: subjects in the top 20 of more than one edition."""
    summary = shared_subjects(top, arts)
    save_table(summary, "q2_subjects_in_several_editions")
    multi = summary[summary["n_editions"] > 1]

    fig, ax = plt.subplots(figsize=(8, 4))
    counts = summary["n_editions"].value_counts().sort_index()
    ax.bar(counts.index.astype(str), counts.values, color="#457b9d")
    ax.set_xlabel("number of editions where the subject was in the daily top 20")
    ax.set_ylabel("subjects")
    ax.set_title("Q2. Most trending subjects are local; a few cross editions")
    fig.tight_layout()
    fig.savefig(C.FIGURES / "q2_editions_per_subject.png", dpi=150)
    plt.close(fig)
    return summary, multi


def hour_profile(h):
    """Per edition: peak and quietest hour in UTC and local time, mobile share, total views."""
    allp = h[h["platform"] == "all"]
    rows = []
    for ed, g in allp.groupby("edition", observed=True):
        # only the hours in the data: a missing hour is unknown, not zero views (a zero
        # would make it the "quietest hour" and the peak/quietest ratio explode)
        g = g.set_index("hour")["share"].sort_index()
        mob = h[(h["edition"] == ed) & (h["platform"] == "mobile")]["views"].sum()
        where, offset = HOME.get(ed, ("?", 0))
        peak = int(g.idxmax())
        trough = int(g.idxmin())
        rows.append({"edition": ed, "language": C.EDITIONS[ed]["language"], "spoken_in": where,
                     "peak_hour_utc": peak, "peak_local": (peak + offset) % 24,
                     "quietest_hour_utc": trough, "quietest_local": (trough + offset) % 24,
                     "peak_to_trough": round(g.max() / max(g.min(), 1e-9), 1),
                     "mobile_share": round(mob / allp[allp["edition"] == ed]["views"].sum(), 3),
                     "total_views": int(allp[allp["edition"] == ed]["views"].sum())})
    return pd.DataFrame(rows).sort_values("peak_hour_utc")


def q3_hours():
    """Q3 figure and table."""
    h = pd.read_parquet(C.HOUR_SHARE)
    table = hour_profile(h)
    save_table(table, "q3_hour_of_day")

    eds = table["edition"].tolist()
    fig, axes = plt.subplots(2, (len(eds) + 1) // 2, figsize=(12, 5), sharex=True, sharey=True)
    for ax, ed in zip(axes.flat, eds):
        for platform, color in (("desktop", "#e76f51"), ("mobile", "#457b9d")):
            g = h[(h["edition"] == ed) & (h["platform"] == platform)].sort_values("hour")
            ax.plot(g["hour"], g["share"] * 100, color=color, label=platform)
        ax.set_title(f"{ed} ({HOME.get(ed, ('?', 0))[0]})", fontsize=9)
        ax.set_xticks([0, 6, 12, 18, 23])
    for ax in axes.flat[len(eds):]:
        ax.axis("off")
    axes.flat[0].legend(fontsize=8)
    fig.supxlabel("hour of the day (UTC)")
    fig.supylabel("% of the edition's views")
    fig.suptitle("Q3. When each edition is read")
    fig.tight_layout()
    fig.savefig(C.FIGURES / "q3_hour_of_day.png", dpi=150)
    plt.close(fig)
    return table


if __name__ == "__main__":
    C.FIGURES.mkdir(parents=True, exist_ok=True)
    top, arts = load()
    print(q1_topics(top, arts).to_string())
    summary, multi = q2_shared_events(top, arts)
    print(multi.head(20).to_string())
    print(q3_hours().to_string())
