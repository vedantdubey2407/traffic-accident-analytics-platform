-- The mart is fully rebuilt from staging each run, so dropping it first makes reruns idempotent.
DROP SCHEMA IF EXISTS mart CASCADE;
CREATE SCHEMA mart;
