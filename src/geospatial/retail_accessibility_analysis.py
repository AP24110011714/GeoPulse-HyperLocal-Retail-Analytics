import os
import warnings

import pandas as pd
import geopandas as gpd
import folium

from shapely.geometry import box
from folium.plugins import HeatMap

warnings.filterwarnings("ignore", category=UserWarning)

# --------------------------------------------------
# PROJECT CONFIGURATION
# --------------------------------------------------

ROOT_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../..")
)

INPUT_FILE = os.path.join(
    ROOT_DIR,
    "data/processed/vijayawada_retail_clean.csv"
)

GRID_OUTPUT = os.path.join(
    ROOT_DIR,
    "data/processed/retail_grid_analysis.csv"
)

SUMMARY_OUTPUT = os.path.join(
    ROOT_DIR,
    "reports/retail_accessibility_summary.csv"
)

MAP_OUTPUT = os.path.join(
    ROOT_DIR,
    "visualizations/vijayawada_retail_accessibility.html"
)

GRID_SIZE = 500

# UTM Zone 44N: suitable projected CRS for Vijayawada
PROJECTED_CRS = "EPSG:32644"

# --------------------------------------------------
# LOAD AND VALIDATE DATA
# --------------------------------------------------

print("\n========== GEOPULSE ACCESSIBILITY ANALYSIS ==========\n")

df = pd.read_csv(INPUT_FILE)

required_columns = ["shop", "latitude", "longitude"]

for column in required_columns:
    if column not in df.columns:
        raise ValueError(f"Missing required column: {column}")

df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")

df = df.dropna(
    subset=["latitude", "longitude"]
).copy()

df = df[
    df["latitude"].between(-90, 90)
    & df["longitude"].between(-180, 180)
].copy()

if df.empty:
    raise ValueError("No valid geographic records found.")

print(f"Total valid retail locations: {len(df)}")

# --------------------------------------------------
# CONVERT TO GEOGRAPHIC DATAFRAME
# --------------------------------------------------

points = gpd.GeoDataFrame(
    df,
    geometry=gpd.points_from_xy(
        df["longitude"],
        df["latitude"]
    ),
    crs="EPSG:4326"
)

# Convert geographic coordinates into metres
points_projected = points.to_crs(PROJECTED_CRS)

# --------------------------------------------------
# GENERATE 500-METRE GRID
# --------------------------------------------------

print("\nGenerating geographic grid...")

min_x, min_y, max_x, max_y = (
    points_projected.total_bounds
)

grid_cells = []

grid_id = 0

x = min_x

while x < max_x:
    y = min_y

    while y < max_y:

        cell = box(
            x,
            y,
            x + GRID_SIZE,
            y + GRID_SIZE
        )

        grid_cells.append({
            "grid_id": grid_id,
            "geometry": cell
        })

        grid_id += 1
        y += GRID_SIZE

    x += GRID_SIZE

grid = gpd.GeoDataFrame(
    grid_cells,
    crs=PROJECTED_CRS
)

print(f"Total geographic grid cells: {len(grid)}")

# --------------------------------------------------
# COUNT RETAIL LOCATIONS IN EACH GRID CELL
# --------------------------------------------------

print("\nCalculating retail concentration...")

joined = gpd.sjoin(
    points_projected,
    grid[["grid_id", "geometry"]],
    how="left",
    predicate="within"
)

counts = (
    joined.groupby("grid_id")
    .size()
    .reset_index(name="retail_count")
)

grid = grid.merge(
    counts,
    on="grid_id",
    how="left"
)

grid["retail_count"] = (
    grid["retail_count"]
    .fillna(0)
    .astype(int)
)

# --------------------------------------------------
# CALCULATE NEAREST RETAIL DISTANCE
# --------------------------------------------------

print("Calculating nearest retail distances...")

grid_centroids = grid.copy()

grid_centroids["geometry"] = (
    grid_centroids.geometry.centroid
)

centroid_join = gpd.sjoin_nearest(
    grid_centroids[
        ["grid_id", "geometry"]
    ],
    points_projected[
        ["geometry"]
    ],
    how="left",
    distance_col="nearest_retail_m"
)

distances = (
    centroid_join.groupby("grid_id")[
        "nearest_retail_m"
    ]
    .min()
    .reset_index()
)

grid = grid.merge(
    distances,
    on="grid_id",
    how="left"
)

# --------------------------------------------------
# CLASSIFY RETAIL COVERAGE
# --------------------------------------------------

grid["coverage_category"] = "Moderate Retail Coverage"

grid.loc[
    grid["retail_count"] == 0,
    "coverage_category"
] = "No Retail Locations"

