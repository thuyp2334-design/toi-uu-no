import streamlit as st
import pandas as pd

st.set_page_config(page_title="Tối ưu tất toán nợ", layout="centered")

st.title("💳 KẾ HOẠCH TỐI ƯU TẤT TOÁN NỢ")
st.caption("So sánh chiến lược Avalanche (Lãi cao trước) & Snowball (Nợ nhỏ trước)")

st.subheader("1. Nhập các khoản nợ hiện tại")
default_debts = pd.DataFrame([
    {"Khoản nợ": "Thẻ tín dụng A", "Dư nợ (VNĐ)": 15000000, "Lãi suất (%/năm)": 28.0, "Trả tối thiểu/tháng": 750000},
    {"Khoản nợ": "Ví trả sau B", "Dư nợ (VNĐ)": 6000000, "Lãi suất (%/năm)": 20.0, "Trả tối thiểu/tháng": 500000},
    {"Khoản nợ": "Vay tiêu dùng C", "Dư nợ (VNĐ)": 25000000, "Lãi suất (%/năm)": 16.0, "Trả tối thiểu/tháng": 1200000},
])
debts_df = st.data_editor(default_debts, num_rows="dynamic", use_container_width=True)

extra_payment = st.number_input(
    "Số tiền có thể trả DƯ thêm mỗi tháng (VNĐ)",
    min_value=0, value=1000000, step=200000
)

def simulate(df, extra, method="avalanche"):
    items = []
    for _, r in df.iterrows():
        bal = float(r["Dư nợ (VNĐ)"] or 0)
        if bal > 0:
            items.append({
                "name": str(r["Khoản nợ"]),
                "balance": bal,
                "rate_m": float(r["Lãi suất (%/năm)"] or 0) / 100.0 / 12.0,
                "min_pay": float(r["Trả tối thiểu/tháng"] or 0),
            })
    if not items:
        return 0, 0.0

    months = 0
    total_interest = 0.0
    while any(x["balance"] > 1 for x in items) and months < 360:
        months += 1
        for x in items:
            if x["balance"] > 0:
                interest = x["balance"] * x["rate_m"]
                total_interest += interest
                x["balance"] += interest

        pool_extra = float(extra)
        for x in items:
            if x["balance"] > 0:
                pay = min(x["balance"], x["min_pay"])
                x["balance"] -= pay
                if x["min_pay"] > pay:
                    pool_extra += (x["min_pay"] - pay)

        active = [x for x in items if x["balance"] > 0]
        if method == "avalanche":
            active.sort(key=lambda x: x["rate_m"], reverse=True)
        else:
            active.sort(key=lambda x: x["balance"])

        for x in active:
            if pool_extra <= 0:
                break
            pay = min(x["balance"], pool_extra)
            x["balance"] -= pay
            pool_extra -= pay

    return months, total_interest

if st.button("Phân tích & So sánh", type="primary"):
    m_av, int_av = simulate(debts_df, extra_payment, "avalanche")
    m_sn, int_sn = simulate(debts_df, extra_payment, "snowball")

    st.subheader("2. Kết quả so sánh")
    c1, c2 = st.columns(2)
    with c1:
        st.info(f"**Avalanche (Lãi cao trước)**\n\n- Hết nợ sau: **{m_av} tháng**\n- Tổng lãi: **{int_av:,.0f} đ**")
    with c2:
        st.success(f"**Snowball (Nợ nhỏ trước)**\n\n- Hết nợ sau: **{m_sn} tháng**\n- Tổng lãi: **{int_sn:,.0f} đ**")

    diff = int_sn - int_av
    if diff > 0:
        st.write(f"👉 Chiến lược **Avalanche** giúp bạn tiết kiệm hơn **{diff:,.0f} đ** tiền lãi.")
    elif diff < 0:
        st.write(f"👉 Chiến lược **Snowball** giúp bạn tiết kiệm hơn **{abs(diff):,.0f} đ** tiền lãi.")
    else:
        st.write("👉 Hai chiến lược có tổng tiền lãi tương đương nhau với số liệu hiện tại.")