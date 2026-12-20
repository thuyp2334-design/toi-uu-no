from io import BytesIO
import numpy as np
import pandas as pd
import streamlit as st

try:
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False

st.set_page_config(
    page_title="Quản lý & Cảnh báo Nợ xấu (NPL & EWS)",
    page_icon="🚨",
    layout="wide",
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

    html, body, .stApp {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        background-color: #f4f6f9;
        color: #0f172a;
    }

    /* Sidebar sáng, tách bạch */
    [data-testid="stSidebar"] {
        background-color: #ffffff;
        border-right: 1px solid #e2e8f0;
    }

    /* Tiêu đề & chữ phụ */
    h1, h2, h3, .stMarkdown p {
        color: #0f172a;
    }
    .app-header {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-left: 5px solid #1d4ed8;
        border-radius: 12px;
        padding: 18px 22px;
        margin-bottom: 14px;
    }
    .app-header h2 {
        margin: 0 0 4px 0;
        font-size: 1.55rem;
        font-weight: 800;
        color: #0f172a;
    }
    .app-sub {
        color: #475569;
        font-size: 0.96rem;
        margin: 0;
    }

    /* Callout dễ đọc */
    .note-box {
        background: #eff6ff;
        border: 1px solid #bfdbfe;
        border-left: 4px solid #2563eb;
        color: #1e3a8a;
        padding: 12px 16px;
        border-radius: 10px;
        margin: 8px 0 14px 0;
        font-size: 0.95rem;
        line-height: 1.5;
    }
    .words-banner {
        background: #fffbeb;
        border: 1px solid #fde68a;
        color: #78350f;
        padding: 10px 14px;
        border-radius: 8px;
        font-size: 0.96rem;
        margin-bottom: 14px;
    }

    /* Thẻ KPI rõ nét, không cắt số */
    [data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 14px 16px;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }
    [data-testid="stMetricLabel"] {
        font-size: 0.85rem !important;
        font-weight: 600 !important;
        color: #475569 !important;
    }
    [data-testid="stMetricValue"] {
        font-size
