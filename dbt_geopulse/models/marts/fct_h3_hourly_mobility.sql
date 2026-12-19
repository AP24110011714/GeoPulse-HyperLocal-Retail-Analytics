-- GeoPulse: H3 Hourly Mobility Fact Model

SELECT
    H3_INDEX,
    EVENT_DATE,
    EVENT_HOUR,
    GPS_OBSERVATIONS,
    UNIQUE_DEVICES,

    CASE
        WHEN GPS_OBSERVATIONS >= 500 THEN 'High Mobility'
        WHEN GPS_OBSERVATIONS >= 100 THEN 'Medium Mobility'
        ELSE 'Low Mobility'
    END AS MOBILITY_LEVEL,

    CURRENT_TIMESTAMP() AS DBT_PROCESSED_AT

FROM {{ ref('stg_h3_hourly_mobility') }}
