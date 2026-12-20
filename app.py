import calendar
from datetime import date
from io import BytesIO
import pandas as pd
import streamlit as st

try:
    import plotly.graph_objects as go
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False

st.set_page_config(
    page_title="Hệ thống Mô phỏng & Thẩm định Khoản vay",
    page_icon="🏦",
    layout="wide",
)

CSS_LINES = [
    "<style>",
    "@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');",
    "html, body, .stApp { font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background-color: #0b0f17; color: #e5e7eb; }",
    "[data-testid='stSidebar'] { background-color: #111827; border-right: 1px solid #1f2937; }",
    ".app-header { background: #131a26; border: 1px solid #243044; border-left: 5px solid #38bdf8; border-radius: 12px; padding: 16px 20px; margin-bottom: 12px; }",
    ".app-header h2 { margin: 0 0 4px 0; font-size: 1.45rem; font-weight: 800; color: #f8fafc; }",
    ".app-sub { color: #94a3b8; font-size: 0.92rem; margin: 0; }",
    ".money-words { background: #1f1a10; border: 1px solid #5c4818; color: #fbbf24; font-size: 0.95rem; padding: 10px 14px; border-radius: 8px; margin-bottom: 14px; }",
    "[data-testid='stMetric'] { background: #131a26; border: 1px solid #243044; border-radius: 12px; padding: 12px 14px; overflow: hidden; }",
    "[data-testid='stMetricLabel'] { font-size: 0.8rem !important; font-weight: 600 !important; color: #94a3b8 !important; }",
    "[data-testid='stMetricValue'] { font-size: clamp(0.88rem, 1.05vw, 1.22rem) !important; font-weight: 700 !important; color: #f8fafc !important; font-variant-numeric: tabular-nums; line-height: 1.25; }",
    ".stTabs [data-baseweb='tab-list'] { gap: 6px; background: #131a26; padding: 6px; border-radius: 10px; border: 1px solid #243044; }",
    ".stTabs [data-baseweb='tab'] { font-size: 0.92rem; font-weight: 600; color: #cbd5e1; border-radius: 8px; padding: 8px 14px; }",
    ".stTabs [aria-selected='true'] { background-color: #2563eb !important; color: #ffffff !important; }",
    "div.stButton > button[kind='primary'] { background: linear-gradient(90deg, #e11d48, #be123c); color: #fff; font-weight: 700; border: none; border-radius: 10px; padding: 0.72rem 1rem; }",
    "</style>",
]
st.markdown("\n".join(CSS_LINES), unsafe_allow_html=True)

# --- Đọc số tiền VNĐ sang tiếng Việt chuẩn ---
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
    result = ", ".join(chunks)
    return result[0].upper() + result[1:] + " đồng"


def fmt_short_vnd(amount: float) -> str:
    if abs(amount) >= 1_000_000_000:
        return f"{amount / 1_000_000_000:,.2f} tỷ"
    if abs(amount) >= 1_000_000:
        return f"{amount / 1_000_000:,.1f} tr"
    return f"{amount:,.0f} đ"


def next_pay_date(prev_dt: date, pay_day: int) -> date:
    y = prev_dt.year + (1 if prev_dt.month == 12 else 0)
    m = 1 if prev_dt.month == 12 else prev_dt.month + 1
    last_d = calendar.monthrange(y, m)[1]
    return date(y, m, min(max(1, pay_day), last_d))


def calc_xirr_monthly(cashflows: list[float]) -> float | None:
    if len(cashflows) < 2 or cashflows[0] >= 0:
        return None
    low, high = -0.05, 0.25
    for _ in range(80):
        mid = (low + high) / 2.0
        npv = sum(cf / ((1.0 + mid) ** t) for t, cf in enumerate(cashflows))
        if npv > 0:
            low = mid
        else:
            high = mid
    r_m = (low + high) / 2.0
    return ((1.0 + r_m) ** 12 - 1.0) * 100.0


