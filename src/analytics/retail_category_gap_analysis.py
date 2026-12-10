import json
from pathlib import Path

import pandas as pd
import geopandas as gpd
import folium

from shapely import wkt
from shapely.geometry import shape


BASE_DIR = Path(__file__).resolve().parents[2]

RETAIL_FILE = BASE_DIR / "data/processed/vijayawada_retail_clean.csv"
GRID_FILE = BASE_DIR / "data/processed/retail_grid_analysis.csv"

OUTPUT_FILE = BASE_DIR / "data/processed/retail_category_gap_analysis.csv"
SUMMARY_FILE = BASE_DIR / "reports/retail_category_gap_summary.csv"
MAP_FILE = BASE_DIR / "visualizations/vijayawada_category_gaps.html"

# Vijayawada projected coordinate system
PROJECTED_CRS = "EPSG:32644"

# Maximum acceptable nearest-grid assignment distance
MAX_ASSIGNMENT_DISTANCE_M = 100


def load_geometry(value):

    if not isinstance(value, str):
        return value

    try:
        return wkt.loads(value)
    except Exception:
        return shape(json.loads(value))


def run_category_gap_analysis():

    print("\n========== RETAIL CATEGORY GAP ANALYSIS ==========\n")

    # --------------------------------------------------
    # 1. LOAD DATASETS
    # --------------------------------------------------

    retail = pd.read_csv(RETAIL_FILE)
    grids = pd.read_csv(GRID_FILE)

    print("Retail establishments:", len(retail))
    print("Geographical grid cells:", len(grids))

    required_retail = ["latitude", "longitude", "shop"]
    required_grid = ["grid_id", "geometry"]

    for column in required_retail:

        if column not in retail.columns:
            raise ValueError(f"Missing retail column: {column}")

    for column in required_grid:

        if column not in grids.columns:
            raise ValueError(f"Missing grid column: {column}")

    # --------------------------------------------------
    # 2. PREPARE RETAIL DATA
    # --------------------------------------------------

    retail = retail.dropna(
        subset=["latitude", "longitude", "shop"]
    ).copy()

    retail["shop"] = (
        retail["shop"]
        .astype(str)
        .str.strip()
        .str.lower()
    )

    retail = retail[
        (retail["shop"] != "")
        & (retail["shop"] != "nan")
    ].copy()

    retail["latitude"] = pd.to_numeric(
        retail["latitude"],
        errors="coerce",
    )

    retail["longitude"] = pd.to_numeric(
        retail["longitude"],
        errors="coerce",
    )

    retail = retail.dropna(
        subset=["latitude", "longitude"]
    ).copy()

    # Unique identifier for each retail record
    retail = retail.reset_index(drop=True)

    retail["_retail_row_id"] = range(len(retail))

    # --------------------------------------------------
    # 3. PREPARE GRID GEOMETRIES
    # --------------------------------------------------

    grids["geometry"] = grids["geometry"].apply(load_geometry)

    grid_gdf = gpd.GeoDataFrame(
        grids[["grid_id", "geometry"]].rename(
            columns={"grid_id": "assigned_grid_id"}
        ),
        geometry="geometry",
        crs=PROJECTED_CRS,
    )

    if grid_gdf.geometry.is_empty.any():
        raise ValueError("Empty grid geometries detected.")

    if (~grid_gdf.geometry.is_valid).any():
        raise ValueError("Invalid grid geometries detected.")

    # --------------------------------------------------
    # 4. CREATE RETAIL POINTS
    # --------------------------------------------------

    retail_gdf = gpd.GeoDataFrame(
        retail,
        geometry=gpd.points_from_xy(
            retail["longitude"],
            retail["latitude"],
        ),
        crs="EPSG:4326",
    )

    # Convert retail coordinates to the same CRS as grids
    retail_gdf = retail_gdf.to_crs(PROJECTED_CRS)

    print("\nCoordinate Reference System:", PROJECTED_CRS)

    print("Retail points CRS:", retail_gdf.crs)
    print("Grid polygons CRS:", grid_gdf.crs)

    # --------------------------------------------------
    # 5. SPATIAL GRID ASSIGNMENT
    # --------------------------------------------------

    print("\nAssigning retail establishments to geographical grids...")

    joined = gpd.sjoin(
        retail_gdf,
        grid_gdf,
        how="left",
        predicate="within",
    )

    # Keep one assignment per source record
    joined = (
        joined.sort_values("_retail_row_id")
        .drop_duplicates(
            subset="_retail_row_id",
            keep="first",
        )
    )

    # Identify points not located inside any polygon
    unmatched_ids = joined.loc[
        joined["assigned_grid_id"].isna(),
        "_retail_row_id",
    ]

    if len(unmatched_ids) > 0:

        print(
            "Resolving boundary/unmatched records:",
            len(unmatched_ids),
        )

        unmatched_gdf = retail_gdf[
            retail_gdf["_retail_row_id"].isin(unmatched_ids)
        ]

        # Both datasets already use EPSG:32644
        nearest = gpd.sjoin_nearest(
            unmatched_gdf,
            grid_gdf,
            how="left",
            distance_col="assignment_distance_m",
        )

        # Resolve possible equal-distance matches
        nearest = (
            nearest.sort_values(
                ["_retail_row_id", "assignment_distance_m"]
            )
            .drop_duplicates(
                subset="_retail_row_id",
                keep="first",
            )
        )

        # Check assignment distances
        maximum_distance = nearest[
            "assignment_distance_m"
        ].max()

        print(
            "Maximum nearest-grid assignment distance:",
            round(maximum_distance, 3),
            "metres",
        )

        if maximum_distance > MAX_ASSIGNMENT_DISTANCE_M:

            raise ValueError(
                "Some retail points are too far from the available "
                "grid polygons. Check the study area and grid coverage."
            )

        # Create retail record -> grid ID lookup
        assignment_lookup = nearest.set_index(
            "_retail_row_id"
        )["assigned_grid_id"]

        # Assign unmatched records
        joined["assigned_grid_id"] = (
            joined["assigned_grid_id"].fillna(
                joined["_retail_row_id"].map(assignment_lookup)
            )
        )

    # Remove records without an assignment
    joined = joined.dropna(
        subset=["assigned_grid_id"]
    )

    joined = joined.drop_duplicates(
        subset="_retail_row_id",
        keep="first",
    )

    print(
        "Successfully assigned establishments:",
        len(joined),
    )

    print(
        "Unassigned establishments:",
        len(retail) - len(joined),
    )

    # Validate assignments
    if len(joined) != len(retail):

        raise ValueError(
            "Not all retail establishments were assigned to grids."
        )

    # --------------------------------------------------
    # 6. CATEGORY COUNTS PER GRID
    # --------------------------------------------------

    print("\nCalculating category counts for each grid...")

    category_counts = (
        joined.groupby(
            ["assigned_grid_id", "shop"]
        )
        .size()
        .reset_index(name="category_count")
        .rename(
            columns={"assigned_grid_id": "grid_id"}
        )
    )

    categories = sorted(
        retail["shop"].unique()
    )

    # Generate all possible grid-category combinations
    complete_index = pd.MultiIndex.from_product(
        [
            grids["grid_id"].unique(),
            categories,
        ],
        names=["grid_id", "shop"],
    )

    complete_data = (
        category_counts
        .set_index(["grid_id", "shop"])
        .reindex(
            complete_index,
            fill_value=0,
        )
        .reset_index()
    )

    # --------------------------------------------------
    # 7. TOTAL RETAIL ESTABLISHMENTS PER GRID
    # --------------------------------------------------

    grid_totals = (
        joined.groupby("assigned_grid_id")
        .size()
        .rename("total_retail_count")
        .reset_index()
        .rename(
            columns={"assigned_grid_id": "grid_id"}
        )
    )

    complete_data = complete_data.merge(
        grid_totals,
        on="grid_id",
        how="left",
    )

    complete_data["total_retail_count"] = (
        complete_data["total_retail_count"].fillna(0)
    )

    # --------------------------------------------------
    # 8. CITYWIDE CATEGORY DISTRIBUTION
    # --------------------------------------------------

    citywide_counts = (
        joined["shop"]
        .value_counts()
        .rename_axis("shop")
        .reset_index(name="citywide_category_count")
    )

    citywide_counts["citywide_category_share"] = (
        citywide_counts["citywide_category_count"]
        / len(joined)
    )

    complete_data = complete_data.merge(
        citywide_counts,
        on="shop",
        how="left",
    )

    # --------------------------------------------------
    # 9. LOCAL CATEGORY DISTRIBUTION
    # --------------------------------------------------

    complete_data["local_category_share"] = 0.0

    valid = complete_data["total_retail_count"] > 0

    complete_data.loc[valid, "local_category_share"] = (
        complete_data.loc[valid, "category_count"]
        / complete_data.loc[valid, "total_retail_count"]
    )

    # --------------------------------------------------
    # 10. EXPECTED CATEGORY COUNTS
    # --------------------------------------------------

    complete_data["expected_category_count"] = (
        complete_data["total_retail_count"]
        * complete_data["citywide_category_share"]
    )

    # --------------------------------------------------
    # 11. CATEGORY GAP SCORE
    # --------------------------------------------------

    complete_data["category_gap_score"] = 0.0

    complete_data.loc[valid, "category_gap_score"] = (
        (
            complete_data.loc[valid, "expected_category_count"]
            - complete_data.loc[valid, "category_count"]
        )
        / complete_data.loc[
            valid,
            "expected_category_count",
        ].replace(0, 1)
    ).clip(0, 1) * 100

    # --------------------------------------------------
    # 12. CATEGORY STATUS
    # --------------------------------------------------

    complete_data["category_status"] = "Category Present"

    complete_data.loc[
        complete_data["total_retail_count"] == 0,
        "category_status",
    ] = "No Retail Establishments"

    complete_data.loc[
        (complete_data["total_retail_count"] > 0)
        & (complete_data["category_count"] == 0),
        "category_status",
    ] = "Category Absent"

    complete_data.loc[
        (complete_data["category_count"] > 0)
        & (complete_data["category_gap_score"] >= 50),
        "category_status",
    ] = "Underrepresented"

    # --------------------------------------------------
    # 13. SAVE DETAILED ANALYSIS
    # --------------------------------------------------

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    SUMMARY_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    MAP_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    complete_data.to_csv(
        OUTPUT_FILE,
        index=False,
    )

    # --------------------------------------------------
    # 14. CATEGORY SUMMARY
    # --------------------------------------------------

    summary = (
        complete_data.groupby("shop")
        .agg(
            total_establishments=(
                "category_count",
                "sum",
            ),
            grids_with_category=(
                "category_count",
                lambda x: (x > 0).sum(),
            ),
            grids_without_category=(
                "category_count",
                lambda x: (x == 0).sum(),
            ),
            average_gap_score=(
                "category_gap_score",
                "mean",
            ),
            underrepresented_grids=(
                "category_status",
                lambda x: (x == "Underrepresented").sum(),
            ),
        )
        .reset_index()
    )

    summary = summary.sort_values(
        ["average_gap_score", "total_establishments"],
        ascending=[False, False],
    )

    summary.to_csv(
        SUMMARY_FILE,
        index=False,
    )

    # --------------------------------------------------
    # 15. SELECT CATEGORY FOR INTERACTIVE MAP
    # --------------------------------------------------

    # Exclude generic OSM value "yes" and very rare categories
    map_candidates = summary[
        (summary["shop"] != "yes")
        & (summary["total_establishments"] >= 10)
    ]

    if map_candidates.empty:

        raise ValueError(
            "No suitable retail category available for mapping."
        )

    top_category = map_candidates.iloc[0]["shop"]

    map_data = complete_data[
        complete_data["shop"] == top_category
    ]

    # Convert grid polygons back to geographic coordinates
    grid_map = grid_gdf.rename(
        columns={"assigned_grid_id": "grid_id"}
    ).copy()

    grid_map = grid_map.to_crs("EPSG:4326")

    grid_map = grid_map.merge(
        map_data[
            [
                "grid_id",
                "category_count",
                "category_gap_score",
                "category_status",
            ]
        ],
        on="grid_id",
        how="left",
    )

    geojson = json.loads(
        grid_map.to_json()
    )

    # --------------------------------------------------
    # 16. GENERATE INTERACTIVE FOLIUM MAP
    # --------------------------------------------------

    category_map = folium.Map(
        location=[16.507828, 80.650761],
        zoom_start=12,
        tiles="OpenStreetMap",
    )

    def style_function(feature):

        properties = feature["properties"]

        score = properties["category_gap_score"]

        status = properties["category_status"]

        if status == "No Retail Establishments":
            color = "#bdbdbd"

        elif score >= 50:
            color = "#d73027"

        elif score > 0:
            color = "#fee08b"

        else:
            color = "#1a9850"

        return {
            "fillColor": color,
            "color": "#333333",
            "weight": 0.6,
            "fillOpacity": 0.65,
        }

    folium.GeoJson(
        geojson,
        style_function=style_function,
        tooltip=folium.GeoJsonTooltip(
            fields=[
                "grid_id",
                "category_count",
                "category_gap_score",
                "category_status",
            ],
            aliases=[
                "Grid ID:",
                "Category Count:",
                "Category Gap Score:",
                "Category Status:",
            ],
            localize=True,
        ),
    ).add_to(category_map)

    folium.LayerControl().add_to(category_map)

    category_map.save(
        str(MAP_FILE)
    )

    # --------------------------------------------------
    # 17. FINAL VALIDATION
    # --------------------------------------------------

    total_grid_establishments = int(
        grid_totals["total_retail_count"].sum()
    )

    grids_with_retail = int(
        (grid_totals["total_retail_count"] > 0).sum()
    )

    print("\n========== CATEGORY GAP RESULTS ==========")

    print("Unique retail categories:", len(categories))

    print("Grid cells analysed:", len(grids))

    print(
        "Category-grid combinations:",
        len(complete_data),
    )

    print(
        "Total establishments across grids:",
        total_grid_establishments,
    )

    print(
        "Grids containing retail:",
        grids_with_retail,
    )

    print(
        "Grids without retail:",
        len(grids) - grids_with_retail,
    )

    print("\nTop 15 categories with highest average gap scores:")

    print(
        summary.head(15).to_string(index=False)
    )

    print(
        "\nCategory selected for interactive map:",
        top_category,
    )

    print("\nGenerated files:")

    print(OUTPUT_FILE)

    print(SUMMARY_FILE)

    print(MAP_FILE)

    # Final consistency check
    if total_grid_establishments != len(joined):

        raise ValueError(
            "Grid totals do not match assigned retail establishments."
        )

    print("\nAll validation checks passed!")

    print("\nCategory-specific market gap analysis completed!")


if __name__ == "__main__":
    run_category_gap_analysis()