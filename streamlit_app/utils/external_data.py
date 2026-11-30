"""Optional monthly exchange-rate and electricity-transfer inputs."""

from io import StringIO
import pandas as pd
import requests
import streamlit as st
from pymongo import MongoClient


@st.cache_data(ttl=3600, show_spinner=False)
def monthly_exchange_rates(start_date, end_date):
    """Download EUR/NOK and USD/NOK and average trading-day rates by month."""
    frames = []
    for currency in ("EUR", "USD"):
        response = requests.get(
            f"https://data.norges-bank.no/api/data/EXR/B.{currency}.NOK.SP",
            params={
                "format": "csvfile",
                "startPeriod": start_date.strftime("%Y-%m-%d"),
                "endPeriod": end_date.strftime("%Y-%m-%d"),
                "locale": "en",
            },
            timeout=45,
        )
        response.raise_for_status()
        rates = pd.read_csv(StringIO(response.text), usecols=["TIME_PERIOD", "OBS_VALUE"])
        rates["TIME_PERIOD"] = pd.to_datetime(rates["TIME_PERIOD"])
        rates["OBS_VALUE"] = pd.to_numeric(rates["OBS_VALUE"], errors="coerce")
        monthly = rates.set_index("TIME_PERIOD")["OBS_VALUE"].resample("MS").mean()
        frames.append(monthly.rename(f"{currency}_NOK"))
    return pd.concat(frames, axis=1)


@st.cache_data(ttl=600, show_spinner=False)
def load_daily_flows(uri):
    """Load prepared daily ENTSO-E electricity transfers from MongoDB."""
    with MongoClient(uri, serverSelectionTimeoutMS=10000) as client:
        return list(
            client["ind320_assignment2"]["entsoe_daily_flows"]
            .find({}, {"_id": 0})
        )


def monthly_electricity_transfers(uri):
    """Aggregate total recorded cross-border energy into calendar months."""
    flows = pd.DataFrame(load_daily_flows(uri))
    if flows.empty:
        raise ValueError("No ENTSO-E records were returned from MongoDB.")
    flows["date"] = pd.to_datetime(flows["date_utc"], utc=True).dt.tz_convert("Europe/Oslo")
    flows["energy_mwh"] = pd.to_numeric(flows["energy_mwh"], errors="coerce")
    # A monthly sum is an external activity indicator, not net import or export.
    months = flows["date"].dt.tz_localize(None).dt.to_period("M").dt.to_timestamp()
    return flows.groupby(months)["energy_mwh"].sum(min_count=1).rename("energy_mwh").to_frame()
