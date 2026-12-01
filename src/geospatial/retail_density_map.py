import logging
from pathlib import Path

import pandas as pd
import folium

from folium.plugins import HeatMap, MarkerCluster


PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    PROJECT_ROOT / "data" / "processed"
    / "vijayawada_retail_clean.csv"
)

OUTPUT_DIR = PROJECT_ROOT / "visualizations"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_FILE = OUTPUT_DIR / "vijayawada_retail_density_map.html"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


def generate_retail_map():

    logging.info("Generating GeoPulse retail density map.")

    df = pd.read_csv(INPUT_FILE)

    df = df.dropna(
        subset=["latitude", "longitude"]
    )

    center_lat = df["latitude"].mean()
    center_lon = df["longitude"].mean()

    retail_map = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=13,
        tiles="CartoDB positron"
    )

    heat_layer = folium.FeatureGroup(
        name="Retail Density Heatmap"
    )

    heat_data = df[
        ["latitude", "longitude"]
    ].values.tolist()

    HeatMap(
        heat_data,
        radius=15,
        blur=20,
        min_opacity=0.4
    ).add_to(heat_layer)

    heat_layer.add_to(retail_map)

    marker_layer = folium.FeatureGroup(
        name="Individual Retail Locations"
    )

    cluster = MarkerCluster().add_to(marker_layer)

    for _, row in df.iterrows():

        shop_name = row.get("name")

        if pd.isna(shop_name) or not str(shop_name).strip():
            shop_name = "Unnamed retail location"

        shop_category = row["shop"]

        popup_text = (
            f"<b>Shop:</b> {shop_name}<br>"
            f"<b>Category:</b> {shop_category}<br>"
            f"<b>Latitude:</b> {row['latitude']}<br>"
            f"<b>Longitude:</b> {row['longitude']}"
        )

        folium.Marker(
            location=[
                row["latitude"],
                row["longitude"]
            ],
            popup=folium.Popup(
                popup_text,
                max_width=300
            ),
            tooltip=str(shop_category)
        ).add_to(cluster)

    marker_layer.add_to(retail_map)

    folium.LayerControl().add_to(retail_map)

    retail_map.save(OUTPUT_FILE)

    logging.info("Retail locations mapped: %s", len(df))
    logging.info("Interactive map generated successfully.")
    logging.info("Output: %s", OUTPUT_FILE)


if __name__ == "__main__":
    generate_retail_map()