import logging
from pathlib import Path

import osmnx as ox


PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = PROJECT_ROOT / "data" / "raw"

PLACE = "Vijayawada, Andhra Pradesh, India"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

ox.settings.http_user_agent = (
    "GeoPulse-Retail-Analytics/1.0 "
    "(github.com/AP24110011714/GeoPulse-HyperLocal-Retail-Analytics)"
)

ox.settings.http_referer = (
    "https://github.com/AP24110011714/GeoPulse-HyperLocal-Retail-Analytics"
)

ox.settings.requests_timeout = 180
ox.settings.overpass_rate_limit = True
ox.settings.use_cache = True

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


def collect_retail_data():

    logging.info("Starting GeoPulse retail data collection.")
    logging.info("Study area: %s", PLACE)

    try:
        tags = {"shop": True}

        retail_gdf = ox.features_from_place(
            PLACE,
            tags=tags
        )

        if retail_gdf.empty:
            logging.warning("No retail locations found.")
            return

        logging.info("Retrieved %s retail records.", len(retail_gdf))

        retail_gdf = retail_gdf.reset_index()

        retail_gdf = retail_gdf[
            retail_gdf.geometry.notna()
        ].copy()

        projected = retail_gdf.to_crs(
            retail_gdf.estimate_utm_crs()
        )

        points = projected.geometry.representative_point()

        points = points.to_crs("EPSG:4326")

        retail_gdf["latitude"] = points.y
        retail_gdf["longitude"] = points.x

        csv_path = OUTPUT_DIR / "vijayawada_retail.csv"
        geojson_path = OUTPUT_DIR / "vijayawada_retail.geojson"

        retail_gdf.drop(columns="geometry").to_csv(
            csv_path,
            index=False
        )

        retail_gdf.to_file(
            geojson_path,
            driver="GeoJSON"
        )

        logging.info("Data collection completed successfully.")
        logging.info("Total records: %s", len(retail_gdf))
        logging.info("CSV: %s", csv_path)
        logging.info("GeoJSON: %s", geojson_path)

    except Exception:
        logging.exception("Data collection failed.")
        raise


if __name__ == "__main__":
    collect_retail_data()