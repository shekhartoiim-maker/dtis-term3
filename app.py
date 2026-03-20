import streamlit as st
import pandas as pd
from datetime import datetime

from forecasting import forecast_demand
from procurement_logic import (
    calculate_order_quantity,
    calculate_eoq,
    select_best_vendor
)

# PDF
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4


# ---------- PDF FUNCTION ----------
def generate_po_pdf(product, order_qty, vendor, score):

    file_path = f"PO_{product.replace(' ', '_')}.pdf"

    doc = SimpleDocTemplate(file_path, pagesize=A4)
    styles = getSampleStyleSheet()

    elements = []

    elements.append(Paragraph("<b>Purchase Order</b>", styles['Title']))
    elements.append(Spacer(1, 12))

    elements.append(Paragraph(f"Date: {datetime.now().strftime('%Y-%m-%d')}", styles['Normal']))
    elements.append(Spacer(1, 12))

    data = [
        ["Product", product],
        ["Order Quantity", order_qty],
        ["Selected Vendor", vendor],
        ["Vendor Score", score]
    ]

    table = Table(data)
    table.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 1, colors.black),
        ('BACKGROUND', (0,0), (-1,0), colors.lightgrey)
    ]))

    elements.append(table)

    doc.build(elements)

    return file_path


# ---------- STREAMLIT ----------
st.title("🚀 AI Procurement + Cost Optimization Agent")

uploaded_file = st.file_uploader("Upload Excel File", type=["xlsx"])

if uploaded_file:

    df = pd.read_excel(uploaded_file)

    # CLEAN COLUMNS
    df.columns = (
        df.columns
        .str.strip()
        .str.lower()
        .str.replace(" ", "_")
    )

    df['date'] = pd.to_datetime(df['date'])

    # =========================
    # 📊 DASHBOARD (ALL PRODUCTS)
    # =========================
    st.header("📊 Portfolio Dashboard")

    summary = []

    for product in df['product_name'].unique():

        product_df = df[df['product_name'] == product].sort_values('date')

        latest = product_df.iloc[-1]

        current_stock = latest['current_stock']
        reorder_level = latest['reorder_level']

        status = "OK"
        if current_stock < reorder_level:
            status = "REORDER"

        summary.append({
            "Product": product,
            "Current Stock": current_stock,
            "Reorder Level": reorder_level,
            "Status": status
        })

    dashboard_df = pd.DataFrame(summary)

    st.dataframe(dashboard_df)

    # KPIs
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Products", len(dashboard_df))
    col2.metric("Reorder Needed", (dashboard_df['Status'] == "REORDER").sum())
    col3.metric("Healthy Products", (dashboard_df['Status'] == "OK").sum())

    # Chart
    st.subheader("Stock vs Reorder Level")
    st.bar_chart(
        dashboard_df.set_index("Product")[["Current Stock", "Reorder Level"]]
    )

    # =========================
    # 🎯 SINGLE PRODUCT ANALYSIS
    # =========================
    st.header("🔍 Product-Level Decision")

    products = df['product_name'].unique()
    selected_product = st.selectbox("Select Product", products)

    product_df = df[df['product_name'] == selected_product].sort_values('date')

    current_stock = product_df['current_stock'].iloc[-1]
    reorder_level = product_df['reorder_level'].iloc[-1]

    st.write("Current Stock:", current_stock)
    st.write("Reorder Level:", reorder_level)

    if st.button("Run AI Agent"):

        # 🔮 Forecast
        forecast = forecast_demand(product_df)

        predicted_demand = forecast['yhat'][-30:].sum()

        # 💰 EOQ
        eoq_qty = calculate_eoq(predicted_demand)

        order_qty = max(0, eoq_qty - current_stock)

        # 🏭 Vendor
        latest_row = product_df.iloc[-1]
        best_vendor, best_score = select_best_vendor(latest_row)

        if current_stock < reorder_level:

            st.success(f"📦 EOQ Optimized Order Quantity: {order_qty}")
            st.success(f"🏭 Selected Vendor: {best_vendor}")
            st.success(f"📊 Vendor Score: {best_score}")

            # PDF
            pdf_path = generate_po_pdf(
                selected_product,
                order_qty,
                best_vendor,
                best_score
            )

            with open(pdf_path, "rb") as f:
                st.download_button(
                    label="📄 Download Purchase Order",
                    data=f,
                    file_name=pdf_path,
                    mime="application/pdf"
                )

        else:
            st.info("✅ Stock level is sufficient")

        # Demand Chart
        st.subheader("Demand Trend")
        st.line_chart(product_df.set_index('date')['demand'])

        # Vendor Comparison
        st.subheader("Vendor Comparison")

        vendor_data = {
            "Vendor": ["Alpha","Beta","Gamma","Zeta","Sigma"],
            "Rate": [
                latest_row["alpha_rate"],
                latest_row["beta_rate"],
                latest_row["gamma_rate"],
                latest_row["zeta_rate"],
                latest_row["sigma_rate"]
            ],
            "Delivery Time": [
                latest_row["alpha_delivery_time"],
                latest_row["beta_delivery_time"],
                latest_row["gamma_delivery_time"],
                latest_row["zeta_delivery_time"],
                latest_row["sigma_delivery_time"]
            ]
        }

        st.table(pd.DataFrame(vendor_data))
