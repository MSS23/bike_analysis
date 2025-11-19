"""
AI-Powered Demand Forecasting Page
Uses Random Forest ML model to predict next-hour bike demand per station
"""

import streamlit as st
import pandas as pd
from datetime import datetime
from pathlib import Path
import pytz
import joblib

from app.utils.data_loader import load_stations_data


# Model storage paths
PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = PROJECT_ROOT / "app" / "models"
MODELS_DIR.mkdir(exist_ok=True)

MODEL_PATH = MODELS_DIR / "demand_model.pkl"
FEATURES_PATH = MODELS_DIR / "feature_cols.pkl"
HOURLY_DEMAND_PATH = MODELS_DIR / "hourly_demand.parquet"


def load_model():
    """Load model and data from disk"""
    if not MODEL_PATH.exists():
        return None, None, None

    model = joblib.load(MODEL_PATH)
    feature_cols = joblib.load(FEATURES_PATH)
    hourly_demand = pd.read_parquet(HOURLY_DEMAND_PATH)

    return model, feature_cols, hourly_demand


def get_lag_features(station_id, prediction_time, hourly_demand):
    """Get lag features for a specific station and time"""
    # Map to 2022 equivalent
    try:
        historical_datetime = datetime(
            year=2022,
            month=prediction_time.month,
            day=prediction_time.day,
            hour=prediction_time.hour,
            minute=0,
            second=0
        )
    except ValueError:
        historical_datetime = datetime(
            year=2022,
            month=prediction_time.month,
            day=min(prediction_time.day, 28),
            hour=prediction_time.hour,
            minute=0,
            second=0
        )

    # Convert to pandas Timestamp
    historical_datetime = pd.Timestamp(historical_datetime)

    station_history = hourly_demand[
        hourly_demand['start_station_id'] == station_id
    ].copy()

    if len(station_history) > 0:
        # Ensure both datetimes are timezone-naive for comparison
        station_history_naive = station_history.copy()
        if pd.api.types.is_datetime64tz_dtype(station_history_naive['start_hour']):
            station_history_naive['start_hour'] = station_history_naive['start_hour'].dt.tz_localize(None)

        station_history['time_diff'] = abs(
            (station_history_naive['start_hour'] - historical_datetime).dt.total_seconds()
        )
        closest_record = station_history.nsmallest(1, 'time_diff')

        if len(closest_record) > 0:
            return {
                'prev_hour_demand': closest_record.iloc[0]['prev_hour_demand'],
                'rolling_avg_3h': closest_record.iloc[0]['rolling_avg_3h']
            }

    return {'prev_hour_demand': 0, 'rolling_avg_3h': 0}


def predict_for_station(model, feature_cols, station_id, prediction_time, hourly_demand):
    """Predict demand for a specific station at a specific time"""
    lag_features = get_lag_features(station_id, prediction_time, hourly_demand)

    features = {
        'hour': prediction_time.hour,
        'day_of_week': prediction_time.weekday(),
        'is_weekend': 1 if prediction_time.weekday() >= 5 else 0,
        'month': prediction_time.month,
        'is_peak_morning': 1 if 7 <= prediction_time.hour <= 9 else 0,
        'is_peak_evening': 1 if 17 <= prediction_time.hour <= 19 else 0,
        **lag_features
    }

    X_pred = pd.DataFrame([features])[feature_cols]
    predicted_demand = model.predict(X_pred)[0]

    return max(0, round(predicted_demand)), features


