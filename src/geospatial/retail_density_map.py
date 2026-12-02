import logging
import html
from pathlib import Path

import folium
import pandas as pd
from folium.plugins import HeatMap, MarkerCluster


# --------------------------------------------------
# PROJECT PATHS
# --------------------------------------------------

ROOT_DIR = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    ROOT_DIR
    / "data"
    / "processed"
    / "vijayawada_retail_clean.csv"
)

OUTPUT_FILE = (
    ROOT_DIR
    / "visualizations"
    / "vijayawada_retail_density_map.html"
)


# --------------------------------------------------
# LOGGING CONFIGURATION
# --------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


# --------------------------------------------------
# RETAIL DENSITY MAP GENERATION
# --------------------------------------------------

def create_retail_density_map():

    logger.info("Starting GeoPulse retail density map generation.")

    # Check dataset availability
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Retail dataset not found: {INPUT_FILE}"
        )

    # Load cleaned dataset
    df = pd.read_csv(INPUT_FILE)

    logger.info("Loaded %s retail records.", len(df))

    # Check required columns
    required_columns = [
        "shop",
        "latitude",
        "longitude"
    ]

    missing_columns = [
        column for column in required_columns
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    # Convert geographical coordinates into numeric values
    df["latitude"] = pd.to_numeric(
        df["latitude"],
        errors="coerce"
    )

    df["longitude"] = pd.to_numeric(
        df["longitude"],
        errors="coerce"
    )

    # Remove records with missing coordinates
    df = df.dropna(
        subset=["latitude", "longitude"]
    )

    # Validate geographical coordinate ranges
    df = df[
        df["latitude"].between(-90, 90)
        & df["longitude"].between(-180, 180)
    ].copy()

    if df.empty:
        raise ValueError(
            "No valid retail coordinates available."
        )

    logger.info(
        "Valid retail locations available: %s",
        len(df)
    )

    # --------------------------------------------------
    # CREATE BASE MAP
    # --------------------------------------------------

    center_lat = df["latitude"].mean()
    center_lon = df["longitude"].mean()

    retail_map = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=13,
        tiles="OpenStreetMap",
        control_scale=True
    )

    # --------------------------------------------------
    # ADD RETAIL DENSITY HEATMAP
    # --------------------------------------------------

    heatmap_layer = folium.FeatureGroup(
        name="Retail Density Heatmap"
    )

    heat_data = df[
        ["latitude", "longitude"]
    ].values.tolist()

    HeatMap(
        heat_data,
        radius=18,
        blur=22,
        min_opacity=0.3,
        name="Retail Density"
    ).add_to(heatmap_layer)

    heatmap_layer.add_to(retail_map)

    # --------------------------------------------------
    # ADD INDIVIDUAL RETAIL LOCATIONS
    # --------------------------------------------------

    marker_cluster = MarkerCluster(
        name="Retail Business Locations"
    ).add_to(retail_map)

    for _, row in df.iterrows():

        business_name = html.escape(
            str(row.get("name", "Name not available"))
        )

        category = html.escape(
            str(row["shop"])
        )

        latitude = row["latitude"]
        longitude = row["longitude"]

        popup_content = f"""
        <div style="width:220px">
            <h4>Retail Business Information</h4>
            <b>Business:</b> {business_name}<br>
            <b>Category:</b> {category}<br>
            <b>Latitude:</b> {latitude:.6f}<br>
            <b>Longitude:</b> {longitude:.6f}
        </div>
        """

        folium.Marker(
            location=[latitude, longitude],
            popup=folium.Popup(
                popup_content,
                max_width=300
            ),
            tooltip=f"Retail Category: {category}"
        ).add_to(marker_cluster)

    # --------------------------------------------------
    # MAP CONTROLS
    # --------------------------------------------------

    folium.LayerControl(
        collapsed=False
    ).add_to(retail_map)

    # --------------------------------------------------
    # SAVE MAP
    # --------------------------------------------------

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    retail_map.save(str(OUTPUT_FILE))

    logger.info("----------------------------------")
    logger.info("RETAIL MAP GENERATION SUCCESSFUL")
    logger.info("----------------------------------")
    logger.info(
        "Total retail locations mapped: %s",
        len(df)
    )
    logger.info(
        "Map center: %.6f, %.6f",
        center_lat,
        center_lon
    )
    logger.info(
        "Output file: %s",
        OUTPUT_FILE
    )


# --------------------------------------------------
# MAIN EXECUTION
# --------------------------------------------------

if __name__ == "__main__":

    try:
        create_retail_density_map()

    except Exception:
        logger.exception(
            "Retail density map generation failed."
        )
        raise