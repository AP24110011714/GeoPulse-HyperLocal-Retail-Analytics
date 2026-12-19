-- ============================================================
-- GeoPulse: Snowflake CSV Data Loading
-- ============================================================

USE SCHEMA GEOPULSE;


-- 1. LOAD RAW MOBILE GPS PINGS

COPY INTO RAW_MOBILE_GPS_PINGS
(
    DEVICE_ID,
    LATITUDE,
    LONGITUDE,
    EVENT_TIMESTAMP,
    ACCURACY_M,
    MOVEMENT_TYPE,
    EVENT_DATE,
    EVENT_HOUR,
    DAY_OF_WEEK,
    DATA_TYPE
)

FROM
(
    SELECT
        $1::VARCHAR,
        $2::FLOAT,
        $3::FLOAT,
        TO_TIMESTAMP_NTZ($4, 'YYYY-MM-DD HH24:MI:SS'),
        $5::FLOAT,
        $6::VARCHAR,
        $7::DATE,
        $8::NUMBER(2,0),
        $9::VARCHAR,
        $10::VARCHAR

    FROM @GEOPULSE_STAGE/mobile_gps_pings.csv
)

FILE_FORMAT = (FORMAT_NAME = GEOPULSE_CSV_FORMAT)
ON_ERROR = 'ABORT_STATEMENT';


-- 2. LOAD RETAIL STORE LOCATIONS

COPY INTO RETAIL_STORE_LOCATIONS
(
    STORE_ID,
    STORE_NAME,
    CATCHMENT_RADIUS_M,
    DATA_TYPE,
    LATITUDE,
    LONGITUDE
)

FROM
(
    SELECT
        $1::VARCHAR,
        $2::VARCHAR,
        $3::FLOAT,
        $4::VARCHAR,
        $5::FLOAT,
        $6::FLOAT

    FROM @GEOPULSE_STAGE/coffee_store_locations.csv
)

FILE_FORMAT = (FORMAT_NAME = GEOPULSE_CSV_FORMAT)
ON_ERROR = 'ABORT_STATEMENT';


-- 3. LOAD HOURLY STORE FOOTFALL

COPY INTO HOURLY_STORE_FOOTFALL
(
    STORE_ID,
    STORE_NAME,
    EVENT_DATE,
    EVENT_HOUR,
    UNIQUE_VISITORS
)

FROM
(
    SELECT
        $1::VARCHAR,
        $2::VARCHAR,
        $3::DATE,
        $4::NUMBER(2,0),
        $5::NUMBER(10,0)

    FROM @GEOPULSE_STAGE/store_hourly_footfall.csv
)

FILE_FORMAT = (FORMAT_NAME = GEOPULSE_CSV_FORMAT)
ON_ERROR = 'ABORT_STATEMENT';


-- 4. LOAD H3 HOURLY MOBILITY

COPY INTO H3_HOURLY_MOBILITY
(
    H3_INDEX,
    EVENT_DATE,
    EVENT_HOUR,
    GPS_OBSERVATIONS,
    UNIQUE_DEVICES
)

FROM
(
    SELECT
        $1::VARCHAR,
        $2::DATE,
        $3::NUMBER(2,0),
        $4::NUMBER(12,0),
        $5::NUMBER(12,0)

    FROM @GEOPULSE_STAGE/h3_hourly_mobility.csv
)

FILE_FORMAT = (FORMAT_NAME = GEOPULSE_CSV_FORMAT)
ON_ERROR = 'ABORT_STATEMENT';

