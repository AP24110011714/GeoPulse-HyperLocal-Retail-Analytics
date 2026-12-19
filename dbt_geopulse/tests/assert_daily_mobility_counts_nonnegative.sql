-- GeoPulse: Daily Mobility Non-Negative Validation

SELECT *
FROM {{ ref('fct_daily_mobility') }}

WHERE TOTAL_GPS_OBSERVATIONS < 0
   OR DAILY_UNIQUE_DEVICES < 0
   OR ACTIVE_HOURS < 0
