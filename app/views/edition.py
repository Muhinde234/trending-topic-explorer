"""Edition explorer: trending(edition, date, k) with a podium, a table and article details."""
import altair as alt
import pandas as pd
import streamlit as st

from app import data as D
from app import ui
from app.views.overview import pick_date


def pick_edition(top):
    editions = list(D.C.EDITIONS)                       # en, sw, fr: always all three
    current = st.session_state.get("edition", editions[0])
    choice = st.pills("Edition", editions, default=current if current in editions else editions[0],
                      format_func=D.language, key="edition_pills", label_visibility="collapsed")
    st.session_state["edition"] = choice or current     # clicking the active pill clears it
    return st.session_state["edition"]


def week_chart(edition, title, date, color):
    """Daily views over every day in the data, the chosen day highlighted, usual level dashed."""
    days = D.coverage()["date"].tolist()
    views = D.daily_series(edition, (title,)).get(title, [0] * len(days))
    df = pd.DataFrame({"date": days, "views": views})
    scored = D.article_days(edition, title)[["date", "baseline", "score"]]
    scored["date"] = scored["date"].dt.date.astype(str)
    df = df.merge(scored, on="date", how="left")
    df["day"] = df["date"].map(D.nice_date)
    df["chosen"] = df["date"] == date
    order = df["day"].tolist()
    bars = alt.Chart(df).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
        x=alt.X("day:N", sort=order, title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("views:Q", title="views per day"),
        color=alt.condition("datum.chosen", alt.value(color), alt.value("#94a3b8")),
        tooltip=["day", alt.Tooltip("views:Q", format=","),
                 alt.Tooltip("baseline:Q", format=",.0f", title="usual"),
                 alt.Tooltip("score:Q", format=".1f", title="jump ×")])
    usual = alt.Chart(df.dropna(subset=["baseline"])).mark_line(
        color="#e76f51", strokeDash=[5, 4], point=alt.OverlayMarkDef(color="#e76f51")).encode(
        x=alt.X("day:N", sort=order), y="baseline:Q")
    return (bars + usual).properties(height=210, title="Each day, and its usual level (dashed)")


def hour_chart(edition, title, date, color):
    hv = D.article_hours(edition, title)
    start = pd.Timestamp(date)
    band = alt.Chart(pd.DataFrame({"a": [start], "b": [start + pd.Timedelta(days=1)]})).mark_rect(
        color=color, opacity=.08).encode(x="a:T", x2="b:T")
    area = alt.Chart(hv).mark_area(
        line={"color": color}, color=alt.Gradient(
            gradient="linear", x1=1, x2=1, y1=1, y2=0,
            stops=[alt.GradientStop(color="rgba(0,0,0,0)", offset=0),
                   alt.GradientStop(color=color, offset=1)]), opacity=.55).encode(
        x=alt.X("time:T", title=None, axis=alt.Axis(format="%a %d", tickCount="day")),
        y=alt.Y("views:Q", title="views per hour"),
        tooltip=[alt.Tooltip("time:T", format="%a %d %b, %H:00 UTC"), "views:Q"])
    return (band + area).properties(height=210, title="Hour by hour (UTC), the day shown shaded")


