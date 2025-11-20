import streamlit as st
import pandas as pd
import folium
from folium.plugins import MarkerCluster
from streamlit_folium import st_folium
import os

def show_live_station_map():
    st.title("🚲 Live Station Map & Availability")

    DATA_PATH = os.path.join(
        os.path.dirname(__file__),
        '../eda/storage/Silver/cleaned_cycle_stations.parquet'
    )

    @st.cache_data
    def load_station_data():
        return pd.read_parquet(DATA_PATH)

    stations = load_station_data()

    # Sidebar filters
    st.sidebar.header("Filter Stations")
    installed_only = st.sidebar.checkbox("Show only installed stations", value=True)
    min_bikes = st.sidebar.slider("Minimum available bikes", 0, int(stations['bikes_count'].max()), 0)
    min_docks = st.sidebar.slider("Minimum empty docks", 0, int(stations['nbEmptyDocks'].max()), 0)

    # Filter logic
    filtered = stations.copy()
    if installed_only:
        filtered = filtered[filtered['installed'] == 'True']
    filtered = filtered[(filtered['bikes_count'] >= min_bikes) & (filtered['nbEmptyDocks'] >= min_docks)]

    # Sidebar summary
    st.sidebar.markdown("---")
    st.sidebar.subheader("Summary of Visible Stations")
    st.sidebar.metric("Total Stations", len(filtered))
    st.sidebar.metric("Total Bikes", int(filtered['bikes_count'].sum()))
    st.sidebar.metric("Total Empty Docks", int(filtered['nbEmptyDocks'].sum()))
    st.sidebar.metric("Total Docks", int(filtered['docks_count'].sum()))

    # Center map
    if not filtered.empty:
        map_center = [filtered['latitude'].mean(), filtered['longitude'].mean()]
    else:
        map_center = [stations['latitude'].mean(), stations['longitude'].mean()]

    m = folium.Map(location=map_center, zoom_start=12)
    marker_cluster = MarkerCluster().add_to(m)

    for _, row in filtered.iterrows():
        # Status badges
        status = []
        if row['locked'] == 'true':
            status.append('<span style="color:red;font-weight:bold;">🔒 Locked</span>')
        if row['temporary'] == 'true':
            status.append('<span style="color:orange;font-weight:bold;">⏳ Temporary</span>')
        if pd.notnull(row['removal_date']):
            status.append('<span style="color:gray;">🗑️ Scheduled for Removal</span>')
        status_html = '<br>'.join(status)
        # Dates
        install_date = row['install_date'].strftime('%Y-%m-%d') if pd.notnull(row['install_date']) else 'N/A'
        removal_date = row['removal_date'].strftime('%Y-%m-%d') if pd.notnull(row['removal_date']) else 'N/A'
        # Popup
        popup = f"""
        <b>{row['name']}</b><br>
        <b>Bikes:</b> {row['bikes_count']}<br>
        <b>Empty Docks:</b> {row['nbEmptyDocks']}<br>
        <b>Total Docks:</b> {row['docks_count']}<br>
        <b>Installed:</b> {row['installed']}<br>
        <b>Install Date:</b> {install_date}<br>
        <b>Removal Date:</b> {removal_date}<br>
        {status_html}
        """
        # Color by bikes availability
        color = 'green'
        if row['bikes_count'] == 0:
            color = 'red'
        elif row['bikes_count'] < 5:
            color = 'orange'
        folium.Marker(
            location=[float(row['latitude']), float(row['longitude'])],
            popup=folium.Popup(popup, max_width=300),
            icon=folium.Icon(color=color, icon='bicycle', prefix='fa')
        ).add_to(marker_cluster)

    st_folium(m, width=900, height=600) 