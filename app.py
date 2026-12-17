"""
GeoPulse: Hyper-Local Retail Mobility Analytics

Interactive Streamlit Dashboard

Study Area:
Vijayawada, Andhra Pradesh, India

Data:
Synthetic GPS observations and simulated store locations.
"""

from pathlib import Path
import json

import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="GeoPulse | Mobility Intelligence",
    page_icon="ðŸ“",
    layout="wide"
)


# ==================================================
# PATH CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"

RAW_DIR = DATA_DIR / "raw"

PROCESSED_DIR = DATA_DIR / "processed"

VISUALIZATION_DIR = BASE_DIR / "visualizations"


# ==================================================
# LOAD DATA
# ==================================================

@st.cache_data
def load_data():

    gps = pd.read_csv(
        RAW_DIR / "mobile_gps_pings.csv"
    )

    stores = pd.read_csv(
        RAW_DIR / "coffee_store_locations.csv"
    )

    footfall = pd.read_csv(
        PROCESSED_DIR / "store_hourly_footfall.csv"
    )

    cannibalization = pd.read_csv(
        PROCESSED_DIR / "store_a_b_cannibalization_summary.csv"
    )

    h3_summary = pd.read_csv(
        PROCESSED_DIR / "h3_mobility_summary.csv"
    )

    h3_hourly = pd.read_csv(
        PROCESSED_DIR / "h3_hourly_mobility.csv"
    )

    movement = pd.read_csv(
        PROCESSED_DIR / "h3_movement_type_summary.csv"
    )

    with open(
        VISUALIZATION_DIR / "h3_mobility_hexagons.geojson",
        "r",
        encoding="utf-8"
    ) as file:

        geojson = json.load(file)

    gps["timestamp"] = pd.to_datetime(gps["timestamp"])

    footfall["date"] = pd.to_datetime(footfall["date"])

    h3_hourly["date"] = pd.to_datetime(
        h3_hourly["date"]
    )

    return (
        gps,
        stores,
        footfall,
        cannibalization,
        h3_summary,
        h3_hourly,
        movement,
        geojson
    )


try:

    (
        gps,
        stores,
        footfall,
        cannibalization,
        h3_summary,
        h3_hourly,
        movement,
        geojson
    ) = load_data()

except Exception as error:

    st.error(
        f"Unable to load project datasets: {error}"
    )

    st.stop()


# ==================================================
# HEADER
# ==================================================

st.title("ðŸ“ GeoPulse")

st.subheader(
    "Hyper-Local Retail Mobility Intelligence"
)

st.markdown(
    """
    Explore simulated mobile GPS activity, retail store
    footfall, H3 spatial mobility patterns and visitor overlap.
    """
)

st.info(
    "Research dataset: All GPS observations and store locations "
    "used in this dashboard are synthetic. Results demonstrate "
    "an analytical workflow and do not represent actual customers "
    "or real-world retail demand."
)


# ==================================================
# SIDEBAR FILTERS
# ==================================================

st.sidebar.title("Dashboard Controls")

available_dates = sorted(
    gps["date"].dropna().unique()
)

date_options = ["All Dates"] + available_dates

selected_date = st.sidebar.selectbox(
    "Select Simulation Date",
    date_options
)

selected_store = st.sidebar.selectbox(
    "Select Store",
    ["All Stores"] + stores["store_id"].tolist()
)

selected_hour = st.sidebar.selectbox(
    "Select Hour",
    ["All Hours"] + list(range(6, 23))
)


# ==================================================
# FILTER DATA
# ==================================================

if selected_date == "All Dates":

    filtered_gps = gps.copy()

    filtered_footfall = footfall.copy()

    filtered_h3 = h3_hourly.copy()

else:

    filtered_gps = gps[
        gps["date"] == selected_date
    ].copy()

    filtered_footfall = footfall[
        footfall["date"].dt.strftime("%Y-%m-%d")
        == selected_date
    ].copy()

    filtered_h3 = h3_hourly[
        h3_hourly["date"].dt.strftime("%Y-%m-%d")
        == selected_date
    ].copy()


if selected_store != "All Stores":

    filtered_footfall = filtered_footfall[
        filtered_footfall["store_id"] == selected_store
    ]


if selected_hour != "All Hours":

    filtered_gps = filtered_gps[
        filtered_gps["hour"] == selected_hour
    ]

    filtered_h3 = filtered_h3[
        filtered_h3["hour"] == selected_hour
    ]

    filtered_footfall = filtered_footfall[
        filtered_footfall["hour"] == selected_hour
    ]


# ==================================================
# SECTION 1: OVERVIEW KPIs
# ==================================================

st.header("1. Mobility Overview")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "GPS Observations",
    f"{len(filtered_gps):,}"
)

col2.metric(
    "Unique Devices",
    f"{filtered_gps['device_id'].nunique():,}"
)

col3.metric(
    "Retail Stores",
    len(stores)
)

col4.metric(
    "H3 Hexagons",
    f"{h3_summary['h3_index'].nunique():,}"
)

st.divider()


# ==================================================
# SECTION 2: H3 MOBILITY MAP
# ==================================================

st.header("2. H3 Hexagonal Mobility Map")

st.write(
    "Geographic distribution of simulated GPS observations "
    "across H3 resolution 9 hexagonal cells."
)

map_data = filtered_h3.groupby(
    "h3_index",
    as_index=False
).agg(
    gps_observations=("gps_observations", "sum"),
    unique_devices=("unique_devices", "sum")
)

map_data = map_data[
    map_data["h3_index"].isin(
        h3_summary["h3_index"]
    )
]

if selected_date == "All Dates" and selected_hour == "All Hours":

    map_data = h3_summary[
        ["h3_index", "total_observations", "unique_devices"]
    ].rename(
        columns={
            "total_observations": "gps_observations"
        }
    )

if not map_data.empty:

    map_fig = px.choropleth_map(
        map_data,
        geojson=geojson,
        locations="h3_index",
        featureidkey="properties.h3_index",
        color="gps_observations",
        hover_name="h3_index",
        hover_data={
            "gps_observations": True,
            "unique_devices": True
        },
        color_continuous_scale="Turbo",
        map_style="open-street-map",
        zoom=11,
        center={
            "lat": 16.5078,
            "lon": 80.6508
        },
        opacity=0.65,
        title="H3 Mobility Intensity â€” Vijayawada"
    )

    map_fig.update_layout(
        height=650,
        margin=dict(l=0, r=0, t=50, b=0)
    )

    st.plotly_chart(
        map_fig,
        use_container_width=True
    )

else:

    st.warning(
        "No H3 mobility observations available for these filters."
    )


st.divider()


# ==================================================
# SECTION 3: HOURLY MOBILITY ANALYSIS
# ==================================================

st.header("3. Hourly Mobility Analytics")

hourly_data = filtered_gps.groupby(
    "hour",
    as_index=False
).agg(
    gps_observations=("device_id", "size"),
    unique_devices=("device_id", "nunique")
)

col1, col2 = st.columns(2)

with col1:

    hourly_fig = px.bar(
        hourly_data,
        x="hour",
        y="gps_observations",
        title="GPS Observation Distribution by Hour",
        labels={
            "hour": "Hour of Day",
            "gps_observations": "GPS Observations"
        }
    )

    st.plotly_chart(
        hourly_fig,
        use_container_width=True
    )


with col2:

    device_fig = px.line(
        hourly_data,
        x="hour",
        y="unique_devices",
        markers=True,
        title="Unique Devices Observed by Hour",
        labels={
            "hour": "Hour of Day",
            "unique_devices": "Unique Devices"
        }
    )

    st.plotly_chart(
        device_fig,
        use_container_width=True
    )


st.divider()


# ==================================================
# SECTION 4: STORE FOOTFALL ANALYSIS
# ==================================================

st.header("4. Retail Store Analytics")

if not filtered_footfall.empty:

    store_summary = filtered_footfall.groupby(
        ["store_id", "store_name"],
        as_index=False
    )["unique_visitors"].sum()

    store_summary = store_summary.sort_values(
        "unique_visitors",
        ascending=False
    )

    store_fig = px.bar(
        store_summary,
        x="store_name",
        y="unique_visitors",
        color="unique_visitors",
        color_continuous_scale="Viridis",
        title="Store-wise Unique Visitor Observations",
        labels={
            "store_name": "Retail Store",
            "unique_visitors": "Unique Visitors"
        }
    )

    st.plotly_chart(
        store_fig,
        use_container_width=True
    )

    st.dataframe(
        store_summary,
        use_container_width=True,
        hide_index=True
    )

else:

    st.warning(
        "No store footfall records available for the selected filters."
    )


# Store locations

st.subheader("Store Locations")

store_map = px.scatter_map(
    stores,
    lat="latitude",
    lon="longitude",
    color="store_id",
    hover_name="store_name",
    hover_data=[
        "catchment_radius_m",
        "data_type"
    ],
    zoom=11,
    center={
        "lat": 16.5078,
        "lon": 80.6508
    },
    map_style="open-street-map",
    title="Simulated Coffee Store Locations"
)

store_map.update_layout(
    height=500,
    margin=dict(l=0, r=0, t=50, b=0)
)

st.plotly_chart(
    store_map,
    use_container_width=True
)


st.divider()


# ==================================================
# SECTION 5: CANNIBALIZATION ANALYSIS
# ==================================================

st.header("5. Store Visitor Overlap Analysis")

st.write(
    "Comparison of simulated same-day, same-period "
    "device overlap between Store A and Store B."
)

if not cannibalization.empty:

    overlap_fig = px.bar(
        cannibalization,
        x="period",
        y="overlap_pct_of_a",
        color="period",
        text="overlap_pct_of_a",
        title="Store A and Store B â€” Visitor Overlap",
        labels={
            "period": "Time Period",
            "overlap_pct_of_a": "Overlap Percentage (%)"
        }
    )

    overlap_fig.update_traces(
        texttemplate="%{text:.2f}%",
        textposition="outside"
    )

    st.plotly_chart(
        overlap_fig,
        use_container_width=True
    )

    st.dataframe(
        cannibalization,
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "Visitor overlap is a simulated device-day overlap proxy. "
        "It does not establish customer switching, lost sales, "
        "revenue loss or causal cannibalization."
    )

else:

    st.warning(
        "Cannibalization data is unavailable."
    )


st.divider()


# ==================================================
# SECTION 6: MOVEMENT TYPE ANALYSIS
# ==================================================

st.header("6. Movement Type Distribution")

movement_summary = movement.groupby(
    "movement_type",
    as_index=False
)["observations"].sum()

movement_fig = px.pie(
    movement_summary,
    names="movement_type",
    values="observations",
    hole=0.45,
    title="GPS Observations by Movement Type"
)

st.plotly_chart(
    movement_fig,
    use_container_width=True
)


st.divider()


# ==================================================
# SECTION 7: TOP H3 HEXAGONS
# ==================================================

st.header("7. Highest Mobility Hexagons")

top_hexagons = h3_summary.nlargest(
    10,
    "total_observations"
)[
    [
        "h3_index",
        "total_observations",
        "unique_devices",
        "average_accuracy_m",
        "observations_per_day"
    ]
]

st.dataframe(
    top_hexagons,
    use_container_width=True,
    hide_index=True
)


# ==================================================
# FOOTER
# ==================================================

st.divider()

st.markdown(
    """
    **GeoPulse | Hyper-Local Retail Mobility Analytics**

    Study Area: Vijayawada, Andhra Pradesh, India

    Technology Stack:
    Python Â· Pandas Â· GeoPandas Â· H3 Â· Plotly Â· Streamlit

    Dataset Classification: Synthetic Research Data
    """
)
