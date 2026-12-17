"""
GeoPulse: H3 Hexagonal Mobility Analysis

Study Area:
Vijayawada, Andhra Pradesh, India

Analysis:
1. Convert GPS coordinates into H3 hexagons.
2. Calculate GPS observation density.
3. Calculate unique devices per hexagon.
4. Analyse hourly mobility intensity.
5. Export hexagonal spatial data as GeoJSON.

Data:
Synthetic mobile GPS observations.

H3 Resolution:
9
"""

from pathlib import Path

import h3
import pandas as pd
import geopandas as gpd

from shapely.geometry import Polygon


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[2]

INPUT_FILE = BASE_DIR / "data/raw/mobile_gps_pings.csv"

OUTPUT_DIR = BASE_DIR / "data/processed"

VISUALIZATION_DIR = BASE_DIR / "visualizations"

RESOLUTION = 9


# --------------------------------------------------
# CREATE OUTPUT DIRECTORIES
# --------------------------------------------------

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

VISUALIZATION_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# LOAD GPS DATA
# --------------------------------------------------

print("\n========== H3 MOBILITY ANALYSIS ==========\n")

print("Loading synthetic GPS observations...")

df = pd.read_csv(INPUT_FILE)

print("GPS observations:", len(df))

print("Unique devices:", df["device_id"].nunique())


# --------------------------------------------------
# DATA VALIDATION
# --------------------------------------------------

required_columns = [
    "device_id",
    "latitude",
    "longitude",
    "timestamp",
    "accuracy_m",
    "movement_type",
    "date",
    "hour"
]

missing_columns = [
    column for column in required_columns
    if column not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing required columns: {missing_columns}"
    )

df = df.dropna(
    subset=["device_id", "latitude", "longitude", "timestamp"]
).copy()

df["latitude"] = pd.to_numeric(
    df["latitude"], errors="coerce"
)

df["longitude"] = pd.to_numeric(
    df["longitude"], errors="coerce"
)

df["hour"] = pd.to_numeric(
    df["hour"], errors="coerce"
)

df = df.dropna(
    subset=["latitude", "longitude", "hour"]
)

valid_coordinates = (
    df["latitude"].between(-90, 90)
    & df["longitude"].between(-180, 180)
)

df = df.loc[valid_coordinates].copy()

df["hour"] = df["hour"].astype(int)

print("Valid GPS observations:", len(df))


# --------------------------------------------------
# CONVERT GPS POINTS INTO H3 HEXAGONS
# --------------------------------------------------

print("\nConverting GPS coordinates into H3 cells...")

df["h3_index"] = df.apply(
    lambda row: h3.latlng_to_cell(
        row["latitude"],
        row["longitude"],
        RESOLUTION
    ),
    axis=1
)

print("H3 resolution:", RESOLUTION)

print("Unique H3 hexagons:", df["h3_index"].nunique())


# --------------------------------------------------
# HEXAGON MOBILITY SUMMARY
# --------------------------------------------------

print("\nCalculating hexagon mobility statistics...")

hex_summary = (
    df.groupby("h3_index")
    .agg(
        total_observations=("device_id", "size"),
        unique_devices=("device_id", "nunique"),
        average_accuracy_m=("accuracy_m", "mean"),
        unique_dates=("date", "nunique"),
        average_hour=("hour", "mean")
    )
    .reset_index()
)

hex_summary["observations_per_day"] = (
    hex_summary["total_observations"]
    / hex_summary["unique_dates"]
)

hex_summary = hex_summary.sort_values(
    "total_observations",
    ascending=False
)

summary_file = OUTPUT_DIR / "h3_mobility_summary.csv"

hex_summary.to_csv(
    summary_file,
    index=False
)


# --------------------------------------------------
# HOURLY MOBILITY INTENSITY
# --------------------------------------------------

print("\nCalculating hourly mobility intensity...")

hourly_mobility = (
    df.groupby(["h3_index", "date", "hour"])
    .agg(
        gps_observations=("device_id", "size"),
        unique_devices=("device_id", "nunique")
    )
    .reset_index()
)

hourly_mobility = hourly_mobility.sort_values(
    ["date", "hour", "h3_index"]
)

hourly_file = OUTPUT_DIR / "h3_hourly_mobility.csv"

hourly_mobility.to_csv(
    hourly_file,
    index=False
)


# --------------------------------------------------
# MOVEMENT TYPE ANALYSIS
# --------------------------------------------------

print("\nAnalysing movement types...")

movement_summary = (
    df.groupby(["h3_index", "movement_type"])
    .size()
    .reset_index(name="observations")
)

movement_file = OUTPUT_DIR / "h3_movement_type_summary.csv"

movement_summary.to_csv(
    movement_file,
    index=False
)


# --------------------------------------------------
# CREATE H3 HEXAGON GEOMETRIES
# --------------------------------------------------

print("\nCreating H3 polygon geometries...")

hex_geometries = []

for cell in hex_summary["h3_index"]:

    boundary = h3.cell_to_boundary(cell)

    coordinates = [
        (longitude, latitude)
        for latitude, longitude in boundary
    ]

    polygon = Polygon(coordinates)

    hex_geometries.append(polygon)


# --------------------------------------------------
# CREATE GEOSPATIAL DATAFRAME
# --------------------------------------------------

hex_gdf = gpd.GeoDataFrame(
    hex_summary.copy(),
    geometry=hex_geometries,
    crs="EPSG:4326"
)


# --------------------------------------------------
# EXPORT GEOJSON
# --------------------------------------------------

geojson_file = (
    VISUALIZATION_DIR / "h3_mobility_hexagons.geojson"
)

hex_gdf.to_file(
    geojson_file,
    driver="GeoJSON"
)


# --------------------------------------------------
# ANALYSIS SUMMARY
# --------------------------------------------------

print("\n========== H3 ANALYSIS RESULTS ==========\n")

print("GPS observations analysed:", len(df))

print("Unique devices:", df["device_id"].nunique())

print("H3 resolution:", RESOLUTION)

print("Unique hexagons:", len(hex_summary))

print(
    "Average observations per hexagon:",
    round(hex_summary["total_observations"].mean(), 2)
)

print(
    "Maximum observations in one hexagon:",
    hex_summary["total_observations"].max()
)

print(
    "Maximum unique devices in one hexagon:",
    hex_summary["unique_devices"].max()
)

print(
    "Hourly aggregation records:",
    len(hourly_mobility)
)

print("\nTop 10 Mobility Hexagons:\n")

print(
    hex_summary[
        [
            "h3_index",
            "total_observations",
            "unique_devices"
        ]
    ].head(10).to_string(index=False)
)


# --------------------------------------------------
# EXPORT CONFIRMATION
# --------------------------------------------------

print("\n========== EXPORTED FILES ==========\n")

print("1.", summary_file)

print("2.", hourly_file)

print("3.", movement_file)

print("4.", geojson_file)

print("\nH3 MOBILITY ANALYSIS COMPLETED SUCCESSFULLY!")