-- GeoPulse: Store Hourly Footfall Fact Model

SELECT
    STORE_ID,
    STORE_NAME,
    EVENT_DATE,
    EVENT_HOUR,
    UNIQUE_VISITORS,

    CASE
        WHEN EVENT_HOUR BETWEEN 6 AND 11 THEN 'Morning'
        WHEN EVENT_HOUR BETWEEN 12 AND 16 THEN 'Afternoon'
        WHEN EVENT_HOUR BETWEEN 17 AND 21 THEN 'Evening'
        ELSE 'Night'
    END AS DAY_PERIOD,

    CURRENT_TIMESTAMP() AS DBT_PROCESSED_AT

FROM {{ ref('stg_hourly_store_footfall') }}
