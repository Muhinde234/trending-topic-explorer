"""Look and feel: one stylesheet and small HTML components.

Colours are semi-transparent or inherit the text colour, so the same components work in
Streamlit's light and dark themes. Every piece of text from Wikipedia goes through
html.escape before it is put in HTML.
"""
import re
from html import escape

import streamlit as st

from app.data import TOPIC_COLORS, pretty, wiki_url

CSS = """
<style>
.block-container {padding-top: 3.2rem; padding-bottom: 3rem; max-width: 1280px;}
h1, h2, h3 {letter-spacing: -0.01em;}
[data-testid="stVegaLiteChart"] {margin-bottom: .6rem;}
[data-testid="stSidebarHeader"] {padding-bottom: .5rem;}

.hero {padding: 1.5rem 1.75rem; border-radius: 18px; color: #fff; margin-bottom: 1.25rem;
       background: linear-gradient(120deg, #0f766e 0%, #0e7490 50%, #1d4ed8 100%);}
.hero h1 {color: #fff; font-size: 2rem; margin: 0; padding: 0;}
.hero p {margin: .35rem 0 0; opacity: .92; font-size: 1rem;}
.hero .pill {display: inline-block; margin: .75rem .4rem 0 0; padding: .2rem .7rem;
             border-radius: 999px; background: rgba(255,255,255,.18); font-size: .8rem;}

.kpis {display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px;
       margin: .25rem 0 1rem;}
.kpi {border: 1px solid rgba(128,128,128,.22); border-radius: 14px; padding: .85rem 1rem;
      background: rgba(128,128,128,.05);}
.kpi .k-label {font-size: .72rem; text-transform: uppercase; letter-spacing: .06em; opacity: .65;}
.kpi .k-value {font-size: 1.55rem; font-weight: 700; line-height: 1.25; margin-top: .15rem;
               overflow: hidden; text-overflow: ellipsis; white-space: nowrap;}
.kpi .k-sub {font-size: .8rem; opacity: .7;}

.grid {display: grid; grid-template-columns: repeat(auto-fill, minmax(255px, 1fr)); gap: 14px;}
.card {border: 1px solid rgba(128,128,128,.22); border-radius: 14px; padding: 1rem 1.1rem;
       background: rgba(128,128,128,.04); display: flex; flex-direction: column; gap: .4rem;
       transition: border-color .15s, transform .15s;}
.card:hover {border-color: rgba(14,116,144,.7); transform: translateY(-1px);}
.card .eyebrow {font-size: .72rem; text-transform: uppercase; letter-spacing: .06em; opacity: .6;}
.card .c-title {font-size: 1.05rem; font-weight: 700; line-height: 1.3;}
.card .c-title a {color: inherit; text-decoration: none;}
.card .c-title a:hover {text-decoration: underline;}
.card .c-lead {font-size: .84rem; opacity: .78; line-height: 1.45;
               display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden;}
.card .c-stats {display: flex; gap: .9rem; font-size: .82rem; opacity: .85; margin-top: auto;}
.card .c-stats b {font-weight: 700;}
.card.empty {opacity: .55; justify-content: center;}

.podium .card {border-width: 1px; border-top: 4px solid var(--accent, #0e7490);}
.rank {font-size: 2rem; font-weight: 800; opacity: .25; line-height: 1;}

.chip {display: inline-block; padding: .08rem .55rem; border-radius: 999px; font-size: .7rem;
       font-weight: 600; color: #fff; letter-spacing: .02em; width: fit-content;}
.muted {opacity: .65; font-size: .85rem;}
.section {margin: 1.6rem 0 .5rem; font-size: 1.15rem; font-weight: 700;}
.note {border-left: 3px solid #0e7490; padding: .5rem .9rem; background: rgba(14,116,144,.07);
       border-radius: 0 8px 8px 0; font-size: .88rem; margin: .5rem 0 1rem;}

/* landing page: one card per edition */
.ed-card {border: 1px solid rgba(128,128,128,.22); border-radius: 16px; overflow: hidden;
          background: rgba(128,128,128,.035); display: flex; flex-direction: column;}
.ed-head {padding: .8rem 1.1rem .7rem; border-top: 5px solid var(--ed); display: flex;
          justify-content: space-between; align-items: baseline;}
.ed-name {font-weight: 800; font-size: 1.1rem;}
.ed-name small {font-weight: 500; opacity: .6; font-size: .8rem; margin-left: .3rem;}
.ed-meta {font-size: .75rem; opacity: .6;}
.ed-top {padding: .2rem 1.1rem .8rem; display: flex; flex-direction: column; gap: .35rem;}
.ed-top .label {font-size: .7rem; text-transform: uppercase; letter-spacing: .07em;
                color: var(--ed); font-weight: 700;}
.ed-top .big {font-size: 1.25rem; font-weight: 800; line-height: 1.25;}
.ed-top .big a {color: inherit; text-decoration: none;}
.ed-top .big a:hover {text-decoration: underline;}
.ed-top .row {display: flex; align-items: center; gap: .6rem; flex-wrap: wrap;
              font-size: .82rem; opacity: .85;}
.spark {display: block; width: 100%; height: 46px; margin-top: .2rem;}
.ed-list {border-top: 1px solid rgba(128,128,128,.18); padding: .45rem 1.1rem .75rem;}
.ed-item {display: grid; grid-template-columns: 1.4rem 1fr auto; gap: .5rem; align-items: baseline;
          padding: .28rem 0; font-size: .86rem; border-bottom: 1px dashed rgba(128,128,128,.16);}
.ed-item:last-child {border-bottom: none;}
.ed-item .n {opacity: .45; font-weight: 700;}
.ed-item a {color: inherit; text-decoration: none; overflow: hidden; text-overflow: ellipsis;
            white-space: nowrap;}
.ed-item a:hover {text-decoration: underline;}
.ed-item .x {font-variant-numeric: tabular-nums; font-weight: 700; color: var(--ed);}
/* edition explorer: top 3 */
.podium3 {display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px;}
@media (max-width: 900px) {.podium3 {grid-template-columns: 1fr;}}
.pcard {border: 1px solid rgba(128,128,128,.2); border-radius: 18px; overflow: hidden;
        background: rgba(128,128,128,.035); display: flex; flex-direction: column;
        padding: 1.1rem 1.25rem 0; gap: .55rem; transition: border-color .15s, box-shadow .15s;}
.pcard:hover {border-color: var(--ed); box-shadow: 0 6px 24px -12px var(--ed);}
.p-top {display: flex; align-items: baseline; justify-content: space-between;}
.p-rank {font-size: 2.4rem; font-weight: 800; line-height: 1; color: var(--ed);
         font-variant-numeric: tabular-nums;}
.p-rank::before {content: "#"; font-size: 1.1rem; opacity: .55; margin-right: .1rem;
                 vertical-align: .9rem;}
.p-when {font-size: .72rem; text-transform: uppercase; letter-spacing: .07em; opacity: .55;}
.p-title {font-size: 1.2rem; font-weight: 750; line-height: 1.25; color: inherit !important;
          text-decoration: none !important;}
.p-title:hover {color: var(--ed) !important;}
.p-tags {display: flex; align-items: center; gap: .45rem; flex-wrap: wrap; font-size: .82rem;}
.p-lead {font-size: .86rem; line-height: 1.5; opacity: .78; margin: 0;
         display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden;}
.p-stats {display: grid; grid-template-columns: repeat(3, 1fr); gap: .5rem; margin-top: auto;
          padding-top: .7rem; border-top: 1px solid rgba(128,128,128,.16);}
.p-stats div {display: flex; flex-direction: column;}
.p-stats span {font-size: .68rem; text-transform: uppercase; letter-spacing: .07em; opacity: .55;}
.p-stats b {font-size: 1.05rem; font-variant-numeric: tabular-nums;}
.p-stats div:last-child b {color: var(--ed);}
.p-spark {margin: .2rem -1.25rem 0;}
.p-spark .spark {height: 52px; margin: 0;}

.legend-dot {display: inline-block; width: .65rem; height: .65rem; border-radius: 50%;
             margin-right: .35rem; vertical-align: 0;}
.footer {margin-top: 2.5rem; padding-top: 1rem; border-top: 1px solid rgba(128,128,128,.2);
         font-size: .78rem; opacity: .6;}
</style>
"""


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


