import pandas as pd
import geopandas as gpd
import numpy as np
import folium

from shapely import wkt
from folium.features import GeoJsonTooltip


DATA_PATH = "data/processed/vijayawada_retail_clean.csv"
GRID_PATH = "data/processed/retail_grid_analysis.csv"

OUTPUT_PATH = "data/processed/retail_category_diversity.csv"
SUMMARY_PATH = "reports/retail_diversity_summary.csv"
MAP_PATH = "visualizations/vijayawada_retail_diversity.html"


def main():

    print("=" * 60)
    print("RETAIL CATEGORY DIVERSITY ANALYSIS")
    print("=" * 60)

    # --------------------------------------------------
    # 1. Load and prepare retail dataset
    # --------------------------------------------------

    retail = pd.read_csv(DATA_PATH)

    retail = retail.dropna(
        subset=["latitude", "longitude", "shop"]
    ).copy()

    retail["shop"] = (
        retail["shop"]
        .astype(str)
        .str.strip()
        .replace("", "Unknown")
    )

    print("\nTotal retail records:", len(retail))

    # --------------------------------------------------
    # 2. Load existing 500m grid
    # --------------------------------------------------

    grid = pd.read_csv(GRID_PATH)

    grid["geometry"] = grid["geometry"].apply(wkt.loads)

    grid = gpd.GeoDataFrame(
        grid,
        geometry="geometry",
        crs="EPSG:32644"
    )

    print("Total grid cells:", len(grid))

    # --------------------------------------------------
    # 3. Convert retail locations into spatial points
    # --------------------------------------------------

    points = gpd.GeoDataFrame(
        retail,
        geometry=gpd.points_from_xy(
            retail["longitude"],
            retail["latitude"]
        ),
        crs="EPSG:4326"
    )

    points = points.to_crs("EPSG:32644")

    # --------------------------------------------------
    # 4. Spatial join
    # Include boundary points using intersects
    # --------------------------------------------------

    joined = gpd.sjoin(
        points,
        grid[["grid_id", "geometry"]],
        how="inner",
        predicate="intersects"
    )

    # A boundary point may intersect multiple cells.
    # Assign it to the cell with the smallest grid_id.

    joined = (
        joined
        .sort_values("grid_id")
        .loc[lambda df: ~df.index.duplicated(keep="first")]
    )

    print(
        "Retail locations assigned to grid:",
        len(joined)
    )

    print(
        "Unassigned retail locations:",
        len(points) - len(joined)
    )

    # --------------------------------------------------
    # 5. Calculate category distribution
    # --------------------------------------------------

    category_groups = (
        joined.groupby(["grid_id", "shop"])
        .size()
        .reset_index(name="category_count")
    )

    results = []

    for grid_id, group in category_groups.groupby("grid_id"):

        total = group["category_count"].sum()

        counts = group["category_count"]

        proportions = counts / total

        # Shannon Diversity Index
        shannon_index = -np.sum(
            proportions * np.log(proportions)
        )

        # Number of unique retail categories
        richness = len(group)

        # Normalized Shannon Diversity Index
        if richness > 1:

            normalized_diversity = (
                shannon_index / np.log(richness)
            )

        else:

            normalized_diversity = 0

        # Dominant category
        dominant_index = counts.idxmax()

        dominant_category = group.loc[
            dominant_index, "shop"
        ]

        dominant_share = (
            counts.max() / total
        ) * 100

        results.append({

            "grid_id": grid_id,

            "retail_count": total,

            "category_richness": richness,

            "shannon_diversity": shannon_index,

            "normalized_diversity": normalized_diversity,

            "dominant_category": dominant_category,

            "dominant_category_share": dominant_share

        })

    diversity = pd.DataFrame(results)

    # --------------------------------------------------
    # 6. Merge diversity results with all grid cells
    # --------------------------------------------------

    analysis = grid.merge(
        diversity,
        on="grid_id",
        how="left",
        suffixes=("_original", "")
    )

    analysis["retail_count"] = (
        analysis["retail_count"].fillna(0).astype(int)
    )

    analysis["category_richness"] = (
        analysis["category_richness"].fillna(0).astype(int)
    )

    analysis["shannon_diversity"] = (
        analysis["shannon_diversity"].fillna(0)
    )

    analysis["normalized_diversity"] = (
        analysis["normalized_diversity"].fillna(0)
    )

    analysis["dominant_category"] = (
        analysis["dominant_category"].fillna("No Retail")
    )

    analysis["dominant_category_share"] = (
        analysis["dominant_category_share"].fillna(0)
    )

    # --------------------------------------------------
    # 7. Classify retail diversity levels
    # --------------------------------------------------

    occupied = analysis["retail_count"] > 0

    q33 = analysis.loc[
        occupied, "normalized_diversity"
    ].quantile(0.33)

    q67 = analysis.loc[
        occupied, "normalized_diversity"
    ].quantile(0.67)

    analysis["diversity_level"] = "No Retail"

    analysis.loc[
        occupied
        & (analysis["normalized_diversity"] <= q33),
        "diversity_level"
    ] = "Low Diversity"

    analysis.loc[
        occupied
        & (analysis["normalized_diversity"] > q33)
        & (analysis["normalized_diversity"] <= q67),
        "diversity_level"
    ] = "Medium Diversity"

    analysis.loc[
        occupied
        & (analysis["normalized_diversity"] > q67),
        "diversity_level"
    ] = "High Diversity"

    # --------------------------------------------------
    # 8. Save detailed diversity analysis
    # --------------------------------------------------

    analysis.drop(
        columns="geometry"
    ).to_csv(
        OUTPUT_PATH,
        index=False
    )

    # --------------------------------------------------
    # 9. Generate diversity summary report
    # --------------------------------------------------

    summary = analysis.groupby(
        "diversity_level"
    ).agg(

        grid_cells=("grid_id", "count"),

        total_retail=("retail_count", "sum"),

        average_categories=("category_richness", "mean"),

        average_shannon_index=("shannon_diversity", "mean"),

        average_normalized_diversity=(
            "normalized_diversity", "mean"
        )

    ).reset_index()

    summary.to_csv(
        SUMMARY_PATH,
        index=False
    )

    # --------------------------------------------------
    # 10. Create interactive diversity map
    # --------------------------------------------------

    map_center = [

        retail["latitude"].mean(),

        retail["longitude"].mean()

    ]

    retail_map = folium.Map(

        location=map_center,

        zoom_start=12,

        tiles="OpenStreetMap"

    )

    colors = {

        "High Diversity": "#238443",

        "Medium Diversity": "#74c476",

        "Low Diversity": "#fd8d3c",

        "No Retail": "#d9d9d9"

    }

    analysis["map_color"] = (
        analysis["diversity_level"].map(colors)
    )

    geojson = analysis.to_crs("EPSG:4326")

    folium.GeoJson(

        geojson,

        name="Retail Category Diversity",

        style_function=lambda feature: {

            "fillColor": feature["properties"]["map_color"],

            "color": "black",

            "weight": 0.5,

            "fillOpacity": 0.65

        },

        tooltip=GeoJsonTooltip(

            fields=[

                "grid_id",

                "retail_count",

                "category_richness",

                "shannon_diversity",

                "normalized_diversity",

                "dominant_category",

                "dominant_category_share",

                "diversity_level"

            ],

            aliases=[

                "Grid ID:",

                "Retail Count:",

                "Unique Categories:",

                "Shannon Index:",

                "Normalized Diversity:",

                "Dominant Category:",

                "Dominant Category Share (%):",

                "Diversity Level:"

            ]

        )

    ).add_to(retail_map)

    folium.LayerControl().add_to(retail_map)

    retail_map.save(MAP_PATH)

    # --------------------------------------------------
    # 11. Display final results
    # --------------------------------------------------

    print("\n" + "=" * 60)

    print("ANALYSIS COMPLETED SUCCESSFULLY")

    print("=" * 60)

    print("\nDiversity Classification:")

    print(
        analysis["diversity_level"].value_counts()
    )

    print("\nSummary Report:")

    print(
        summary.to_string(index=False)
    )

    print("\nGenerated Files:")

    print(OUTPUT_PATH)

    print(SUMMARY_PATH)

    print(MAP_PATH)

    print("\n" + "=" * 60)


if __name__ == "__main__":

    main()