def build_loan_schedule(
    principal_vnd: float,
    months: int,
    promo_rate: float,
    promo_months: int,
    float_rate: float,
    grace_months: int,
    method: str,
    disburse_date: date,
    pay_day: int,
    rate_shock_pct: float = 0.0,
    extra_monthly_prin: float = 0.0,
) -> pd.DataFrame:
    bal = float(principal_vnd)
    prev_dt = disburse_date
    grace = min(max(0, grace_months), max(0, months - 1))
    amort_months = max(1, months - grace)
    fixed_prin = principal_vnd / amort_months

    rows = []
    for k in range(1, months + 1):
        if bal <= 0:
            break
        due_dt = next_pay_date(prev_dt, pay_day)
        days = max(1, (due_dt - prev_dt).days)
        base_rate = promo_rate if k <= promo_months else (float_rate + rate_shock_pct)
        rate_dec = max(0.0, base_rate) / 100.0

        interest = bal * rate_dec / 365.0 * days
        if k <= grace:
            prin = 0.0
        elif method == "Gốc đều (Dư nợ giảm dần)":
            prin = fixed_prin if k < months else bal
        else:
            rem_n = max(1, months - k + 1)
            r_m = rate_dec / 12.0
            if r_m > 0:
                pmt_target = bal * (r_m * (1 + r_m) ** rem_n) / ((1 + r_m) ** rem_n - 1)
                prin = max(0.0, min(bal, pmt_target - interest))
            else:
                prin = bal / rem_n

        prin = min(bal, prin + max(0.0, extra_monthly_prin))
        total_pmt = prin + interest
        end_bal = max(0.0, bal - prin)

        rows.append({
            "Kỳ": k,
            "Năm": (k - 1) // 12 + 1,
            "Ngày trả": due_dt.strftime("%d/%m/%Y"),
            "Số ngày": days,
            "Lãi suất (%/năm)": round(base_rate, 2),
            "Dư nợ đầu kỳ": round(bal),
            "Gốc trả": round(prin),
            "Lãi phải trả": round(interest),
            "Tổng gốc + lãi": round(total_pmt),
            "Dư nợ cuối kỳ": round(end_bal),
        })
        bal = end_bal
        prev_dt = due_dt

    return pd.DataFrame(rows)


def to_excel_bytes(sheets: dict[str, pd.DataFrame]) -> bytes:
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for name, frame in sheets.items():
            frame.to_excel(writer, sheet_name=name[:31], index=False)
    return buf.getvalue()


