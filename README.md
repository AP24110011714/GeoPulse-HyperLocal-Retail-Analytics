# GeoPulse: Hyper-Local Retail Mobility Analytics

## 1. Project Overview

GeoPulse is a geospatial data analytics project that analyzes the geographical distribution of retail establishments in Vijayawada, Andhra Pradesh, India.

The project uses retail location data collected from OpenStreetMap to identify retail concentration, geographical hotspots, accessibility patterns, category diversity, and spatial relationships.

By combining data analytics, geospatial techniques, and machine learning, GeoPulse provides insights into how retail businesses are distributed across different areas.

## 2. Project Objectives

The main objectives of GeoPulse are:

- Collect retail location data from OpenStreetMap.
- Validate and preprocess geographical data.
- Analyze retail category distribution.
- Visualize retail density across Vijayawada.
- Identify retail hotspots using DBSCAN clustering.
- Analyze retail accessibility using geographical grid cells.
- Measure retail category diversity using the Shannon Diversity Index.
- Identify spatial patterns using Global and Local Moran's I.

## 3. Study Area and Dataset

**Study Area:** Vijayawada, Andhra Pradesh, India.

**Data Source:** OpenStreetMap (OSM).

**Total Retail Records:** 974.

**Unique Retail Categories:** 101.

The dataset includes geographical and business-related information such as:

- Retail category
- Shop name, where available
- Latitude
- Longitude
- Other available OpenStreetMap attributes

The collected dataset is validated and processed before performing further analysis.

## 4. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| Pandas | Data manipulation and analysis |
| NumPy | Numerical operations |
| GeoPandas | Geospatial data processing |
| Folium | Interactive geographical maps |
| Scikit-learn | DBSCAN clustering |
| Matplotlib | Data visualization |
| Plotly | Interactive visualizations |
| PySAL | Spatial autocorrelation analysis |
| libpysal | Spatial weights |
| esda | Spatial statistical analysis |
| Git and GitHub | Version control |

## 5. Project Workflow

The project follows these major stages:

1. Data Collection
2. Data Validation and Cleaning
3. Exploratory Data Analysis
4. Retail Density Mapping
5. DBSCAN Hotspot Clustering
6. Retail Accessibility Analysis
7. Retail Category Diversity Analysis
8. Spatial Autocorrelation Analysis
9. Interactive Visualization

## 6. Major Analysis Modules

### 6.1 Data Collection and Validation

Retail location data is collected from OpenStreetMap.

The dataset is checked for duplicate records, missing geographical coordinates, and data quality issues.

**Results:**
- Original records: 974
- Cleaned records: 974
- Removed records: 0
- Missing latitude: 0
- Missing longitude: 0

### 6.2 Retail Category Analysis

This analysis identifies the distribution of different retail categories.

**Results:**
- Total retail locations: 974
- Unique categories: 101
- Largest mapped category: Clothes
- Clothes locations: 141
- Clothes percentage: 14.48%

The analysis helps understand which retail categories are more common in the study area.

### 6.3 Retail Density Mapping

An interactive geographical density map is generated using Folium.

The map helps visualize areas with higher and lower concentrations of retail establishments.

**Output:**
`visualizations/vijayawada_retail_density_map.html`

### 6.4 DBSCAN Retail Hotspot Clustering

DBSCAN (Density-Based Spatial Clustering of Applications with Noise) is used to identify groups of geographically nearby retail establishments.

The clustering uses geographical coordinates and the Haversine distance metric.

**Parameters:**
- Epsilon distance: 200 metres
- Minimum samples: 5

**Results:**
- Total retail locations: 974
- Identified hotspots: 20
- Clustered locations: 874
- Noise points: 100

**Output:**
`visualizations/vijayawada_retail_hotspots.html`

### 6.5 Retail Accessibility Analysis

The study area is divided into geographical grid cells to understand retail concentration and proximity.

The analysis calculates the number of retail establishments in each cell and the straight-line distance to the nearest mapped retail location.

**Results:**
- Grid cells: 266
- Cells without mapped retail: 171
- Low concentration cells: 33
- Moderate concentration cells: 37
- High concentration cells: 25
- Average nearest retail distance: 656.92 metres

**Output:**
`visualizations/vijayawada_retail_accessibility.html`

### 6.6 Retail Category Diversity Analysis

This module measures the variety and distribution of retail categories within geographical grid cells.

The Shannon Diversity Index is used to measure retail category diversity.

