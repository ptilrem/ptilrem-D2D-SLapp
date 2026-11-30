# Norwegian Electricity Dashboard

**IND320 · Data to Decision · NMBU — Assignment 4**  
**Author:** ptilrem · **Version:** 4.0

[Live Streamlit dashboard](https://ptilrem-d2d-slapp.streamlit.app/) · [GitHub repository](https://github.com/ptilrem/ptilrem-D2D-SLapp)

An interactive Streamlit dashboard for exploring Norwegian hydropower reservoirs, historical weather and cross-border electricity transfers, and forecasting reservoir filling. The project was developed across four IND320 assignments.

## Dashboard pages

The sidebar follows an **Explore → Analyse → Predict** workflow, with Home and About pages for orientation and documentation.

| Section | Page | What it does |
| --- | --- | --- |
| Explore | **Interactive Map** | View EL, VASS and national boundaries, coloured by reservoir filling or available weather measurements. Click an area to select it. |
| Explore | **Reservoir Plots & Table** | Plot NVE reservoir measurements by area and month, and view first-month trends using Streamlit's `LineChartColumn`. |
| Explore | **Electricity Transfers** | Explore annual inbound/outbound energy and selected months of cross-border flows from MongoDB. |
| Analyse | **Reservoir Analysis** | Interactive STL decomposition and spectrogram with adjustable parameters. |
| Analyse | **Weather Analysis** | DCT/SPC outlier detection and Local Outlier Factor (LOF), with selectable temperature or precipitation. |
| Analyse | **Weather Correlations** | Rolling Pearson correlations between reservoir measurements and historical weather, with adjustable window and lag. |
| Predict | **Reservoir Forecasting** | Monthly River SNARIMAX forecasting with selectable history, horizon, model parameters and optional external variables. |

Where applicable, the pages share the selected NVE area (**EL**, **VASS** or **NO**) through Streamlit session state. **Time controls remain local to each page**, since the data have different temporal resolutions.

## Data sources

- **NVE Magasinstatistikk:** Weekly reservoir filling, capacity and energy measurements, downloaded directly from the [NVE API](https://www.nve.no/energi/analyser-og-statistikk/magasinstatistikk/).
- **NVE Atlas:** Geographic shapefiles prepared as GeoJSON for the map and used to generate regional weather-sampling points. The original sampling generated 1,000 locations per region across eight regions.
- **Open-Meteo ERA5:** Historical hourly temperature and precipitation from the [archive API](https://open-meteo.com/en/docs/historical-weather-api). Saved 2024 samples of 100 locations are reused where available; other requests use smaller location samples to respect API limits.
- **ENTSO-E:** Cross-border electricity data prepared in the notebooks with Spark and Cassandra and made available to Streamlit through MongoDB Atlas. Some earlier notebook runs used **explicitly labelled synthetic demonstration records** when real ENTSO-E observations were unavailable; verify the deployed collection's provenance before interpreting its results as observed flows.
- **Norges Bank:** Historical [EUR/NOK and USD/NOK rates](https://data.norges-bank.no/) aggregated to monthly values for optional forecasting inputs.

**Interpretation notes:** Weather values are averages from sampled locations, not complete observations of an entire area. Correlations indicate association, not causation. Forecasts use monthly averages of weekly reservoir measurements; when external variables are selected, future values are held at their latest observed level rather than separately forecast. The forecast page also shows a previous-year seasonal baseline for comparison.

## How the project developed

| Assignment | Main additions |
| --- | --- |
| **1 — Dashboard basics** | Local reservoir CSV, plots, LineChartColumn table, initial Streamlit application. |
| **2 — Data sources** | Direct NVE API, ENTSO-E workflow, Spark, Cassandra, MongoDB, adjustable area and time selectors. |
| **3 — Data quality** | NVE Atlas sampling, ERA5 weather data, DCT/SPC, LOF, STL decomposition and spectrogram. |
| **4 — Interactive analysis** | GeoJSON map, shared geographic selection, weather correlations, Norges Bank data, River SNARIMAX forecasting, Plotly visualisations and reorganised navigation. |

## Project structure

```text
├── data/
│   ├── geojson/                     # Prepared boundaries for the interactive map
│   └── *.parquet                    # Sampled locations and saved weather observations
├── notebook/
│   ├── assignment1.ipynb
│   ├── assignment2.ipynb
│   ├── assignment3.ipynb
│   └── assignment4.ipynb
├── streamlit_app/
│   ├── Home.py                      # Page registration and grouped navigation
│   ├── pages/                      # Dashboard pages
│   ├── utils/
│   │   ├── dataLoader.py           # NVE API access and data preparation
│   │   ├── regions.py              # Shared area selections and mappings
│   │   ├── weather.py              # ERA5 loading and weekly/monthly aggregation
│   │   ├── external_data.py        # Norges Bank and MongoDB data access
│   │   └── forecasting.py          # River forecasting model
│   └── .streamlit/
│       └── config.toml             # Dashboard theme
├── requirements.txt
└── README.md
```

The geographic files, Parquet datasets and notebook assets need to be present at the paths referenced by the application or notebook.

## Run locally

```bash
git clone https://github.com/ptilrem/ptilrem-D2D-SLapp.git
cd ptilrem-D2D-SLapp
python -m venv venv
# Windows: venv\Scripts\activate
# macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
streamlit run streamlit_app/Home.py
```

The app needs internet access for the public APIs. The electricity-transfer page and optional ENTSO-E forecasting input require a MongoDB connection string in Streamlit secrets:

```toml
# streamlit_app/.streamlit/secrets.toml (local only; do not commit)
MONGODB_URI = "your-mongodb-connection-string"
```

Set the same secret in Streamlit Community Cloud for the deployed app. Never commit credentials, tokens or local `secrets.toml` files to GitHub.

## Performance and user feedback

NVE and public-API downloads are cached with time-to-live limits, while prepared local GeoJSON and sampled-location data are cached for reuse. MongoDB results are cached for ten minutes. Repeated model fits and selected analysis calculations reuse cached results when their inputs have not changed. Expensive data loading and forecasting actions show loading indicators; missing data or failed connections produce user-facing messages.

## Development branches

Development changes are made on a temporary branch (such as `dev`) while the current submission is under peer review. Changes are merged into `main` after the review and teacher feedback, following the assignment instructions.
