# GeoPulse - dbt Data Warehouse

## Project Overview

GeoPulse is a hyper-local retail mobility analytics project focused on Vijayawada, Andhra Pradesh, India.

This dbt project transforms synthetic GPS mobility observations, retail store information, hourly store footfall, and H3 mobility aggregates using Snowflake SQL.

## Technology Stack

- dbt Core: 1.13.0-b1
- dbt Snowflake Adapter: 1.12.6
- Data Warehouse: Snowflake
- SQL and YAML
- Python-generated synthetic mobility data

## Architecture

The project follows a three-layer architecture.

### 1. Staging Layer

Location: `models/staging/`

Models:
- stg_mobile_gps_pings
- stg_retail_store_locations
- stg_h3_hourly_mobility
- stg_hourly_store_footfall

Purpose:
- Read raw source tables.
- Select and standardize required columns.
- Apply basic data validation.

Materialization: Views.

### 2. Intermediate Layer

Location: `models/intermediate/`

Model:
- int_hourly_mobility

Purpose:
- Aggregate GPS observations by date and hour.
- Calculate total observations and distinct devices.
- Calculate shopping, commuting, leisure, and transit counts.

Materialization: View.

### 3. Marts Layer

Location: `models/marts/`

Models:
- fct_store_hourly_footfall
- fct_h3_hourly_mobility
- fct_daily_mobility

Purpose:
- Store-level hourly analytics.
- H3-based mobility classification.
- Daily mobility summaries.

Materialization: Tables.

## Data Quality

The project contains 24 configured dbt data tests.

Coverage includes:
- Not-null validation.
- Unique identifier validation.
- Daily mobility count validation.
- Duplicate store-hourly record detection.
- Duplicate H3-hourly record detection.
- Duplicate overall hourly mobility record detection.

## Snowflake Configuration

Database: `GEOPULSE_DB`

Schema: `GEOPULSE`

Source tables:
1. RAW_MOBILE_GPS_PINGS
2. RETAIL_STORE_LOCATIONS
3. STORE_CATCHMENTS
4. HOURLY_STORE_FOOTFALL
5. H3_HOURLY_MOBILITY

## Project Validation

Successfully recognized by dbt:

- 8 models
- 24 data tests
- 4 sources
- 568 macros

The project has passed local dbt parsing and resource discovery.

Snowflake model execution and data tests have not yet been performed because a live Snowflake connection has not been configured.

## Configuration and Security

The dbt profile is maintained outside the repository at `~/.dbt/profiles.yml`.

Snowflake credentials should be provided through environment variables. Never commit passwords or other secrets to GitHub.

## Data Disclaimer

GPS mobility observations are synthetically generated for analytical and demonstration purposes. They do not represent actual customer journeys or verified commercial footfall.

## Project Information

Project: GeoPulse - Hyper-Local Retail Mobility Analytics

Study Area: Vijayawada, Andhra Pradesh, India.

GitHub: AP24110011714/GeoPulse-HyperLocal-Retail-Analytics
