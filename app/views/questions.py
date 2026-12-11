"""The three questions of Stage 4, one page each."""
import altair as alt
import streamlit as st

from app import data as D
from app import ui
from src.analysis import HOME, hour_profile, shared_subjects, topic_share

def edition_scale(editions):
    """Colour each language as everywhere else in the app."""
    return alt.Scale(domain=[D.language(e) for e in editions],
                     range=[D.edition_color(e) for e in editions])


TOPIC_SCALE = alt.Scale(domain=D.TOPIC_ORDER + [D.NOT_SCRAPED],
                        range=[D.TOPIC_COLORS[t] for t in D.TOPIC_ORDER + [D.NOT_SCRAPED]])


def topics():
    st.title("What each edition reads")
    st.caption("Q1 · Topic of the trending articles, as a share of their views over the week.")
    top, arts = D.top20(), D.articles()
    if top is None:
        ui.note("No trending list yet: run `python -m src.process`, then press Reload data.")
        return
    if arts is None:
        ui.note("Topics come from the scraped articles: run `python -m src.scrape`, then reload.")
        return
    share, table = topic_share(top[D.TOP_COLUMNS], arts)
    long = share.reset_index().melt("edition", var_name="topic", value_name="share")
    long["language"] = long["edition"].map(D.language)
    long["order"] = long["topic"].map(D.TOPIC_ORDER.index)
    order = [D.language(e) for e in share.index]
    st.altair_chart(alt.Chart(long).mark_bar(cornerRadius=2).encode(
        y=alt.Y("language:N", title=None, sort=order),
        x=alt.X("share:Q", stack="normalize", axis=alt.Axis(format="%", tickCount=5), title=None),
        color=alt.Color("topic:N", scale=TOPIC_SCALE, legend=alt.Legend(orient="top", title=None)),
        order="order:Q",
        tooltip=["language", "topic", alt.Tooltip("share:Q", format=".0%")],
    ).properties(height=56 * len(share) + 70), width="stretch")
    ui.note("Each bar rests on about 20 labelled articles per edition, so one big story can "
            "move a small edition's bar a lot. Topics come from category keywords: check "
            "a sample by hand before quoting a number.")

    ui.section("Day by day")
    editions = list(D.C.EDITIONS)
    edition = st.pills("Edition", editions, default=editions[0], format_func=D.language,
                       key="topics_edition") or editions[0]
    if edition not in share.index:
        ui.note(D.missing_note(edition))
        return
    e = top[top["edition"] == edition].assign(day=lambda d: d["date"].map(D.nice_date))
    st.altair_chart(alt.Chart(e).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        x=alt.X("day:N", title=None, sort=[D.nice_date(d) for d in sorted(e["date"].unique())],
                axis=alt.Axis(labelAngle=0)),
        y=alt.Y("sum(views):Q", title="views of the top 20"),
        color=alt.Color("topic:N", scale=TOPIC_SCALE, legend=None),
        order=alt.Order("topic:N"),
        tooltip=["day", "topic", alt.Tooltip("sum(views):Q", title="views", format=","),
                 alt.Tooltip("count():Q", title="articles")],
    ).properties(height=280), width="stretch")
    with st.expander("Table: share of trending views by topic"):
        pct = {t: st.column_config.NumberColumn(t, format="percent") for t in D.TOPIC_ORDER}
        st.dataframe(table, hide_index=True, width="stretch", column_config={
            **pct, "edition": "Edition", "articles": "Articles labelled",
            "share_of_top20_views_labelled": st.column_config.NumberColumn(
                "Views covered", format="percent", help="share of the top-20 views that were scraped")})


def crossing():
    st.title("Stories across borders")
    st.caption("Q2 · Subjects in the daily top 20 of more than one edition, matched through "
               "each scraped article's language links and Wikidata id.")
    top, arts = D.top20(), D.articles()
    if top is None:
        ui.note("No trending list yet: run `python -m src.process`, then press Reload data.")
        return
    if arts is None:
        ui.note("Matching needs the scraped language links: run `python -m src.scrape`, then reload.")
        return
    subjects = shared_subjects(top[D.TOP_COLUMNS], arts)
    most = int(subjects["n_editions"].max())
    ui.kpis([
        ("Subjects checked", len(subjects), "scraped trending articles"),
        ("In 2+ editions", int((subjects["n_editions"] > 1).sum()), "same subject, different languages"),
        ("Widest story", f"{most} editions",
         D.pretty(subjects.iloc[0]["en_title"]) if isinstance(subjects.iloc[0]["en_title"], str) else ""),
    ])
    n_min = st.slider("Show subjects in at least this many editions", 1, max(2, most), min(2, most))
    multi = subjects[subjects["n_editions"] >= n_min].copy()
    multi["subject"] = [D.pretty(t) if isinstance(t, str) else s
                        for t, s in zip(multi["en_title"], multi["titles"])]

    if not multi.empty:
        # one dot per subject and edition that had it in its top 20
        timeline = multi[["subject", "first_day", "last_day", "n_editions", "editions"]]
        timeline = timeline.assign(edition=timeline["editions"].str.split(", ")).explode("edition")
        timeline["language"] = timeline["edition"].map(D.language)
        height = 26 * multi["subject"].nunique() + 50
        st.altair_chart(alt.Chart(timeline).mark_circle(size=140, opacity=.85).encode(
            y=alt.Y("subject:N", title=None, sort=alt.SortField("n_editions", order="descending")),
            x=alt.X("language:N", title=None, axis=alt.Axis(orient="top", labelAngle=0)),
            color=alt.Color("language:N", scale=edition_scale(list(D.C.EDITIONS)), legend=None),
            tooltip=["subject", "language", alt.Tooltip("first_day", title="first day"),
                     alt.Tooltip("last_day", title="last day")],
        ).properties(height=height), width="stretch")

    shown = multi.assign(first_day=multi["first_day"].map(D.nice_date),
                         last_day=multi["last_day"].map(D.nice_date))
    st.dataframe(shown[["subject", "n_editions", "max_editions_same_day", "editions",
                        "first_editions", "first_day", "last_day", "views"]],
                 hide_index=True, width="stretch",
                 column_config={"subject": "Subject", "n_editions": "Editions",
                                "max_editions_same_day": "Same day (max)", "editions": "Which",
                                "first_editions": "Noticed first by", "first_day": "First day",
                                "last_day": "Last day",
                                "views": st.column_config.NumberColumn("Views", format="localized")})
    ui.note("A subject is only found if at least one of its pages was scraped, so the count "
            "of shared stories is a lower bound.")