positive_counts = grid.loc[
    grid["retail_count"] > 0,
    "retail_count"
]

if not positive_counts.empty:

    low_threshold = positive_counts.quantile(0.25)

    grid.loc[
        (grid["retail_count"] > 0)
        & (grid["retail_count"] <= low_threshold),
        "coverage_category"
    ] = "Low Retail Concentration"

    high_threshold = positive_counts.quantile(0.75)

    grid.loc[
        grid["retail_count"] >= high_threshold,
        "coverage_category"
    ] = "High Retail Concentration"

# --------------------------------------------------
# CALCULATE GRID AREA AND DENSITY
# --------------------------------------------------

grid["area_sq_km"] = (
    grid.geometry.area / 1_000_000
)

grid["retail_density_per_sq_km"] = (
    grid["retail_count"] / grid["area_sq_km"]
)

# --------------------------------------------------
# SAVE GRID DATA
# --------------------------------------------------

os.makedirs(
    os.path.dirname(GRID_OUTPUT),
    exist_ok=True
)

os.makedirs(
    os.path.dirname(SUMMARY_OUTPUT),
    exist_ok=True
)

os.makedirs(
    os.path.dirname(MAP_OUTPUT),
    exist_ok=True
)

grid.to_csv(
    GRID_OUTPUT,
    index=False
)

# --------------------------------------------------
# GENERATE ACCESSIBILITY SUMMARY
# --------------------------------------------------

summary = (
    grid.groupby("coverage_category")
    .agg(
        grid_cells=("grid_id", "count"),
        total_retail_locations=("retail_count", "sum"),
        average_retail_count=("retail_count", "mean"),
        average_nearest_distance_m=("nearest_retail_m", "mean")
    )
    .reset_index()
)

summary.to_csv(
    SUMMARY_OUTPUT,
    index=False
)

# --------------------------------------------------
# CREATE INTERACTIVE MAP
# --------------------------------------------------

print("\nGenerating interactive accessibility map...")

grid_map = grid.to_crs("EPSG:4326")

center_lat = df["latitude"].mean()
center_lon = df["longitude"].mean()

retail_map = folium.Map(
    location=[center_lat, center_lon],
    zoom_start=13,
    tiles="OpenStreetMap"
)

color_map = {
    "No Retail Locations": "#d73027",
    "Low Retail Concentration": "#fc8d59",
    "Moderate Retail Coverage": "#fee08b",
    "High Retail Concentration": "#1a9850"
}

def style_grid(feature):

    category = feature["properties"][
        "coverage_category"
    ]

    return {
        "fillColor": color_map.get(
            category,
            "#808080"
        ),
        "color": "#444444",
        "weight": 0.5,
        "fillOpacity": 0.55
    }


folium.GeoJson(
    grid_map,
    name="Retail Coverage Grid",
    style_function=style_grid,
    tooltip=folium.GeoJsonTooltip(
        fields=[
            "grid_id",
            "retail_count",
            "nearest_retail_m",
            "coverage_category"
        ],
        aliases=[
            "Grid ID:",
            "Retail Locations:",
            "Nearest Retail Distance (m):",
            "Coverage:"
        ],
        localize=True
    )
).add_to(retail_map)

# --------------------------------------------------
# ADD RETAIL LOCATION HEATMAP
# --------------------------------------------------

HeatMap(
    df[["latitude", "longitude"]].values.tolist(),
    name="Retail Location Heatmap",
    radius=12,
    blur=18
).add_to(retail_map)

folium.LayerControl().add_to(retail_map)

# --------------------------------------------------
# SAVE MAP
# --------------------------------------------------

retail_map.save(MAP_OUTPUT)

# --------------------------------------------------
# PRINT FINAL RESULTS
# --------------------------------------------------

print("\n========== ACCESSIBILITY RESULTS ==========")

print(f"Retail locations analysed: {len(df)}")

print(f"Grid cells generated: {len(grid)}")

print(
    "Cells without retail:",
    (grid["retail_count"] == 0).sum()
)

print(
    "Low concentration cells:",
    (grid["coverage_category"] == "Low Retail Concentration").sum()
)

print(
    "High concentration cells:",
    (grid["coverage_category"] == "High Retail Concentration").sum()
)

print(
    "Average nearest retail distance:",
    round(grid["nearest_retail_m"].mean(), 2),
    "metres"
)

print("\n========== OUTPUT FILES ==========")

print(GRID_OUTPUT)
print(SUMMARY_OUTPUT)
print(MAP_OUTPUT)

print("\nRETAIL ACCESSIBILITY ANALYSIS COMPLETED SUCCESSFULLY!")