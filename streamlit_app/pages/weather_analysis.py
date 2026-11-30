"""Interactive DCT/SPC and LOF analysis of historical ERA5 weather data."""

from datetime import date
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
from scipy.fft import dct, idct
from sklearn.neighbors import LocalOutlierFactor
from utils.regions import VASS_NAMES, select_area_number, select_area_type
from utils.weather import load_locations, load_weather


WEATHER_PROPERTIES = {
    "Temperature": ("temperature_2m", "Temperature (°C)"),
    "Precipitation": ("precipitation", "Precipitation (mm per hour)"),
}


def prepare_hourly_weather(weather):
    """Average multiple sampled locations into one observation per UTC hour."""
    hourly = weather[["time", "temperature_2m", "precipitation"]].copy()
    hourly["time"] = pd.to_datetime(hourly["time"], utc=True, errors="coerce")
    for column, _ in WEATHER_PROPERTIES.values():
        hourly[column] = pd.to_numeric(hourly[column], errors="coerce")
    return (
        hourly.dropna(subset=["time"])
        .groupby("time", as_index=False)[["temperature_2m", "precipitation"]]
        .mean()
        .sort_values("time")
    )


@st.cache_data(show_spinner="Detecting weather anomalies...", max_entries=40)
def detect_lof_anomalies(values, fraction):
    """Return a LOF anomaly mask for an hourly weather series."""
    model = LocalOutlierFactor(
        n_neighbors=min(20, len(values) - 1),
        contamination=fraction,
    )
    return model.fit_predict(values.to_frame()) == -1


st.title("Weather Analysis", icon=":material/partly_cloudy_day:")
st.write(
    "Investigate unusual temperature and precipitation measurements "
    "using DCT/SPC and Local Outlier Factor (LOF)."
)

area_type = select_area_type()
if area_type == "EL":
    area_number = select_area_number([1, 2, 3, 4, 5])
    region = f"NO{area_number}"
elif area_type == "VASS":
    area_number = select_area_number([1, 2, 3])
    region = VASS_NAMES[area_number]
else:
    region = "Norway"

try:
    locations = load_locations()
except (OSError, ValueError, KeyError) as error:
    st.error(f"Could not load sampled weather locations: {error}")
    st.stop()

region_points = (
    locations[locations["area"].str.startswith("NO")]
    if region == "Norway"
    else locations[locations["area"] == region]
)

st.subheader("Weather Data Settings", icon=":material/tune:")
with st.form("weather_settings"):
    st.caption(f"Selected region: {region}")
    left, middle = st.columns(2)
    with left:
        start_date = st.date_input("Start date", value=date(2024, 1, 1))
    with middle:
        end_date = st.date_input("End date", value=date(2024, 12, 31))

    n_locations = st.selectbox(
        "Number of locations", [5, 10, 25, 50, 100],
        index=4 if region in ("NO1", "NO2", "NO3") else 0,
    )
    load_clicked = st.form_submit_button(
        "Load weather data", icon=":material/download:"
    )

if load_clicked:
    try:
        with st.spinner("Loading historical ERA5 weather data..."):
            weather, actual_locations = load_weather(
                region, start_date, end_date, n_locations
            )
            hourly_weather = prepare_hourly_weather(weather)
        st.session_state["weather_result"] = {
            "region": region,
            "hourly_weather": hourly_weather,
            "n_locations": actual_locations,
            "start_date": start_date,
            "end_date": end_date,
        }
    except (requests.RequestException, OSError, ValueError, KeyError) as error:
        st.error(f"Could not load weather data: {error}")
        st.stop()

result = st.session_state.get("weather_result")
if result is None or result["region"] != region:
    st.info("Click 'Load weather data' to display the analyses.")
    st.stop()

period_label = f"{result['start_date']:%Y-%m-%d} to {result['end_date']:%Y-%m-%d}"
st.caption(
    f"Region: {region} | Period: {period_label} | "
    f"Hourly ERA5 average across {result['n_locations']} "
    f"of {len(region_points):,} sampled locations."
)

hourly_weather = result["hourly_weather"]
spc_tab, lof_tab = st.tabs(["DCT / SPC", "LOF Anomalies"])