def html(markup):
    st.markdown(markup, unsafe_allow_html=True)


LUCIDE_PATHS = {
    "book-open": (
        '<path d="M12 7v14"/>'
        '<path d="M3 18a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"/>'
    ),
    "trending-up": '<polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/>',
    "tags": (
        '<path d="M12.586 2.586A2 2 0 0 0 11.172 2H4a2 2 0 0 0-2 2v7.172a2 2 0 0 0 .586 1.414l8.704 8.704a2.426 2.426 0 0 0 3.42 0l6.58-6.58a2.426 2.426 0 0 0 0-3.42z"/>'
        '<circle cx="7.5" cy="7.5" r=".5" fill="currentColor"/>'
    ),
    "globe": '<circle cx="12" cy="12" r="10"/><path d="M2 12h20"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    "link": '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
    "external-link": '<path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
    "network": '<rect width="6" height="6" x="9" y="2" rx="1"/><rect width="6" height="6" x="16" y="16" rx="1"/><rect width="6" height="6" x="2" y="16" rx="1"/><path d="M5 16v-3a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v3"/><path d="M12 12v4"/>',
}


def icon(name, size=18):
    paths = LUCIDE_PATHS.get(name)
    if paths is None:
        raise ValueError(f"Unknown Lucide icon: {name}")
    return (
        f'<svg class="lucide lucide-{escape(name)}" xmlns="http://www.w3.org/2000/svg" '
        f'width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true">{paths}</svg>'
    )


