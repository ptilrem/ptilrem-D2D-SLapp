"""Weather analysis using historical Open-Meteo ERA5 data."""

import streamlit as st
import pandas as pd
import requests
import matplotlib.pyplot as plt
import numpy as np
from scipy.fft import dct, idct
from sklearn.neighbors import LocalOutlierFactor
from datetime import date
from utils.regions import VASS_NAMES, select_area_type, select_area_number
from utils.weather import load_locations, load_weather

st.title("Weather Analysis", icon=":material/partly_cloudy_day:")
st.write(
    "Explore precipitation outliers and temperature anomalies "
    "using historical ERA5 weather data."
)

# Share the selected geographic area with the NVE pages.
area_type = select_area_type()
if area_type == "EL":
    area_number = select_area_number([1, 2, 3, 4, 5])
    region = f"NO{area_number}"
elif area_type == "VASS":
    area_number = select_area_number([1, 2, 3])
    region = VASS_NAMES[area_number]
else:
    region = "Norway"

# Use the same ERA5 loader as the weather correlation page.
locations = load_locations()

if region == "Norway":
    region_points = locations[locations["area"].str.startswith("NO")]
else:
    region_points = locations[locations["area"] == region]


# Let users explicitly load weather data instead of downloading automatically.
st.subheader("Weather Data Settings", icon=":material/tune:")


with st.form("weather_settings"):
    st.caption(f"Selected region: {region}")

    # Choose the period of historical weather data.
    col1, col2 = st.columns(2)

    with col1:
        start_date = st.date_input(
            "Start date",
            value=date(2024, 1, 1)
        )

    with col2:
        end_date = st.date_input(
            "End date",
            value=date(2024, 12, 31)
        )

    # Choose how many sampled coordinates to use.
    n_locations = st.selectbox(
        "Number of locations",
        options=[5, 10, 25, 50, 100],
        index=4 if region in ["NO1", "NO2", "NO3"] else 0
    )

    load_clicked = st.form_submit_button(
        "Load weather data",
        icon=":material/download:"
    )


if load_clicked:
    try:
        with st.spinner("Loading historical ERA5 weather data..."):
            weather, n_locations = load_weather(
                region, start_date, end_date, n_locations
            )

        # Keep the results when users adjust the analysis sliders.
        st.session_state["weather_result"] = {
            "region": region,
            "weather": weather,
            "n_locations": n_locations,
            "start_date": start_date,
            "end_date": end_date
        }

    except (requests.RequestException, ValueError) as error:
        st.error(f"Could not load weather data: {error}")
        st.stop()

# Only display analyses when data for the selected region is available.
result = st.session_state.get("weather_result")

if result is None or result["region"] != region:
    st.info("Click 'Load weather data' to display the analyses.")
    st.stop()

weather = result["weather"]
n_locations = result["n_locations"]
loaded_start = result.get("start_date", date(2024, 1, 1))
loaded_end = result.get("end_date", date(2024, 12, 31))


period_label = f"{loaded_start:%Y-%m-%d} to {loaded_end:%Y-%m-%d}"

st.caption(
    f"Region: {region} | Period: {period_label} | "
    f"Hourly ERA5 average across {n_locations} "
    f"of {len(region_points):,} sampled locations."
)


# Prepare the weather measurements for the analysis plots.
hourly_weather = weather.rename(columns={
    "precipitation": "precipitation_mm",
    "temperature_2m": "temperature_c"
}).copy()

hourly_weather["time"] = pd.to_datetime(
    hourly_weather["time"], utc=True
)

# Separate tabs for the two weather analyses.
spc_tab, lof_tab = st.tabs([
    "Precipitation — DCT/SPC",
    "Temperature — LOF"
])

with spc_tab:
    st.subheader("Precipitation Outliers — DCT/SPC")

    # Adjustable parameters for the outlier detection.
    cutoff = st.slider("DCT frequency cutoff", 1, 50, 12)
    n_std = st.slider("Standard deviations", 1.0, 5.0, 3.0, 0.5)

    precipitation = hourly_weather["precipitation_mm"].to_numpy()

    # Remove slow variations using the Discrete Cosine Transform.
    coefficients = dct(precipitation, norm="ortho")
    coefficients[cutoff:] = 0
    trend = idct(coefficients, norm="ortho")
    satv = precipitation - trend

    # Calculate robust SPC boundaries using median and MAD.
    centre = np.median(satv)
    sigma = 1.4826 * np.median(np.abs(satv - centre))

    lower = trend + centre - n_std * sigma
    upper = trend + centre + n_std * sigma

    # Identify precipitation values outside the boundaries.
    mask = (precipitation < lower) | (precipitation > upper)
    outliers = hourly_weather.loc[
        mask, ["time", "precipitation_mm"]
    ]

    # Display precipitation, SPC boundaries and detected outliers.
    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(
        hourly_weather["time"],
        precipitation,
        label="Hourly precipitation"
    )
    ax.plot(hourly_weather["time"], lower, "--", label="Lower SPC boundary")
    ax.plot(hourly_weather["time"], upper, "--", label="Upper SPC boundary")
    ax.scatter(
        outliers["time"],
        outliers["precipitation_mm"],
        color="red",
        label="Outliers",
        zorder=3
    )

    ax.set_title(f"Precipitation Outliers — {region} ({period_label})")
    ax.set_xlabel("Date")
    ax.set_ylabel("Precipitation (mm per hour)")
    ax.legend()
    fig.tight_layout()

    st.pyplot(fig)
    plt.close(fig)

    st.metric("Outliers detected", len(outliers))
    st.dataframe(outliers, hide_index=True)

with lof_tab:
    st.subheader("Temperature Anomalies — LOF")

    # Choose the expected proportion of anomalies.
    outlier_fraction = st.slider(
        "Outlier proportion",
        0.01, 0.10, 0.01, 0.01,
        format="%.2f"
    )

    # Detect unusual temperatures using Local Outlier Factor.
    lof = LocalOutlierFactor(
        n_neighbors=20,
        contamination=outlier_fraction
    )

    mask = lof.fit_predict(hourly_weather[["temperature_c"]]) == -1
    anomalies = hourly_weather.loc[
        mask, ["time", "temperature_c"]
    ]

    # Plot daily temperatures and highlight anomalies.
    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(
        hourly_weather["time"],
        hourly_weather["temperature_c"],
        label="Hourly temperature"
    )
    ax.scatter(
        anomalies["time"],
        anomalies["temperature_c"],
        color="red",
        label="Anomalies",
        zorder=3
    )

    ax.set_title(f"Temperature Anomalies — {region} ({period_label})")
    ax.set_xlabel("Date")
    ax.set_ylabel("Temperature (°C)")
    ax.legend()
    fig.tight_layout()

    st.pyplot(fig)
    plt.close(fig)

    st.metric("Anomalies detected", len(anomalies))
    st.dataframe(anomalies, hide_index=True)