-- ============================================================
-- GeoPulse: Hyper-Local Retail Mobility Analytics
-- Snowflake Spatial Data Warehouse
-- Module: Database and Table Definitions
-- ============================================================

-- 1. DATABASE INITIALIZATION

CREATE DATABASE IF NOT EXISTS GEOPULSE_DB;

USE DATABASE GEOPULSE_DB;

-- 2. SCHEMA INITIALIZATION

CREATE SCHEMA IF NOT EXISTS GEOPULSE;

USE SCHEMA GEOPULSE;


-- ============================================================
-- 3. RAW MOBILE GPS PINGS
-- ============================================================

CREATE TABLE IF NOT EXISTS RAW_MOBILE_GPS_PINGS (

    DEVICE_ID VARCHAR(50),
    LATITUDE FLOAT,
    LONGITUDE FLOAT,
    EVENT_TIMESTAMP TIMESTAMP_NTZ,
    ACCURACY_M FLOAT,
    MOVEMENT_TYPE VARCHAR(50),
    EVENT_DATE DATE,
    EVENT_HOUR NUMBER(2,0),
    DAY_OF_WEEK VARCHAR(20),
    DATA_TYPE VARCHAR(30),
    LOCATION GEOGRAPHY,
    LOADED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()

);


-- ============================================================
-- 4. RETAIL STORE LOCATIONS
-- ============================================================

CREATE TABLE IF NOT EXISTS RETAIL_STORE_LOCATIONS (

    STORE_ID VARCHAR(30),
    STORE_NAME VARCHAR(150),
    CATCHMENT_RADIUS_M FLOAT,
    DATA_TYPE VARCHAR(30),
    LATITUDE FLOAT,
    LONGITUDE FLOAT,
    LOCATION GEOGRAPHY,
    CREATED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()

);


-- ============================================================
-- 5. STORE CATCHMENT POLYGONS
-- ============================================================

CREATE TABLE IF NOT EXISTS STORE_CATCHMENTS (

    STORE_ID VARCHAR(30),
    STORE_NAME VARCHAR(150),
    CATCHMENT_RADIUS_M FLOAT,
    CATCHMENT_GEOGRAPHY GEOGRAPHY,
    CREATED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()

);


-- ============================================================
-- 6. HOURLY STORE FOOTFALL
-- ============================================================

CREATE TABLE IF NOT EXISTS HOURLY_STORE_FOOTFALL (

    STORE_ID VARCHAR(30),
    STORE_NAME VARCHAR(150),
    EVENT_DATE DATE,
    EVENT_HOUR NUMBER(2,0),
    UNIQUE_VISITORS NUMBER(10,0),
    CREATED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()

);


-- ============================================================
-- 7. H3 HOURLY MOBILITY
-- ============================================================

CREATE TABLE IF NOT EXISTS H3_HOURLY_MOBILITY (

    H3_INDEX VARCHAR(20),
    EVENT_DATE DATE,
    EVENT_HOUR NUMBER(2,0),
    GPS_OBSERVATIONS NUMBER(12,0),
    UNIQUE_DEVICES NUMBER(12,0),
    CREATED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()

);


-- ============================================================
-- END OF DATABASE AND TABLE DEFINITIONS
-- ============================================================
