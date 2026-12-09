import json
from pathlib import Path

import pandas as pd
import folium
from shapely import wkt
from shapely.geometry import mapping, shape


BASE_DIR = Path(__file__).resolve().parents[2]

ACCESSIBILITY_FILE = BASE_DIR / "data/processed/retail_grid_analysis.csv"
DIVERSITY_FILE = BASE_DIR / "data/processed/retail_category_diversity.csv"

OUTPUT_FILE = BASE_DIR / "data/processed/retail_opportunity_scores.csv"
SUMMARY_FILE = BASE_DIR / "reports/retail_opportunity_summary.csv"
MAP_FILE = BASE_DIR / "visualizations/vijayawada_retail_opportunity.html"


def load_geometry(value):
    """Convert stored geometry into a Shapely geometry."""
    if not isinstance(value, str):
        return value

    try:
        return wkt.loads(value)
    except Exception:
        return shape(json.loads(value))


def calculate_opportunity_scores():
    print("\n========== GEOPULSE MARKET OPPORTUNITY ANALYSIS ==========\n")

    # Load datasets
    accessibility = pd.read_csv(ACCESSIBILITY_FILE)
    diversity = pd.read_csv(DIVERSITY_FILE)

    print("Accessibility records:", len(accessibility))
    print("Diversity records:", len(diversity))

    # Select required columns
    accessibility = accessibility[
        [
            "grid_id",
            "geometry",
            "retail_count",
            "nearest_retail_m",
            "retail_density_per_sq_km",
        ]
    ]

    diversity = diversity[
        [
            "grid_id",
            "category_richness",
            "normalized_diversity",
        ]
    ]

    # Merge using grid ID
    data = accessibility.merge(
        diversity,
        on="grid_id",
        how="inner",
        validate="one_to_one",
    )

    if len(data) != len(accessibility):
        raise ValueError("Some grid cells could not be matched.")

    print("Successfully matched grid cells:", len(data))

    # Calculate percentile-based component scores
    # Lower retail density means higher opportunity
    data["density_opportunity_score"] = (
        1 - data["retail_density_per_sq_km"].rank(pct=True)
    ) * 100

    # Greater distance to nearest retail means higher opportunity
    data["accessibility_opportunity_score"] = (
        data["nearest_retail_m"].rank(pct=True)
    ) * 100

    # Lower category diversity means higher potential opportunity
    data["diversity_opportunity_score"] = (
        1 - data["normalized_diversity"].rank(pct=True)
    ) * 100

    # Calculate weighted final score
    data["opportunity_score"] = (
        data["density_opportunity_score"] * 0.40
        + data["accessibility_opportunity_score"] * 0.35
        + data["diversity_opportunity_score"] * 0.25
    )

    data["opportunity_score"] = data["opportunity_score"].round(2)

    # Assign opportunity categories
    def classify_opportunity(score):
        if score >= 70:
            return "High Opportunity"
        elif score >= 40:
            return "Moderate Opportunity"
        return "Low Opportunity"

    data["opportunity_level"] = data["opportunity_score"].apply(
        classify_opportunity
    )

    # Sort highest opportunity first
    data = data.sort_values(
        "opportunity_score",
        ascending=False,
    ).reset_index(drop=True)

    # Save scored dataset without geometry
    output_columns = [
        "grid_id",
        "retail_count",
        "nearest_retail_m",
        "retail_density_per_sq_km",
        "category_richness",
        "normalized_diversity",
        "density_opportunity_score",
        "accessibility_opportunity_score",
        "diversity_opportunity_score",
        "opportunity_score",
        "opportunity_level",
    ]

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_FILE.parent.mkdir(parents=True, exist_ok=True)
    MAP_FILE.parent.mkdir(parents=True, exist_ok=True)

    data[output_columns].to_csv(OUTPUT_FILE, index=False)

    # Generate summary report
    summary = (
        data.groupby("opportunity_level")
        .agg(
            grid_cells=("grid_id", "count"),
            average_score=("opportunity_score", "mean"),
            average_retail_count=("retail_count", "mean"),
            average_nearest_distance_m=("nearest_retail_m", "mean"),
            average_retail_density=("retail_density_per_sq_km", "mean"),
            average_category_richness=("category_richness", "mean"),
        )
        .reset_index()
    )

    summary["average_score"] = summary["average_score"].round(2)
    summary.to_csv(SUMMARY_FILE, index=False)

    # Prepare geometries for the interactive map
    data["geometry_object"] = data["geometry"].apply(load_geometry)

    features = []

    for _, row in data.iterrows():
        features.append(
            {
                "type": "Feature",
                "geometry": mapping(row["geometry_object"]),
                "properties": {
                    "grid_id": int(row["grid_id"]),
                    "opportunity_score": float(row["opportunity_score"]),
                    "opportunity_level": row["opportunity_level"],
                    "retail_count": int(row["retail_count"]),
                    "nearest_retail_m": round(
                        float(row["nearest_retail_m"]), 2
                    ),
                    "category_richness": int(row["category_richness"]),
                },
            }
        )

    feature_collection = {
        "type": "FeatureCollection",
        "features": features,
    }

    # Create interactive map
    map_center = [16.507828, 80.650761]

    opportunity_map = folium.Map(
        location=map_center,
        zoom_start=12,
        tiles="OpenStreetMap",
    )

    colors = {
        "High Opportunity": "#d73027",
        "Moderate Opportunity": "#fee08b",
        "Low Opportunity": "#1a9850",
    }

    def style_function(feature):
        level = feature["properties"]["opportunity_level"]

        return {
            "fillColor": colors[level],
            "color": "#333333",
            "weight": 0.5,
            "fillOpacity": 0.65,
        }

    folium.GeoJson(
        feature_collection,
        name="Retail Market Opportunity",
        style_function=style_function,
        tooltip=folium.GeoJsonTooltip(
            fields=[
                "grid_id",
                "opportunity_score",
                "opportunity_level",
                "retail_count",
                "nearest_retail_m",
                "category_richness",
            ],
            aliases=[
                "Grid ID:",
                "Opportunity Score:",
                "Opportunity Level:",
                "Retail Count:",
                "Nearest Retail (m):",
                "Category Richness:",
            ],
            localize=True,
        ),
    ).add_to(opportunity_map)

    # Add map legend
    legend_html = """
    <div style="
        position: fixed;
        bottom: 30px;
        left: 30px;
        width: 190px;
        background-color: white;
        border: 2px solid grey;
        z-index: 9999;
        padding: 12px;
        font-size: 14px;
        ">
        <b>Market Opportunity</b><br><br>
        <span style="color:#d73027;">&#9632;</span>
        High Opportunity (70-100)<br>
        <span style="color:#fee08b;">&#9632;</span>
        Moderate Opportunity (40-69.99)<br>
        <span style="color:#1a9850;">&#9632;</span>
        Low Opportunity (0-39.99)
    </div>
    """

    opportunity_map.get_root().html.add_child(
        folium.Element(legend_html)
    )

    folium.LayerControl().add_to(opportunity_map)

    opportunity_map.save(str(MAP_FILE))

    # Display results
    print("\n========== OPPORTUNITY RESULTS ==========")

    print("Total grid cells analysed:", len(data))

    print("\nOpportunity level distribution:")
    print(data["opportunity_level"].value_counts())

    print("\nTop 10 potential market-gap locations:")
    print(
        data[
            [
                "grid_id",
                "retail_count",
                "nearest_retail_m",
                "opportunity_score",
                "opportunity_level",
            ]
        ].head(10).to_string(index=False)
    )

    print("\nAverage opportunity score:", round(data["opportunity_score"].mean(), 2))

    print("\nGenerated files:")
    print(OUTPUT_FILE)
    print(SUMMARY_FILE)
    print(MAP_FILE)

    print("\nMarket opportunity analysis completed successfully!")


if __name__ == "__main__":
    calculate_opportunity_scores()