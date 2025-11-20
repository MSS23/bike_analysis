"""
Helper functions for data quality checks, spatial analysis, and capacity monitoring.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import pytz
from sklearn.neighbors import BallTree

# Earth's radius in metres (used for distance calculations)
EARTH_RADIUS_M = 6_371_000


# ============================================================================
# DATA QUALITY VALIDATION
# ============================================================================

def _is_non_numeric(series: pd.Series) -> pd.Series:
    """Check if series values are non-numeric (helper for validation)."""
    return ~series.astype(str).str.isnumeric()


def dq_validity_bike_hire(df: pd.DataFrame, return_masks: bool = False):
    """
    Perform data quality validation on bike hire trip data.

    Args:
        df: DataFrame containing trip records
        return_masks: If True, return both summary and boolean masks for each rule

    Returns:
        Summary DataFrame (and optionally dict of boolean masks)
    """
    df = df.copy()
    df["start_date"] = pd.to_datetime(df["start_date"], errors="coerce")

    # Define validation rules
    masks = {
        "Year not 2015-2023": ~df["start_date"].dt.year.between(2015, 2023),
        "Duration ≤ 0 OR ≥ 86400": (df["duration"] <= 0) | (df["duration"] >= 86400),
        "bike_id non-numeric": _is_non_numeric(df["bike_id"]),
        "start_station_id non-numeric": _is_non_numeric(df["start_station_id"]),
        "end_station_id non-numeric": _is_non_numeric(df["end_station_id"]),
        "rental_id non-numeric": _is_non_numeric(df["rental_id"]),
    }

    # Build summary table
    summary = pd.DataFrame({
        "rule": list(masks.keys()),
        "invalid_rows": [mask.sum() for mask in masks.values()],
    })
    summary["total_rows"] = len(df)
    summary["invalid_%"] = (summary["invalid_rows"] / summary["total_rows"] * 100).round(2)

    return (summary, masks) if return_masks else summary


# ============================================================================
# MAINTENANCE TRIAGE
# ============================================================================


def dq_validity_bike_triage(df: pd.DataFrame, return_masks: bool = False):
    """
    Data quality checks with operational labels for bike maintenance triage.
    Similar to dq_validity_bike_hire but with user-friendly labels.

    Args:
        df: DataFrame containing trip records
        return_masks: If True, return both summary and boolean masks

    Returns:
        Summary DataFrame (and optionally dict of boolean masks)
    """
    # Define validation rules with operational context
    masks = {
        "⚠️ Year not in 2015–2023 (possible test/faulty clock)":
            ~df["start_date"].dt.year.between(2015, 2023),
        "⏱️ Duration ≤ 0 or > 24h (possible logging or docking error)":
            (df["duration"] <= 0) | (df["duration"] >= 86400),
        "🔧 Bike ID not recognised (likely unregistered or test bike)":
            _is_non_numeric(df["bike_id"]),
        "📍 Start station invalid (bike may not have docked in)":
            _is_non_numeric(df["start_station_id"]),
        "📍 End station invalid (bike may not have docked out)":
            _is_non_numeric(df["end_station_id"]),
        "🧾 Rental session corrupt or missing ID":
            _is_non_numeric(df["rental_id"]),
    }

    # Build summary table
    summary_df = pd.DataFrame({
        "Validation Rule": list(masks.keys()),
        "Flagged Records": [mask.sum() for mask in masks.values()],
    })

    return (summary_df, masks) if return_masks else summary_df


# ============================================================================
# STATION CAPACITY MONITORING
# ============================================================================

def get_bikes_at_station_date(df: pd.DataFrame, start_dt: datetime, end_dt: datetime) -> pd.DataFrame:
    """
    Count unique bikes present at each station within a time window.

    Args:
        df: Trip DataFrame with end_date and end_station_id
        start_dt: Start of time window
        end_dt: End of time window

    Returns:
        DataFrame with end_station_id and bikes_present count
    """
    df_window = df[(df["end_date"] >= start_dt) & (df["end_date"] < end_dt)]
    return (
        df_window.groupby("end_station_id")["bike_id"]
        .nunique()
        .reset_index(name="bikes_present")
    )


def get_bikes_at_station_right_now(df: pd.DataFrame) -> pd.DataFrame:
    """
    Count bikes at each station based on trips in the last hour.
    Uses current date/time but mapped to 2022 (since dataset is from 2022).

    Args:
        df: Trip DataFrame with end_date and end_station_id

    Returns:
        DataFrame with end_station_id and bikes_present count
    """
    uk_tz = pytz.timezone("Europe/London")
    now_uk = datetime.now(uk_tz)

    # Map current date/time to 2022
    now_2022 = now_uk.replace(year=2022)
    one_hour_ago = now_2022 - timedelta(hours=1)

    return get_bikes_at_station_date(df, one_hour_ago, now_2022)


def merge_station_status(stations: pd.DataFrame, bikes: pd.DataFrame, thresh: float = 0.75) -> pd.DataFrame:
    """
    Merge station metadata with current bike counts and calculate capacity metrics.

    Args:
        stations: DataFrame with station info (id, docks_count, etc.)
        bikes: DataFrame with bike counts (end_station_id, bikes_present)
        thresh: Threshold for "at_capacity" flag (default 0.75 = 75%)

    Returns:
        Merged DataFrame with capacity_pct and at_capacity columns
    """
    merged = stations.merge(bikes, left_on="id", right_on="end_station_id", how="left")
    merged["bikes_present"] = merged["bikes_present"].fillna(0).astype(int)
    merged["capacity_pct"] = merged["bikes_present"] / merged["docks_count"]
    merged["at_capacity"] = merged["capacity_pct"] >= thresh
    return merged


def get_under_capacity_stations(df: pd.DataFrame, capacity_threshold: float = 0.25) -> pd.DataFrame:
    """
    Filter stations below a capacity threshold (e.g., < 25% full).

    Args:
        df: Station DataFrame with capacity_pct column
        capacity_threshold: Maximum capacity to include (default 0.25)

    Returns:
        Filtered DataFrame sorted by capacity
    """
    return df[df["capacity_pct"] < capacity_threshold].sort_values("capacity_pct")


# ============================================================================
# SPATIAL ANALYSIS (Rebalancing)
# ============================================================================

def build_ball_tree(df: pd.DataFrame):
    """
    Build a spatial index for fast nearest-neighbor queries.

    Args:
        df: DataFrame with latitude and longitude columns

    Returns:
        Tuple of (BallTree object, radians coordinates array)
    """
    coords = df[["latitude", "longitude"]].astype(float).to_numpy()
    coords_radians = np.radians(coords)
    tree = BallTree(coords_radians, metric="haversine")
    return tree, coords_radians


def find_suitable_rebalance_target(tree: BallTree, coords: np.ndarray, df: pd.DataFrame,
                                   idx: int, k: int = 5) -> pd.DataFrame:
    """
    Find nearby stations with available dock capacity for bike rebalancing.

    Args:
        tree: BallTree spatial index
        coords: Coordinate array in radians
        df: Station DataFrame with capacity info
        idx: Index of origin station
        k: Number of nearby stations to find (default 5)

    Returns:
        DataFrame of candidate stations with 50%+ dock availability, sorted by availability
    """
    # Find k+1 nearest (first result is the origin station itself)
    distances, indices = tree.query(coords[idx].reshape(1, -1), k=k + 1)

    # Convert distances to metres and exclude origin station
    distances_m = distances[0][1:] * EARTH_RADIUS_M
    nearest_indices = indices[0][1:]

    # Build candidate stations DataFrame
    candidates = df.iloc[nearest_indices].copy()
    candidates["distance_m"] = distances_m.round(1)
    candidates["available_docks"] = candidates["docks_count"] - candidates["bikes_present"]
    candidates["available_ratio"] = candidates["available_docks"] / candidates["docks_count"]

    # Filter for stations with at least 50% dock availability
    suitable = candidates[candidates["available_ratio"] >= 0.5]
    return suitable.sort_values("available_ratio", ascending=False).reset_index(drop=True)
