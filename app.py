import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sklearn.linear_model import LinearRegression
import warnings
warnings.filterwarnings('ignore')

# PDF generation
try:
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.pagesizes import A4
    REPORTLAB_AVAILABLE = True
except ImportError:
    st.warning("reportlab not available. PDF download disabled.")
    REPORTLAB_AVAILABLE = False

# ---------- FORECASTING FUNCTION ----------
def forecast_demand(product_df, forecast_days=30):
    """Simple demand forecasting using linear regression"""
    df = product_df.sort_values('date').copy()
    df['days'] = (df['date'] - df['date'].min()).dt.days
    
    X = df[['days']].values
    y = df['demand'].values
    
    model = LinearRegression()
    model.fit(X, y)
    
    future_days = np.arange(df['days'].max() + 1, df['days'].max() + 1 + forecast_days).reshape(-1, 1)
    predictions = model.predict(future_days)
    
    return pd.DataFrame({
        'date': pd.date_range(start=df['date'].max() + timedelta(days=1), periods=forecast_days),
        'yhat': np.maximum(0, predictions)  # No negative demand
    })

# ---------- EOQ CALCULATION ----------
def calculate_eoq(annual_demand, setup_cost=100, holding_cost_per_unit=0.2):
    """Economic Order Quantity calculation"""
    if annual_demand <= 0:
        return 0
    return np.sqrt((2 * annual_demand * setup_cost) / holding_cost_per_unit)

# ---------- VENDOR SELECTION ----------
def select_best_vendor(latest_row):
    """Select best vendor based on rate * delivery_time score (lower is better)"""
    vendors = {
        'Alpha': latest_row.get('alpha_rate', 0) * latest_row.get('alpha_delivery_time', 999),
        'Beta': latest_row.get('beta_rate', 0) * latest_row.get('beta_delivery_time', 999),
        'Gamma': latest_row.get('gamma_rate', 0) * latest_row.get('gamma_delivery_time', 999),
        'Zeta': latest_row.get('zeta_rate', 0) * latest_row.get('zeta_delivery_time', 999),
        'Sigma': latest_row.get('sigma_rate', 0) * latest_row.get('sigma_delivery_time', 999)
    }
    
    best_vendor = min(vendors, key=vendors.get)
    best_score = vendors[best_vendor]
    
    return best_vendor, best_score

# ---------- PDF FUNCTION ----------
def generate_po_pdf(product, order_qty, vendor, score):
    if not REPORTLAB_AVAILABLE:
        return None
        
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
        ["Order Quantity", f"{order_qty:.0f}"],
        ["Selected Vendor", vendor],
        ["Vendor Score", f"{score:.2f}"]
    ]

    table = Table(data)
    table.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 1, colors.black),
        ('BACKGROUND', (0,0), (-1,0), colors.lightgrey)
    ]))

    elements.append(table)
    doc.build(elements)
    return file_path

