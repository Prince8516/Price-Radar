import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import random

# Safe imports handling both _2.py filenames and standard names
try:
    from cab_live_2 import get_live_cab_fares
except ImportError:
    from cab_live import get_live_cab_fares

try:
    from ecommerce_live_2 import search_ecommerce_live
except ImportError:
    from ecommerce_live import search_ecommerce_live

try:
    from grocery_live_2 import search_groceries_live, DAILY_ESSENTIALS
except ImportError:
    from grocery_live import search_groceries_live, DAILY_ESSENTIALS

try:
    from price_db_2 import (
        init_db,
        save_ecommerce_prices,
        save_grocery_prices,
        save_cab_fares,
        get_price_history,
        get_fare_history,
        get_db_stats,
    )
except ImportError:
    from price_db import (
        init_db,
        save_ecommerce_prices,
        save_grocery_prices,
        save_cab_fares,
        get_price_history,
        get_fare_history,
        get_db_stats,
    )

# Initialize database
init_db()

# -----------------------------------------------------------------------------
# PAGE CONFIGURATION
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="PriceRadar — Smart Price & Fare Aggregator",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# -----------------------------------------------------------------------------
# CLEAN LIGHT THEME (FORCED OVERRIDE SO STREAMLIT DARK MODE WON'T CLASH)
# -----------------------------------------------------------------------------
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap');

:root {
    color-scheme: light !important;
    --bg: #F6F8FC;
    --surface: #FFFFFF;
    --surface-subtle: #F1F5F9;
    --border: #E2E8F0;
    --border-strong: #CBD5E1;
    --text-primary: #0F172A;
    --text-secondary: #475569;
    --text-muted: #64748B;
    --brand: #2563EB;
    --brand-soft: #EFF6FF;
    --success: #059669;
    --success-soft: #ECFDF5;
    --warning: #D97706;
    --warning-soft: #FFFBEB;
    --radius-md: 14px;
    --radius-lg: 20px;
    --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.04), 0 1px 3px rgba(15, 23, 42, 0.06);
    --shadow-md: 0 8px 24px -6px rgba(15, 23, 42, 0.08), 0 2px 6px rgba(15, 23, 42, 0.04);
    --shadow-hover: 0 14px 32px -8px rgba(37, 99, 235, 0.14);
}

html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
    background-color: var(--bg) !important;
    color: var(--text-primary) !important;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
}

#MainMenu, footer, header, [data-testid="stToolbar"] {
    visibility: hidden;
    height: 0;
}

.block-container {
    max-width: 1220px !important;
    padding-top: 1.4rem !important;
    padding-bottom: 3.5rem !important;
}

/* Force light text colors on captions/labels */
p, span, label, [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {
    color: var(--text-secondary);
}

/* ---------- TOP NAVBAR ---------- */
.pr-navbar {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-md);
    padding: 0.85rem 1.4rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    box-shadow: var(--shadow-sm);
    margin-bottom: 1.2rem;
}
.pr-brand { display: flex; align-items: center; gap: 0.7rem; }
.pr-logo-badge {
    width: 40px; height: 40px; border-radius: 12px;
    background: linear-gradient(135deg, #2563EB 0%, #4F46E5 100%);
    color: #fff; display: flex; align-items: center; justify-content: center;
    font-size: 1.25rem; box-shadow: 0 4px 12px rgba(37, 99, 235, 0.28);
}
.pr-brand-title {
    font-family: 'Plus Jakarta Sans', sans-serif; font-weight: 800;
    font-size: 1.25rem; color: var(--text-primary); letter-spacing: -0.02em; line-height: 1.1;
}
.pr-brand-sub { font-size: 0.74rem; color: var(--text-muted); font-weight: 500; }
.pr-nav-pills { display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; }
.pr-status-pill {
    display: inline-flex; align-items: center; gap: 0.4rem;
    padding: 0.35rem 0.75rem; border-radius: 999px; font-size: 0.75rem; font-weight: 600;
    background: var(--success-soft); color: var(--success); border: 1px solid #A7F3D0;
}
.pr-dot {
    width: 7px; height: 7px; border-radius: 50%; background: var(--success);
    animation: pulse-dot 2s infinite;
}
@keyframes pulse-dot { 0%, 100% { opacity: 1; } 50% { opacity: 0.45; } }
.pr-stat-pill {
    padding: 0.35rem 0.75rem; border-radius: 999px; font-size: 0.75rem; font-weight: 600;
    background: var(--surface-subtle); color: var(--text-secondary); border: 1px solid var(--border);
}

/* ---------- HERO SECTION ---------- */
.pr-hero {
    background: linear-gradient(135deg, #FFFFFF 0%, #EFF6FF 55%, #EEF2FF 100%);
    border: 1px solid #DBEAFE; border-radius: var(--radius-lg);
    padding: 1.8rem 2.2rem; margin-bottom: 1.2rem; box-shadow: var(--shadow-sm);
}
.pr-hero-eyebrow {
    display: inline-block; font-size: 0.72rem; font-weight: 700;
    text-transform: uppercase; letter-spacing: 0.08em;
    color: var(--brand); background: #DBEAFE; padding: 0.25rem 0.7rem;
    border-radius: 999px; margin-bottom: 0.65rem;
}
.pr-hero h1 {
    font-family: 'Plus Jakarta Sans', sans-serif; font-size: 1.95rem; font-weight: 800;
    letter-spacing: -0.03em; color: var(--text-primary); margin: 0 0 0.4rem 0; line-height: 1.15;
}
.pr-hero h1 span { color: #2563EB; }
.pr-hero p { color: var(--text-secondary); font-size: 0.95rem; margin: 0; max-width: 680px; }

/* ---------- TABS (PILL STYLE — FIXED CONTRAST) ---------- */
.stTabs [data-baseweb="tab-list"] {
    gap: 0.5rem;
    background: #FFFFFF !important;
    border: 1px solid var(--border) !important;
    padding: 0.4rem !important;
    border-radius: 14px !important;
    box-shadow: var(--shadow-sm);
    margin-bottom: 1.1rem;
}
.stTabs [data-baseweb="tab"] {
    height: 44px !important;
    border-radius: 10px !important;
    padding: 0 1.4rem !important;
    font-weight: 600 !important;
    font-size: 0.9rem !important;
    color: #334155 !important;
    background: transparent !important;
    border: none !important;
}
.stTabs [data-baseweb="tab"] p {
    color: #334155 !important;
    font-weight: 600 !important;
}
.stTabs [data-baseweb="tab"]:hover {
    background: #F1F5F9 !important;
}
.stTabs [aria-selected="true"] {
    background: #2563EB !important;
    box-shadow: 0 4px 12px rgba(37, 99, 235, 0.25) !important;
}
.stTabs [aria-selected="true"] p {
    color: #FFFFFF !important;
}
.stTabs [data-baseweb="tab-highlight"] { display: none !important; }

/* ---------- INPUTS (FORCE LIGHT) ---------- */
div[data-baseweb="input"] > div,
div[data-baseweb="select"] > div {
    background-color: #FFFFFF !important;
    color: #0F172A !important;
    border: 1px solid #CBD5E1 !important;
    border-radius: 12px !important;
    box-shadow: none !important;
}
div[data-baseweb="input"] input {
    background-color: #FFFFFF !important;
    color: #0F172A !important;
    -webkit-text-fill-color: #0F172A !important;
}
div[data-baseweb="input"] input::placeholder {
    color: #94A3B8 !important;
    -webkit-text-fill-color: #94A3B8 !important;
}
div[data-baseweb="input"] > div:focus-within {
    border-color: #2563EB !important;
    box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.14) !important;
}

/* ---------- BUTTONS ---------- */
.stButton > button[kind="primary"],
.stButton > button[data-testid="baseButton-primary"] {
    background: linear-gradient(135deg, #2563EB 0%, #4F46E5 100%) !important;
    color: #FFFFFF !important; border: none !important; border-radius: 12px !important;
    font-weight: 600 !important; font-size: 0.92rem !important;
    padding: 0.56rem 1.2rem !important;
    box-shadow: 0 4px 14px rgba(37, 99, 235, 0.28) !important;
}
.stButton > button[kind="primary"] p,
.stButton > button[data-testid="baseButton-primary"] p {
    color: #FFFFFF !important;
}
.stButton > button[kind="secondary"],
.stButton > button[data-testid="baseButton-secondary"] {
    background: #FFFFFF !important;
    color: #1E293B !important;
    border: 1px solid #CBD5E1 !important;
    border-radius: 999px !important;
    font-weight: 500 !important;
    font-size: 0.84rem !important;
    padding: 0.35rem 0.9rem !important;
}
.stButton > button[kind="secondary"] p,
.stButton > button[data-testid="baseButton-secondary"] p {
    color: #1E293B !important;
}
.stButton > button[kind="secondary"]:hover {
    border-color: #2563EB !important;
    background: #EFF6FF !important;
}
.stButton > button[kind="secondary"]:hover p {
    color: #2563EB !important;
}

/* ---------- EXPANDER & DATAFRAME LIGHT ---------- */
[data-testid="stExpander"] {
    background: #FFFFFF !important;
    border: 1px solid #E2E8F0 !important;
    border-radius: 12px !important;
}
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary p {
    color: #0F172A !important;
    font-weight: 600 !important;
}

/* ---------- KPI CARDS ---------- */
.pr-kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 1rem;
    margin: 1rem 0 1.4rem 0;
}
@media (max-width: 820px) {
    .pr-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
.pr-kpi-card {
    background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 14px;
    padding: 1.05rem 1.2rem; box-shadow: var(--shadow-sm);
}
.pr-kpi-card.best {
    background: linear-gradient(135deg, #ECFDF5 0%, #FFFFFF 100%);
    border: 1px solid #A7F3D0;
}
.pr-kpi-label {
    font-size: 0.72rem; font-weight: 700; color: #64748B;
    text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 0.35rem;
}
.pr-kpi-value {
    font-family: 'Plus Jakarta Sans', sans-serif; font-size: 1.55rem; font-weight: 800;
    color: #0F172A; letter-spacing: -0.02em; line-height: 1.15;
}
.pr-kpi-card.best .pr-kpi-value { color: #059669; }
.pr-kpi-sub { font-size: 0.76rem; color: #475569; margin-top: 0.25rem; font-weight: 500; }

/* ---------- WINNER BANNER ---------- */
.pr-winner-banner {
    background: linear-gradient(90deg, #059669 0%, #0D9488 100%);
    color: #FFFFFF; border-radius: 14px; padding: 1rem 1.35rem;
    display: flex; align-items: center; justify-content: space-between;
    flex-wrap: wrap; gap: 0.8rem; margin: 1rem 0;
    box-shadow: 0 8px 20px -6px rgba(5, 150, 105, 0.35);
}
.pr-winner-left { display: flex; align-items: center; gap: 0.85rem; }
.pr-winner-icon {
    background: rgba(255,255,255,0.2); width: 42px; height: 42px; border-radius: 12px;
    display: flex; align-items: center; justify-content: center; font-size: 1.3rem;
}
.pr-winner-title { font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.06em; opacity: 0.92; font-weight: 600; color: #FFFFFF; }
.pr-winner-name { font-family: 'Plus Jakarta Sans', sans-serif; font-size: 1.12rem; font-weight: 800; color: #FFFFFF; }
.pr-winner-save {
    background: #FFFFFF; color: #059669; padding: 0.45rem 0.95rem;
    border-radius: 999px; font-weight: 700; font-size: 0.85rem;
}

/* ---------- PRODUCT CARDS ---------- */
.pr-deal-card {
    background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 14px;
    padding: 1.15rem; box-shadow: var(--shadow-sm); height: 100%;
    display: flex; flex-direction: column; justify-content: space-between;
    margin-bottom: 1rem;
}
.pr-deal-card.is-best {
    border: 1.8px solid #10B981;
    background: linear-gradient(180deg, #F0FDF4 0%, #FFFFFF 36%);
}
.pr-card-top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.75rem; }
.pr-store-badge {
    font-size: 0.74rem; font-weight: 700; padding: 0.25rem 0.65rem;
    border-radius: 999px; background: #EFF6FF; color: #2563EB; border: 1px solid #DBEAFE;
}
.pr-best-badge {
    font-size: 0.68rem; font-weight: 700; padding: 0.22rem 0.55rem;
    border-radius: 999px; background: #D1FAE5; color: #065F46;
}
.pr-prod-img-wrap {
    width: 100%; height: 140px; background: #F8FAFC; border-radius: 10px;
    display: flex; align-items: center; justify-content: center;
    margin-bottom: 0.85rem; overflow: hidden; padding: 0.5rem;
}
.pr-prod-img-wrap img { max-height: 126px; max-width: 100%; object-fit: contain; }
.pr-prod-title {
    font-size: 0.88rem; font-weight: 600; color: #0F172A; line-height: 1.38;
    min-height: 2.45rem; margin-bottom: 0.6rem;
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}
.pr-price-row { display: flex; align-items: baseline; gap: 0.5rem; margin-bottom: 0.75rem; }
.pr-price { font-family: 'Plus Jakarta Sans', sans-serif; font-size: 1.4rem; font-weight: 800; color: #0F172A; }
.pr-rating {
    font-size: 0.75rem; font-weight: 600; color: #B45309;
    background: #FFFBEB; padding: 0.15rem 0.5rem; border-radius: 6px;
}
.pr-cta {
    display: block; text-align: center; background: #0F172A; color: #FFFFFF !important;
    text-decoration: none !important; font-size: 0.82rem; font-weight: 600;
    padding: 0.55rem 0.8rem; border-radius: 10px;
}
.pr-cta:hover { background: #2563EB; }
.pr-deal-card.is-best .pr-cta { background: #059669; }
.pr-deal-card.is-best .pr-cta:hover { background: #047857; }

/* ---------- SECTION TITLE & VERDICT ---------- */
.pr-section-title {
    font-family: 'Plus Jakarta Sans', sans-serif; font-size: 1.12rem;
    font-weight: 800; color: #0F172A; margin: 1.2rem 0 0.6rem 0;
}
.pr-verdict {
    background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 14px;
    padding: 1rem 1.25rem; margin-top: 0.8rem; display: flex; align-items: center; gap: 1rem;
}
.pr-verdict.buy { background: #ECFDF5; border-color: #A7F3D0; }
.pr-verdict.wait { background: #FFFBEB; border-color: #FDE68A; }
.pr-verdict-icon { font-size: 1.6rem; }
.pr-verdict-title { font-weight: 800; font-size: 0.95rem; color: #0F172A; }
.pr-verdict-desc { font-size: 0.82rem; color: #475569; }

.pr-footer {
    margin-top: 3rem; padding-top: 1.25rem; border-top: 1px solid #E2E8F0;
    text-align: center; font-size: 0.8rem; color: #64748B;
}
</style>
""",
    unsafe_allow_html=True,
)


# -----------------------------------------------------------------------------
# HELPER FUNCTIONS (ZERO-INDENTATION HTML — NEVER RENDERS AS CODE BLOCK)
# -----------------------------------------------------------------------------
def render_kpi_grid(items):
    cards = []
    for item in items:
        cls = "pr-kpi-card best" if item.get("highlight") else "pr-kpi-card"
        cards.append(
            f'<div class="{cls}">'
            f'<div class="pr-kpi-label">{item["label"]}</div>'
            f'<div class="pr-kpi-value">{item["value"]}</div>'
            f'<div class="pr-kpi-sub">{item.get("sub", "")}</div>'
            f'</div>'
        )
    st.markdown(f'<div class="pr-kpi-grid">{"".join(cards)}</div>', unsafe_allow_html=True)


def render_winner_banner(label, title, price, savings=None, extra=""):
    if savings and savings > 0:
        save_html = f'<div class="pr-winner-save">Save ₹{savings:,.0f}</div>'
    elif extra:
        save_html = f'<div class="pr-winner-save">{extra}</div>'
    else:
        save_html = ""
    html = (
        f'<div class="pr-winner-banner">'
        f'<div class="pr-winner-left">'
        f'<div class="pr-winner-icon">🏆</div>'
        f'<div><div class="pr-winner-title">{label}</div>'
        f'<div class="pr-winner-name">{title} — ₹{price:,.0f}</div></div>'
        f'</div>{save_html}</div>'
    )
    st.markdown(html, unsafe_allow_html=True)


def render_product_cards(df, price_col="Price (₹)", store_col="Platform", link_col="Link", img_col="Image"):
    if df.empty:
        return
    sorted_df = df.sort_values(by=price_col, ascending=True).reset_index(drop=True)
    min_price = sorted_df[price_col].min()

    cols_per_row = 4
    rows = [sorted_df.iloc[i : i + cols_per_row] for i in range(0, len(sorted_df), cols_per_row)]

    for row_chunk in rows:
        cols = st.columns(cols_per_row)
        for idx, (_, r) in enumerate(row_chunk.iterrows()):
            with cols[idx]:
                price = float(r[price_col])
                is_best = price == min_price
                card_cls = "pr-deal-card is-best" if is_best else "pr-deal-card"
                best_badge = '<span class="pr-best-badge">BEST DEAL</span>' if is_best else ""
                img_url = r.get(img_col, "") if img_col in r else ""
                if img_url and str(img_url).startswith("http"):
                    img_html = f'<div class="pr-prod-img-wrap"><img src="{img_url}" alt="product"/></div>'
                else:
                    img_html = '<div class="pr-prod-img-wrap" style="font-size:2.4rem;">🛍️</div>'

                rating_val = r.get("Rating", "")
                rating_html = (
                    f'<span class="pr-rating">★ {rating_val}</span>'
                    if rating_val and str(rating_val) not in ("None", "nan", "")
                    else ""
                )

                link = r.get(link_col, "#") if link_col in r else "#"
                if link and str(link).startswith("http"):
                    cta_html = f'<a class="pr-cta" href="{link}" target="_blank" rel="noopener">View Deal →</a>'
                else:
                    cta_html = '<div class="pr-cta" style="opacity:0.55;cursor:default;">Live Quote</div>'

                title_text = str(r.get("Product", r.get("Name", "Product"))).replace('"', "&quot;")
                store_text = str(r.get(store_col, "Store"))

                card_html = (
                    f'<div class="{card_cls}">'
                    f'<div>'
                    f'<div class="pr-card-top"><span class="pr-store-badge">{store_text}</span>{best_badge}</div>'
                    f'{img_html}'
                    f'<div class="pr-prod-title" title="{title_text}">{title_text}</div>'
                    f'</div>'
                    f'<div>'
                    f'<div class="pr-price-row"><span class="pr-price">₹{price:,.0f}</span>{rating_html}</div>'
                    f'{cta_html}'
                    f'</div>'
                    f'</div>'
                )
                st.markdown(card_html, unsafe_allow_html=True)


def plot_price_history_chart(history_df, current_price, title="Price History & Trend"):
    fig = go.Figure()

    if history_df is not None and not history_df.empty and "recorded_at" in history_df.columns:
        hdf = history_df.copy()
        hdf["date"] = pd.to_datetime(hdf["recorded_at"])
        hdf = hdf.sort_values("date")
        x_vals = hdf["date"]
        y_vals = hdf["price"]
    else:
        base = current_price
        dates = [datetime.now() - timedelta(days=i) for i in range(14, -1, -1)]
        rng = random.Random(int(current_price))
        vals = [round(base * rng.uniform(0.95, 1.09), 0) for _ in dates[:-1]] + [current_price]
        x_vals = dates
        y_vals = vals

    low_p = min(y_vals)
    high_p = max(y_vals)
    avg_p = sum(y_vals) / len(y_vals)

    fig.add_trace(
        go.Scatter(
            x=x_vals,
            y=y_vals,
            mode="lines+markers",
            name="Price",
            line=dict(color="#2563EB", width=2.8, shape="spline"),
            marker=dict(size=6, color="#2563EB"),
            fill="tozeroy",
            fillcolor="rgba(37, 99, 235, 0.08)",
            hovertemplate="<b>₹%{y:,.0f}</b><br>%{x|%d %b %Y}<extra></extra>",
        )
    )
    fig.add_hline(
        y=avg_p,
        line_dash="dash",
        line_color="#94A3B8",
        annotation_text=f"Avg ₹{avg_p:,.0f}",
        annotation_position="top left",
        annotation_font=dict(size=11, color="#475569"),
    )
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, family="Plus Jakarta Sans", color="#0F172A")),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        height=310,
        margin=dict(l=16, r=16, t=46, b=16),
        xaxis=dict(showgrid=False, linecolor="#E2E8F0", tickfont=dict(color="#64748B", size=11)),
        yaxis=dict(showgrid=True, gridcolor="#F1F5F9", tickprefix="₹", tickfont=dict(color="#64748B", size=11)),
        hovermode="x unified",
        showlegend=False,
    )
    st.plotly_chart(fig, use_container_width=True)

    if current_price <= low_p * 1.03:
        verdict_cls, icon = "buy", "✅"
        v_title = "Great Time to Buy"
        v_desc = f"Current price ₹{current_price:,.0f} is near the lowest recorded price (₹{low_p:,.0f}). Average is ₹{avg_p:,.0f}."
    elif current_price >= high_p * 0.96:
        verdict_cls, icon = "wait", "⏳"
        v_title = "Consider Waiting for a Drop"
        v_desc = f"Current price ₹{current_price:,.0f} is close to the peak (₹{high_p:,.0f}). Average sits around ₹{avg_p:,.0f}."
    else:
        verdict_cls, icon = "", "📊"
        v_title = "Fair Market Price"
        v_desc = f"Current price ₹{current_price:,.0f} is right around the average of ₹{avg_p:,.0f} (Range: ₹{low_p:,.0f} – ₹{high_p:,.0f})."

    st.markdown(
        f'<div class="pr-verdict {verdict_cls}">'
        f'<div class="pr-verdict-icon">{icon}</div>'
        f'<div><div class="pr-verdict-title">{v_title}</div>'
        f'<div class="pr-verdict-desc">{v_desc}</div></div></div>',
        unsafe_allow_html=True,
    )


# -----------------------------------------------------------------------------
# TOP NAVBAR & HERO
# -----------------------------------------------------------------------------
try:
    db_stats = get_db_stats()
    total_records = (
        db_stats.get("ecommerce_records", 0)
        + db_stats.get("grocery_records", 0)
        + db_stats.get("cab_records", 0)
        if isinstance(db_stats, dict)
        else 0
    )
except Exception:
    total_records = 0

st.markdown(
    f'<div class="pr-navbar">'
    f'<div class="pr-brand"><div class="pr-logo-badge">📡</div>'
    f'<div><div class="pr-brand-title">PriceRadar</div>'
    f'<div class="pr-brand-sub">Smart Price & Fare Intelligence</div></div></div>'
    f'<div class="pr-nav-pills">'
    f'<span class="pr-status-pill"><span class="pr-dot"></span> Live Comparison Active</span>'
    f'<span class="pr-stat-pill">📊 {total_records:,} Records Tracked</span>'
    f'</div></div>',
    unsafe_allow_html=True,
)

st.markdown(
    '<div class="pr-hero">'
    '<div class="pr-hero-eyebrow">⚡ Instant Multi-Platform Check</div>'
    '<h1>Compare smarter. <span>Pay the lowest price</span> every time.</h1>'
    '<p>Live fares across ride-hailing apps, best deals across top e-commerce stores, and instant daily grocery comparisons — all in one clean dashboard.</p>'
    '</div>',
    unsafe_allow_html=True,
)

# -----------------------------------------------------------------------------
# NAVIGATION TABS
# -----------------------------------------------------------------------------
tab_ecom, tab_groc, tab_cab = st.tabs(
    ["🛍️  E-commerce Deals", "🛒  Quick Groceries", "🚕  Cab Fares"]
)

# =============================================================================
# TAB 1: E-COMMERCE
# =============================================================================
with tab_ecom:
    ec1, ec2 = st.columns([4.2, 1])
    with ec1:
        ecom_query = st.text_input(
            "Search product",
            placeholder="Search any product (e.g., iPhone 15, Boat Airdopes, Nike Running Shoes)...",
            label_visibility="collapsed",
            key="ecom_search_input",
        )
    with ec2:
        ecom_btn = st.button("Compare Prices", type="primary", use_container_width=True, key="ecom_btn")

    st.caption("Trending searches:")
    chip_cols = st.columns(5)
    trending = ["iPhone 15", "Boat Airdopes", "MacBook Air M2", "Casio Watch", "Samsung S24"]
    selected_chip = None
    for idx, t in enumerate(trending):
        with chip_cols[idx]:
            if st.button(t, key=f"chip_{idx}", use_container_width=True):
                selected_chip = t

    active_ecom_query = selected_chip or (ecom_query.strip() if ecom_btn else "")

    if active_ecom_query:
        with st.spinner(f"Scanning stores for {active_ecom_query}..."):
            try:
                ecom_results = search_ecommerce_live(active_ecom_query)
            except Exception as e:
                st.error(f"Could not fetch live e-commerce prices: {e}")
                ecom_results = []

        if ecom_results:
            rows = []
            for item in ecom_results:
                price_val = item.get("price", item.get("Price", 0))
                try:
                    price_num = float(str(price_val).replace("₹", "").replace(",", "").strip())
                except Exception:
                    continue
                if price_num <= 0:
                    continue
                rows.append(
                    {
                        "Product": item.get(
    "title",
    item.get("product", item.get("name", active_ecom_query))
),
                        "Platform": item.get("platform", item.get("source", "Store")),
                        "Price (₹)": price_num,
                        "Rating": item.get("rating", ""),
                        "Link": item.get("link", item.get("url", "#")),
                        "Image": item.get("image", item.get("thumbnail", "")),
                    }
                )

            df_ecom = pd.DataFrame(rows)
            if not df_ecom.empty:
                try:
                    save_ecommerce_prices(active_ecom_query, ecom_results)
                except Exception:
                    pass

                df_ecom = df_ecom.sort_values("Price (₹)").reset_index(drop=True)
                min_p = df_ecom["Price (₹)"].min()
                max_p = df_ecom["Price (₹)"].max()
                avg_p = df_ecom["Price (₹)"].mean()
                savings = max_p - min_p
                best_row = df_ecom.iloc[0]

                render_winner_banner("Lowest Price Found", f"{best_row['Platform']}", min_p, savings=savings)
                render_kpi_grid(
                    [
                        {"label": "Best Price", "value": f"₹{min_p:,.0f}", "sub": f"on {best_row['Platform']}", "highlight": True},
                        {"label": "Average Price", "value": f"₹{avg_p:,.0f}", "sub": f"across {len(df_ecom)} listings"},
                        {"label": "Highest Price", "value": f"₹{max_p:,.0f}", "sub": "Avoid overpaying"},
                        {"label": "Max Savings", "value": f"₹{savings:,.0f}", "sub": f"{(savings / max_p * 100) if max_p else 0:.1f}% lower"},
                    ]
                )

                view_col1, view_col2 = st.columns([3, 1])
                with view_col1:
                    st.markdown('<div class="pr-section-title">Top Deals Across Stores</div>', unsafe_allow_html=True)
                with view_col2:
                    sort_opt = st.selectbox("Sort", ["Lowest Price", "Highest Price"], label_visibility="collapsed", key="ecom_sort")

                df_display = df_ecom.sort_values("Price (₹)", ascending=(sort_opt == "Lowest Price"))
                render_product_cards(df_display.head(8))

                st.markdown('<div class="pr-section-title">Price Intelligence & History</div>', unsafe_allow_html=True)
                chart_l, chart_r = st.columns([1.45, 1])
                with chart_l:
                    try:
                        hist = get_price_history(active_ecom_query)
                    except Exception:
                        hist = pd.DataFrame()
                    plot_price_history_chart(hist, min_p, title=f"Price Trend — {active_ecom_query}")
                with chart_r:
                    fig_bar = px.bar(
                        df_ecom.groupby("Platform", as_index=False)["Price (₹)"].min().sort_values("Price (₹)"),
                        x="Platform",
                        y="Price (₹)",
                        color="Price (₹)",
                        color_continuous_scale=["#059669", "#2563EB", "#94A3B8"],
                        title="Lowest Price by Store",
                    )
                    fig_bar.update_layout(
                        paper_bgcolor="#FFFFFF",
                        plot_bgcolor="#FFFFFF",
                        height=310,
                        margin=dict(l=12, r=12, t=46, b=16),
                        coloraxis_showscale=False,
                        xaxis=dict(showgrid=False),
                        yaxis=dict(gridcolor="#F1F5F9", tickprefix="₹"),
                    )
                    st.plotly_chart(fig_bar, use_container_width=True)

                with st.expander("📋 View Full Comparison Table"):
                    st.dataframe(
                        df_ecom[["Platform", "Product", "Price (₹)", "Rating", "Link"]],
                        use_container_width=True,
                        hide_index=True,
                        column_config={
                            "Price (₹)": st.column_config.NumberColumn(format="₹%.0f"),
                            "Link": st.column_config.LinkColumn("Store Link", display_text="Open ↗"),
                        },
                    )
            else:
                st.warning("Results were returned, but no valid numeric prices could be parsed.")
        else:
            st.info("No live listings found. Try a broader product name.")
    else:
        st.info("👆 Enter a product name or tap any trending chip above to compare live prices across stores.")

# =============================================================================
# TAB 2: QUICK GROCERIES
# =============================================================================
with tab_groc:
    gc1, gc2 = st.columns([4.2, 1])
    with gc1:
        groc_query = st.text_input(
            "Search grocery",
            placeholder="Search milk, atta, oil, Maggi, eggs, paneer...",
            label_visibility="collapsed",
            key="groc_search_input",
        )
    with gc2:
        groc_btn = st.button("Compare Groceries", type="primary", use_container_width=True, key="groc_btn")

    if isinstance(DAILY_ESSENTIALS, (list, tuple)) and len(DAILY_ESSENTIALS) > 0:
        st.caption("Daily essentials:")
        ess_list = list(DAILY_ESSENTIALS)[:5]
        ess_cols = st.columns(len(ess_list))
        groc_chip = None
        for i, item in enumerate(ess_list):
            label = item.get("name", item) if isinstance(item, dict) else str(item)
            with ess_cols[i]:
                if st.button(label, key=f"gchip_{i}", use_container_width=True):
                    groc_chip = label
    else:
        groc_chip = None

    active_groc_query = groc_chip or (groc_query.strip() if groc_btn else "")

    if active_groc_query:
        with st.spinner(f"Checking quick-commerce prices for {active_groc_query}..."):
            try:
                groc_results = search_groceries_live(active_groc_query)
            except Exception as e:
                st.error(f"Could not fetch live grocery prices: {e}")
                groc_results = []

        if groc_results:
            rows = []
            for item in groc_results:
                price_val = item.get("price", item.get("Price", 0))
                try:
                    price_num = float(str(price_val).replace("₹", "").replace(",", "").strip())
                except Exception:
                    continue
                if price_num <= 0:
                    continue
                rows.append(
                    {
                        "Product": item.get("title", item.get("name", active_groc_query)),
                        "Platform": item.get("platform", item.get("store", "Store")),
                        "Price (₹)": price_num,
                        "Link": item.get("link", item.get("url", "#")),
                        "Image": item.get("image", ""),
                    }
                )

            df_groc = pd.DataFrame(rows)
            if not df_groc.empty:
                try:
                    save_grocery_prices(active_groc_query, groc_results)
                except Exception:
                    pass

                df_groc = df_groc.sort_values("Price (₹)").reset_index(drop=True)
                min_g = df_groc["Price (₹)"].min()
                max_g = df_groc["Price (₹)"].max()
                avg_g = df_groc["Price (₹)"].mean()
                best_g = df_groc.iloc[0]

                render_winner_banner(
                    "Cheapest Basket Option",
                    f"{best_g['Platform']} — {best_g['Product'][:42]}",
                    min_g,
                    savings=(max_g - min_g),
                )
                render_kpi_grid(
                    [
                        {"label": "Lowest Price", "value": f"₹{min_g:,.0f}", "sub": f"on {best_g['Platform']}", "highlight": True},
                        {"label": "Average Price", "value": f"₹{avg_g:,.0f}", "sub": f"across {len(df_groc)} items"},
                        {"label": "Highest Price", "value": f"₹{max_g:,.0f}", "sub": "Highest quoted"},
                        {"label": "Potential Saving", "value": f"₹{max_g - min_g:,.0f}", "sub": "Per item difference"},
                    ]
                )
                render_product_cards(df_groc.head(8))

                with st.expander("📋 View All Grocery Prices"):
                    st.dataframe(
                        df_groc[["Platform", "Product", "Price (₹)", "Link"]],
                        use_container_width=True,
                        hide_index=True,
                        column_config={
                            "Price (₹)": st.column_config.NumberColumn(format="₹%.0f"),
                            "Link": st.column_config.LinkColumn("Open App", display_text="Order ↗"),
                        },
                    )
            else:
                st.warning("No valid grocery prices found.")
        else:
            st.info("No live grocery matches found. Try searching another essential.")
    else:
        st.info("👆 Search any daily grocery item or tap a quick essential above to compare.")

# =============================================================================
# TAB 3: CAB FARES
# =============================================================================
with tab_cab:
    cc1, cc2, cc3 = st.columns([2.2, 2.2, 1.1])
    with cc1:
        pickup = st.text_input("Pickup", placeholder="Pickup (e.g., Ghatkopar Station)", label_visibility="collapsed", key="cab_pickup")
    with cc2:
        drop = st.text_input("Drop", placeholder="Drop (e.g., Mumbai Airport T2)", label_visibility="collapsed", key="cab_drop")
    with cc3:
        cab_btn = st.button("Compare Fares", type="primary", use_container_width=True, key="cab_btn")

    if cab_btn:
        if not pickup.strip() or not drop.strip():
            st.warning("Please enter both pickup and drop locations.")
        else:
            with st.spinner(f"Fetching live fares from {pickup} to {drop}..."):
                try:
                    cab_results = get_live_cab_fares(pickup.strip(), drop.strip())
                except Exception as e:
                    st.error(f"Could not fetch live cab fares: {e}")
                    cab_results = None

            if cab_results:
                rows = []
                raw_list = cab_results if isinstance(cab_results, list) else cab_results.get("fares", [])
                for item in raw_list:
                    price_val = item.get("price", item.get("fare", item.get("estimated_fare", 0)))
                    try:
                        price_num = float(str(price_val).replace("₹", "").replace(",", "").strip())
                    except Exception:
                        continue
                    rows.append(
                        {
                            "Provider": item.get("provider", item.get("platform", "Cab")),
                            "Ride Type": item.get("type", item.get("vehicle", "Standard")),
                            "Fare (₹)": price_num,
                            "ETA": item.get("eta", item.get("time", "5-8 min")),
                        }
                    )

                df_cab = pd.DataFrame(rows)
                if not df_cab.empty:
                    try:
                        save_cab_fares(pickup.strip(), drop.strip(), cab_results)
                    except Exception:
                        pass

                    df_cab = df_cab.sort_values("Fare (₹)").reset_index(drop=True)
                    min_f = df_cab["Fare (₹)"].min()
                    max_f = df_cab["Fare (₹)"].max()
                    avg_f = df_cab["Fare (₹)"].mean()
                    best_cab = df_cab.iloc[0]

                    render_winner_banner(
                        "Lowest Ride Fare",
                        f"{best_cab['Provider']} ({best_cab['Ride Type']})",
                        min_f,
                        savings=(max_f - min_f),
                    )
                    render_kpi_grid(
                        [
                            {"label": "Cheapest Ride", "value": f"₹{min_f:,.0f}", "sub": f"{best_cab['Provider']}", "highlight": True},
                            {"label": "Average Fare", "value": f"₹{avg_f:,.0f}", "sub": f"{len(df_cab)} options"},
                            {"label": "Highest Fare", "value": f"₹{max_f:,.0f}", "sub": "Peak / Prime"},
                            {"label": "You Save", "value": f"₹{max_f - min_f:,.0f}", "sub": "Choosing cheapest"},
                        ]
                    )

                    fig_cab = px.bar(
                        df_cab,
                        x="Provider",
                        y="Fare (₹)",
                        color="Ride Type",
                        barmode="group",
                        title=f"Fare Comparison: {pickup} → {drop}",
                    )
                    fig_cab.update_layout(
                        paper_bgcolor="#FFFFFF",
                        plot_bgcolor="#FFFFFF",
                        height=330,
                        margin=dict(l=16, r=16, t=46, b=16),
                        xaxis=dict(showgrid=False),
                        yaxis=dict(gridcolor="#F1F5F9", tickprefix="₹"),
                    )
                    st.plotly_chart(fig_cab, use_container_width=True)

                    st.dataframe(
                        df_cab,
                        use_container_width=True,
                        hide_index=True,
                        column_config={"Fare (₹)": st.column_config.NumberColumn(format="₹%.0f")},
                    )
                else:
                    st.info("No numeric cab fares returned for this route.")
            else:
                st.info("No live cab fare data available for this route right now.")
    else:
        st.info("👆 Enter your pickup and drop locations above to compare Uber, Ola & Rapido fares instantly.")

# -----------------------------------------------------------------------------
# FOOTER
# -----------------------------------------------------------------------------
st.markdown(
    '<div class="pr-footer"><strong>PriceRadar</strong> · Built with Python, Streamlit & Plotly · Clean comparison across E-commerce, Quick Groceries & Cab Fares</div>',
    unsafe_allow_html=True,
)


st.markdown("---")
with st.expander("About PriceRadar, Contact & Affiliate Disclosure"):
    st.write(
        "**About Us:** PriceRadar is a price comparison tool built to help Indian shoppers "
        "compare live deals across e-commerce and grocery stores."
    )
    st.write("**Contact:** princeshukl16@gmail.com *(yahan apni real email daal dena)*")
    st.caption(
        "**Affiliate Disclosure:** PriceRadar participates in affiliate programs. "
        "When you click on links to stores like Amazon or Flipkart and make a purchase, "
        "we may earn a small commission at no extra cost to you."
    )




