import streamlit as st
import pandas as pd
import plotly.express as px
import requests
from datetime import datetime
import base64

st.set_page_config(page_title="iSolve Sales Insights", layout="wide")
st.title("🚀 iSolve Produce Sales Insights Tool")

st.sidebar.header("Authentication")
username = st.sidebar.text_input("Username")
password = st.sidebar.text_input("Password", type="password")

st.sidebar.header("Date Range")
col1, col2 = st.sidebar.columns(2)
dFrom = col1.date_input("From", datetime(2025, 1, 1))
dTo = col2.date_input("To", datetime.today())

if st.sidebar.button("🔄 Load / Refresh Sales Data", type="primary"):
    if not username or not password:
        st.error("Please enter username and password")
        st.stop()
    
    with st.spinner("Fetching data..."):
        try:
            url = f"https://trufresh.isolveproduce.net/GrwSalesByPostDateAPI.aspx?dFrom={dFrom.strftime('%m/%d/%Y')}&dTo={dTo.strftime('%m/%d/%Y')}"
            credentials = base64.b64encode(f"{username}:{password}".encode()).decode()
            headers = {"Authorization": f"Basic {credentials}"}
            
            response = requests.get(url, headers=headers, timeout=60)
            
            if response.status_code == 200:
                data = response.json()
                df = pd.DataFrame(data)
                df.columns = [col.strip().replace(" ", "_").replace(".", "") for col in df.columns]
                st.session_state.df = df
                st.success(f"✅ Loaded {len(df):,} records!")
            else:
                st.error(f"API Error: {response.status_code}")
        except Exception as e:
            st.error(f"Failed to load: {str(e)}")

# ====================== MAIN DASHBOARD ======================
if 'df' in st.session_state:
    df = st.session_state.df.copy()
    
    revenue_col = next((col for col in df.columns if "Gross" in col or "Amount" in col), None)
    qty_col = 'Qty' if 'Qty' in df.columns else None
    date_col = next((col for col in df.columns if "Date" in col), None)
    commodity_col = next((col for col in df.columns if "Commodity" in col), None)
    variety_col = 'Variety_Name' if 'Variety_Name' in df.columns else None
    size_col = 'Size_Code' if 'Size_Code' in df.columns else None
    pack_col = 'Pack_Style_Code' if 'Pack_Style_Code' in df.columns else None

    df[date_col] = pd.to_datetime(df[date_col], errors='coerce')
    if revenue_col and qty_col:
        df['Avg_Price'] = df[revenue_col] / df[qty_col]

    # Main Metrics
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Revenue", f"${df[revenue_col].sum():,.2f}")
    col2.metric("Total Quantity", f"{df[qty_col].sum():,}")
    col3.metric("Records", len(df))
    col4.metric("Avg Price/Unit", f"${df['Avg_Price'].mean():.2f}" if 'Avg_Price' in df.columns else "N/A")

    st.subheader("Overall Revenue Trend")
    daily = df.groupby(df[date_col].dt.date)[revenue_col].sum().reset_index()
    st.plotly_chart(px.line(daily, x=date_col, y=revenue_col, title="Daily Revenue"), use_container_width=True)

    # ====================== ALL PRODUCTS DEEP DIVE ======================
    st.divider()
    st.subheader("📊 All Products Deep Dive (Weekly Price & Volume)")

    # Create clean Product Name
    df['Product'] = df.apply(
        lambda row: f"{row[commodity_col] if commodity_col else ''} | "
                    f"{row[variety_col] if variety_col else ''} | "
                    f"{row[size_col] if size_col else ''} | "
                    f"{row[pack_col] if pack_col else ''}".strip(" |"),
        axis=1
    )

    # Weekly aggregation
    df['Week'] = df[date_col].dt.to_period('W').dt.start_time
    weekly = df.groupby(['Week', 'Product', commodity_col]).agg({
        revenue_col: 'sum',
        qty_col: 'sum',
        'Avg_Price': 'mean'
    }).reset_index()
    weekly.columns = ['Week', 'Product', 'Commodity', 'Revenue', 'Quantity', 'Avg_Price']

    # Commodity filter
    commodities = sorted(weekly['Commodity'].dropna().unique())
    selected_commodities = st.multiselect("Filter by Commodity", commodities, default=commodities[:5])

    if selected_commodities:
        filtered_weekly = weekly[weekly['Commodity'].isin(selected_commodities)]
        
        # Top products in selected commodities
        top_products = filtered_weekly.groupby('Product')['Revenue'].sum().nlargest(30).index.tolist()
        selected_products = st.multiselect(
            "Select Products to Compare (up to 8 recommended)", 
            top_products, 
            default=top_products[:6]
        )

        if selected_products:
            plot_df = filtered_weekly[filtered_weekly['Product'].isin(selected_products)]

            # Price Trend
            st.plotly_chart(
                px.line(plot_df, x='Week', y='Avg_Price', color='Product',
                        title="Weekly Average Price Trend by Product",
                        markers=True, height=700),
                use_container_width=True
            )

            # Quantity Trend
            st.plotly_chart(
                px.line(plot_df, x='Week', y='Quantity', color='Product',
                        title="Weekly Quantity Sold by Product",
                        markers=True, height=600),
                use_container_width=True
            )

            # Summary Table
            st.subheader("📋 Summary Table")
            summary = plot_df.groupby('Product').agg({
                'Avg_Price': ['mean', 'min', 'max'],
                'Quantity': 'sum',
                'Revenue': 'sum'
            }).round(2)
            summary.columns = ['Avg Price', 'Lowest Price', 'Highest Price', 'Total Qty', 'Total Revenue']
            st.dataframe(summary, use_container_width=True)

        else:
            st.info("Select one or more products above to see trends.")

    else:
        st.info("Select at least one commodity to begin analysis.")

    # Optional: Full product list
    if st.checkbox("Show All Unique Products in Data"):
        st.dataframe(weekly.groupby(['Commodity', 'Product']).size().reset_index(name='Records').sort_values('Records', ascending=False))

else:
    st.info("👈 Enter credentials and click **Load / Refresh Sales Data** to begin.")
