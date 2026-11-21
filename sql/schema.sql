-- --------------------------------------
-- File: schema.sql
-- Author: Alex McKenzie
-- Purpose: Build the cra_lending star schema (dimension tables, fact table, analysis parameters, ML feature table, model predictions, AI summaries)
-- Created: October 11, 2026
-- --------------------------------------

DROP TABLE IF EXISTS ai_summaries CASCADE;
DROP TABLE IF EXISTS predictions CASCADE;
DROP TABLE IF EXISTS ml_features_lmi_lending CASCADE;
DROP TABLE IF EXISTS fact_bank_county_lending_year CASCADE;
DROP TABLE IF EXISTS analysis_parameters CASCADE;
DROP TABLE IF EXISTS dim_exam_tier CASCADE;
DROP TABLE IF EXISTS dim_year CASCADE;
DROP TABLE IF EXISTS dim_county CASCADE;
DROP TABLE IF EXISTS dim_bank CASCADE;

-- One row = one FDIC-insured bank (who?)
CREATE TABLE dim_bank (
    bank_id                   INTEGER PRIMARY KEY,
    fdic_cert                 INTEGER NOT NULL UNIQUE,
    rssd_id                   INTEGER,
    bank_name                 TEXT NOT NULL,
    charter_class             TEXT,
    primary_regulator         TEXT,
    date_established          DATE,
    hq_state                  TEXT,
    hq_county_fips            TEXT,
    is_certified_cdfi         BOOLEAN,
    holding_co_certified_cdfi BOOLEAN
);

-- One row = one county or county-equivalent (where?)
CREATE TABLE dim_county (
    county_id        INTEGER PRIMARY KEY,
    county_fips      TEXT NOT NULL UNIQUE,
    county_name      TEXT NOT NULL,
    is_metro         BOOLEAN,
    median_hh_income NUMERIC,
    poverty_rate     NUMERIC,
    population       INTEGER,
    housing_units    INTEGER,
    cdfi_count       INTEGER
);

-- One row = one CRA reporting year (when?)
CREATE TABLE dim_year (
    year_id                  INTEGER PRIMARY KEY,
    activity_year            INTEGER NOT NULL UNIQUE,
    large_bank_threshold     NUMERIC,
    intermediate_threshold   NUMERIC,
    tract_income_acs_vintage TEXT
);

-- One row = one CRA examination tier: small, intermediate small, or large (graded on what?)
CREATE TABLE dim_exam_tier (
    exam_tier_id      INTEGER PRIMARY KEY,
    tier_label        TEXT NOT NULL UNIQUE,
    performance_tests TEXT,
    framework_version TEXT
);

-- One row = one bank's small business lending in one county inside its CRA assessment area in one year
CREATE TABLE fact_bank_county_lending_year (
    fact_id                   INTEGER PRIMARY KEY,
    bank_id                   INTEGER NOT NULL REFERENCES dim_bank (bank_id),
    county_id                 INTEGER NOT NULL REFERENCES dim_county (county_id),
    year_id                   INTEGER NOT NULL REFERENCES dim_year (year_id),
    exam_tier_id              INTEGER REFERENCES dim_exam_tier (exam_tier_id),
    sb_loan_count             INTEGER,
    sb_loan_amt               NUMERIC,
    lmi_loan_count            INTEGER,
    lmi_loan_amt              NUMERIC,
    lmi_lending_share         NUMERIC,
    total_assets              NUMERIC,
    net_loans_leases          NUMERIC,
    total_deposits            NUMERIC,
    total_equity              NUMERIC,
    roa                       NUMERIC,
    financials_as_of          DATE,
    total_branches            INTEGER,
    branches_in_county        INTEGER,
    deposits_in_county        NUMERIC,
    county_deposit_share      NUMERIC,
    other_reporters_in_county INTEGER,
    aa_number                 TEXT,
    partial_county            BOOLEAN,
    split_county              BOOLEAN,
    pop_class                 TEXT,
    meets_inclusion           BOOLEAN
);

-- One row = one analytic choice (for example, an inclusion floor); documentation only, not joined to the star
CREATE TABLE analysis_parameters (
    parameter_id   INTEGER PRIMARY KEY,
    parameter_name TEXT NOT NULL,
    value          NUMERIC,
    units          TEXT,
    applies_to     TEXT,
    derivation     TEXT,
    date_set       DATE
);

-- One row = one bank-county-year that meets the inclusion rule: the target, every feature, and its time split
CREATE TABLE ml_features_lmi_lending (
    fact_id               INTEGER PRIMARY KEY REFERENCES fact_bank_county_lending_year (fact_id),
    bank_id               INTEGER NOT NULL REFERENCES dim_bank (bank_id),
    county_id             INTEGER NOT NULL REFERENCES dim_county (county_id),
    year_id               INTEGER NOT NULL REFERENCES dim_year (year_id),
    activity_year         INTEGER NOT NULL,
    split                 TEXT NOT NULL,
    lmi_lending_share     NUMERIC NOT NULL,
    total_assets          NUMERIC,
    net_loans_leases      NUMERIC,
    total_deposits        NUMERIC,
    total_equity          NUMERIC,
    roa                   NUMERIC,
    total_branches        INTEGER,
    branches_in_county    INTEGER,
    deposits_in_county    NUMERIC,
    county_deposit_share  NUMERIC,
    partial_county        INTEGER,
    is_metro              INTEGER,
    median_hh_income      NUMERIC,
    poverty_rate          NUMERIC,
    population            INTEGER,
    housing_units         INTEGER,
    bank_age_years        INTEGER,
    is_hq_county          INTEGER,
    loan_to_deposit_ratio NUMERIC,
    equity_to_assets      NUMERIC,
    tier_intermediate     INTEGER,
    tier_large            INTEGER,
    pop_class_large       INTEGER,
    charter_n             INTEGER,
    charter_sm            INTEGER,
    charter_savings       INTEGER,
    regulator_occ         INTEGER,
    regulator_fed         INTEGER
);

-- One row = the chosen model's prediction for one bank-county-year in the ML feature table
CREATE TABLE predictions (
    fact_id    INTEGER PRIMARY KEY REFERENCES fact_bank_county_lending_year (fact_id),
    split      TEXT NOT NULL,
    actual     NUMERIC NOT NULL,
    predicted  NUMERIC NOT NULL,
    error      NUMERIC NOT NULL,
    model_name TEXT NOT NULL
);

-- One row = one AI-written plain-language summary of one prediction (2024 test rows in the state set in analysis_parameters)
CREATE TABLE ai_summaries (
    fact_id    INTEGER PRIMARY KEY REFERENCES predictions (fact_id),
    summary    TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL
);