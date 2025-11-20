# London Bicycle Hires Dashboard

A comprehensive Streamlit dashboard for monitoring and analyzing London's cycle hire operations. Built with real-time operational insights, AI-powered demand forecasting, and data quality validation.

## Features

### 1. KPI Summary
- Daily and monthly metrics (trips, bikes, stations)
- Top-performing and problematic bikes identification
- Station capacity alerts (>75% full, <25% full)

### 2. Bike Maintenance
- Data quality validation to flag bikes with operational issues
- Filterable by fault type (duration errors, invalid IDs, docking issues)
- Bike metadata, recent faulty trips, and last known location mapping

### 3. Station Capacity & Rebalancing
- Real-time station fill level monitoring
- Configurable 3-hour time window analysis
- Spatial search for nearest rebalancing targets using BallTree

### 4. Live Station Map
- Interactive Folium map with marker clustering
- Color-coded markers by bike availability (green/orange/red)
- Filterable by installation status, minimum bikes, minimum docks

### 5. AI Demand Forecasting
- Random Forest ML model predicting next-hour bike demand per station
- Trained on 11 million trips from 2022
- MAE: 0.98 trips | R²: 0.783
- Interactive prediction UI with historical context

---

## Prerequisites

- **Python 3.12+**
- **`uv` package manager** - [Install uv](https://docs.astral.sh/uv/)
- **GCP service account** with BigQuery read access (optional - for live data)
- **Service account key JSON** file (if using BigQuery)

---

## Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/MSS23/London-Bicycle-Hires-App.git
cd London-Bicycle-Hires-App
```

### 2. Set Up Credentials (Optional)

If you want to connect to BigQuery for live data:

```bash
# Create credentials directory
mkdir -p credentials

# Add your GCP service account key
# Place your key file at: credentials/bq_viewer_key.json
```

**Important:** The `credentials/bq_viewer_key.json` file is required only if you want to query BigQuery directly. The app works with local Parquet files by default.

### 3. Install Dependencies

```bash
# uv will automatically create a virtual environment and install dependencies
uv sync
```

### 4. Train the AI Model (First Time Only)

```bash
uv run python train_model_locally.py
```

This will:
- Load 11 million trips from 2022
- Engineer 8 features (time-based + lag features)
- Train a Random Forest model (100 trees)
- Save 3 files to `app/models/`:
  - `demand_model.pkl` (12 MB)
  - `feature_cols.pkl` (130 bytes)
  - `hourly_demand.parquet` (16 MB)

**Training time:** ~30 seconds
**Model performance:** MAE = 0.98 trips, R² = 0.783

### 5. Run the Dashboard

```bash
uv run streamlit run app/main.py
```

Open your browser at [http://localhost:8501](http://localhost:8501)

---

## Data Architecture

### Multi-Tier Data Storage

| Layer | Location | Purpose | Data Quality |
|-------|----------|---------|--------------|
| **Bronze** | `eda/storage/Bronze/` | Raw data | Contains ALL quality issues (for maintenance triage) |
| **Silver** | `eda/storage/Silver/` | Cleaned data | Issues removed (for statistical analysis) |

**Why two layers?**
- **Bronze (Raw):** Used by Streamlit app for bike maintenance - we WANT to find problematic bikes
- **Silver (Cleaned):** Used by EDA notebooks - ensures accurate statistical analysis

### Data Quality Framework

The project implements a 4-dimensional data quality framework:

1. **Completeness** - Missing value detection
2. **Uniqueness** - Duplicate record identification
3. **Validity** - Business rule validation
4. **Consistency** - Cross-dataset referential integrity

**Key findings:**
- 312,144 trips (2.83%) excluded due to missing `end_station_id`
- 4,195 trips (0.04%) excluded due to invalid duration (≤0 or >24 hours)
- 827 orphan station IDs identified and excluded

---

## Project Structure

```
London-Bicycle-Hires-App/
├── app/
│   ├── main.py                      # Streamlit entry point
│   ├── kpi_summary.py               # KPI dashboard page
│   ├── bike_maintenance.py          # Maintenance triage page
│   ├── station_capacity.py          # Capacity monitoring page
│   ├── live_station_map.py          # Interactive map page
│   ├── demand_forecast.py           # AI forecasting page
│   ├── models/                      # Trained ML models (gitignored)
│   │   ├── demand_model.pkl
│   │   ├── feature_cols.pkl
│   │   └── hourly_demand.parquet
│   └── utils/
│       ├── data_loader.py           # Data loading utilities
│       └── helper.py                # DQ checks, spatial analysis
├── credentials/
│   └── bq_viewer_key.json           # GCP credentials (gitignored)
├── eda/                             # Exploratory analysis notebooks
│   ├── data_analysis.ipynb          # Statistical analysis & visualizations
│   ├── data_quality.ipynb           # Data quality validation
│   ├── store_dataset.ipynb          # Data ingestion from BigQuery
│   └── storage/
│       ├── Bronze/                  # Raw data (gitignored)
│       │   ├── cycle_hire_2022.parquet (11M trips, 1.2 GB)
│       │   └── cycle_stations.parquet (800 stations)
│       └── Silver/                  # Cleaned data
│           ├── cleaned_cycle_hire.parquet
│           └── cleaned_cycle_stations.parquet
├── train_model_locally.py           # ML model training script
├── .gitignore
├── pyproject.toml                   # uv dependencies
└── README.md
```

---

## Notebooks

Under `eda/` you'll find Jupyter notebooks for exploratory analysis:

### 1. `data_quality.ipynb`
- Implements 4-dimensional data quality framework
- Identifies 312K+ incomplete trips and 4K+ invalid durations
- Documents cleaning decisions and thresholds

### 2. `data_analysis.ipynb`
- Trip duration analysis (IQR = 16 minutes, median = 12 minutes)
- Seasonal patterns (Summer: 32.33%, Winter: 17.58%)
- Peak hour identification (weekday vs. weekend)
- Top/least-used stations analysis
- Spatial clustering of stations

### 3. `store_dataset.ipynb`
- Loads raw data from BigQuery into Parquet format
- Stores in Bronze layer (11M trips, 1.2 GB compressed)

---

## AI Demand Forecasting

### Model Details

- **Algorithm:** Random Forest Regressor (scikit-learn)
- **Training data:** 3.5M hourly aggregated records from 2022
- **Features:** 8 total (6 time-based + 2 lag features)
- **Performance:** MAE = 0.98 trips, R² = 0.783

### Features Used

| Feature | Type | Description |
|---------|------|-------------|
| `hour` | Numeric (0-23) | Hour of day |
| `day_of_week` | Numeric (0-6) | Monday=0, Sunday=6 |
| `is_weekend` | Binary | Saturday/Sunday flag |
| `month` | Numeric (1-12) | Month of year |
| `is_peak_morning` | Binary | 7-9am flag |
| `is_peak_evening` | Binary | 5-7pm flag |
| `prev_hour_demand` | Numeric | Demand from previous hour (2022 equivalent) |
| `rolling_avg_3h` | Numeric | 3-hour rolling average (2022 equivalent) |

### How to Use

1. Navigate to "AI Demand Forecasting" page
2. Select station from dropdown (800+ stations)
3. Choose date and hour for prediction
4. Click "Predict Demand"
5. View instant prediction with historical context and alerts

**Limitations:**
- Uses 2022 historical data for lag features (not real-time)
- Assumes patterns haven't changed significantly since 2022
- No weather or event data integration

**Production improvements:**
- Real-time lag features from live data pipeline
- Weather API integration (temperature, precipitation)
- Event calendar (concerts, holidays, strikes)
- Monthly model retraining

---

## Key Technologies

- **Streamlit** - Dashboard framework
- **Pandas** - Data manipulation
- **scikit-learn** - ML modeling (Random Forest, BallTree)
- **Google Cloud BigQuery** - Data warehouse
- **PyDeck** - 3D mapping for maintenance view
- **Folium** - Interactive maps for station view
- **PyArrow** - Fast Parquet I/O
- **joblib** - Model serialization

---

## Development

### Running Linting

```bash
uv run ruff check .
```

### Retraining the Model

```bash
uv run python train_model_locally.py
```

### Clearing Streamlit Cache

If you update the data files, clear the cache:

```python
# In the Streamlit UI
st.cache_data.clear()
```

Or restart the app.

---

## Git LFS Configuration

Large data files are tracked using Git LFS:

```
*.parquet filter=lfs diff=lfs merge=lfs -text
*.pkl filter=lfs diff=lfs merge=lfs -text
```

**Files tracked by LFS:**
- `eda/storage/Bronze/cycle_hire_2022.parquet` (1.2 GB)
- `app/models/demand_model.pkl` (12 MB)
- `app/models/hourly_demand.parquet` (16 MB)

---

## .gitignore

Key ignored files:

```gitignore
# Credentials
credentials/*.json

# Virtual environment
.venv/
__pycache__/

# Model artifacts (optional - can track with LFS)
app/models/*.pkl
app/models/*.parquet

# Raw data (large files - use LFS or exclude)
eda/storage/Bronze/*.parquet
```

---

## License

This project is for educational and portfolio purposes.

---

## Contact

- **GitHub:** [MSS23](https://github.com/MSS23)
- **Repository:** [London-Bicycle-Hires-App](https://github.com/MSS23/London-Bicycle-Hires-App)

---

## Acknowledgments

- Data source: [BigQuery Public Dataset - London Bicycle Hires](https://console.cloud.google.com/marketplace/product/greater-london-authority/london-bicycles)
- Greater London Authority for providing open data
"# data_analysis_assignment" 
"# data_analysis_assignment" 
"# bike_analysis" 
"# bike_analysis" 
