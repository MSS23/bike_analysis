import streamlit as st

# MUST be first Streamlit command
st.set_page_config(page_title="London Cycle Hire – Operational Insights", layout="wide")

# Import page modules after set_page_config
from kpi_summary import show_kpi_summary
from bike_maintenance import show_bike_maintenance
from station_capacity import show_station_capacity
from live_station_map import show_live_station_map
from demand_forecast import show_demand_forecast

# Sidebar navigation
page = st.sidebar.selectbox(
    "Select a Page",
    [
        "📊 Overview",
        "🔧 Bike Maintenance",
        "🌇️ Station Capacity / Rebalancing",
        "🗺️ Live Station Map & Availability",
        "🤖 AI Demand Forecasting"
    ],
)

# Route to selected page
if page == "📊 Overview":
    show_kpi_summary()
elif page == "🔧 Bike Maintenance":
    show_bike_maintenance()
elif page == "🌇️ Station Capacity / Rebalancing":
    show_station_capacity()
elif page == "🗺️ Live Station Map & Availability":
    show_live_station_map()
elif page == "🤖 AI Demand Forecasting":
    show_demand_forecast()