def render():
    top = D.top20()
    if top is None:
        ui.note("No trending list yet: run `python -m src.process`, then press Reload data.")
        return
    edition = pick_edition(top)
    color = D.edition_color(edition)
    dates = sorted(top.loc[top["edition"] == edition, "date"].unique())
    if not dates:
        ui.note(D.missing_note(edition))
        return
    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
    with c1:
        date = pick_date(dates, f"date_{edition}")
    with c2:
        k = st.segmented_control("Articles shown", [5, 10, 20], default=10, key="k",
                                 format_func=lambda n: f"Top {n}", label_visibility="collapsed") or 10

    day = top[(top["edition"] == edition) & (top["date"] == date)].sort_values("rank").head(k)
    labelled = day["topic"] != D.NOT_SCRAPED
    main_topic = day.loc[labelled, "topic"].mode()
    ui.html(f'<h2 style="margin:.6rem 0 0"><span class="legend-dot" style="background:{color};'
            f'width:.9rem;height:.9rem"></span>{ui.escape(D.language(edition))} Wikipedia</h2>'
            f'<div class="muted">Mostly read in {ui.escape(D.region(edition))} · '
            f'{ui.escape(D.nice_date(date))} · code <code>{ui.escape(edition)}</code></div>')
    best = day.loc[day["score"].idxmax()]
    ui.kpis([
        ("Biggest jump", f"×{best['score']:.1f}", D.pretty(best["title"])),
        ("Views of these articles", ui.fmt_int(day["views"].sum()), "desktop + mobile"),
        ("Read on mobile", f"{day['mobile_views'].sum() / max(day['views'].sum(), 1):.0%}",
         "of those views"),
        ("Main topic", main_topic.iloc[0] if len(main_topic) else "—",
         f"{int(labelled.sum())} of {len(day)} articles labelled"),
    ])

    spark = D.daily_series(edition, tuple(day["title"]))
    days = D.coverage()["date"].tolist()
    highlight = days.index(date) if date in days else None
    ui.section("Top 3")
    cards = [ui.podium_card(edition, r, color, spark.get(r["title"], []), highlight,
                            when=f"trending · {D.nice_date(date)}")
             for r in day.head(3).to_dict("records")]
    ui.html(f'<div class="podium3">{"".join(cards)}</div>')

    ui.section(f"Top {len(day)}")
    table = day.assign(
        article=day["title"].map(D.pretty),
        week=day["title"].map(lambda t: spark.get(t, [])),
        link=[D.wiki_url(edition, t) for t in day["title"]],
        lead=day["lead"].map(ui.clean_lead).str.slice(0, 160))
    st.dataframe(
        table[["rank", "article", "topic", "views", "baseline", "score", "week", "lead", "link"]],
        hide_index=True, width="stretch", height=35 * (len(table) + 1) + 3,
        column_config={
            "rank": st.column_config.NumberColumn("#", width=40),
            "article": st.column_config.TextColumn("Article", width="medium"),
            "topic": st.column_config.TextColumn("Topic", width=110),
            "views": st.column_config.NumberColumn("Views", format="localized", width=80),
            "baseline": st.column_config.NumberColumn(
                "Usual", format="%.0f", width=70, help=f"mean of the {D.C.BASELINE_DAYS} days before"),
            "score": st.column_config.ProgressColumn("Jump", format="×%.1f", min_value=0, width=120,
                                                     max_value=float(table["score"].max())),
            "week": st.column_config.LineChartColumn("Daily views, whole week", width="medium"),
            "lead": st.column_config.TextColumn("Lead paragraph", width="large"),
            "link": st.column_config.LinkColumn("", display_text="Open ↗", width=70),
        })

    ui.section("Article in detail")
    pick = st.selectbox("Article", day["title"], format_func=D.pretty, label_visibility="collapsed")
    row = day[day["title"] == pick].iloc[0]
    left, right = st.columns([2, 3], gap="large")
    with left:
        ui.html(ui.article_card(edition, row.to_dict(),
                                eyebrow=f"#{int(row['rank'])} · {D.nice_date(date)}"))
        cats = row["categories"]
        if cats is not None and not isinstance(cats, float) and len(cats):
            st.caption("Categories: " + " · ".join(cats))
        if pd.notna(row["n_languages"]):                  # missing if not scraped
            st.caption(f"Also in {int(row['n_languages'])} other Wikipedias")
    with right:
        st.altair_chart(week_chart(edition, pick, date, color), width="stretch")
        st.altair_chart(hour_chart(edition, pick, date, color), width="stretch")
    ui.footer()
