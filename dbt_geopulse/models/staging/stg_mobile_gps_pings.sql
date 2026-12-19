-- GeoPulse: GPS Staging Model
-- Standardizes and validates synthetic GPS observations.

WITH source_data AS (

    SELECT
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

    FROM {{ source('geopulse', 'RAW_MOBILE_GPS_PINGS') }}

),

cleaned_data AS (

    SELECT
        DEVICE_ID,
        LATITUDE,
        LONGITUDE,
        EVENT_TIMESTAMP,
        ACCURACY_M,
        MOVEMENT_TYPE,
        EVENT_DATE,
        EVENT_HOUR,
        DAY_OF_WEEK,
        DATA_TYPE,

        ST_MAKEPOINT(LONGITUDE, LATITUDE) AS LOCATION,

        CURRENT_TIMESTAMP() AS DBT_PROCESSED_AT

    FROM source_data

    WHERE DEVICE_ID IS NOT NULL
      AND EVENT_TIMESTAMP IS NOT NULL
      AND LATITUDE BETWEEN -90 AND 90
      AND LONGITUDE BETWEEN -180 AND 180
      AND EVENT_HOUR BETWEEN 0 AND 23
      AND ACCURACY_M >= 0

)

SELECT *
FROM cleaned_data
