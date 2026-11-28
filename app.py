import streamlit as st
import sqlite3
import hashlib
import secrets
import uuid
import calendar
from datetime import date, datetime
from contextlib import contextmanager
import pandas as pd
import altair as alt

# ============================================================
# FINBANK | DARK SAVINGS BANKING DEMO
# Educational simulation - not connected to a real bank.
# ============================================================

st.set_page_config(
    page_title="FINBANK | Digital Savings",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

DB_PATH = "finbank.db"
CURRENCY = "VNĐ"

# DEMO rates only. Replace with an authorized bank rate table
# before using this application for any real financial purpose.
RATES = {
    "Không kỳ hạn": 0.20,
    "1 tháng": 3.00,
    "3 tháng": 3.50,
    "6 tháng": 4.50,
    "9 tháng": 4.70,
    "12 tháng": 5.50,
    "18 tháng": 5.70,
    "24 tháng": 6.00,
}
TERM_MONTHS = {
    "1 tháng": 1, "3 tháng": 3, "6 tháng": 6, "9 tháng": 9,
    "12 tháng": 12, "18 tháng": 18, "24 tháng": 24,
}
NON_TERM_RATE = RATES["Không kỳ hạn"]

# --------------------------- THEME ---------------------------

st.markdown("""
<style>
:root {
    --bg: #080F1C;
    --panel: #101B2D;
    --panel-2: #142238;
    --panel-3: #192A42;
    --line: #263A54;
    --text: #F2F6FC;
    --muted: #A7B5C8;
    --muted-2: #7F91A9;
    --accent: #36D6B0;
    --accent-dark: #0D9F83;
    --blue: #65A9FF;
    --danger: #FF7885;
    --warning: #F4C66A;
}
html, body, [class*="css"] {
    font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
    background: var(--bg) !important;
    color: var(--text) !important;
}
[data-testid="stHeader"] {
    background: rgba(8,15,28,0.96) !important;
}
[data-testid="stToolbar"] { right: 1rem; }
[data-testid="stSidebar"] {
    background: #0B1728 !important;
    border-right: 1px solid var(--line);
}
[data-testid="stSidebar"] > div:first-child {
    background: #0B1728 !important;
}
[data-testid="stSidebar"] * {
    color: var(--text);
}
[data-testid="stSidebar"] [data-testid="stRadio"] label {
    padding: 0.45rem 0.55rem;
    border-radius: 9px;
    font-weight: 550;
}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
    background: #172940;
}
h1, h2, h3, h4, p, label, li, span, small, strong {
    color: var(--text);
}
h1 { letter-spacing: -0.04em; font-weight: 760 !important; }
