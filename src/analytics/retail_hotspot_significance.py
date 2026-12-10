import os
import numpy as np
import pandas as pd
import geopandas as gpd
import folium

from shapely import wkt
from libpysal.weights import Queen
from esda.getisord import G_Local


# ============================================================
# CONFIGURATION
# ============================================================

DATA_PATH = "data/processed/retail_grid_analysis.csv"

OUTPUT_PATH = "data/processed/retail_hotspot_significance.csv"

SUMMARY_PATH = "reports/retail_hotspot_significance_summary.csv"

MAP_PATH = "visualizations/vijayawada_retail_hotspot_significance.html"

CRS = "EPSG:32644"

PERMUTATIONS = 999

SIGNIFICANCE_LEVEL = 0.05

RANDOM_SEED = 42


# ============================================================
# BENJAMINI-HOCHBERG FDR CORRECTION
# ============================================================

def apply_fdr_correction(p_values):

    p_values = np.asarray(p_values, dtype=float)

    if len(p_values) == 0:
        raise ValueError("No p-values available for correction.")

    if not np.isfinite(p_values).all():
        raise ValueError("Invalid p-values detected.")

    if ((p_values < 0) | (p_values > 1)).any():
        raise ValueError("P-values must be between 0 and 1.")

    n = len(p_values)

    sorted_indices = np.argsort(p_values)

    sorted_p = p_values[sorted_indices]

    adjusted = sorted_p * n / np.arange(1, n + 1)

    adjusted = np.minimum.accumulate(
        adjusted[::-1]
    )[::-1]

    adjusted = np.clip(adjusted, 0, 1)

    corrected_p = np.empty(n)

    corrected_p[sorted_indices] = adjusted

    return corrected_p


# ============================================================
# CLASSIFY HOTSPOTS AND COLDSPOTS
# ============================================================

def classify_hotspots(row):

    z_score = row["gi_z_score"]

    adjusted_p = row["fdr_adjusted_p_value"]

    if adjusted_p >= SIGNIFICANCE_LEVEL:

        return "Not Significant"

    if z_score > 0:

        return "Hotspot"

    if z_score < 0:

        return "Coldspot"

    return "Not Significant"


# ============================================================
# CLASSIFY STATISTICAL CONFIDENCE
# ============================================================

def classify_confidence(row):

    if row["spatial_pattern"] == "Not Significant":

        return "Not Significant"

    p_value = row["fdr_adjusted_p_value"]

    if p_value < 0.01:

        return "99% Confidence"

    return "95% Confidence"


# ============================================================
# MAIN ANALYSIS
# ============================================================

