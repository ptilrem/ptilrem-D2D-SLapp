"""Explain the dashboard's purpose, data sources, and analysis methods."""

import streamlit as st


st.title("About This Project", icon=":material/info:")
st.write(
    "The Norwegian Electricity Dashboard was developed for IND320 (Data to Decision). "
    "Across four assignments, it grew from a reservoir data viewer into an "
    "interactive application for exploring, analysing and forecasting Norwegian energy data."
)

st.subheader("Explore, analyse and predict", icon=":material/dashboard:")
st.markdown(
    "- **Explore:** Select Norwegian EL, VASS or NO areas on the interactive map, "
    "view reservoir statistics and compare cross-border electricity transfers.\n"
    "- **Analyse:** Investigate reservoir seasonality with STL and spectrograms, "
    "detect weather outliers with DCT/SPC and LOF, and explore rolling correlations "
    "between weather and reservoir filling.\n"
    "- **Predict:** Forecast monthly reservoir filling using River SNARIMAX, "
    "with optional weather, exchange-rate and electricity-transfer inputs."
)
st.caption(
    "Geographic selections are shared across relevant pages. "
    "Each page has its own time controls."
)

st.divider()
st.subheader("Data sources", icon=":material/database:")
st.markdown(
    "- **NVE Magasinstatistikk:** Weekly reservoir measurements for electricity "
    "price areas (EL), water areas (VASS) and Norway as a whole (NO), retrieved "
    "through the NVE API.\n"
    "- **NVE Atlas:** Geographic boundaries converted from shapefiles to GeoJSON "
    "for the interactive map and regional weather sampling.\n"
    "- **Open-Meteo ERA5:** Historical temperature and precipitation at sampled "
    "regional locations. The app reuses saved observations where available "
    "and requests other periods through the API.\n"
    "- **ENTSO-E:** Cross-border electricity-transfer data processed with Spark "
    "and Cassandra in the notebook and served to the app from MongoDB Atlas.\n"
    "- **Norges Bank:** EUR/NOK and USD/NOK historical exchange rates, available "
    "as optional forecasting inputs."
)

st.subheader("Interpreting the results", icon=":material/analytics:")
st.write(
    "Weather results describe averages across sampled locations rather than "
    "measurements covering every point in a region. Rolling correlations show "
    "associations, not evidence of causation."
)
st.write(
    "Reservoir forecasts use monthly averages of weekly filling data. "
    "When optional external inputs are selected, their future values are held "
    "at the latest observed levels rather than independently forecast. "
    "The seasonal baseline provides a simple comparison with the previous year."
)

st.divider()
st.subheader("Project development", icon=":material/history:")
st.markdown(
    "- **Assignment 1 — Dashboard basics:** Local reservoir dataset, tables, plots "
    "and initial Streamlit navigation.\n"
    "- **Assignment 2 — Data sources:** NVE and ENTSO-E APIs, Spark, Cassandra, "
    "MongoDB and interactive energy visualisations.\n"
    "- **Assignment 3 — Data quality:** ERA5 weather, geographic sampling, "
    "DCT/SPC, LOF, STL and spectrograms.\n"
    "- **Assignment 4 — Interactive analysis and forecasting:** GeoJSON map, "
    "weather correlations, exchange rates, River forecasting and improved "
    "navigation and interactive charts."
)

st.subheader("Useful links", icon=":material/link:")
st.markdown(
    "- [GitHub repository](https://github.com/ptilrem/ptilrem-D2D-SLapp)\n"
    "- [NVE Magasinstatistikk](https://www.nve.no/energi/analyser-og-statistikk/magasinstatistikk/)\n"
    "- [NVE Atlas](https://atlas.nve.no/)\n"
    "- [ENTSO-E Transparency Platform](https://transparency.entsoe.eu/)\n"
    "- [Open-Meteo historical weather](https://open-meteo.com/en/docs/historical-weather-api)\n"
    "- [Norges Bank API](https://data.norges-bank.no/)"
)