def hero(title, subtitle, pills=()):
    p = "".join(f'<span class="pill">{escape(x)}</span>' for x in pills)
    html(f'<div class="hero"><h1>{escape(title)}</h1><p>{escape(subtitle)}</p>{p}</div>')


def kpis(items):
    """items: [(label, value, sub)]"""
    cells = "".join(
        f'<div class="kpi"><div class="k-label">{escape(l)}</div>'
        f'<div class="k-value" title="{escape(str(v))}">{escape(str(v))}</div>'
        f'<div class="k-sub">{escape(s or "")}</div></div>' for l, v, s in items)
    html(f'<div class="kpis">{cells}</div>')


def chip(topic):
    color = TOPIC_COLORS.get(topic, "#888")
    text_color = "#222" if topic == "(not scraped)" else "#fff"
    return (f'<span class="chip" style="background:{color};color:{text_color}">'
            f'{escape(topic)}</span>')


def section(text):
    html(f'<div class="section">{escape(text)}</div>')


def note(text):
    html(f'<div class="note">{escape(text)}</div>')


def fmt_int(n):
    return f"{int(n):,}"


def article_card(edition, row, eyebrow="", show_lead=True):
    """One trending article as a card: eyebrow, linked title, topic, lead, numbers."""
    title = escape(pretty(row["title"]))
    url = escape(wiki_url(edition, row["title"]))
    lead = clean_lead(row.get("lead"))
    lead_html = f'<div class="c-lead">{escape(lead[:300])}</div>' if show_lead and lead else ""
    english = row.get("en_title")
    en_html = (f'<div class="muted">English: {escape(pretty(english))}</div>'
               if isinstance(english, str) and english and edition != "en" else "")
    return (f'<div class="card">'
            f'<div class="eyebrow">{escape(eyebrow)}</div>'
            f'<div class="c-title"><a href="{url}" target="_blank" rel="noopener">{title}</a> '
            f'<span style="display:inline-flex;vertical-align:-2px">{icon("external-link", 14)}</span></div>'
            f'{chip(row.get("topic") or "(not scraped)")}{en_html}{lead_html}'
            f'<div class="c-stats"><span><b>{fmt_int(row["views"])}</b> views</span>'
            f'<span><b>×{row["score"]:.1f}</b> usual</span></div></div>')


