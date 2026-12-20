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

CSS_STYLE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, .stApp {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    background-color: #f4f6f9;
    color: #0f172a;
}

[data-testid="stSidebar"] {
    background-color: #ffffff;
    border-right: 1px solid #e2e8f0;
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
    font-size: clamp(1.05rem, 1.35vw, 1.45rem) !important;
    font-weight: 700 !important;
    color: #0f172a !important;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
}

.stTabs [data-baseweb="tab-list"] {
    gap: 8px;
    background: #ffffff;
    padding: 6px;
    border-radius: 10px;
    border: 1px solid #e2e8f0;
}
.stTabs [data-baseweb="tab"] {
    font-size: 0.95rem;
    font-weight: 600;
    color: #334155;
    border-radius: 8px;
    padding: 8px 16px;
}
.stTabs [aria-selected="true"] {
    background-color: #1d4ed8 !important;
    color: #ffffff !important;
}

div.stButton > button {
    font-weight: 600;
    border-radius: 8px;
}
</style>
"""
st.markdown(CSS_STYLE, unsafe_allow_html=True)

_NUM_WORDS = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]


def _read_three_digits(num: int, force_hundred: bool) -> str:
    hundred = num // 100
    ten = (num % 100) // 10
    unit = num % 10
    parts = []
    if hundred > 0 or force_hundred:
        parts.append(f"{_NUM_WORDS[hundred]} trăm")
    if ten > 1:
        parts.append(f"{_NUM_WORDS[ten]} mươi")
        if unit == 1:
            parts.append("mốt")
        elif unit == 4:
            parts.append("tư")
        elif unit == 5:
            parts.append("lăm")
        elif unit > 0:
            parts.append(_NUM_WORDS[unit])
    elif ten == 1:
        parts.append("mười")
        if unit == 5:
            parts.append("lăm")
        elif unit > 0:
            parts.append(_NUM_WORDS[unit])
    else:
        if unit > 0:
            if hundred > 0 or force_hundred:
                parts.append("lẻ")
            parts.append(_NUM_WORDS[unit])
    return " ".join(parts)


def vnd_to_words(amount: float) -> str:
    val = int(round(max(0.0, amount)))
    if val == 0:
        return "Không đồng"
    scales = ["", "nghìn", "triệu", "tỷ", "nghìn tỷ", "triệu tỷ"]
    groups = []
    while val > 0:
        groups.append(val % 1000)
        val //= 1000
    chunks = []
    for i in range(len(groups) - 1, -1, -1):
        g = groups[i]
        if g == 0:
            continue
        text = _read_three_digits(g, force_hundred=i < len(groups) - 1)
        chunks.append(f"{text} {scales[i]}".strip())
    out = ", ".join(chunks)
    return out[0].upper() + out[1:] + " đồng"


def classify_bucket_by_dpd(dpd: int) -> int:
    if dpd <= 0:
        return 1
    if dpd < 90:
        return 2
    if dpd < 180:
        return 3
    if dpd < 360:
        return 4
    return 5


def default_sample_data() -> pd.DataFrame:
    return pd.DataFrame([
        {"Ma_HD": "HD001", "Khach_hang": "Nguyễn Văn A", "Chi_nhanh": "Tân Phú", "Du_no_VND": 1_800_000_000, "TSDB_VND": 2_400_000_000, "DPD": 0, "Ty_le_tra_ky_gan": 1.0, "Ghi_chu_CIC": 1},
        {"Ma_HD": "HD002", "Khach_hang": "Trần Thị B", "Chi_nhanh": "Bình Tân", "Du_no_VND": 950_000_000, "TSDB_VND": 1_100_000_000, "DPD": 18, "Ty_le_tra_ky_gan": 0.7, "Ghi_chu_CIC": 1},
        {"Ma_HD": "HD003", "Khach_hang": "Lê Minh C", "Chi_nhanh": "Quận 6", "Du_no_VND": 2_200_000_000, "TSDB_VND": 2_100_000_000, "DPD": 65, "Ty_le_tra_ky_gan": 0.4, "Ghi_chu_CIC": 2},
        {"Ma_HD": "HD004", "Khach_hang": "Phạm Thu D", "Chi_nhanh": "Tân Phú", "Du_no_VND": 720_000_000, "TSDB_VND": 650_000_000, "DPD": 105, "Ty_le_tra_ky_gan": 0.0, "Ghi_chu_CIC": 3},
        {"Ma_HD": "HD005", "Khach_hang": "Hoàng Quốc E", "Chi_nhanh": "Bình Tân", "Du_no_VND": 1_350_000_000, "TSDB_VND": 900_000_000, "DPD": 210, "Ty_le_tra_ky_gan": 0.0, "Ghi_chu_CIC": 4},
        {"Ma_HD": "HD006", "Khach_hang": "Đỗ Ngọc F", "Chi_nhanh": "Quận 6", "Du_no_VND": 540_000_000, "TSDB_VND": 200_000_000, "DPD": 400, "Ty_le_tra_ky_gan": 0.0, "Ghi_chu_CIC": 5},
    ])


def evaluate_portfolio(df: pd.DataFrame, prov_rates: dict[int, float]) -> pd.DataFrame:
    out = df.copy()
    out["Du_no_VND"] = pd.to_numeric(out["Du_no_VND"], errors="coerce").fillna(0.0)
    out["TSDB_VND"] = pd.to_numeric(out["TSDB_VND"], errors="coerce").fillna(0.0)
    out["DPD"] = pd.to_numeric(out["DPD"], errors="coerce").fillna(0).astype(int)
    out["Ty_le_tra_ky_gan"] = pd.to_numeric(out["Ty_le_tra_ky_gan"], errors="coerce").fillna(1.0).clip(0.0, 1.5)
    out["Ghi_chu_CIC"] = pd.to_numeric(out["Ghi_chu_CIC"], errors="coerce").fillna(1).astype(int).clip(1, 5)

    out["Nhom_DPD"] = out["DPD"].apply(classify_bucket_by_dpd)
    out["Nhom_no"] = np.maximum(out["Nhom_DPD"], out["Ghi_chu_CIC"])
    out["LTV_pct"] = np.where(out["TSDB_VND"] > 0, out["Du_no_VND"] / out["TSDB_VND"] * 100.0, 999.0)

    dpd_score = np.clip(out["DPD"] / 180.0 * 45.0, 0.0, 45.0)
    pay_score = (1.0 - np.clip(out["Ty_le_tra_ky_gan"], 0.0, 1.0)) * 25.0
    ltv_score = np.where(out["LTV_pct"] >= 100, 20.0, np.where(out["LTV_pct"] >= 80, 12.0, 4.0))
    cic_score = (out["Nhom_no"] - 1) * 2.5
    out["EWS_score"] = np.round(np.clip(dpd_score + pay_score + ltv_score + cic_score, 0, 100), 1)

    def alert_level(row):
        if row["Nhom_no"] >= 3 or row["EWS_score"] >= 70:
            return "CRITICAL"
        if row["Nhom_no"] == 2 or row["EWS_score"] >= 45:
            return "WARNING"
        if row["EWS_score"] >= 25:
            return "WATCH"
        return "NORMAL"

    out["Canh_bao"] = out.apply(alert_level, axis=1)
    out["Ty_le_du_phong"] = out["Nhom_no"].map(prov_rates).fillna(0.0)
    out["Du_phong_uoc_tinh"] = np.round(out["Du_no_VND"] * out["Ty_le_du_phong"], 0)
    return out


def to_excel_bytes(sheets: dict[str, pd.DataFrame]) -> bytes:
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for name, frame in sheets.items():
            frame.to_excel(writer, sheet_name=name[:31], index=False)
    return buf.getvalue()


st.markdown(
    '<div class="app-header"><h2>🚨 Quản lý &amp; Cảnh báo Nợ xấu (NPL &amp; EWS)</h2>'
    '<p class="app-sub">Giám sát phân nhóm nợ, điểm cảnh báo sớm (EWS), LTV/TSĐB và dự phòng rủi ro ước tính</p></div>',
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("⚙️ Cấu hình dự phòng")
    r1 = st.number_input("Nhóm 1 - Đủ tiêu chuẩn (%)", 0.0, 50.0, 0.5, 0.1) / 100.0
    r2 = st.number_input("Nhóm 2 - Cần chú ý (%)", 0.0, 50.0, 5.0, 0.5) / 100.0
    r3 = st.number_input("Nhóm 3 - Dưới tiêu chuẩn (%)", 0.0, 100.0, 20.0, 1.0) / 100.0
    r4 = st.number_input("Nhóm 4 - Nghi ngờ (%)", 0.0, 100.0, 50.0, 1.0) / 100.0
    r5 = st.number_input("Nhóm 5 - Có khả năng mất vốn (%)", 0.0, 100.0, 100.0, 1.0) / 100.0

    st.divider()
    uploaded = st.file_uploader("📂 Tải danh mục (CSV/XLSX)", type=["csv", "xlsx"])

prov_map = {1: r1, 2: r2, 3: r3, 4: r4, 5: r5}

if "npl_df" not in st.session_state:
    st.session_state["npl_df"] = default_sample_data()

if uploaded is not None:
    if uploaded.name.endswith(".csv"):
        st.session_state["npl_df"] = pd.read_csv(uploaded)
    else:
        st.session_state["npl_df"] = pd.read_excel(uploaded)

st.markdown(
    '<div class="note-box">💡 <b>Quy ước tham chiếu:</b> Nợ xấu (NPL) = Nhóm 3 + 4 + 5. '
    "Phân nhóm cuối cùng lấy mức cao hơn giữa <b>DPD</b> và <b>CIC nội bộ</b>.</div>",
    unsafe_allow_html=True,
)

with st.expander("➕ Thêm nhanh khoản vay vào danh mục"):
    c1, c2, c3, c4 = st.columns(4)
    ma_hd = c1.text_input("Mã HĐ", value="HD007")
    kh = c2.text_input("Khách hàng", value="Vũ Thị G")
    cn = c3.text_input("Chi nhánh", value="Tân Phú")
    dpd_new = c4.number_input("Số ngày quá hạn (DPD)", min_value=0, value=35, step=1)

    c5, c6, c7, c8 = st.columns(4)
    du_no_m = c5.number_input("Dư nợ (triệu VNĐ)", min_value=1.0, value=800.0, step=50.0)
    tsdb_m = c6.number_input("TSĐB (triệu VNĐ)", min_value=0.0, value=950.0, step=50.0)
    pay_ratio = c7.slider("Tỷ lệ trả kỳ gần nhất", 0.0, 1.0, 0.5, 0.05)
    cic_new = c8.selectbox("Nhóm CIC/nội bộ", [1, 2, 3, 4, 5], index=0)

    if st.button("Lưu khoản vay", type="primary"):
        new_row = pd.DataFrame([{
            "Ma_HD": ma_hd, "Khach_hang": kh, "Chi_nhanh": cn,
            "Du_no_VND": du_no_m * 1e6, "TSDB_VND": tsdb_m * 1e6,
            "DPD": int(dpd_new), "Ty_le_tra_ky_gan": pay_ratio, "Ghi_chu_CIC": int(cic_new),
        }])
        st.session_state["npl_df"] = pd.concat([st.session_state["npl_df"], new_row], ignore_index=True)
        st.rerun()

df_eval = evaluate_portfolio(st.session_state["npl_df"], prov_map)

f1, f2, f3 = st.columns(3)
branches = ["Tất cả"] + sorted(df_eval["Chi_nhanh"].dropna().unique().tolist())
alerts = ["Tất cả", "CRITICAL", "WARNING", "WATCH", "NORMAL"]
buckets = ["Tất cả", 1, 2, 3, 4, 5]

sel_branch = f1.selectbox("Chi nhánh", branches)
sel_alert = f2.selectbox("Mức cảnh báo", alerts)
sel_bucket = f3.selectbox("Nhóm nợ", buckets)

df_view = df_eval.copy()
if sel_branch != "Tất cả":
    df_view = df_view[df_view["Chi_nhanh"] == sel_branch]
if sel_alert != "Tất cả":
    df_view = df_view[df_view["Canh_bao"] == sel_alert]
if sel_bucket != "Tất cả":
    df_view = df_view[df_view["Nhom_no"] == sel_bucket]

total_exposure = float(df_view["Du_no_VND"].sum())
npl_exposure = float(df_view[df_view["Nhom_no"] >= 3]["Du_no_VND"].sum())
sml_exposure = float(df_view[df_view["Nhom_no"] == 2]["Du_no_VND"].sum())
total_prov = float(df_view["Du_phong_uoc_tinh"].sum())
npl_ratio = (npl_exposure / total_exposure * 100.0) if total_exposure > 0 else 0.0

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Tổng dư nợ", f"{total_exposure:,.0f} đ")
k2.metric("Nợ xấu (Nhóm 3–5)", f"{npl_exposure:,.0f} đ")
k3.metric("Tỷ lệ NPL", f"{npl_ratio:.2f}%")
k4.metric("Nợ cần chú ý (Nhóm 2)", f"{sml_exposure:,.0f} đ")
k5.metric("Dự phòng ước tính", f"{total_prov:,.0f} đ")

st.markdown(
    f'<div class="words-banner">💰 <b>Tổng dư nợ bằng chữ:</b> {vnd_to_words(total_exposure)}</div>',
    unsafe_allow_html=True,
)

tab1, tab2, tab3 = st.tabs(["📋 Danh sách & Cảnh báo", "📊 Cơ cấu nhóm nợ", "📥 Mẫu & Xuất Excel"])

with tab1:
    df_show = df_view.sort_values(by=["EWS_score", "Du_no_VND"], ascending=[False, False])
    st.dataframe(
        df_show.style.format({
            "Du_no_VND": "{:,.0f}",
            "TSDB_VND": "{:,.0f}",
            "LTV_pct": "{:.1f}%",
            "Ty_le_tra_ky_gan": "{:.0%}",
            "Ty_le_du_phong": "{:.1%}",
            "Du_phong_uoc_tinh": "{:,.0f}",
        }),
        use_container_width=True,
        height=390,
    )

with tab2:
    grp = df_view.groupby("Nhom_no", as_index=False).agg(
        So_HD=("Ma_HD", "count"),
        Du_no=("Du_no_VND", "sum"),
        Du_phong=("Du_phong_uoc_tinh", "sum"),
        EWS_TB=("EWS_score", "mean"),
    )
    if HAS_PLOTLY and len(grp) > 0:
        fig = go.Figure()
        fig.add_trace(go.Bar(x=[f"Nhóm {x}" for x in grp["Nhom_no"]], y=grp["Du_no"], name="Dư nợ (VNĐ)", marker_color="#1d4ed8"))
        fig.add_trace(go.Bar(x=[f"Nhóm {x}" for x in grp["Nhom_no"]], y=grp["Du_phong"], name="Dự phòng (VNĐ)", marker_color="#dc2626"))
        fig.update_layout(
            barmode="group",
            template="plotly_white",
            height=360,
            legend=dict(orientation="h", y=1.12),
        )
        st.plotly_chart(fig, use_container_width=True)
    st.dataframe(grp, use_container_width=True)

with tab3:
    template_csv = default_sample_data().to_csv(index=False).encode("utf-8-sig")
    st.download_button("⬇️ Tải file CSV mẫu", data=template_csv, file_name="mau_danh_muc_no.csv", mime="text/csv")

    summary_grp = df_eval.groupby("Nhom_no", as_index=False).agg(
        So_HD=("Ma_HD", "count"),
        Du_no_VND=("Du_no_VND", "sum"),
        Du_phong_uoc_tinh=("Du_phong_uoc_tinh", "sum"),
    )
    excel_out = to_excel_bytes({
        "Tong_hop_nhom_no": summary_grp,
        "Chi_tiet_EWS": df_eval,
    })
    st.download_button(
        "📥 Xuất báo cáo NPL & EWS (.xlsx)",
        data=excel_out,
        file_name="bao_cao_npl_ews.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
