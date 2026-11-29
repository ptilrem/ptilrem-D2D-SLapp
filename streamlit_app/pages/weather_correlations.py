"""Explore rolling correlations between ERA5 weather and NVE reservoir filling."""

from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st
import requests

from utils.dataLoader import DataLoader
from utils.regions import VASS_NAMES, select_area_number, select_area_type
from utils.weather import load_weather, weekly_weather


WEATHER_PROPERTIES = {
    "Temperature (weekly average)": ("temperature_c", "Temperature (°C)"),
    "Precipitation (weekly total)": ("precipitation_mm", "Precipitation (mm)"),
}
RESERVOIR_PROPERTIES = {
    "Weekly change in filling": ("change_fill_percentage", "Change (percentage points)"),
    "Reservoir filling": ("fill_percentage", "Filling (%)"),
}


def rolling_correlation(reservoir, weather, target_column, weather_column, lag, window):
    """Match ISO weeks and correlate a reservoir measure with earlier weather."""
    nve = reservoir.copy()
    nve["iso_year"] = pd.to_numeric(nve["iso_year"], errors="coerce")
    nve["iso_week"] = pd.to_numeric(nve["iso_week"], errors="coerce")
    nve = nve.dropna(subset=["iso_year", "iso_week"])
    nve = nve.sort_values("date_id").drop_duplicates(["iso_year", "iso_week"], keep="last")
    nve["week_start"] = pd.to_datetime(
        nve["iso_year"].astype(int).astype(str) + "-W"
        + nve["iso_week"].astype(int).astype(str).str.zfill(2) + "-1",
        format="%G-W%V-%u",
    )

    # Shift weather dates forward: lag=1 compares the previous week's weather
    # against the current week's reservoir observation.
    earlier_weather = weather[["week_start", weather_column]].copy()
    earlier_weather["week_start"] += pd.Timedelta(weeks=lag)
    paired = (
        nve[["week_start", target_column]]
        .merge(earlier_weather, on="week_start", how="inner")
        .sort_values("week_start")
        .rename(columns={target_column: "reservoir", weather_column: "weather"})
    )

    # A continuous weekly index prevents missing weeks from shortening a window.
    if paired.empty:
        return paired.assign(correlation=pd.Series(dtype=float))
    paired = paired.set_index("week_start").asfreq("7D")
    paired["correlation"] = (
        paired["reservoir"].rolling(window, min_periods=window).corr(paired["weather"])
    )
    return paired.reset_index()


st.title("Weather & Reservoir Correlations", icon=":material/query_stats:")
st.write(
    "Compare weekly reservoir filling with temperature or precipitation "
    "using an adjustable rolling Pearson correlation."
)

try:
    reservoir_data = DataLoader().load()
except (requests.RequestException, ValueError, KeyError, TypeError) as error:
    st.error(f"Could not load NVE reservoir data: {error}")
    st.stop()

area_type = select_area_type()
area_data = reservoir_data[reservoir_data["area_type"] == area_type].copy()
area_numbers = sorted(area_data["area_number"].dropna().astype(int).unique())
if not area_numbers:
    st.warning("No reservoir data is available for this area type.")
    st.stop()

if area_type == "NO":
    area_number = area_numbers[0]
    st.session_state["nve_area_number"] = area_number
    region = "Norway"
else:
    area_number = select_area_number(area_numbers)
    region = f"NO{area_number}" if area_type == "EL" else VASS_NAMES[area_number]

area_data = area_data[area_data["area_number"] == area_number]

st.subheader("Weather data", icon=":material/partly_cloudy_day:")
with st.form("correlation_weather_settings"):
    st.caption(f"Selected region: {region}")
    col1, col2, col3 = st.columns(3)
    with col1:
        start_date = st.date_input("Start date", value=date(2024, 1, 1))
    with col2:
        end_date = st.date_input("End date", value=date(2024, 12, 31))
    with col3:
        n_locations = st.selectbox(
            "Number of locations",
            [5, 10, 25, 50, 100],
            index=4 if region in ("NO1", "NO2", "NO3") else 0,
        )
    clicked = st.form_submit_button("Load weather data", icon=":material/download:")

if clicked:
    try:
        with st.spinner("Loading weather and preparing weekly observations..."):
            weather, actual_locations = load_weather(region, start_date, end_date, n_locations)
            weekly = weekly_weather(weather)
        st.session_state["correlation_weather"] = {
            "region": region,
            "weekly": weekly,
            "start_date": start_date,
            "end_date": end_date,
            "n_locations": actual_locations,
        }
    except (requests.RequestException, OSError, ValueError, KeyError) as error:
        st.error(f"Could not load weather data: {error}")
        st.stop()

result = st.session_state.get("correlation_weather")
if result is None or result["region"] != region:
    st.info("Select the weather period and click 'Load weather data' to continue.")
    st.stop()

st.caption(
    f"Weather period: {result['start_date']:%Y-%m-%d} to {result['end_date']:%Y-%m-%d} "
    f"· {result['n_locations']} sampled locations · Complete reporting weeks only"
)

st.subheader("Correlation settings", icon=":material/tune:")
col1, col2 = st.columns(2)
with col1:
    weather_property = st.selectbox("Weather property", list(WEATHER_PROPERTIES))
    target_property = st.selectbox("Reservoir variable", list(RESERVOIR_PROPERTIES))
with col2:
    window = st.slider("Rolling window (weeks)", min_value=4, max_value=26, value=12)
    lag = st.slider("Weather lag (weeks)", min_value=0, max_value=8, value=0)

weather_column, weather_label = WEATHER_PROPERTIES[weather_property]
target_column, target_label = RESERVOIR_PROPERTIES[target_property]
paired = rolling_correlation(area_data, result["weekly"], target_column, weather_column, lag, window)
valid = paired.dropna(subset=["reservoir", "weather"])
valid_correlations = paired.dropna(subset=["correlation"])

if len(valid) < window or valid_correlations.empty:
    st.warning(
        "Not enough overlapping complete weeks to calculate this correlation. "
        "Try a shorter rolling window, a smaller lag, or a longer weather period."
    )
    st.stop()

latest = valid_correlations.iloc[-1]
st.metric("Latest rolling correlation (r)", f"{latest['correlation']:+.2f}")
st.caption(
    f"Based on the {window} weeks ending {latest['week_start']:%d %b %Y}. "
    f"Lag {lag} means weather is measured {lag} week(s) before the reservoir value."
)

line = px.line(
    valid_correlations,
    x="week_start",
    y="correlation",
    title=f"Rolling correlation — {region}",
    labels={"week_start": "Reservoir reporting week", "correlation": "Pearson r"},
)
line.add_hline(y=0, line_dash="dash", line_color="gray")
line.update_yaxes(range=[-1.05, 1.05])
st.plotly_chart(line, use_container_width=True)

scatter = px.scatter(
    valid,
    x="weather",
    y="reservoir",
    hover_data={"week_start": "|%d %b %Y"},
    title="Paired weekly measurements",
    labels={"weather": weather_label, "reservoir": target_label},
)
st.plotly_chart(scatter, use_container_width=True)

st.caption(
    "A positive r indicates that higher weather values tend to accompany higher "
    "reservoir values or changes. Correlation does not establish causation, "
    "and seasonal patterns may influence the result."
)