def clean_lead(text):
    """Lead paragraph without the pronunciation guide: "Name ( / ˈeɪmən / ; 3 December…)"
    becomes "Name (3 December…)"; an empty "( )" left behind is removed."""
    text = re.sub(r"\(\s*/[^/()]*/\s*[;,]?\s*", "(", text or "")
    text = re.sub(r"\(\s*\)\s*", "", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def podium_card(edition, row, color, spark_values=(), highlight=None, when=""):
    """Top-3 card: big rank in the edition's colour, title, topic, lead, numbers, week line."""
    url = escape(wiki_url(edition, row["title"]))
    lead = clean_lead(row.get("lead"))
    lead_html = f'<p class="p-lead">{escape(lead[:320])}</p>' if lead else ""
    english = row.get("en_title")
    en_html = (f'<span class="muted">· {escape(pretty(english))}</span>'
               if isinstance(english, str) and english and edition != "en" else "")
    stats = "".join(f'<div><span>{label}</span><b>{value}</b></div>' for label, value in [
        ("Views", fmt_int(row["views"])), ("Usual", fmt_int(row["baseline"])),
        ("Jump", f'×{row["score"]:,.0f}' if row["score"] >= 10 else f'×{row["score"]:.1f}')])
    return (f'<article class="pcard" style="--ed:{color}">'
            f'<div class="p-top"><span class="p-rank">{int(row["rank"])}</span>'
            f'<span class="p-when">{escape(when)}</span></div>'
            f'<a class="p-title" href="{url}" target="_blank" rel="noopener">'
            f'{escape(pretty(row["title"]))}</a>'
            f'<div class="p-tags">{chip(row.get("topic") or "(not scraped)")}{en_html}</div>'
            f'{lead_html}<div class="p-stats">{stats}</div>'
            f'<div class="p-spark">{sparkline(list(spark_values), color, highlight, height=52)}</div>'
            f'</article>')


def grid(cards, cls=""):
    html(f'<div class="grid {cls}">{"".join(cards)}</div>')


def sparkline(values, color, highlight=None, height=46, width=300):
    """A small area chart of a list of numbers, as inline SVG (scales to its container).

    highlight: index of a point to mark (the selected day).
    """
    if not values or max(values) <= 0:
        return ""
    n, top = len(values), max(values)
    xs = [i * width / max(n - 1, 1) for i in range(n)]
    ys = [height - 4 - (v / top) * (height - 10) for v in values]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    area = f"0,{height} {line} {width},{height}"
    dot = ""
    if highlight is not None and 0 <= highlight < n:
        dot = (f'<circle cx="{xs[highlight]:.1f}" cy="{ys[highlight]:.1f}" r="3.5" fill="{color}" '
               'vector-effect="non-scaling-stroke"/>')
    return (f'<svg class="spark" viewBox="0 0 {width} {height}" preserveAspectRatio="none" '
            f'aria-hidden="true"><polygon points="{area}" fill="{color}" opacity=".13"/>'
            f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="2" '
            f'vector-effect="non-scaling-stroke" stroke-linejoin="round"/>{dot}</svg>')


def edition_card(edition, rows, language, region, color, spark_values, highlight):
    """Landing page card: the edition's number one, a week sparkline, then numbers 2 to 5."""
    head = (f'<div class="ed-head"><div class="ed-name">{escape(language)}<small>{escape(edition)}'
            f'</small></div><div class="ed-meta">{escape(region)}</div></div>')
    if not rows:
        return (f'<div class="ed-card" style="--ed:{color}">{head}<div class="ed-top">'
                f'<div class="muted">No article above the minimum views that day.</div></div></div>')
    first = rows[0]
    url = escape(wiki_url(edition, first["title"]))
    top = (f'<div class="ed-top"><div class="label">Number one today</div>'
           f'<div class="big"><a href="{url}" target="_blank" rel="noopener">'
           f'{escape(pretty(first["title"]))}</a></div>'
           f'<div class="row">{chip(first.get("topic") or "(not scraped)")}'
           f'<span><b>{fmt_int(first["views"])}</b> views</span>'
           f'<span><b>×{first["score"]:.1f}</b> its usual</span></div>'
           f'{sparkline(spark_values, color, highlight)}</div>')
    items = "".join(
        f'<div class="ed-item"><span class="n">{int(r["rank"])}</span>'
        f'<a href="{escape(wiki_url(edition, r["title"]))}" target="_blank" rel="noopener" '
        f'title="{escape(pretty(r["title"]))}">{escape(pretty(r["title"]))}</a>'
        f'<span class="x">×{r["score"]:.1f}</span></div>' for r in rows[1:])
    rest = f'<div class="ed-list">{items}</div>' if items else ""
    return f'<div class="ed-card" style="--ed:{color}">{head}{top}{rest}</div>'


def footer():
    html('<div class="footer">Page views: Wikimedia Foundation, CC0 · Article text: Wikipedia '
         'contributors, CC BY-SA 4.0 · Collected politely: our User-Agent, robots.txt respected, '
         'one request at a time.</div>')
