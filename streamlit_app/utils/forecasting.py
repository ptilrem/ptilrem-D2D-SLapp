"""Monthly reservoir forecasting with River SNARIMAX."""

import numpy as np
import pandas as pd
import streamlit as st
from river import time_series


def monthly_filling(reservoir, area_type, area_number):
    """Average the NVE weekly filling fractions into complete calendar months."""
    selected = reservoir.loc[
        (reservoir["area_type"] == area_type)
        & (reservoir["area_number"] == area_number),
        ["date_id", "fill_percentage"],
    ].copy()
    selected["date_id"] = pd.to_datetime(selected["date_id"])
    selected["fill_percentage"] = pd.to_numeric(selected["fill_percentage"], errors="coerce")

    monthly = (
        selected.set_index("date_id")["fill_percentage"]
        .sort_index()
        .resample("MS")
        .mean()
        / 100
    )
    current_month = pd.Timestamp.now(tz="Europe/Oslo").tz_localize(None).to_period("M").to_timestamp()
    return monthly.loc[monthly.index < current_month].rename("filling")


@st.cache_data(show_spinner=False, max_entries=40)
def forecast_reservoir(
    history, horizon=3, history_months=240,
    p=3, d=0, q=0, m=12, sp=1, sd=0, sq=0,
    sources=None,
):
    """Forecast reservoir filling; hold future external inputs at their last value."""
    if horizon < 1 or history_months < 24:
        raise ValueError("Select at least 24 months of history and a positive forecast horizon.")

    training = history.sort_index().astype(float).iloc[-history_months:].rename("filling")
    if len(training) < 24 or training.isna().any():
        raise ValueError("At least 24 consecutive months of NVE filling data are required.")

    features = None
    if sources:
        frames = []
        for name, data in sources.items():
            frame = data.to_frame() if isinstance(data, pd.Series) else data.copy()
            frames.append(frame.add_prefix(f"{name}_"))

        joined = pd.concat([training, *frames], axis=1, join="inner").dropna()
        if joined.empty:
            raise ValueError("No overlapping NVE and external observations were found.")
        joined = joined.asfreq("MS")
        if joined.index[-1] != training.index[-1]:
            raise ValueError(
                "The external data do not reach the selected training end month. "
                "Choose an earlier training end month or remove that source."
            )
        if joined.isna().any().any() or len(joined) < 24:
            raise ValueError(
                "External sources need at least 24 consecutive months overlapping with NVE. "
                "Try another training end month or fewer sources."
            )
        training = joined["filling"]
        features = joined.drop(columns="filling")

    model = time_series.SNARIMAX(p=p, d=d, q=q, m=m, sp=sp, sd=sd, sq=sq)
    for timestamp, value in training.items():
        x = None if features is None else {key: float(val) for key, val in features.loc[timestamp].items()}
        model.learn_one(y=float(value), x=x)

    if features is None:
        values = model.forecast(horizon=horizon)
    else:
        # Actual future weather, exchange rates and electricity transfers are unknown.
        last_features = {name: float(value) for name, value in features.iloc[-1].items()}
        values = model.forecast(horizon=horizon, xs=[last_features.copy() for _ in range(horizon)])

    predictions = np.asarray(values, dtype=float)
    if len(predictions) != horizon or not np.isfinite(predictions).all():
        raise ValueError("The selected model produced invalid forecasts. Try simpler parameters.")
    dates = pd.date_range(training.index[-1] + pd.offsets.MonthBegin(1), periods=horizon, freq="MS")
    return pd.Series(predictions, index=dates, name="SNARIMAX"), training