def main():

    print("=" * 70)

    print("GETIS-ORD GI* RETAIL HOTSPOT SIGNIFICANCE ANALYSIS")

    print("=" * 70)

    np.random.seed(RANDOM_SEED)

    # --------------------------------------------------------
    # CREATE OUTPUT DIRECTORIES
    # --------------------------------------------------------

    os.makedirs("data/processed", exist_ok=True)

    os.makedirs("reports", exist_ok=True)

    os.makedirs("visualizations", exist_ok=True)

    # --------------------------------------------------------
    # 1. LOAD DATA
    # --------------------------------------------------------

    print("\n1. Loading retail grid dataset...")

    data = pd.read_csv(DATA_PATH)

    required_columns = [
        "grid_id",
        "geometry",
        "retail_count"
    ]

    missing_columns = [
        column
        for column in required_columns
        if column not in data.columns
    ]

    if missing_columns:

        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    if data.empty:

        raise ValueError("Retail grid dataset is empty.")

    data["geometry"] = data["geometry"].apply(wkt.loads)

    grid = gpd.GeoDataFrame(
        data,
        geometry="geometry",
        crs=CRS
    )

    grid = grid.sort_values(
        "grid_id"
    ).reset_index(drop=True)

    # --------------------------------------------------------
    # DATA VALIDATION
    # --------------------------------------------------------

    if grid["grid_id"].duplicated().any():

        raise ValueError("Duplicate grid IDs detected.")

    if grid["retail_count"].isnull().any():

        raise ValueError("Missing retail counts detected.")

    if (grid["retail_count"] < 0).any():

        raise ValueError("Negative retail counts detected.")

    if not grid.geometry.is_valid.all():

        raise ValueError("Invalid grid geometries detected.")

    if grid.geometry.is_empty.any():

        raise ValueError("Empty grid geometries detected.")

    y = grid["retail_count"].astype(float).values

    if not np.isfinite(y).all():

        raise ValueError("Invalid retail count values detected.")

    if np.var(y) == 0:

        raise ValueError("Retail counts have no variation.")

    total_retail = int(y.sum())

    print("Grid cells:", len(grid))

    print("Total retail establishments:", total_retail)

    print("Coordinate Reference System:", grid.crs)

    # --------------------------------------------------------
    # 2. CONSTRUCT QUEEN CONTIGUITY WEIGHTS
    # --------------------------------------------------------

    print("\n2. Constructing Queen Contiguity Weights...")

    weights = Queen.from_dataframe(
        grid,
        ids=grid["grid_id"].tolist()
    )

    print("Spatial units:", weights.n)

    print("Disconnected cells:", len(weights.islands))

    print(
        "Average neighbours:",
        round(weights.mean_neighbors, 2)
    )

    if weights.n != len(grid):

        raise ValueError(
            "Spatial weights and grid counts do not match."
        )

    if weights.islands:

        raise ValueError(
            "Disconnected grid cells detected."
        )

    # --------------------------------------------------------
    # 3. CALCULATE GETIS-ORD GI*
    # --------------------------------------------------------

    print("\n3. Calculating Getis-Ord Gi* statistics...")

    print("Spatial weights: Binary Queen Contiguity")

    print("Self-weight: 1.0")

    print("Permutations:", PERMUTATIONS)

    print("Calculating local Gi* statistics...")

    gi_star = G_Local(
        y,
        weights,
        transform="B",
        permutations=PERMUTATIONS,
        star=1.0,
        seed=RANDOM_SEED
    )

    grid["gi_star"] = gi_star.Gs

    grid["gi_z_score"] = gi_star.Zs

    grid["gi_p_value"] = gi_star.p_sim

    # --------------------------------------------------------
    # VALIDATE STATISTICAL RESULTS
    # --------------------------------------------------------

    if not np.isfinite(grid["gi_star"]).all():

        raise ValueError("Invalid Gi* statistics detected.")

    if not np.isfinite(grid["gi_z_score"]).all():

        raise ValueError("Invalid Gi* Z-scores detected.")

    if not np.isfinite(grid["gi_p_value"]).all():

        raise ValueError("Invalid Gi* p-values detected.")

    if (
        (grid["gi_p_value"] < 0) |
        (grid["gi_p_value"] > 1)
    ).any():

        raise ValueError("Invalid p-values detected.")

    print("Gi* calculation completed successfully.")

    # --------------------------------------------------------
    # 4. FDR CORRECTION
    # --------------------------------------------------------

    print("\n4. Applying Benjamini-Hochberg FDR Correction...")

    grid["fdr_adjusted_p_value"] = apply_fdr_correction(
        grid["gi_p_value"].values
    )

    # --------------------------------------------------------
    # 5. CLASSIFY HOTSPOTS AND COLDSPOTS
    # --------------------------------------------------------

    print("\n5. Identifying significant hotspots and coldspots...")

    grid["spatial_pattern"] = grid.apply(
        classify_hotspots,
        axis=1
    )

    grid["confidence_level"] = grid.apply(
        classify_confidence,
        axis=1
    )

    print("\nHOTSPOT CLASSIFICATION")

    print(
        grid["spatial_pattern"]
        .value_counts()
        .to_string()
    )

    # --------------------------------------------------------
    # 6. GENERATE DETAILED CSV
    # --------------------------------------------------------

    print("\n6. Generating detailed results...")

    output_data = pd.DataFrame(
        grid.drop(columns="geometry")
    )

    output_data.to_csv(
        OUTPUT_PATH,
        index=False
    )

    # --------------------------------------------------------
    # 7. GENERATE SUMMARY REPORT
    # --------------------------------------------------------

    print("\n7. Generating summary report...")

    summary = (
        grid.groupby("spatial_pattern")
        .agg(
            grid_cells=("grid_id", "count"),
            total_retail=("retail_count", "sum"),
            average_retail_count=("retail_count", "mean"),
            average_gi_star=("gi_star", "mean"),
            average_z_score=("gi_z_score", "mean"),
            average_p_value=("gi_p_value", "mean"),
            average_fdr_p_value=(
                "fdr_adjusted_p_value",
                "mean"
            )
        )
        .reset_index()
    )

    summary.to_csv(
        SUMMARY_PATH,
        index=False
    )

    print("\nGETIS-ORD GI* SUMMARY")

    print(summary.to_string(index=False))

    # --------------------------------------------------------
    # 8. GENERATE INTERACTIVE MAP
    # --------------------------------------------------------

    print("\n8. Generating interactive hotspot map...")

    grid_wgs84 = grid.to_crs(epsg=4326)

    center = grid_wgs84.geometry.union_all().centroid

    hotspot_map = folium.Map(
        location=[center.y, center.x],
        zoom_start=12,
        tiles="OpenStreetMap"
    )

    color_mapping = {

        "Hotspot": "red",

        "Coldspot": "blue",

        "Not Significant": "lightgray"

    }

    def style_function(feature):

        pattern = feature["properties"]["spatial_pattern"]

        return {

            "fillColor": color_mapping.get(
                pattern,
                "gray"
            ),

            "color": "black",

            "weight": 0.6,

            "fillOpacity": 0.65

        }

    tooltip = folium.GeoJsonTooltip(

        fields=[

            "grid_id",

            "retail_count",

            "gi_star",

            "gi_z_score",

            "gi_p_value",

            "fdr_adjusted_p_value",

            "spatial_pattern",

            "confidence_level"

        ],

        aliases=[

            "Grid ID:",

            "Retail Count:",

            "Gi* Statistic:",

            "Z-score:",

            "Raw P-value:",

            "FDR Adjusted P-value:",

            "Spatial Pattern:",

            "Confidence:"

        ],

        localize=True

    )

    folium.GeoJson(

        grid_wgs84.to_json(),

        name="Getis-Ord Gi* Hotspot Analysis",

        style_function=style_function,

        tooltip=tooltip

    ).add_to(hotspot_map)

    # --------------------------------------------------------
    # 9. ADD MAP LEGEND
    # --------------------------------------------------------

    legend_html = """

    <div style="

        position: fixed;

        bottom: 35px;

        left: 35px;

        width: 225px;

        background-color: white;

        border: 2px solid grey;

        z-index: 9999;

        padding: 12px;

        font-size: 13px;

    ">

    <b>Getis-Ord Gi* Legend</b>

    <br><br>

    <span style="color:red;">&#9632;</span>

    Significant Hotspot

    <br>

    <span style="color:blue;">&#9632;</span>

    Significant Coldspot

    <br>

    <span style="color:lightgray;">&#9632;</span>

    Not Significant

    <br><br>

    <b>Significance:</b>

    <br>

    FDR adjusted p &lt; 0.05

    <br>

    <b>Spatial Weights:</b>

    <br>

    Binary Queen Contiguity

    </div>

    """

    hotspot_map.get_root().html.add_child(
        folium.Element(legend_html)
    )

    folium.LayerControl().add_to(hotspot_map)

    hotspot_map.save(MAP_PATH)

    # --------------------------------------------------------
    # 10. FINAL VALIDATION
    # --------------------------------------------------------

    print("\n10. Validating analysis outputs...")

    if len(output_data) != len(grid):

        raise ValueError(
            "Detailed output record count mismatch."
        )

    if grid["spatial_pattern"].isnull().any():

        raise ValueError(
            "Missing spatial classifications detected."
        )

    if grid["confidence_level"].isnull().any():

        raise ValueError(
            "Missing confidence classifications detected."
        )

    if int(grid["retail_count"].sum()) != total_retail:

        raise ValueError(
            "Retail establishment total mismatch."
        )

    if int(summary["grid_cells"].sum()) != len(grid):

        raise ValueError(
            "Summary grid count mismatch."
        )

    if int(summary["total_retail"].sum()) != total_retail:

        raise ValueError(
            "Summary retail total mismatch."
        )

    if not os.path.exists(OUTPUT_PATH):

        raise FileNotFoundError(OUTPUT_PATH)

    if not os.path.exists(SUMMARY_PATH):

        raise FileNotFoundError(SUMMARY_PATH)

    if not os.path.exists(MAP_PATH):

        raise FileNotFoundError(MAP_PATH)

    print("Grid validation: PASSED")

    print("Retail count validation: PASSED")

    print("Statistical validation: PASSED")

    print("Classification validation: PASSED")

    print("Summary validation: PASSED")

    print("Output file validation: PASSED")

    # --------------------------------------------------------
    # 11. FINAL RESULTS
    # --------------------------------------------------------

    hotspots = int(
        (grid["spatial_pattern"] == "Hotspot").sum()
    )

    coldspots = int(
        (grid["spatial_pattern"] == "Coldspot").sum()
    )

    insignificant = int(
        (grid["spatial_pattern"] == "Not Significant").sum()
    )

    print("\n" + "=" * 70)

    print("GETIS-ORD GI* ANALYSIS COMPLETED")

    print("=" * 70)

    print("\nTotal grid cells:", len(grid))

    print("Total retail establishments:", total_retail)

    print("Significant hotspots:", hotspots)

    print("Significant coldspots:", coldspots)

    print("Not significant:", insignificant)

    print("\nGenerated Files:")

    print("1.", OUTPUT_PATH)

    print("2.", SUMMARY_PATH)

    print("3.", MAP_PATH)

    print("\nAll validation checks passed!")

    print("\nGetis-Ord Gi* analysis completed successfully!")


# ============================================================
# PROGRAM ENTRY POINT
# ============================================================

if __name__ == "__main__":

    main()