def hours():
    st.title("When each edition is read")
    st.caption("Q3 · Share of an edition's views in each hour of the day, averaged over the "
               "days downloaded.")
    shares = D.hour_shares()
    if shares is None:
        ui.note("Run `python -m src.process` first.")
        return
    editions = list(D.C.EDITIONS)
    have = set(shares["edition"])
    c1, c2, c3 = st.columns([2.2, 1.4, 1], vertical_alignment="bottom")
    pick = c1.segmented_control(
        "Editions", ["all"] + editions, default="all", key="hours_editions",
        format_func=lambda e: "All editions" if e == "all" else D.language(e)) or "all"
    platform = c2.segmented_control("Platform", ["all", "mobile", "desktop"], default="all",
                                    format_func=str.capitalize, key="hours_platform") or "all"
    local = c3.toggle("Local time", help="Shift by the UTC offset of the main country: "
                      + "; ".join(f"{D.language(e)}: {HOME[e][0]} UTC+{HOME[e][1]}"
                                  for e in editions if e in HOME))
    if pick != "all" and pick not in have:
        ui.note(D.missing_note(pick))
        return
    chosen = [e for e in editions if e in have] if pick == "all" else [pick]
    waiting = [D.language(e) for e in editions if e not in have]
    if pick == "all" and waiting:
        st.caption(f"No data yet for {' and '.join(waiting)}: they appear after the next "
                   "`python -m src.process`.")
    h = shares[(shares["platform"] == platform) & shares["edition"].isin(chosen)].copy()
    h["language"] = h["edition"].map(D.language)
    if local:
        h["hour"] = (h["hour"] + h["edition"].map(lambda e: HOME.get(e, ("", 0))[1])) % 24
    n_hours = h["hour"].nunique()
    line = alt.Chart(h).mark_line(point=True, strokeWidth=2.2).encode(
        x=alt.X("hour:Q", scale=alt.Scale(domain=[0, 23]), axis=alt.Axis(tickCount=12),
                title="hour of the day (" + ("local" if local else "UTC") + ")"),
        y=alt.Y("share:Q", axis=alt.Axis(format="%"), title="share of the edition's views"),
        color=alt.Color("language:N", title=None, scale=edition_scale(chosen),
                        legend=alt.Legend(orient="top")),
        tooltip=["language", "hour", alt.Tooltip("share:Q", format=".1%")])
    evening = alt.Chart({"values": [{"a": 18, "b": 22}]}).mark_rect(opacity=.07, color="#0e7490").encode(
        x="a:Q", x2="b:Q")
    st.altair_chart(((evening + line) if local else line).properties(height=400).interactive(),
                    width="stretch")
    if n_hours < 24:
        ui.note(f"Only {n_hours} hours of the day are in the data so far, so the curves join "
                "the hours we have. They fill in as more hours are downloaded.")
    hour = st.column_config.NumberColumn
    st.dataframe(hour_profile(shares[shares["edition"].isin(chosen)]).drop(columns=["edition"]), hide_index=True, width="stretch",
                 column_config={
                     "language": "Edition", "spoken_in": "Mostly spoken in",
                     "peak_hour_utc": hour("Peak (UTC)", format="%02d:00"),
                     "peak_local": hour("Peak (local)", format="%02d:00"),
                     "quietest_hour_utc": hour("Quietest (UTC)", format="%02d:00"),
                     "quietest_local": hour("Quietest (local)", format="%02d:00"),
                     "peak_to_trough": hour("Peak ÷ quietest", format="×%.1f"),
                     "mobile_share": st.column_config.ProgressColumn(
                         "Mobile share", min_value=0, max_value=1, format="percent"),
                     "total_views": hour("Views", format="localized")})
    st.caption("If readers live where we think, the peak falls in the local evening (shaded "
               "18:00 to 22:00 in local time). An odd local peak points to readers elsewhere or to "
               "automated traffic; a very high desktop share is a hint of the second.")
