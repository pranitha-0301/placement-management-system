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
        padding-top: 0.85rem;
        padding-bottom: 1.1rem;
        max-width: 1280px;
    }

    /* Sidebar Navy Theme */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #091A32 0%, #0F2942 100%);
        color: #FFFFFF;
        border-right: 1px solid #1E3A5F;
    }
    section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
        padding-top: 0.5rem;
        padding-bottom: 1rem;
    }
    section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] {
        padding-bottom: 0.2rem;
        margin-bottom: 0;
    }
    section[data-testid="stSidebar"] hr {
        margin: 0.55rem 0;
        border-color: rgba(147, 197, 253, 0.22);
    }
    section[data-testid="stSidebar"] .stMarkdown h1,
    section[data-testid="stSidebar"] .stMarkdown h2,
    section[data-testid="stSidebar"] .stMarkdown h3,
    section[data-testid="stSidebar"] .stMarkdown h4,
    section[data-testid="stSidebar"] .stMarkdown p,
    section[data-testid="stSidebar"] .stMarkdown span,
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
        color: #F1F5F9 !important;
    }
    section[data-testid="stSidebar"] [data-testid="stAlert"] p,
    section[data-testid="stSidebar"] [data-testid="stAlert"] span {
        color: #0F2942 !important;
    }
    .sidebar-db-pill {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        border-radius: 8px;
        padding: 0.5rem 0.75rem;
        font-size: 0.83rem;
        font-weight: 600;
        margin: 0.35rem 0 0.2rem 0;
    }
    .sidebar-db-ok {
        background-color: rgba(22, 163, 74, 0.18);
        border: 1px solid rgba(74, 222, 128, 0.42);
        color: #DCFCE7;
    }
    .sidebar-db-err {
        background-color: rgba(220, 38, 38, 0.2);
        border: 1px solid rgba(248, 113, 113, 0.45);
        color: #FEE2E2;
    }
    .sidebar-db-dot {
        width: 8px;
        height: 8px;
        border-radius: 999px;
        flex-shrink: 0;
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
        padding: 0.95rem 1.4rem;
        border-radius: 12px;
        color: #FFFFFF;
        margin-bottom: 0.75rem;
        box-shadow: 0 4px 16px rgba(9, 26, 50, 0.10);
    }
    .corp-header h2 {
        margin: 0;
        color: #FFFFFF;
        font-size: 1.5rem;
        font-weight: 700;
        letter-spacing: -0.015em;
    }
    .corp-header p {
        margin: 0.2rem 0 0 0;
        color: #DBEAFE;
        font-size: 0.9rem;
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
        padding: 0.9rem 1.1rem;
        margin-bottom: 0.65rem;
        box-shadow: 0 2px 8px rgba(15, 41, 66, 0.04);
    }
    .info-card-navy {
        border-left-color: #0F2942;
    }
    .sidebar-brand-box {
        display: flex;
        align-items: center;
        gap: 0.75rem;
        background-color: rgba(255, 255, 255, 0.07);
        border: 1px solid rgba(147, 197, 253, 0.25);
        border-radius: 10px;
        padding: 0.7rem 0.85rem;
        margin-bottom: 0.65rem;
    }
    .sidebar-brand-title {
        font-size: 0.96rem;
        font-weight: 700;
        color: #FFFFFF;
        line-height: 1.25;
        margin: 0;
    }
    .sidebar-brand-sub {
        font-size: 0.76rem;
        color: #BFDBFE;
        margin: 0.1rem 0 0 0;
    }
    .sidebar-visual-card {
        background-color: rgba(255, 255, 255, 0.05);
        border: 1px solid rgba(147, 197, 253, 0.2);
        border-radius: 10px;
        padding: 0.75rem 0.85rem;
        margin-top: 0.45rem;
    }
    .sidebar-visual-title {
        font-size: 0.74rem;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #93C5FD;
        font-weight: 700;
        margin-bottom: 0.45rem;
    }
    .sidebar-step {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        font-size: 0.8rem;
        color: #E2E8F0;
        padding: 0.22rem 0;
    }
    .sidebar-step-dot {
        width: 7px;
        height: 7px;
        border-radius: 999px;
        background-color: #60A5FA;
        flex-shrink: 0;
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
    .badge-status {
        display: inline-block;
        padding: 0.22rem 0.65rem;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 700;
        letter-spacing: 0.015em;
    }
    .badge-pending {
        background-color: #FEF3C7;
        color: #92400E;
        border: 1px solid #FDE68A;
    }
    .badge-verified {
        background-color: #DCFCE7;
        color: #166534;
        border: 1px solid #BBF7D0;
    }
    .badge-rejected {
        background-color: #FEE2E2;
        color: #991B1B;
        border: 1px solid #FECACA;
    }
    .badge-more-info {
        background-color: #DBEAFE;
        color: #1E40AF;
        border: 1px solid #BFDBFE;
    }

    /* Form Alignment & Button Proportions */
    [data-testid="stForm"] {
        border: none;
        padding: 0.15rem 0 0 0;
    }
    .stTextInput, .stSelectbox, .stNumberInput {
        margin-bottom: 0.25rem;
    }
    .stFormSubmitButton > button[kind="primary"] {
        min-height: 2.6rem;
        padding: 0.5rem 1.15rem;
        margin-top: 0.45rem;
        font-size: 0.94rem;
    }

    /* Responsive adjustments for laptop screens (1024px - 1366px) */
    @media (max-width: 1366px) {
        .block-container {
            padding-left: 1.35rem;
            padding-right: 1.35rem;
        }
        .stTabs [data-baseweb="tab"] {
            padding: 0.4rem 0.72rem;
            font-size: 0.88rem;
        }
    }
    @media (max-width: 1024px) {
        .corp-header h2 {
            font-size: 1.35rem;
        }
        .stTabs [data-baseweb="tab-list"] {
            flex-wrap: wrap;
        }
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


def render_sidebar_brand(subtitle: str = "Training & Placement Cell") -> None:
    """Render a subtle institutional placement crest in the navy sidebar."""
    safe_sub = html.escape(subtitle)
    st.markdown(
        f"""
        <div class="sidebar-brand-box">
            <svg width="36" height="36" viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                <rect width="36" height="36" rx="9" fill="#1D4ED8"/>
                <path d="M18 8L7 13.5L18 19L29 13.5L18 8Z" fill="#FFFFFF"/>
                <path d="M11 16.5V22.5C11 24.7 14.1 26.5 18 26.5C21.9 26.5 25 24.7 25 22.5V16.5L18 20L11 16.5Z" fill="#DBEAFE"/>
            </svg>
            <div>
                <div class="sidebar-brand-title">Campus Placement Portal</div>
                <div class="sidebar-brand-sub">{safe_sub}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_db_status(db_ok: bool) -> None:
    """Render a clean dark-sidebar database connectivity pill."""
    if db_ok:
        st.markdown(
            """
            <div class="sidebar-db-pill sidebar-db-ok">
                <span class="sidebar-db-dot" style="background-color:#4ADE80;"></span>
                <span>PostgreSQL Connected</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            """
            <div class="sidebar-db-pill sidebar-db-err">
                <span class="sidebar-db-dot" style="background-color:#F87171;"></span>
                <span>Database Not Ready</span>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_sidebar_placement_visual() -> None:
    """Render a clean placement workflow summary in the lower sidebar area."""
    st.markdown(
        """
        <div class="sidebar-visual-card">
            <div class="sidebar-visual-title">Placement Cycle</div>
            <div class="sidebar-step"><span class="sidebar-step-dot"></span><span>1. Academic Profile &amp; Skills</span></div>
            <div class="sidebar-step"><span class="sidebar-step-dot"></span><span>2. Achievement Verification</span></div>
            <div class="sidebar-step"><span class="sidebar-step-dot"></span><span>3. Automated Eligibility Check</span></div>
            <div class="sidebar-step"><span class="sidebar-step-dot"></span><span>4. Campus Drive Selection</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def verification_status_badge_html(status: str) -> str:
    """Return an HTML badge for an achievement verification status."""
    css_map = {
        "Pending Verification": "badge-pending",
        "Verified": "badge-verified",
        "Rejected": "badge-rejected",
        "More Information Required": "badge-more-info",
    }
    cls = css_map.get(status, "badge-pending")
    return f'<span class="badge-status {cls}">{html.escape(status)}</span>'
