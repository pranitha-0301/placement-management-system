"""Corporate Navy Blue, White, and Light Blue styling helpers for Streamlit."""

from __future__ import annotations

import html
import streamlit as st

CORPORATE_CSS = """
<style>
    /* Global Typography & Spacing */
    html, body, [class*="css"] {
        font-family: 'Inter', 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif;
    }
    .stApp {
        background-color: #F4F7FB;
        color: #0F2942;
    }
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2.5rem;
        max-width: 1360px;
    }

    /* Sidebar Navy Theme */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #091A32 0%, #0F2942 100%);
        color: #FFFFFF;
        border-right: 1px solid #1E3A5F;
    }
    section[data-testid="stSidebar"] .stMarkdown,
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] p,
    section[data-testid="stSidebar"] span {
        color: #F1F5F9 !important;
    }
    section[data-testid="stSidebar"] .stRadio > div {
        gap: 0.35rem;
    }
    section[data-testid="stSidebar"] .stButton > button {
        background-color: #1D4ED8;
        color: #FFFFFF;
        border: 1px solid #3B82F6;
        border-radius: 8px;
        font-weight: 600;
    }
    section[data-testid="stSidebar"] .stButton > button:hover {
        background-color: #2563EB;
        border-color: #93C5FD;
    }

    /* Header Banner */
    .corp-header {
        background: linear-gradient(135deg, #091A32 0%, #13386B 60%, #1D4ED8 100%);
        padding: 1.35rem 1.8rem;
        border-radius: 14px;
        color: #FFFFFF;
        margin-bottom: 1.25rem;
        box-shadow: 0 6px 20px rgba(9, 26, 50, 0.12);
    }
    .corp-header h2 {
        margin: 0;
        color: #FFFFFF;
        font-size: 1.65rem;
        font-weight: 700;
        letter-spacing: -0.015em;
    }
    .corp-header p {
        margin: 0.35rem 0 0 0;
        color: #DBEAFE;
        font-size: 0.94rem;
    }

    /* Metric KPI Cards */
    .kpi-card {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-top: 4px solid #1D4ED8;
        border-radius: 12px;
        padding: 0.95rem 1.15rem;
        box-shadow: 0 2px 10px rgba(15, 41, 66, 0.04);
        margin-bottom: 0.75rem;
        min-height: 108px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }
    .kpi-card-navy {
        border-top-color: #0F2942;
    }
    .kpi-label {
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #64748B;
        font-weight: 700;
        margin-bottom: 0.25rem;
    }
    .kpi-value {
        font-size: 1.6rem;
        font-weight: 700;
        color: #0F2942;
        line-height: 1.15;
    }
    .kpi-sub {
        font-size: 0.8rem;
        color: #1D4ED8;
        margin-top: 0.3rem;
        font-weight: 500;
    }

    /* Info & Credential Cards */
    .info-card {
        background-color: #FFFFFF;
        border: 1px solid #DBEAFE;
        border-left: 4px solid #1D4ED8;
        border-radius: 12px;
        padding: 1.15rem 1.3rem;
        margin-bottom: 1rem;
        box-shadow: 0 2px 10px rgba(15, 41, 66, 0.04);
    }
    .cred-card {
        background: linear-gradient(180deg, #FFFFFF 0%, #EFF6FF 100%);
        border: 1px solid #BFDBFE;
        border-top: 4px solid #0F2942;
        border-radius: 12px;
        padding: 1.15rem 1.3rem;
        margin-bottom: 1rem;
        box-shadow: 0 2px 10px rgba(15, 41, 66, 0.05);
    }
    .cred-row {
        background-color: #FFFFFF;
        border: 1px solid #DBEAFE;
        border-radius: 8px;
        padding: 0.65rem 0.85rem;
        margin-top: 0.55rem;
        font-size: 0.88rem;
        color: #0F2942;
    }
    .cred-role {
        font-weight: 700;
        color: #1D4ED8;
        font-size: 0.78rem;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    .cred-code {
        background-color: #EFF6FF;
        color: #0F2942;
        padding: 0.12rem 0.42rem;
        border-radius: 5px;
        font-family: 'Consolas', 'Courier New', monospace;
        font-size: 0.85rem;
        font-weight: 600;
        border: 1px solid #BFDBFE;
    }

    /* Badges */
    .badge-eligible {
        display: inline-block;
        background-color: #DCFCE7;
        color: #166534;
        padding: 0.2rem 0.65rem;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 700;
        letter-spacing: 0.02em;
    }
    .badge-ineligible {
        display: inline-block;
        background-color: #FEE2E2;
        color: #991B1B;
        padding: 0.2rem 0.65rem;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 700;
        letter-spacing: 0.02em;
    }

    /* Clean Tabs */
    .stTabs [data-baseweb="tab-list"] {
        gap: 0.4rem;
        background-color: #EFF6FF;
        padding: 0.35rem;
        border-radius: 10px;
        border: 1px solid #DBEAFE;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px;
        padding: 0.45rem 0.95rem;
        font-weight: 600;
        color: #1E3A5F;
    }
    .stTabs [aria-selected="true"] {
        background-color: #FFFFFF !important;
        color: #1D4ED8 !important;
        box-shadow: 0 1px 4px rgba(15, 41, 66, 0.08);
    }

    /* Primary Buttons */
    .stButton > button[kind="primary"],
    .stFormSubmitButton > button[kind="primary"] {
        background-color: #1D4ED8;
        border-color: #1D4ED8;
        border-radius: 8px;
        font-weight: 600;
        color: #FFFFFF;
    }
    .stButton > button[kind="primary"]:hover,
    .stFormSubmitButton > button[kind="primary"]:hover {
        background-color: #1E40AF;
        border-color: #1E40AF;
    }
</style>
"""


def inject_corporate_theme() -> None:
    """Inject global corporate CSS theme into the current Streamlit page."""
    st.markdown(CORPORATE_CSS, unsafe_allow_html=True)


def render_page_header(title: str, subtitle: str) -> None:
    """Render a consistent navy-to-blue gradient header banner."""
    safe_title = html.escape(title)
    safe_subtitle = html.escape(subtitle)
    st.markdown(
        f"""
        <div class="corp-header">
            <h2>{safe_title}</h2>
            <p>{safe_subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, sublabel: str = "", navy: bool = False) -> None:
    """Render a clean corporate metric card."""
    safe_label = html.escape(label)
    safe_value = html.escape(value)
    safe_sub = html.escape(sublabel)
    extra_cls = " kpi-card-navy" if navy else ""
    sub_html = f'<div class="kpi-sub">{safe_sub}</div>' if safe_sub else ""
    st.markdown(
        f"""
        <div class="kpi-card{extra_cls}">
            <div class="kpi-label">{safe_label}</div>
            <div class="kpi-value">{safe_value}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )
