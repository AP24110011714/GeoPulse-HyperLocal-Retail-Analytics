import os
import pandas as pd
import numpy as np
import folium

from sklearn.cluster import DBSCAN
from folium.plugins import MarkerCluster

# --------------------------------------------------
# PROJECT PATHS
# --------------------------------------------------

ROOT_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../..")
)

INPUT_FILE = os.path.join(
    ROOT_DIR, "data/processed/vijayawada_retail_clean.csv"
)

CLUSTER_OUTPUT = os.path.join(
    ROOT_DIR, "data/processed/vijayawada_retail_clusters.csv"
)

SUMMARY_OUTPUT = os.path.join(
    ROOT_DIR, "reports/retail_hotspot_summary.csv"
)

MAP_OUTPUT = os.path.join(
    ROOT_DIR, "visualizations/vijayawada_retail_hotspots.html"
)

# --------------------------------------------------
# DBSCAN CONFIGURATION
# --------------------------------------------------

EARTH_RADIUS = 6371000
EPS_METERS = 200
MIN_SAMPLES = 5

# --------------------------------------------------
# LOAD DATA
# --------------------------------------------------

print("\n========== GEOPULSE RETAIL HOTSPOT ANALYSIS ==========\n")

df = pd.read_csv(INPUT_FILE)

print(f"Total records loaded: {len(df)}")

required_columns = ["shop", "latitude", "longitude"]

for column in required_columns:
    if column not in df.columns:
        raise ValueError(f"Missing required column: {column}")

df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")

df = df.dropna(subset=["latitude", "longitude"]).copy()

df = df[
    df["latitude"].between(-90, 90)
    & df["longitude"].between(-180, 180)
].copy()

if len(df) < MIN_SAMPLES:
    raise ValueError("Not enough valid locations for DBSCAN clustering.")

print(f"Valid retail locations: {len(df)}")

# --------------------------------------------------
# DBSCAN CLUSTERING
# --------------------------------------------------

coordinates = np.radians(
    df[["latitude", "longitude"]].to_numpy()
)

eps_radians = EPS_METERS / EARTH_RADIUS

model = DBSCAN(
    eps=eps_radians,
    min_samples=MIN_SAMPLES,
    metric="haversine",
    algorithm="ball_tree"
)

df["cluster_id"] = model.fit_predict(coordinates)

# --------------------------------------------------
# CLASSIFY RETAIL LOCATIONS
# --------------------------------------------------

df["cluster_type"] = np.where(
    df["cluster_id"] == -1,
    "Noise - Isolated Location",
    "Retail Cluster"
)

# --------------------------------------------------
# SAVE CLUSTERED DATA
# --------------------------------------------------

os.makedirs(os.path.dirname(CLUSTER_OUTPUT), exist_ok=True)
os.makedirs(os.path.dirname(SUMMARY_OUTPUT), exist_ok=True)
os.makedirs(os.path.dirname(MAP_OUTPUT), exist_ok=True)

df.to_csv(CLUSTER_OUTPUT, index=False)

# --------------------------------------------------
# GENERATE CLUSTER SUMMARY
# --------------------------------------------------

clustered = df[df["cluster_id"] != -1]

if not clustered.empty:
    summary = (
        clustered.groupby("cluster_id")
        .agg(
            location_count=("shop", "size"),
            average_latitude=("latitude", "mean"),
            average_longitude=("longitude", "mean"),
            dominant_category=(
                "shop",
                lambda values: (
                    values.dropna().mode().iloc[0]
                    if not values.dropna().mode().empty
                    else "Unknown"
                )
            )
        )
        .reset_index()
    )

    summary["cluster_type"] = "Retail Hotspot"

else:
    summary = pd.DataFrame(
        columns=[
            "cluster_id",
            "location_count",
            "average_latitude",
            "average_longitude",
            "dominant_category",
            "cluster_type"
        ]
    )

summary.to_csv(SUMMARY_OUTPUT, index=False)

# --------------------------------------------------
# ANALYSIS STATISTICS
# --------------------------------------------------

total_clusters = df.loc[
    df["cluster_id"] != -1, "cluster_id"
].nunique()

noise_count = (df["cluster_id"] == -1).sum()

clustered_count = len(df) - noise_count

print("\n========== CLUSTERING RESULTS ==========")

print(f"Total retail locations: {len(df)}")
print(f"Retail hotspots detected: {total_clusters}")
print(f"Locations inside clusters: {clustered_count}")
print(f"Isolated locations (noise): {noise_count}")

# --------------------------------------------------
# CREATE INTERACTIVE HOTSPOT MAP
# --------------------------------------------------

center_lat = df["latitude"].mean()
center_lon = df["longitude"].mean()

retail_map = folium.Map(
    location=[center_lat, center_lon],
    zoom_start=13,
    tiles="OpenStreetMap"
)

marker_cluster = MarkerCluster(
    name="Retail Locations"
).add_to(retail_map)

colors = [
    "red", "blue", "green", "purple",
    "orange", "darkred", "cadetblue",
    "darkgreen", "pink", "darkblue"
]

for _, row in df.iterrows():

    cluster_id = int(row["cluster_id"])

    if cluster_id == -1:
        color = "gray"
        cluster_name = "Isolated Location"
    else:
        color = colors[cluster_id % len(colors)]
        cluster_name = f"Retail Cluster {cluster_id}"

    popup_text = f"""
    <b>Shop Category:</b> {row['shop']}<br>
    <b>Cluster:</b> {cluster_name}<br>
    <b>Latitude:</b> {row['latitude']:.6f}<br>
    <b>Longitude:</b> {row['longitude']:.6f}
    """

    folium.CircleMarker(
        location=[row["latitude"], row["longitude"]],
        radius=5,
        color=color,
        fill=True,
        fill_color=color,
        fill_opacity=0.75,
        popup=folium.Popup(popup_text, max_width=300),
        tooltip=cluster_name
    ).add_to(marker_cluster)

# --------------------------------------------------
# MAP LEGEND
# --------------------------------------------------

legend_html = """
<div style="
position: fixed;
bottom: 30px;
left: 30px;
width: 210px;
background-color: white;
border: 2px solid grey;
z-index: 9999;
padding: 12px;
font-size: 13px;
">
<b>GeoPulse Retail Hotspots</b><br><br>
<span style="color:red;">●</span> Retail Clusters<br>
<span style="color:gray;">●</span> Isolated Locations<br>
<br>
<b>DBSCAN Parameters</b><br>
Radius: 200 metres<br>
Minimum samples: 5
</div>
"""

retail_map.get_root().html.add_child(
    folium.Element(legend_html)
)

folium.LayerControl().add_to(retail_map)

retail_map.save(MAP_OUTPUT)

# --------------------------------------------------
# FINAL OUTPUT
# --------------------------------------------------

print("\n========== OUTPUT FILES ==========")

print(f"Clustered dataset: {CLUSTER_OUTPUT}")
print(f"Hotspot summary: {SUMMARY_OUTPUT}")
print(f"Interactive map: {MAP_OUTPUT}")

print("\nRETAIL HOTSPOT ANALYSIS COMPLETED SUCCESSFULLY!")