# ---------- STREAMLIT APP ----------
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

    # Ensure date column exists and is datetime
    if 'date' in df.columns:
        df['date'] = pd.to_datetime(df['date'])
    else:
        st.error("Excel file must contain a 'date' column")
        st.stop()

    # =========================
    # 📊 DASHBOARD (ALL PRODUCTS)
    # =========================
    st.header("📊 Portfolio Dashboard")

    summary = []

    for product in df['product_name'].unique():
        product_df = df[df['product_name'] == product].sort_values('date')
        
        if len(product_df) == 0:
            continue
            
        latest = product_df.iloc[-1]

        current_stock = latest.get('current_stock', 0)
        reorder_level = latest.get('reorder_level', 0)

        status = "OK"
        if current_stock < reorder_level:
            status = "REORDER"

        summary.append({
            "Product": product,
            "Current Stock": current_stock,
            "Reorder Level": reorder_level,
            "Status": status
        })

    if summary:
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

    if 'product_name' in df.columns:
        products = df['product_name'].unique()
        selected_product = st.selectbox("Select Product", products)

        product_df = df[df['product_name'] == selected_product].sort_values('date')

        if len(product_df) > 0:
            current_stock = product_df['current_stock'].iloc[-1]
            reorder_level = product_df['reorder_level'].iloc[-1]

            col1, col2 = st.columns(2)
            col1.metric("Current Stock", current_stock)
            col2.metric("Reorder Level", reorder_level)

            if st.button("Run AI Agent", type="primary"):
                with st.spinner("Running AI Procurement Agent..."):
                    # 🔮 Forecast (30-day demand)
                    forecast = forecast_demand(product_df)
                    predicted_demand = forecast['yhat'].sum()

                    # 💰 EOQ (annualize demand)
                    annual_demand = predicted_demand * 12
                    eoq_qty = calculate_eoq(annual_demand)
                    order_qty = max(0, eoq_qty - current_stock)

                    # 🏭 Vendor
                    latest_row = product_df.iloc[-1]
                    best_vendor, best_score = select_best_vendor(latest_row)

                    if current_stock < reorder_level:
                        st.success(f"📦 **EOQ Optimized Order Quantity:** {order_qty:.0f}")
                        st.success(f"🏭 **Selected Vendor:** {best_vendor}")
                        st.success(f"📊 **Vendor Score:** {best_score:.2f}")

                        # PDF Download
                        pdf_path = generate_po_pdf(
                            selected_product,
                            order_qty,
                            best_vendor,
                            best_score
                        )
                        
                        if pdf_path and os.path.exists(pdf_path):
                            with open(pdf_path, "rb") as f:
                                st.download_button(
                                    label="📄 Download Purchase Order",
                                    data=f.read(),
                                    file_name=pdf_path,
                                    mime="application/pdf"
                                )
                        else:
                            st.info("PDF generation unavailable (install reportlab)")

                    else:
                        st.info("✅ Stock level is sufficient. No order needed.")

                    # Charts
                    st.subheader("📈 Demand Forecast")
                    fig_data = pd.concat([
                        product_df[['date', 'demand']].rename(columns={'demand': 'Actual'}),
                        forecast.rename(columns={'yhat': 'Forecast'})
                    ])
                    st.line_chart(fig_data.set_index('date'))

                    # Vendor Comparison
                    st.subheader("🏭 Vendor Comparison")
                    vendor_data = {
                        "Vendor": ["Alpha","Beta","Gamma","Zeta","Sigma"],
                        "Rate": [
                            latest_row.get("alpha_rate", 0),
                            latest_row.get("beta_rate", 0),
                            latest_row.get("gamma_rate", 0),
                            latest_row.get("zeta_rate", 0),
                            latest_row.get("sigma_rate", 0)
                        ],
                        "Delivery Time": [
                            latest_row.get("alpha_delivery_time", 0),
                            latest_row.get("beta_delivery_time", 0),
                            latest_row.get("gamma_delivery_time", 0),
                            latest_row.get("zeta_delivery_time", 0),
                            latest_row.get("sigma_delivery_time", 0)
                        ],
                        "Score": [
                            latest_row.get("alpha_rate", 0) * latest_row.get("alpha_delivery_time", 999),
                            latest_row.get("beta_rate", 0) * latest_row.get("beta_delivery_time", 999),
                            latest_row.get("gamma_rate", 0) * latest_row.get("gamma_delivery_time", 999),
                            latest_row.get("zeta_rate", 0) * latest_row.get("zeta_delivery_time", 999),
                            latest_row.get("sigma_rate", 0) * latest_row.get("sigma_delivery_time", 999)
                        ]
                    }
                    st.dataframe(pd.DataFrame(vendor_data))
        else:
            st.warning("No data found for selected product")
    else:
        st.error("Excel file must contain 'product_name' column")

else:
    st.info("👆 Please upload an Excel file with columns: date, product_name, demand, current_stock, reorder_level, and vendor columns (alpha_rate, etc.)")

# Add import for os at top if using file checks