def show_demand_forecast():
    """Main function to display the demand forecasting page"""

    st.title("🤖 AI Demand Forecasting")

    st.info("**Predict bike rental demand** for any station, any time. Trained on 11 million trips from 2022.")

    # Load stations
    stations_df = load_stations_data()

    # Check if model exists
    model, feature_cols, hourly_demand = load_model()
    model_exists = model is not None

    if not model_exists:
        st.error("⚠️ **Model not found!** Run: `uv run python train_model_locally.py`")
        return

    st.markdown("---")

    # Input section - simplified layout
    st.subheader("1️⃣ Select Station & Time")

    # Station selector
    station_options = sorted(stations_df['name'].unique())
    selected_station_name = st.selectbox(
        "**Station Name**",
        station_options,
        index=station_options.index("Hyde Park Corner, Hyde Park") if "Hyde Park Corner, Hyde Park" in station_options else 0,
        help="Choose any bike station in London"
    )

    station_id = stations_df[stations_df['name'] == selected_station_name]['id'].iloc[0]

    # Time selectors in columns
    col1, col2 = st.columns(2)

    with col1:
        uk_tz = pytz.timezone("Europe/London")
        now_uk = datetime.now(uk_tz)

        prediction_date = st.date_input(
            "**Date**",
            value=now_uk.date(),
            help="Select the date for prediction"
        )

    with col2:
        prediction_hour = st.selectbox(
            "**Hour**",
            options=list(range(24)),
            index=now_uk.hour,
            format_func=lambda x: f"{x:02d}:00 ({['Midnight','1am','2am','3am','4am','5am','6am','7am','8am','9am','10am','11am','Noon','1pm','2pm','3pm','4pm','5pm','6pm','7pm','8pm','9pm','10pm','11pm'][x]})",
            help="Select the hour of day"
        )

    # Create prediction datetime (timezone-naive for compatibility with get_lag_features)
    prediction_time = datetime.combine(prediction_date, datetime.min.time()).replace(hour=prediction_hour)

    st.markdown("---")

    # Predict button - centered and prominent
    st.subheader("2️⃣ Generate Prediction")
    if st.button("🔮 Predict Demand", type="primary", use_container_width=True):
        with st.spinner("Analyzing historical patterns..."):
            predicted_demand, features_used = predict_for_station(
                model, feature_cols, station_id, prediction_time, hourly_demand
            )

        # Display results - clean and clear
        st.markdown("---")
        st.subheader("3️⃣ Prediction Result")

        # Main prediction - large and prominent
        st.markdown(f"### 📊 Expected Demand: **{predicted_demand} trips/hour**")
        st.caption(f"For {selected_station_name} on {prediction_time.strftime('%A, %B %d, %Y')} at {prediction_time.strftime('%H:00')}")

        st.markdown("")  # Spacing

        # Context cards - simplified
        col1, col2, col3 = st.columns(3)

        with col1:
            day_type = "Weekend" if features_used['is_weekend'] else "Weekday"
            st.metric("Day Type", day_type)

        with col2:
            if features_used['is_peak_morning']:
                period = "Morning Peak (7-9am)"
            elif features_used['is_peak_evening']:
                period = "Evening Peak (5-7pm)"
            else:
                period = "Off-Peak"
            st.metric("Time Period", period)

        with col3:
            st.metric("Historical Average", f"{features_used['rolling_avg_3h']:.1f} trips/hr")

        # Historical comparison - only if significantly different
        station_historical = hourly_demand[hourly_demand['start_station_id'] == station_id]

        if len(station_historical) > 0:
            same_hour = station_historical[station_historical['hour'] == prediction_hour]

            if len(same_hour) > 0:
                avg_demand = same_hour['trip_count'].mean()
                min_demand = same_hour['trip_count'].min()
                max_demand = same_hour['trip_count'].max()

                # Show alert only if prediction is unusual
                st.markdown("")  # Spacing
                if predicted_demand > avg_demand * 1.2:
                    st.warning(f"⚠️ **Higher than usual** – Typical demand at this time: {avg_demand:.0f} trips/hr (Range: {min_demand:.0f}-{max_demand:.0f})")
                elif predicted_demand < avg_demand * 0.8:
                    st.info(f"ℹ️ **Lower than usual** – Typical demand at this time: {avg_demand:.0f} trips/hr (Range: {min_demand:.0f}-{max_demand:.0f})")
                else:
                    st.success(f"✅ **Normal range** – Typical demand at this time: {avg_demand:.0f} trips/hr (Range: {min_demand:.0f}-{max_demand:.0f})")

        # Advanced details - collapsed by default
        with st.expander("🔬 Technical Details (AI Features Used)"):
            st.markdown("**The AI model analyzed these 8 features to make the prediction:**")
            features_df = pd.DataFrame([{
                'Feature': k.replace('_', ' ').title(),
                'Value': f"{v:.2f}" if isinstance(v, float) else str(v)
            } for k, v in features_used.items()])

            st.dataframe(features_df, use_container_width=True, hide_index=True)
            st.caption("Model: Random Forest (100 trees) • Training data: 11M trips from 2022 • Accuracy: MAE = 0.98 trips")

    # Simple explanation at bottom
    st.markdown("---")
    st.markdown("""
    ### 💡 About This Tool

    This AI predicts **how many people will rent a bike** from the selected station during the chosen hour.

    - **Why it's useful**: Operations teams can plan bike rebalancing before stations run empty
    - **How it works**: Machine learning model trained on 11 million historical trips
    - **Accuracy**: Predictions are typically within ±1 trip of actual demand
    """)


if __name__ == "__main__":
    show_demand_forecast()