with spc_tab:
    st.subheader("DCT / Statistical Process Control")
    spc_property = st.selectbox(
        "Weather property", list(WEATHER_PROPERTIES), key="spc_weather_property"
    )
    spc_column, spc_label = WEATHER_PROPERTIES[spc_property]
    spc_data = hourly_weather.dropna(subset=[spc_column])

    if len(spc_data) < 10:
        st.warning("At least 10 valid hourly observations are needed for DCT/SPC.")
    else:
        max_cutoff = min(50, len(spc_data) - 1)
        cutoff = st.slider("DCT frequency cutoff", 1, max_cutoff, min(12, max_cutoff))
        n_std = st.slider("Standard deviations", 1.0, 5.0, 3.0, 0.5)

        observations = spc_data[spc_column].to_numpy()
        coefficients = dct(observations, norm="ortho")
        coefficients[cutoff:] = 0
        trend = idct(coefficients, norm="ortho")
        variations = observations - trend

        # Median and MAD define robust SPC limits around the low-frequency trend.
        centre = np.median(variations)
        sigma = 1.4826 * np.median(np.abs(variations - centre))
        lower = trend + centre - n_std * sigma
        upper = trend + centre + n_std * sigma
        mask = (observations < lower) | (observations > upper)
        outliers = spc_data.loc[mask, ["time", spc_column]]

        figure = go.Figure()
        figure.add_trace(go.Scatter(
            x=spc_data["time"], y=observations,
            name=spc_property, mode="lines",
        ))
        figure.add_trace(go.Scatter(
            x=spc_data["time"], y=lower,
            name="Lower SPC boundary", mode="lines",
            line={"dash": "dash", "color": "#888888"},
        ))
        figure.add_trace(go.Scatter(
            x=spc_data["time"], y=upper,
            name="Upper SPC boundary", mode="lines",
            line={"dash": "dash", "color": "#c58a43"},
        ))
        figure.add_trace(go.Scatter(
            x=outliers["time"], y=outliers[spc_column],
            name="Outliers", mode="markers",
            marker={"color": "#d94c58", "size": 7},
        ))
        figure.update_layout(
            title=f"{spc_property} outliers — {region}",
            xaxis_title="Time (UTC)", yaxis_title=spc_label,
            hovermode="x unified",
        )
        st.plotly_chart(figure, use_container_width=True)
        st.metric("Outliers detected", len(outliers))
        st.dataframe(outliers.rename(columns={spc_column: spc_label}), hide_index=True)
        if sigma == 0:
            st.caption(
                "The median absolute deviation is zero for this period; "
                "the SPC limits may flag many small changes."
            )

with lof_tab:
    st.subheader("Local Outlier Factor")
    lof_property = st.selectbox(
        "Weather property", list(WEATHER_PROPERTIES), key="lof_weather_property"
    )
    lof_column, lof_label = WEATHER_PROPERTIES[lof_property]
    lof_data = hourly_weather.dropna(subset=[lof_column])

    if len(lof_data) < 3:
        st.warning("At least three valid hourly observations are needed for LOF.")
    else:
        outlier_fraction = st.slider(
            "Outlier proportion", 0.01, 0.10, 0.01, 0.01, format="%.2f"
        )
        mask = detect_lof_anomalies(lof_data[lof_column], outlier_fraction)
        anomalies = lof_data.loc[mask, ["time", lof_column]]

        figure = go.Figure()
        figure.add_trace(go.Scatter(
            x=lof_data["time"], y=lof_data[lof_column],
            name=lof_property, mode="lines",
        ))
        figure.add_trace(go.Scatter(
            x=anomalies["time"], y=anomalies[lof_column],
            name="Anomalies", mode="markers",
            marker={"color": "#d94c58", "size": 7},
        ))
        figure.update_layout(
            title=f"{lof_property} anomalies — {region}",
            xaxis_title="Time (UTC)", yaxis_title=lof_label,
            hovermode="x unified",
        )
        st.plotly_chart(figure, use_container_width=True)
        st.metric("Anomalies detected", len(anomalies))
        st.dataframe(anomalies.rename(columns={lof_column: lof_label}), hide_index=True)
