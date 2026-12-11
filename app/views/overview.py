"""Today: every edition's top stories on one screen."""
import streamlit as st

from app import data as D
from app import ui
from src.analysis import shared_subjects


def pick_date(dates, key):
    """Day picker: one button per scored day, latest selected first."""
    choice = st.segmented_control("Day", dates, default=dates[-1], format_func=D.nice_date,
                                  key=key, label_visibility="collapsed")
    return choice or dates[-1]                 # clicking the active day clears it


def render():
    top = D.top20()
    cov = D.coverage()
    days = len(cov) if cov is not None else 0
    names = [D.language(e) for e in D.C.EDITIONS]
    pills = [" · ".join(names), f"{days} days of hourly page views"]
    if cov is not None:
        pills.append(f"{D.nice_date(cov['date'].min())} → {D.nice_date(cov['date'].max())}")
    ui.hero("What Africa reads on Wikipedia",
            f"What readers of {', '.join(names[:-1])} and {names[-1]} Wikipedia look for, "
            "and which stories trend in several languages at once.", pills)

    if top is None:
        ui.note(f"No trending list yet. A trending score compares a day with the "
                f"{D.C.BASELINE_DAYS} days before it, so it needs {D.C.BASELINE_DAYS + 1} days "
                f"of data; there are {days} so far. Download more hours, run "
                "`python -m src.process`, then press Reload data. Meanwhile, see Reading hours "
                "and About the data.")
        if cov is not None:
            st.dataframe(cov, hide_index=True, width="stretch",
                         column_config={"hours": "hours downloaded",
                                        "hours_utc": "hours of the day (UTC)"})
        ui.footer()
        return

    dates = sorted(top["date"].unique())
    date = pick_date(dates, "overview_date")
    day = top[top["date"] == date]
    arts = D.articles()
    subjects = shared_subjects(top[D.TOP_COLUMNS], arts) if arts is not None else None
    crossing = 0 if subjects is None else int((subjects["n_editions"] > 1).sum())
    best = day.loc[day["score"].idxmax()]
    ui.kpis([
        ("Views of the trending lists", ui.fmt_int(day["views"].sum()), D.nice_date(date)),
        ("Biggest jump", f"×{best['score']:.0f}",
         f"{D.pretty(best['title'])} ({best['edition']})"),
        ("Read on mobile", f"{day['mobile_views'].sum() / max(day['views'].sum(), 1):.0%}",
         "of those views"),
        ("Stories in 2+ languages", crossing if subjects is not None else "—", "this week"),
    ])

    all_days = cov["date"].tolist() if cov is not None else dates
    highlight = all_days.index(date) if date in all_days else None
    cards = []
    for ed in D.C.EDITIONS:
        rows = day[day["edition"] == ed].sort_values("rank").head(5).to_dict("records")
        spark = D.daily_series(ed, (rows[0]["title"],)).get(rows[0]["title"], []) if rows else []
        cards.append(ui.edition_card(ed, rows, D.language(ed), D.region(ed), D.edition_color(ed),
                                     spark, highlight))
    ui.grid(cards)
    st.caption("The line under each number one is its daily views over the whole week; the dot "
               "is the day shown. ×N = that day's views divided by the mean of the 3 days before.")

    if subjects is not None:
        multi = subjects[subjects["n_editions"] > 1].head(6)
        ui.section("Stories that crossed language borders")
        if multi.empty:
            st.caption("No subject was in the top 20 of more than one edition.")
        else:
            cards = []
            for r in multi.itertuples():
                name = D.pretty(r.en_title) if isinstance(r.en_title, str) else r.titles.split(" | ")[0]
                dots = "".join(f'<span class="legend-dot" style="background:{D.edition_color(e)}"></span>'
                               for e in r.editions.split(", "))
                cards.append(
                    f'<div class="card"><div class="eyebrow">{r.n_editions} editions · '
                    f'{ui.escape(D.nice_date(r.first_day))} → {ui.escape(D.nice_date(r.last_day))}</div>'
                    f'<div class="c-title">{ui.escape(D.pretty(name))}</div>'
                    f'<div class="muted">{dots}{ui.escape(r.editions)} · first: '
                    f'{ui.escape(r.first_editions)}</div>'
                    f'<div class="c-stats"><span><b>{ui.fmt_int(r.views)}</b> views in the top 20s'
                    f'</span></div></div>')
            ui.grid(cards)
    ui.footer()
