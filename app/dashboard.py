"""Trending-topics explorer: what readers read on Wikipedia, and what trends together.

    streamlit run app/dashboard.py

Reads the tables written by src.process, src.scrape and src.analysis. Pages that need the
trending list are hidden until it exists, so the app is useful at every stage of the pipeline.
"""
import sys
from pathlib import Path

import streamlit as st

ROOT = str(Path(__file__).resolve().parent.parent)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# Streamlit re-runs this file on every click but keeps imported modules in memory. After a
# code update (a git pull on Streamlit Cloud, an edit here) it would mix old copies of
# src/ and app/ with new ones ("module 'src.config' has no attribute ..."). Dropping our own
# modules makes every run import the current code; libraries stay loaded, so it stays fast.
for name in [m for m in sys.modules if m in ("src", "app") or m.startswith(("src.", "app."))]:
    del sys.modules[name]

from app import data as D                                           # noqa: E402
from app import ui                                                   # noqa: E402
from app.views import about, edition, overview, questions, related   # noqa: E402

st.set_page_config(page_title="Wikipedia trends", page_icon=":material/menu_book:",
                   layout="wide", initial_sidebar_state="expanded")
ui.inject_css()
st.logo(str(Path(__file__).with_name("static") / "logo.svg"), size="large")

have_trending = D.top20() is not None
explore = [st.Page(overview.render, title="Today", icon=":material/public:", url_path="today",
                   default=True)]
insights = []
if have_trending:
    explore += [st.Page(edition.render, title="Edition explorer", icon=":material/trending_up:",
                        url_path="explorer"),
                st.Page(related.render, title="Read together", icon=":material/hub:",
                        url_path="related")]
    insights += [st.Page(questions.topics, title="Topics", icon=":material/sell:", url_path="topics"),
                 st.Page(questions.crossing, title="Across editions", icon=":material/language:",
                         url_path="across")]
insights.append(st.Page(questions.hours, title="Reading hours", icon=":material/schedule:",
                        url_path="hours"))

nav = st.navigation({"Explore": explore, "Questions": insights,
                     "Project": [st.Page(about.render, title="About the data",
                                         icon=":material/info:", url_path="about")]})

with st.sidebar:
    st.caption("Editions: " + ", ".join(D.label(e) for e in D.C.EDITIONS))
    if D.using_snapshot():
        st.caption(":material/inventory_2: Snapshot of our results (6 to 10 Dec 2026). "
                   "The full pipeline runs locally.")
    if st.button("Reload data", icon=":material/refresh:",
                 help="Read the tables again after re-running the pipeline"):
        st.cache_data.clear()
        st.rerun()
    st.caption("Page views: Wikimedia (CC0) · Articles: Wikipedia (CC BY-SA 4.0)")

nav.run()
