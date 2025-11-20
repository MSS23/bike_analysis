"""
Train the demand forecasting model locally and save it for use in the Streamlit app.
Run this script once to generate the model files that the app will use.

Usage:
    uv run python train_model_locally.py
"""

import pandas as pd
import numpy as np
from pathlib import Path
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, r2_score
import joblib

# Paths
PROJECT_ROOT = Path(__file__).resolve().parent
DATA_STORAGE = PROJECT_ROOT / "eda" / "storage" / "Bronze"
MODELS_DIR = PROJECT_ROOT / "app" / "models"
MODELS_DIR.mkdir(exist_ok=True)

MODEL_PATH = MODELS_DIR / "demand_model.pkl"
FEATURES_PATH = MODELS_DIR / "feature_cols.pkl"
HOURLY_DEMAND_PATH = MODELS_DIR / "hourly_demand.parquet"


def load_trips_data():
    """Load historical trip data"""
    trips_path = DATA_STORAGE / "cycle_hire_2022.parquet"
    if not trips_path.exists():
        raise FileNotFoundError(f"Trip data not found: {trips_path}")

    print(f"Loading trip data from {trips_path}...")
    return pd.read_parquet(trips_path)


def create_demand_features(df):
    """Engineer features for demand prediction"""
    print("Engineering features...")
    df['start_hour'] = pd.to_datetime(df['start_date']).dt.floor('h')

    hourly_demand = (
        df.groupby(['start_station_id', 'start_hour'])
        .size()
        .reset_index(name='trip_count')
    )

    # Feature engineering
    hourly_demand['hour'] = hourly_demand['start_hour'].dt.hour
    hourly_demand['day_of_week'] = hourly_demand['start_hour'].dt.dayofweek
    hourly_demand['is_weekend'] = (hourly_demand['day_of_week'] >= 5).astype(int)
    hourly_demand['month'] = hourly_demand['start_hour'].dt.month
    hourly_demand['is_peak_morning'] = hourly_demand['hour'].between(7, 9).astype(int)
    hourly_demand['is_peak_evening'] = hourly_demand['hour'].between(17, 19).astype(int)

    # Lag features
    hourly_demand = hourly_demand.sort_values(['start_station_id', 'start_hour'])
    hourly_demand['prev_hour_demand'] = (
        hourly_demand
        .groupby('start_station_id')['trip_count']
        .shift(1)
        .fillna(0)
    )

    hourly_demand['rolling_avg_3h'] = (
        hourly_demand
        .groupby('start_station_id')['trip_count']
        .transform(lambda x: x.rolling(3, min_periods=1).mean())
    )

    return hourly_demand


def train_demand_model(hourly_demand):
    """Train Random Forest model"""
    print("Training Random Forest model...")

    feature_cols = [
        'hour', 'day_of_week', 'is_weekend', 'month',
        'is_peak_morning', 'is_peak_evening',
        'prev_hour_demand', 'rolling_avg_3h'
    ]

    X = hourly_demand[feature_cols]
    y = hourly_demand['trip_count']

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    model = RandomForestRegressor(
        n_estimators=100,
        max_depth=10,
        min_samples_split=20,
        random_state=42,
        n_jobs=-1
    )

    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    mae = mean_absolute_error(y_test, y_pred)
    r2 = r2_score(y_test, y_pred)

    print(f"\nModel Performance:")
    print(f"  Mean Absolute Error: {mae:.2f} trips")
    print(f"  R² Score: {r2:.3f}")
    print(f"  Training samples: {len(X_train):,}")
    print(f"  Test samples: {len(X_test):,}")

    return model, feature_cols, {'mae': mae, 'r2': r2}


def save_model(model, feature_cols, hourly_demand):
    """Save model and data to disk"""
    print("\nSaving model files...")

    joblib.dump(model, MODEL_PATH)
    print(f"  [OK] Model saved to: {MODEL_PATH}")

    joblib.dump(feature_cols, FEATURES_PATH)
    print(f"  [OK] Features saved to: {FEATURES_PATH}")

    hourly_demand.to_parquet(HOURLY_DEMAND_PATH, index=False)
    print(f"  [OK] Hourly demand data saved to: {HOURLY_DEMAND_PATH}")


def main():
    """Main training pipeline"""
    print("=" * 60)
    print("London Bicycle Demand Forecasting - Model Training")
    print("=" * 60)

    # Load data
    trips_df = load_trips_data()
    print(f"Loaded {len(trips_df):,} trip records")

    # Create features
    hourly_demand = create_demand_features(trips_df)
    print(f"Created {len(hourly_demand):,} hourly demand records")

    # Train model
    model, feature_cols, metrics = train_demand_model(hourly_demand)

    # Save everything
    save_model(model, feature_cols, hourly_demand)

    print("\n" + "=" * 60)
    print("[SUCCESS] Training complete! Model ready for use in Streamlit app.")
    print("=" * 60)
    print("\nYou can now run the app with:")
    print("  uv run streamlit run app/main.py")


if __name__ == "__main__":
    main()
