"""Interactive STL and spectrogram analysis of NVE reservoir filling."""

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
from plotly.subplots import make_subplots
from scipy.signal import spectrogram
from statsmodels.tsa.seasonal import STL

from utils.dataLoader import DataLoader
from utils.regions import select_area_number, select_area_type


@st.cache_data(show_spinner="Calculating STL decomposition...", max_entries=40)
def calculate_stl(filling, seasonal, trend, robust):
    """Fit the seasonal decomposition for one reservoir series and settings."""
    result = STL(
        filling, period=52, seasonal=seasonal, trend=trend, robust=robust
    ).fit()
    return [result.observed, result.trend, result.seasonal, result.resid]


@st.cache_data(show_spinner="Calculating reservoir spectrogram...", max_entries=40)
def calculate_spectrogram(filling, window_length, overlap):
    """Calculate frequency and spectral-power arrays for the selected window."""
    return spectrogram(
        filling.to_numpy(), fs=1, nperseg=window_length,
        noverlap=overlap, detrend="linear", scaling="spectrum",
    )


st.title("Reservoir Analysis", icon=":material/water_drop:")

try:
    df = DataLoader().load()
except (requests.RequestException, ValueError, KeyError, TypeError) as error:
    st.error(f"Could not load NVE reservoir data: {error}")
    st.stop()

area_type = select_area_type()
df = df[df["area_type"] == area_type].copy()
area_numbers = sorted(df["area_number"].dropna().astype(int).unique())
if not area_numbers:
    st.warning("No reservoir data is available for this area type.")
    st.stop()
area_number = select_area_number(area_numbers)
df = df[df["area_number"] == area_number]

# Both analyses use regularly spaced weekly filling values on a 0–100% scale.
filling = (
    df.set_index("date_id")["fill_percentage"]
    .astype(float)
    .resample("W-SUN")
    .mean()
    .interpolate()
    .dropna()
)
if len(filling) < 104:
    st.warning("At least two years of weekly filling data are needed for these analyses.")
    st.stop()

stl_tab, spectrogram_tab = st.tabs(["STL Decomposition", "Spectrogram"])

with stl_tab:
    st.subheader("Seasonal-Trend Decomposition")
    seasonal = st.slider("Seasonal smoother", 7, 51, 13, step=2)
    trend = st.slider("Trend smoother", 55, 155, 101, step=2)
    robust = st.checkbox("Robust fitting", value=True)

    components = calculate_stl(filling, seasonal, trend, robust)

    figure = make_subplots(
        rows=4, cols=1, shared_xaxes=True, vertical_spacing=0.055,
        subplot_titles=["Observed", "Trend", "Seasonal", "Residual"],
    )
    for row, series in enumerate(
        components, start=1
    ):
        figure.add_trace(go.Scatter(
            x=filling.index, y=series, mode="lines", showlegend=False,
        ), row=row, col=1)

    figure.update_yaxes(title_text="Filling (%)", row=1, col=1)
    figure.update_yaxes(title_text="Filling (%)", row=2, col=1)
    figure.update_yaxes(title_text="Change (pp)", row=3, col=1)
    figure.update_yaxes(title_text="Change (pp)", row=4, col=1)
    figure.update_xaxes(title_text="Date", row=4, col=1)
    figure.update_layout(
        title=f"STL Decomposition — {area_type} {area_number}",
        height=800, hovermode="x unified", showlegend=False,
    )
    st.plotly_chart(figure, use_container_width=True)

with spectrogram_tab:
    st.subheader("Spectrogram")
    window_length = st.slider(
        "Window length (weeks)", 52, min(156, len(filling)),
        min(104, len(filling)),
    )
    overlap = st.slider(
        "Window overlap (weeks)", 0, window_length - 1, window_length // 2
    )

    frequencies, times, power = calculate_spectrogram(
        filling, window_length, overlap
    )
    dates = filling.index[0] + pd.to_timedelta(times * 7, unit="D")
    cycles_per_year = frequencies * 52
    visible = cycles_per_year <= 4

    figure = go.Figure(go.Heatmap(
        x=dates, y=cycles_per_year[visible], z=power[visible],
        colorscale="Viridis", colorbar={"title": "Spectral power"},
        hovertemplate="Date: %{x|%b %Y}<br>Cycles/year: %{y:.2f}"
                      "<br>Power: %{z:.3f}<extra></extra>",
    ))
    figure.update_layout(
        title=f"Reservoir Filling Spectrogram — {area_type} {area_number}",
        xaxis_title="Date", yaxis_title="Frequency (cycles per year)",
    )
    st.plotly_chart(figure, use_container_width=True)