st.markdown(
    '<div class="app-header"><h2>🏦 HỆ THỐNG MÔ PHỎNG &amp; THẨM ĐỊNH KHOẢN VAY (ACTUAL/365)</h2>'
    '<p class="app-sub">Dành cho QHKH / Tư vấn tín dụng: Tối ưu trả thêm gốc, APR/XIRR, DTI/LTV và Stress Test</p></div>',
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("📋 Hồ sơ & Thông số vay")
    customer_name = st.text_input("Tên khách hàng / Mã hồ sơ", value="KH-001")
    loan_m = st.number_input("Số tiền vay (triệu VNĐ)", min_value=10, value=1500, step=50)
    months = st.number_input("Thời gian vay (tháng)", min_value=6, max_value=360, value=120, step=6)
    method = st.selectbox("Phương thức trả nợ", ["Gốc đều (Dư nợ giảm dần)", "Niên kim cố định"])

    st.divider()
    st.subheader("📈 Lãi suất & Ân hạn")
    promo_rate = st.number_input("Lãi suất ưu đãi (%/năm)", min_value=0.0, value=7.20, step=0.1, format="%.2f")
    promo_months = st.number_input("Kỳ ưu đãi (tháng)", min_value=0, max_value=int(months), value=12, step=1)
    float_rate = st.number_input("Lãi suất thả nổi (%/năm)", min_value=0.0, value=10.80, step=0.1, format="%.2f")
    grace_months = st.number_input("Ân hạn gốc (tháng)", min_value=0, max_value=36, value=0, step=1)

    st.divider()
    st.subheader("🚀 Tối ưu trả nợ sớm")
    extra_m = st.number_input("Trả thêm gốc/tháng (triệu VNĐ)", min_value=0.0, value=0.0, step=2.0)

    st.divider()
    st.subheader("💸 Phí & Tất toán sớm")
    upfront_fee_pct = st.number_input("Phí thẩm định/giải ngân (%)", min_value=0.0, value=0.5, step=0.1)
    insurance_pct = st.number_input("Phí bảo hiểm khoản vay (%)", min_value=0.0, value=1.2, step=0.1)
    prepay_penalty_pct = st.number_input("Phí trả trước hạn giả định (%)", min_value=0.0, value=2.0, step=0.1)

    st.divider()
    st.subheader("📅 Lịch giải ngân")
    disburse_date = st.date_input("Ngày giải ngân", value=date(2026, 12, 20), format="DD/MM/YYYY")
    pay_day = st.number_input("Ngày trả nợ hàng tháng", min_value=1, max_value=31, value=25, step=1)

principal_vnd = float(loan_m) * 1_000_000
st.markdown(
    f'<div class="money-words">💰 Hồ sơ: <b>{customer_name}</b> — Bằng chữ: <b>{vnd_to_words(principal_vnd)}</b></div>',
    unsafe_allow_html=True,
)

df_base = build_loan_schedule(
    principal_vnd, int(months), float(promo_rate), int(promo_months),
    float(float_rate), int(grace_months), method, disburse_date, int(pay_day), 0.0, 0.0,
)
df_opt = build_loan_schedule(
    principal_vnd, int(months), float(promo_rate), int(promo_months),
    float(float_rate), int(grace_months), method, disburse_date, int(pay_day), 0.0, float(extra_m) * 1e6,
)
df_stress_15 = build_loan_schedule(
    principal_vnd, int(months), float(promo_rate), int(promo_months),
    float(float_rate), int(grace_months), method, disburse_date, int(pay_day), 1.5, 0.0,
)
df_stress_30 = build_loan_schedule(
    principal_vnd, int(months), float(promo_rate), int(promo_months),
    float(float_rate), int(grace_months), method, disburse_date, int(pay_day), 3.0, 0.0,
)

upfront_fee = principal_vnd * (upfront_fee_pct + insurance_pct) / 100.0
total_interest = float(df_base["Lãi phải trả"].sum())
saved_interest = max(0.0, total_interest - float(df_opt["Lãi phải trả"].sum()))
saved_months = max(0, len(df_base) - len(df_opt))
net_disbursed = max(1.0, principal_vnd - upfront_fee)
cf_list = [-net_disbursed] + [float(x) for x in df_base["Tổng gốc + lãi"].tolist()]
apr_est = calc_xirr_monthly(cf_list)

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Kỳ 1 phải trả", fmt_short_vnd(df_base.loc[0, "Tổng gốc + lãi"]), help=f"{df_base.loc[0, 'Tổng gốc + lãi']:,.0f} đ")
k2.metric("Tổng lãi cơ sở", fmt_short_vnd(total_interest), help=f"{total_interest:,.0f} đ")
k3.metric("Phí ban đầu", fmt_short_vnd(upfront_fee), help=f"{upfront_fee:,.0f} đ")
k4.metric("APR / EAR ước tính", f"{apr_est:.2f}%" if apr_est is not None else "N/A")
k5.metric("Tiết kiệm trả sớm", fmt_short_vnd(saved_interest), delta=f"-{saved_months} kỳ" if saved_months > 0 else "0 kỳ")

tab1, tab2, tab3, tab4 = st.tabs([
    "📊 Lịch trả nợ & Biểu đồ",
    "📅 Tổng hợp theo năm",
    "🛡️ Thẩm định DTI / LTV",
    "⚡ Stress Test lãi suất",
])

with tab1:
    if HAS_PLOTLY:
        fig = go.Figure()
        fig.add_trace(go.Bar(x=df_base["Kỳ"], y=df_base["Gốc trả"], name="Gốc trả"))
        fig.add_trace(go.Bar(x=df_base["Kỳ"], y=df_base["Lãi phải trả"], name="Lãi phải trả"))
        fig.add_trace(
            go.Scatter(
                x=df_base["Kỳ"], y=df_base["Dư nợ cuối kỳ"],
                name="Dư nợ cuối kỳ", yaxis="y2", mode="lines",
            )
        )
        fig.update_layout(
            barmode="stack",
            template="plotly_dark",
            height=380,
            yaxis=dict(title="Gốc / Lãi kỳ (VNĐ)"),
            yaxis2=dict(title="Dư nợ (VNĐ)", overlaying="y", side="right"),
            legend=dict(orientation="h", y=1.14),
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.line_chart(df_base.set_index("Kỳ")[["Tổng gốc + lãi", "Dư nợ cuối kỳ"]])

    st.dataframe(
        df_base.style.format({
            "Dư nợ đầu kỳ": "{:,.0f}",
            "Gốc trả": "{:,.0f}",
            "Lãi phải trả": "{:,.0f}",
            "Tổng gốc + lãi": "{:,.0f}",
            "Dư nợ cuối kỳ": "{:,.0f}",
        }),
        use_container_width=True,
        height=400,
    )

df_year = (
    df_base.groupby("Năm", as_index=False)
    .agg(
        Số_kỳ=("Kỳ", "count"),
        LS_trung_bình=("Lãi suất (%/năm)", "mean"),
        Gốc_năm=("Gốc trả", "sum"),
        Lãi_năm=("Lãi phải trả", "sum"),
        Tổng_trả_năm=("Tổng gốc + lãi", "sum"),
        Dư_nợ_cuối_năm=("Dư nợ cuối kỳ", "last"),
    )
)
df_year["LS_trung_bình"] = df_year["LS_trung_bình"].round(2)

with tab2:
    st.dataframe(
        df_year.style.format({
            "LS_trung_bình": "{:.2f}%",
            "Gốc_năm": "{:,.0f}",
            "Lãi_năm": "{:,.0f}",
            "Tổng_trả_năm": "{:,.0f}",
            "Dư_nợ_cuối_năm": "{:,.0f}",
        }),
        use_container_width=True,
    )

with tab3:
    c_a, c_b, c_c = st.columns(3)
    income_m = c_a.number_input("Thu nhập ròng/tháng (triệu VNĐ)", min_value=5.0, value=45.0, step=2.0) * 1e6
    other_debt_m = c_b.number_input("Nghĩa vụ nợ khác/tháng (triệu VNĐ)", min_value=0.0, value=5.0, step=1.0) * 1e6
    collateral_m = c_c.number_input("Giá trị TSĐB (triệu VNĐ)", min_value=10.0, value=2500.0, step=50.0) * 1e6

    pmt_ref = float(df_base["Tổng gốc + lãi"].max())
    dti = (pmt_ref + other_debt_m) / income_m * 100.0
    ltv = principal_vnd / collateral_m * 100.0
    rem_income = income_m - other_debt_m - pmt_ref
    dti_shock = (pmt_ref + other_debt_m) / (income_m * 0.8) * 100.0

    u1, u2, u3, u4 = st.columns(4)
    u1.metric("DTI đỉnh (cơ sở)", f"{dti:.1f}%")
    u2.metric("DTI khi thu nhập -20%", f"{dti_shock:.1f}%")
    u3.metric("LTV tài sản", f"{ltv:.1f}%")
    u4.metric("Dư dòng tiền/tháng", f"{rem_income:,.0f} đ")

    if dti <= 55 and ltv <= 80 and dti_shock <= 70:
        st.success("Nhận định thẩm định: Hồ sơ đạt ngưỡng an toàn tham khảo (cả cơ sở lẫn shock thu nhập -20%).")
    elif dti <= 70 and ltv <= 90:
        st.warning("Nhận định thẩm định: Căng thẳng dòng tiền nhẹ — nên bổ sung đồng vay, tăng TSĐB hoặc kéo dài kỳ hạn.")
    else:
        st.error("Nhận định thẩm định: Rủi ro tín dụng cao — cần hạ hạn mức vay hoặc điều chỉnh phương thức trả.")

summary_stress = pd.DataFrame([
    {
        "Kịch bản": "Cơ sở (0%)",
        "Lãi thả nổi (%/năm)": float_rate,
        "Tổng lãi (VNĐ)": df_base["Lãi phải trả"].sum(),
        "Chênh lệch lãi so với cơ sở": 0,
        "Kỳ trả cao nhất": df_base["Tổng gốc + lãi"].max(),
    },
    {
        "Kịch bản": "Stress +1.5%",
        "Lãi thả nổi (%/năm)": float_rate + 1.5,
        "Tổng lãi (VNĐ)": df_stress_15["Lãi phải trả"].sum(),
        "Chênh lệch lãi so với cơ sở": df_stress_15["Lãi phải trả"].sum() - total_interest,
        "Kỳ trả cao nhất": df_stress_15["Tổng gốc + lãi"].max(),
    },
    {
        "Kịch bản": "Stress +3.0%",
        "Lãi thả nổi (%/năm)": float_rate + 3.0,
        "Tổng lãi (VNĐ)": df_stress_30["Lãi phải trả"].sum(),
        "Chênh lệch lãi so với cơ sở": df_stress_30["Lãi phải trả"].sum() - total_interest,
        "Kỳ trả cao nhất": df_stress_30["Tổng gốc + lãi"].max(),
    },
])

with tab4:
    st.dataframe(
        summary_stress.style.format({
            "Lãi thả nổi (%/năm)": "{:.2f}%",
            "Tổng lãi (VNĐ)": "{:,.0f}",
            "Chênh lệch lãi so với cơ sở": "{:+,.0f}",
            "Kỳ trả cao nhất": "{:,.0f}",
        }),
        use_container_width=True,
    )

excel_bytes = to_excel_bytes({
    "Tong_hop_nam": df_year,
    "Lich_tra_no": df_base,
    "Lich_toi_uu_som": df_opt,
    "Stress_test_tom_tat": summary_stress,
})
st.download_button(
    "📥 Xuất báo cáo Excel (.xlsx)",
    data=excel_bytes,
    file_name=f"tham_dinh_{customer_name}.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
)
