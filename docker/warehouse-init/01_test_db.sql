-- Runs once, the first time the warehouse volume is created.
-- A separate database for the integration tests, so tests never touch real data.
CREATE DATABASE accidents_test;
\c accidents_test
CREATE EXTENSION IF NOT EXISTS postgis;