**Results:**
- Total retail records: 974
- Grid cells: 266
- Successfully assigned records: 974
- Unassigned records: 0
- High Diversity cells: 32
- Medium Diversity cells: 32
- Low Diversity cells: 32
- No Retail cells: 170

**Output:**
`visualizations/vijayawada_retail_diversity.html`

### 6.7 Spatial Autocorrelation Analysis

Global Moran's I and Local Moran's I are used to study spatial patterns in retail concentration.

Global Moran's I measures whether similar spatial values tend to occur near each other.

Local Moran's I helps identify local spatial clusters and outliers.

**Global Moran's I Results:**
- Moran's I: 0.458861
- Expected I: -0.003774
- Z-score: 14.066740
- P-value: 0.001

The positive Moran's I value indicates positive spatial autocorrelation in the analyzed retail grid values.

**Local Analysis Results:**
- High-High clusters: 12
- Low-High clusters: 4
- Not significant: 250

**Output:**
`visualizations/vijayawada_lisa_clusters.html`

## 7. Project Folder Structure

```text
GeoPulse-HyperLocal-Retail-Analytics/
│
├── data/
│   ├── raw/
│   ├── processed/
│   └── external/
│
├── documentation/
│   ├── development_log.md
│   └── project_scope.md
│
├── reports/
│   ├── retail_category_analysis.csv
│   ├── retail_accessibility_summary.csv
│   ├── retail_diversity_summary.csv
│   ├── retail_hotspot_summary.csv
│   └── spatial_autocorrelation_summary.csv
│
├── src/
│   ├── analytics/
│   ├── data_processing/
│   ├── geospatial/
│   ├── machine_learning/
│   ├── mobility/
│   └── utils/
│
├── visualizations/
│
├── tests/
├── dashboard/
├── notebooks/
├── requirements.txt
└── README.md
```

## 8. How to Run the Project

### Step 1: Clone the Repository

```bash
git clone https://github.com/AP24110011714/GeoPulse-HyperLocal-Retail-Analytics.git
```

### Step 2: Open the Project Directory

```bash
cd GeoPulse-HyperLocal-Retail-Analytics
```

### Step 3: Create a Virtual Environment

```bash
python -m venv .venv
```

### Step 4: Activate the Environment (Windows PowerShell)

```powershell
.\.venv\Scripts\Activate.ps1
```

### Step 5: Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### Step 6: Generate Interactive Maps

```bash
python -m src.geospatial.retail_density_map

python -m src.machine_learning.retail_hotspot_clustering

python -m src.geospatial.retail_accessibility_analysis

python -m src.analytics.retail_category_diversity

python -m src.analytics.spatial_autocorrelation
```

### Step 7: View the Maps

```bash
python -m http.server 8000
```

Open the following address in your browser:

`http://localhost:8000/`

## 9. Key Project Outcomes

GeoPulse provides the following analytical outcomes:

- Identification of retail concentration patterns.
- Detection of 20 geographical retail hotspots.
- Analysis of retail accessibility across 266 grid cells.
- Measurement of retail category diversity.
- Identification of positive spatial autocorrelation.
- Interactive geographical visualization of analytical results.

## 10. Limitations

- The analysis is based on retail establishments mapped in OpenStreetMap.
- OpenStreetMap data may be incomplete or contain outdated business information.
- Accessibility is measured using straight-line geographical distance, not actual road-network travel distance.
- Grid cells without mapped retail establishments do not necessarily mean that residents have no retail access.
- Spatial autocorrelation analysis uses grid-based retail counts and has a known two-record boundary-assignment difference compared with the full 974-record dataset.

## 11. Future Enhancements

- Integrate real-time retail information where available.
- Add road-network-based accessibility analysis.
- Develop an interactive Streamlit dashboard.
- Improve retail category standardization.
- Integrate population and demographic datasets.
- Expand the analysis to additional cities.

## 12. Conclusion

GeoPulse combines data analytics, geospatial analysis, and machine learning to understand retail distribution in Vijayawada.

Through retail density mapping, DBSCAN clustering, accessibility analysis, category diversity measurement, and spatial autocorrelation, the project provides useful insights into geographical retail patterns.

The project demonstrates how open geographical data and analytical techniques can support location-based retail planning and decision-making.

---

**Project:** GeoPulse – Hyper-Local Retail Mobility Analytics

**Data Source:** OpenStreetMap

**Study Area:** Vijayawada, Andhra Pradesh, India

**Repository:** https://github.com/AP24110011714/GeoPulse-HyperLocal-Retail-Analytics