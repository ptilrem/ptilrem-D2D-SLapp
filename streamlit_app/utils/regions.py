"""Shared geographic selections for NVE and Open-Meteo pages."""

import streamlit as st


AREA_TYPES = ("EL", "NO", "VASS")
VASS_NAMES = {1: "East", 2: "West", 3: "North"}
VASS_NUMBERS = {name: number for number, name in VASS_NAMES.items()}


def select_area_type():
    """Show the area type selector and keep it available across pages."""
    previous = st.session_state.get("nve_area_type")
    selected = st.radio(
        "Area type",
        AREA_TYPES,
        index=AREA_TYPES.index(previous) if previous in AREA_TYPES else 0,
        horizontal=True,
    )

    # An area number from a different area type may refer to another region.
    if selected != previous:
        st.session_state["nve_area_number"] = None
    st.session_state["nve_area_type"] = selected
    return selected


def select_area_number(numbers):
    """Select an NVE area number, defaulting to the selection from the map."""
    options = sorted(set(int(number) for number in numbers))
    if not options:
        st.info("No area numbers available.")
        st.stop()

    previous = st.session_state.get("nve_area_number")
    selected = st.selectbox(
        "Area number",
        options,
        index=options.index(previous) if previous in options else 0,
    )
    st.session_state["nve_area_number"] = selected
    return selected
