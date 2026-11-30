"""Interactive monthly reservoir forecasts using River SNARIMAX."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

from utils.dataLoader import DataLoader
from utils.external_data import monthly_electricity_transfers, monthly_exchange_rates
from utils.forecasting import forecast_reservoir, monthly_filling
from utils.regions import VASS_NAMES, select_area_number, select_area_type
from utils.weather import monthly_forecast_weather


SOURCE_OPTIONS = (
    "EUR/NOK",
    "USD/NOK",
    "Temperature",
    "Precipitation",
    "ENTSO-E transfers",
)


def forecast_plot(history, predicted):
    """Show observations, a seasonal benchmark, and an animated forecast."""
    observed = history.iloc[-48:] * 100
    values = predicted * 100
    baseline = pd.Series(history.iloc[-12:].to_numpy()[:len(values)], index=values.index) * 100
    anchor_date, anchor_value = history.index[-1], float(history.iloc[-1] * 100)
    forecast_dates = [anchor_date, *values.index.tolist()]
    forecast_values = [anchor_value, *values.tolist()]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=observed.index, y=observed, name="Observed filling",
        mode="lines", line={"color": "#3978ad", "width": 3},
    ))
    fig.add_trace(go.Scatter(
        x=forecast_dates, y=forecast_values, name="SNARIMAX",
        mode="lines+markers", line={"color": "#dd8440", "width": 3},
    ))
    fig.add_trace(go.Scatter(
        x=baseline.index, y=baseline, name="Seasonal baseline",
        mode="lines", line={"color": "#78916a", "dash": "dash"},
    ))

    fig.frames = [
        go.Frame(
            name=str(i),
            data=[go.Scatter(
                x=forecast_dates[:i+1], y=forecast_values[:i+1],
                mode="lines+markers", line={"color": "#dd8440", "width": 3},
            )],
            traces=[1],
        )
        for i in range(1, len(values) + 1)
    ]
    fig.update_layout(
        title="Monthly reservoir filling — observations and forecast",
        xaxis_title="Month",
        yaxis_title="Reservoir filling (%)",
        hovermode="x unified",
        legend={"orientation": "h", "y": 1.08, "x": 0},
        margin={"t": 80},
        updatemenus=[{
            "type": "buttons", "showactive": False, "x": 0, "y": -0.15,
            "buttons": [
                {"label": "Play forecast", "method": "animate", "args": [
                    None, {"frame": {"duration": 450, "redraw": False},
                           "transition": {"duration": 200}, "fromcurrent": False},
                ]},
                {"label": "Pause", "method": "animate", "args": [
                    [None], {"mode": "immediate", "frame": {"duration": 0},
                             "transition": {"duration": 0}},
                ]},
            ],
        }],
    )
    fig.add_hline(y=100, line_dash="dot", line_color="gray", opacity=0.5)
    fig.add_hline(y=0, line_dash="dot", line_color="gray", opacity=0.5)
    fig.update_yaxes(
        range=[min(-5, float(np.min(values)) - 5), max(105, float(np.max(values)) + 5)]
    )
    return fig, baseline


st.title("Reservoir Forecasting", icon=":material/trending_up:")
st.write(
    "Forecast monthly reservoir filling with River SNARIMAX. "
    "Compare the model against the same months from the previous year."
)

try:
    reservoir = DataLoader().load()
except (requests.RequestException, ValueError, KeyError, TypeError) as error:
    st.error(f"Could not load NVE reservoir data: {error}")
    st.stop()

area_type = select_area_type()
area_data = reservoir[reservoir["area_type"] == area_type]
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

monthly = monthly_filling(reservoir, area_type, area_number)
if len(monthly.dropna()) < 24:
    st.warning("This area does not have 24 complete months for forecasting.")
    st.stop()

st.subheader("Forecast settings", icon=":material/tune:")
with st.form("forecast_settings"):
    col1, col2, col3 = st.columns(3)
    with col1:
        valid_end_months = monthly.index[23:][::-1]
        training_end = st.selectbox(
            "Training ends in", valid_end_months,
            format_func=lambda month: month.strftime("%B %Y"),
        )
    with col2:
        available_months = len(monthly.loc[:training_end])
        history_months = st.slider(
            "History (months)", min_value=24,
            max_value=min(240, available_months),
            value=min(240, available_months),
        )
    with col3:
        horizon = st.slider("Forecast horizon (months)", 1, 12, 3)

    selected_sources = st.multiselect(
        "Optional external variables", SOURCE_OPTIONS, default=[],
        help="External variables are historical inputs. Their future values are held constant.",
    )
    with st.expander("Advanced SNARIMAX parameters"):
        a, b, c, dcol = st.columns(4)
        with a:
            p = st.number_input("p", 0, 12, 3)
            d = st.number_input("d", 0, 2, 0)
        with b:
            q = st.number_input("q", 0, 6, 0)
            m = st.selectbox("Season length (m)", [6, 12], index=1)
        with c:
            sp = st.number_input("sp", 0, 3, 1)
            sd = st.number_input("sd", 0, 2, 0)
        with dcol:
            sq = st.number_input("sq", 0, 3, 0)
    submitted = st.form_submit_button("Generate forecast", icon=":material/auto_graph:")

if submitted:
    try:
        with st.spinner("Preparing monthly data and training the River model..."):
            history = monthly.loc[:training_end].iloc[-history_months:]
            if history.isna().any():
                raise ValueError("The selected NVE history has missing months. Choose another interval.")

            sources = {}
            if any(source in selected_sources for source in ("EUR/NOK", "USD/NOK")):
                rates = monthly_exchange_rates(history.index[0], training_end + pd.offsets.MonthEnd(0))
                columns = [{"EUR/NOK": "EUR_NOK", "USD/NOK": "USD_NOK"}[source]
                           for source in selected_sources if source in ("EUR/NOK", "USD/NOK")]
                sources["Norges Bank"] = rates[columns]

            if any(source in selected_sources for source in ("Temperature", "Precipitation")):
                # Historical ERA5 samples are limited to 24 months to keep API requests manageable.
                weather_start = max(history.index[0], training_end - pd.DateOffset(months=23))
                weather = monthly_forecast_weather(region, weather_start, training_end)
                columns = [{"Temperature": "temperature_c", "Precipitation": "precipitation_mm"}[source]
                           for source in selected_sources if source in ("Temperature", "Precipitation")]
                sources["Open-Meteo"] = weather[columns]

            if "ENTSO-E transfers" in selected_sources:
                try:
                    uri = st.secrets["MONGODB_URI"]
                except (FileNotFoundError, KeyError) as error:
                    raise ValueError("Add MONGODB_URI to Streamlit secrets for ENTSO-E inputs.") from error
                sources["ENTSO-E"] = monthly_electricity_transfers(uri)

            predicted, trained = forecast_reservoir(
                history, horizon=horizon, history_months=history_months,
                p=int(p), d=int(d), q=int(q), m=int(m),
                sp=int(sp), sd=int(sd), sq=int(sq), sources=sources,
            )

        st.session_state["reservoir_forecast_result"] = {
            "area": (area_type, area_number),
            "history": trained, "predicted": predicted,
            "sources": selected_sources,
            "requested_history": history_months,
        }
    except Exception as error:
        st.error(f"Could not generate the forecast: {error}")
        st.stop()

result = st.session_state.get("reservoir_forecast_result")
if result is None or result["area"] != (area_type, area_number):
    st.info("Adjust the settings and click 'Generate forecast' to see the results.")
    st.stop()

history = result["history"]
predicted = result["predicted"]
source_names = result["sources"]
st.caption(
    f"Model fitted to {len(history)} months ({history.index[0]:%b %Y}–"
    f"{history.index[-1]:%b %Y}). "
    f"External inputs: {', '.join(source_names) if source_names else 'None'}."
)
if len(history) < result["requested_history"]:
    st.warning(
        f"The external data overlap with only {len(history)} of the "
        f"{result['requested_history']} requested months. The model uses the overlap."
    )
if source_names:
    st.info(
        "Scenario assumption: future external inputs remain at their last observed "
        "monthly values. They are not independently forecast."
    )
if (predicted.lt(0) | predicted.gt(1)).any():
    st.warning(
        "The model predicts filling outside the physically possible 0–100% range. "
        "Values are shown unchanged to make the model limitation visible."
    )

figure, baseline = forecast_plot(history, predicted)
st.plotly_chart(figure, use_container_width=True)

results = pd.DataFrame({
    "Month": predicted.index.strftime("%B %Y"),
    "SNARIMAX (%)": (predicted * 100).round(1).to_numpy(),
    "Seasonal baseline (%)": baseline.round(1).to_numpy(),
})
st.dataframe(results, hide_index=True, use_container_width=True)
st.caption(
    "The seasonal baseline repeats filling from the same month a year earlier. "
    "The comparison is descriptive: actual future values are not yet known."
)
