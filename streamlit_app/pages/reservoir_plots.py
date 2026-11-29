"""Interactive NVE reservoir plots and first-month trend table."""

import pandas as pd
import plotly.express as px
import streamlit as st

from utils.dataLoader import DataLoader
from utils.regions import select_area_type


st.title("Reservoir Plots", icon=":material/monitoring:")
loader = DataLoader()

try:
    df = loader.load()
except Exception as error:
    st.error(f"Could not load NVE data: {error}")
    st.stop()

area_type = select_area_type()
df = df[df["area_type"] == area_type].copy()
if df.empty:
    st.info("No data for this area type.")
    st.stop()

# The month interval applies to both the plots and the trend table.
df["year_month"] = df["date_id"].dt.strftime("%Y-%m")
months = sorted(df["year_month"].dropna().unique().tolist())
if not months:
    st.info("No reporting months are available.")
    st.stop()

previous = st.session_state.get("nve_month_range", (months[0], months[0]))
if (
    not isinstance(previous, (tuple, list))
    or len(previous) != 2
    or any(month not in months for month in previous)
):
    previous = (months[0], months[0])
month_range = st.select_slider("Select month interval", options=months, value=previous)
st.session_state["nve_month_range"] = month_range
st.caption("The NVE API provides the full history; this slider filters the displayed data.")

columns = loader.get_measurement_columns()
measurement = st.selectbox(
    "Measurement",
    ["All measurements"] + columns,
    format_func=lambda value: value.replace("_", " ").title(),
)
plot_columns = columns if measurement == "All measurements" else [measurement]
selected = df[df["year_month"].between(*month_range)].copy()
if selected.empty:
    st.info("No measurements for the selected interval.")
    st.stop()

plots_tab, table_tab = st.tabs(["Interactive plots", "First-month trends"])

with plots_tab:
    # Plot one line per area number, including all areas in the selected type.
    selected["Area"] = area_type + " " + selected["area_number"].astype(int).astype(str)
    for column in plot_columns:
        label = column.replace("_", " ").title()
        figure = px.line(
            selected,
            x="date_id", y=column, color="Area",
            title=label,
            labels={"date_id": "Date", column: label},
        )
        st.plotly_chart(figure, use_container_width=True)

with table_tab:
    # Each trend is the weekly observations from the first selected month.
    first_month = selected["year_month"].min()
    first_month_data = selected[selected["year_month"] == first_month]
    st.caption(f"Weekly measurements during {first_month}.")

    rows = []
    for area_number, area_rows in first_month_data.groupby("area_number"):
        area_rows = area_rows.sort_values("date_id")
        for column in plot_columns:
            rows.append({
                "Area number": int(area_number),
                "Measurement": column.replace("_", " ").title(),
                "Trend": area_rows[column].dropna().tolist(),
            })

    st.dataframe(
        pd.DataFrame(rows),
        column_config={"Trend": st.column_config.LineChartColumn("Trend")},
        hide_index=True,
        use_container_width=True,
    )
