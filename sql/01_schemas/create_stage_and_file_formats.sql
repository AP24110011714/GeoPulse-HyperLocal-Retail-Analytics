-- ============================================================
-- GeoPulse: Snowflake Stage Configuration
-- ============================================================

USE SCHEMA GEOPULSE;

-- Internal stage for GeoPulse datasets
CREATE STAGE IF NOT EXISTS GEOPULSE_STAGE;

-- CSV file format
CREATE FILE FORMAT IF NOT EXISTS GEOPULSE_CSV_FORMAT
    TYPE = CSV
    FIELD_DELIMITER = ','
    SKIP_HEADER = 1
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    NULL_IF = ('', 'NULL', 'null')
    EMPTY_FIELD_AS_NULL = TRUE
    TRIM_SPACE = TRUE;

-- JSON file format for future GeoJSON ingestion
CREATE FILE FORMAT IF NOT EXISTS GEOPULSE_JSON_FORMAT
    TYPE = JSON
    STRIP_OUTER_ARRAY = FALSE;

