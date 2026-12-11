"""related(article): articles read at the same moments, computed in Spark on demand."""
import altair as alt
import pandas as pd
import streamlit as st

from app import data as D
from app import ui


def render():
    st.title("Read together")
    st.caption("Articles whose hourly views rise and fall with the chosen one: Pearson "
               "correlation of each article's share of its edition's views, hour by hour, "
               "computed in Spark over every hourly series.")
    if not D.full_data():
        ui.note("Read together runs Spark over every hourly series (3.5 GB for the three "
                "editions), so it only works where the full data is: on our computer, with "
                "`streamlit run app/dashboard.py` after the pipeline. This online copy holds a "
                "small snapshot of the results.")
        return
    top = D.top20()
    if top is None:
        ui.note("No trending list yet: run `python -m src.process`, then press Reload data.")
        return
    editions = list(D.C.EDITIONS)
    c1, c2 = st.columns([1, 2])
    edition = c1.selectbox("Edition", editions, format_func=D.label,
                           index=editions.index(st.session_state.get("edition", editions[0]))
                           if st.session_state.get("edition") in editions else 0)
    choices = (top[top["edition"] == edition].sort_values(["date", "rank"], ascending=[False, True])
               .drop_duplicates("title")["title"].tolist())
    if not choices:
        ui.note(D.missing_note(edition))
        return
    target = c2.selectbox("Article (this week's trending)", choices, format_func=D.pretty)
    with st.expander("Options"):
        o1, o2, o3 = st.columns(3)
        k = o1.number_input("How many", 3, 30, 10)
        min_views = o2.number_input("Minimum views in the week", 10, 10_000, 100, step=50,
                                    help="Small articles reach a high r by chance")
        same = o3.toggle("Same edition only", True)

    key = (edition, target, int(k), int(min_views), same)
    if st.button("Find related articles", type="primary"):
        with st.spinner("Spark is computing correlations. The first run starts Spark and reads "
                        "the edition's hourly data: up to a few minutes for English."):
            try:
                st.session_state["related"] = (key, D.related(*key))
            except ValueError as e:          # e.g. the article has too few views for a series
                ui.note(str(e))
                return
            except Exception as e:           # Spark failed twice: short message, details folded
                st.error("Spark could not compute this. Press the button again; if it keeps "
                         "failing, restart the dashboard.")
                with st.expander("Technical details"):
                    st.code(str(e)[:3000])
                return
    saved = st.session_state.get("related")
    if not saved or saved[0] != key:
        ui.note("Choose an article and press the button. The first run takes a little "
                "longer because Spark has to start.")
        return

    rel = saved[1].copy()
    rel["article"] = rel["title"].map(D.pretty)
    rel["edition"] = rel["edition"].map(D.language)
    st.dataframe(rel[["article", "edition", "topic", "views", "r"]], hide_index=True, width="stretch",
                 column_config={"r": st.column_config.ProgressColumn(
                     "Correlation r", min_value=-1, max_value=1, format="%.2f"),
                     "views": st.column_config.NumberColumn("Views in the week", format="localized")})
    st.caption(f"Over {rel.attrs.get('hours', '?')} hours. Close to 1: read at the same moments.")

    same_edition = saved[1][saved[1]["edition"] == edition]["title"].head(3).tolist()
    series = []
    for t in [target] + same_edition:
        s = D.article_hours(edition, t)
        if not s.empty:
            s["views"] = s["views"] / max(s["views"].max(), 1)
            series.append(s.assign(article=D.pretty(t), main=t == target))
    if series:
        st.altair_chart(alt.Chart(pd.concat(series)).mark_line().encode(
            x=alt.X("time:T", title="hour (UTC)"),
            y=alt.Y("views:Q", title="views, scaled to each article's peak"),
            color=alt.Color("article:N", title=None, legend=alt.Legend(orient="top")),
            strokeWidth=alt.condition("datum.main", alt.value(3.2), alt.value(1.3)),
        ).properties(height=320).interactive(), width="stretch")
