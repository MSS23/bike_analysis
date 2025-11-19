"""
Data loading utilities for London Bicycle Hires Dashboard.
Handles loading historical trip and station data from Parquet files.
"""

from pathlib import Path
import pandas as pd
import os
from google.cloud import bigquery
import streamlit as st

# Calculate the storage path relative to this file
# app/utils/data_loader.py -> go up 2 levels to project root
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_STORAGE = PROJECT_ROOT / "eda" / "storage" / "Bronze"


@st.cache_data(ttl=3600)  # Cache for 1 hour (3600 seconds)
def load_trips_data() -> pd.DataFrame:
    """
    Load historical bicycle trip data.

    Cached for 1 hour to improve performance. Use st.cache_data.clear() to force reload.

    Returns:
        DataFrame with trip records including bike_id, start/end stations, duration, etc.
    """
    trips_path = DATA_STORAGE / "cycle_hire_2022.parquet"

    if not trips_path.exists():
        raise FileNotFoundError(f"Trip data not found: {trips_path}")

    return pd.read_parquet(trips_path)


@st.cache_data(ttl=3600)  # Cache for 1 hour (3600 seconds)
def load_stations_data() -> pd.DataFrame:
    """
    Load bicycle station metadata.

    Cached for 1 hour to improve performance. Use st.cache_data.clear() to force reload.

    Returns:
        DataFrame with station info including id, name, location, dock capacity, etc.
    """
    import pyarrow.parquet as pq

    stations_path = DATA_STORAGE / "cycle_stations.parquet"

    if not stations_path.exists():
        raise FileNotFoundError(f"Station data not found: {stations_path}")

    # Read parquet using PyArrow directly to avoid dbdate type issues
    table = pq.read_table(stations_path)

    # Convert to pandas without trying to preserve extension types
    df = table.to_pandas(ignore_metadata=True, types_mapper=pd.ArrowDtype)

    # Convert numeric columns to standard float/int types
    numeric_columns = ['latitude', 'longitude', 'bikes_count', 'docks_count', 'nbEmptyDocks', 'id']
    for col in numeric_columns:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')

    # Manually convert date columns to standard datetime
    date_columns = ['install_date', 'removal_date']
    for col in date_columns:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce')

    return df


# Google Cloud Platform BigQuery configuration
# Note: Update the credentials path to match your local setup
GCP_PROJECT = "london-bike-hire-dataset-test"
GCP_LOCATION = "EU"
CREDENTIALS_PATH = PROJECT_ROOT / "credentials" / "bq_viewer_key.json"


@st.cache_resource
def get_bigquery_client():
    """
    Initialize and cache the BigQuery client connection.

    Uses @st.cache_resource to maintain a single connection across reruns.
    This prevents creating multiple client instances and improves performance.

    Returns:
        BigQuery Client instance if credentials exist, None otherwise
    """
    if CREDENTIALS_PATH.exists():
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = str(CREDENTIALS_PATH)
        return bigquery.Client(project=GCP_PROJECT, location=GCP_LOCATION)
    else:
        st.warning(f"BigQuery credentials not found at {CREDENTIALS_PATH}")
        return None


# Initialize the BigQuery client (cached)
bigquery_client = get_bigquery_client()
