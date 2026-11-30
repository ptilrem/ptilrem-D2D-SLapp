"""Shared Open-Meteo ERA5 loading and weekly weather aggregation."""

from datetime import date
from pathlib import Path
import pandas as pd
import requests
import streamlit as st


DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@st.cache_data(show_spinner="Loading sampled weather locations...")
def load_locations():
    """Load the geographic sample points generated in Assignment 3."""
    return pd.read_parquet(DATA_DIR / "region_locations.parquet")


@st.cache_data(ttl=3600, show_spinner=False)
def load_weather(region, start_date, end_date, n_locations):
    """Return hourly ERA5 measurements averaged across sampled locations."""
    if start_date > end_date:
        raise ValueError("The start date must be before the end date.")

    # Reuse the complete 2024 sample when the requested settings match.
    saved_file = DATA_DIR / f"weather_{region}_2024_100locations.parquet"
    if (
        start_date == date(2024, 1, 1)
        and end_date == date(2024, 12, 31)
        and n_locations == 100
        and saved_file.exists()
    ):
        return pd.read_parquet(saved_file), 100

    days = (end_date - start_date).days + 1
    if days * n_locations > 2000:
        raise ValueError(
            "This request is too large. Choose fewer locations "
            "or a shorter date range."
        )

    locations = load_locations()
    if region == "Norway":
        # Sample each electricity area equally for the national mean.
        points = (
            locations[locations["area"].str.startswith("NO")]
            .groupby("area")
            .head(n_locations // 5)
        )
    else:
        points = locations[locations["area"] == region].head(n_locations)

    if points.empty:
        raise ValueError(f"No sampled weather locations are available for {region}.")

    response = requests.get(
        "https://archive-api.open-meteo.com/v1/archive",
        params={
            "latitude": ",".join(points["latitude"].astype(str)),
            "longitude": ",".join(points["longitude"].astype(str)),
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "hourly": "temperature_2m,precipitation",
            "models": "era5",
            "timezone": "UTC",
        },
        timeout=120,
    )
    response.raise_for_status()

    results = response.json()
    if isinstance(results, dict):
        results = [results]
    if not results or any("hourly" not in result for result in results):
        raise ValueError("The weather API did not return hourly measurements.")

    # Average across locations at each hour before aggregating through time.
    frames = [pd.DataFrame(result["hourly"]) for result in results]
    weather = (
        pd.concat(frames, ignore_index=True)
        .groupby("time", as_index=False)[["temperature_2m", "precipitation"]]
        .mean()
    )
    weather["time"] = pd.to_datetime(weather["time"], utc=True)
    return weather, len(points)


def weekly_weather(weather):
    """Aggregate hourly ERA5 values into Norwegian ISO reporting weeks."""
    hourly = weather[["time", "temperature_2m", "precipitation"]].copy()
    hourly["time"] = pd.to_datetime(hourly["time"], utc=True).dt.tz_convert("Europe/Oslo")
    hourly["temperature_2m"] = pd.to_numeric(hourly["temperature_2m"], errors="coerce")
    hourly["precipitation"] = pd.to_numeric(hourly["precipitation"], errors="coerce")

    # Saved parquet files can contain one row per sampled location and hour.
    hourly = hourly.groupby("time", as_index=False)[["temperature_2m", "precipitation"]].mean()
    iso = hourly["time"].dt.isocalendar()
    hourly["iso_year"] = iso.year.astype(int)
    hourly["iso_week"] = iso.week.astype(int)

    weekly = (
        hourly.groupby(["iso_year", "iso_week"], as_index=False)
        .agg(
            temperature_c=("temperature_2m", "mean"),
            precipitation_mm=("precipitation", "sum"),
            hours=("time", "size"),
        )
    )

    # Ignore truncated boundary weeks, which would bias precipitation totals.
    weekly = weekly[weekly["hours"] >= 24 * 6].copy()
    weekly["week_start"] = pd.to_datetime(
        weekly["iso_year"].astype(str) + "-W" + weekly["iso_week"].astype(str).str.zfill(2) + "-1",
        format="%G-W%V-%u",
    )
    return weekly


def monthly_weather(weather):
    """Average sampled weather by local hour, then aggregate into calendar months."""
    hourly = weather[["time", "temperature_2m", "precipitation"]].copy()
    hourly["time"] = pd.to_datetime(hourly["time"], utc=True).dt.tz_convert("Europe/Oslo")
    hourly["temperature_2m"] = pd.to_numeric(hourly["temperature_2m"], errors="coerce")
    hourly["precipitation"] = pd.to_numeric(hourly["precipitation"], errors="coerce")
    hourly = hourly.groupby("time", as_index=False)[["temperature_2m", "precipitation"]].mean()
    month = hourly["time"].dt.tz_localize(None).dt.to_period("M").dt.to_timestamp()
    return hourly.groupby(month).agg(
        temperature_c=("temperature_2m", "mean"),
        precipitation_mm=("precipitation", "sum"),
    )


@st.cache_data(ttl=3600, show_spinner=False)
def monthly_forecast_weather(region, first_month, last_month):
    """Fetch the last 24 monthly observations in cacheable one-year API chunks."""
    first_month = pd.Timestamp(first_month)
    last_month = pd.Timestamp(last_month)
    chunks = []
    month = first_month
    while month <= last_month:
        chunk_last = min(month + pd.DateOffset(months=11), last_month)
        # Fetch an extra local day at both ends to cover UTC/Oslo offsets.
        start = (month - pd.Timedelta(days=1)).date()
        end = (chunk_last + pd.offsets.MonthEnd(0) + pd.Timedelta(days=1)).date()
        hourly, _ = load_weather(region, start, end, 5)
        aggregated = monthly_weather(hourly)
        chunks.append(aggregated.loc[month:chunk_last])
        month = chunk_last + pd.offsets.MonthBegin(1)
    return pd.concat(chunks).sort_index()