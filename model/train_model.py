# --------------------------------------
# File: train_model.py
# Author: Alex McKenzie
# Purpose: Read the ML feature table from Postgres, explore the train rows, compare a baseline and three models on the validate rows, score the chosen model once on the test rows, save the chosen model to a file, and save its predictions to Postgres
# Created: November 7, 2026
# --------------------------------------

import os
import warnings

import joblib
import matplotlib.pyplot as plt
import pandas as pd
import psycopg2
from dotenv import load_dotenv
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error

warnings.filterwarnings("ignore", message="pandas only supports SQLAlchemy")

load_dotenv(".env")

DB_CONFIG = {
    "host": os.getenv("PGHOST", "localhost"),
    "port": os.getenv("PGPORT", "5432"),
    "dbname": os.getenv("PGDATABASE", "cra_lending"),
    "user": os.getenv("PGUSER", "postgres"),
    "password": os.getenv("PGPASSWORD"),
}

conn = psycopg2.connect(**DB_CONFIG)
df = pd.read_sql("SELECT * FROM ml_features_lmi_lending ORDER BY fact_id", conn)
conn.close()

train = df[df["split"] == "train"]
validate = df[df["split"] == "validate"]
test = df[df["split"] == "test"]

print(f"Train rows: {len(train)}")
print(f"Validate rows: {len(validate)}")
print(f"Test rows: {len(test)}")

print(train["lmi_lending_share"].describe())

corr = train.drop(columns=["fact_id", "bank_id", "county_id", "year_id", "activity_year", "split"]).corr()
print(corr["lmi_lending_share"].sort_values())

check = train[["poverty_rate", "branches_in_county", "lmi_lending_share"]].dropna()
print(f"Rows in poverty x branch check: {len(check)} of {len(train)}")
check["poverty_group"] = pd.qcut(check["poverty_rate"], 4, labels=["Q1 lowest", "Q2", "Q3", "Q4 highest"])
check["has_branch"] = check["branches_in_county"] > 0
print(check.groupby("poverty_group", observed=True)["poverty_rate"].agg(["min", "max"]))
print(check.groupby(["poverty_group", "has_branch"], observed=True)["lmi_lending_share"].agg(["count", "mean"]))

# Chart 1: distribution of the target
fig, ax = plt.subplots(figsize=(9, 5))
ax.hist(train["lmi_lending_share"], bins=40)
ax.set_title("Bank LMI lending share by county, 2022 (train rows)")
ax.set_xlabel("Bank's LMI share: LMI-tract dollars ÷ all its small-business dollars in the county (0 to 1; 0.25 = 25%)")
ax.set_ylabel("Number of bank-county rows")
fig.tight_layout()
fig.savefig("docs/figures/target_histogram.png")
plt.close(fig)

# Chart 2: county poverty rate vs. the target
fig, ax = plt.subplots(figsize=(9, 5))
ax.scatter(train["poverty_rate"], train["lmi_lending_share"], s=6, alpha=0.2)
ax.set_title("County poverty rate vs. bank LMI lending share, 2022 (train rows)")
ax.set_xlabel("County poverty rate (share of residents below the poverty line)")
ax.set_ylabel("Bank LMI lending share in the county (0 to 1)")
fig.tight_layout()
fig.savefig("docs/figures/poverty_vs_share.png")
plt.close(fig)

# Chart 3: average target by county poverty quartile and branch presence
means = check.groupby(["poverty_group", "has_branch"], observed=True)["lmi_lending_share"].mean().unstack()
means.columns = ["No branch in county", "1+ branches in county"]
fig, ax = plt.subplots(figsize=(9, 5))
means.plot(kind="bar", ax=ax, rot=0)
ax.set_title("Average bank LMI lending share by county poverty and branch presence, 2022")
ax.set_xlabel("County poverty quartile (bank-county rows sorted by county poverty rate; Q1 = lowest)")
ax.set_ylabel("Average bank LMI lending share (0 to 1 scale)")
fig.tight_layout()
fig.savefig("docs/figures/share_by_poverty_and_branch.png")
plt.close(fig)

print("Saved 3 charts to docs/figures/")

# Baseline: guess the 2022 average share for every 2023 row
baseline_guess = train["lmi_lending_share"].mean()
baseline_mae = mean_absolute_error(validate["lmi_lending_share"], [baseline_guess] * len(validate))
print(f"Baseline guess (2022 average share): {baseline_guess:.3f}")
print(f"Baseline MAE on 2023 validate rows: {baseline_mae:.3f}")

# charter_sm matches regulator_fed on every row, so it is left out
feature_cols = df.columns.drop(["fact_id", "bank_id", "county_id", "year_id", "activity_year", "split", "lmi_lending_share", "charter_sm"])
print(f"Feature columns: {len(feature_cols)}")
print(f"Blank feature cells across all splits: {df[feature_cols].isna().sum().sum()}")

X_train = train[feature_cols]
y_train = train["lmi_lending_share"]
X_validate = validate[feature_cols]
y_validate = validate["lmi_lending_share"]

models = {
    "Linear regression": LinearRegression(),
    "Random forest": RandomForestRegressor(random_state=42),
    "Gradient boosting": GradientBoostingRegressor(random_state=42),
    "Gradient boosting (300 trees, depth 5)": GradientBoostingRegressor(n_estimators=300, max_depth=5, random_state=42),
}

rows = [["Baseline (2022 average)", baseline_mae, "—"]]
for name, model in models.items():
    model.fit(X_train, y_train)
    mae = mean_absolute_error(y_validate, model.predict(X_validate))
    rows.append([name, mae, "Yes" if mae < baseline_mae else "No"])

results = pd.DataFrame(rows, columns=["Model", "Validate MAE", "Better than baseline?"])
print(results.to_string(index=False, float_format="%.3f"))

# Chosen model: lowest validate MAE, scored once on the test rows
chosen_name = "Random forest"
chosen = models[chosen_name]
X_test = test[feature_cols]
y_test = test["lmi_lending_share"]
validate_mae = results.loc[results["Model"] == chosen_name, "Validate MAE"].iloc[0]
test_mae = mean_absolute_error(y_test, chosen.predict(X_test))
print(f"Chosen model: {chosen_name}")
print(f"Validate MAE (2023): {validate_mae:.3f}")
print(f"Test MAE (2024): {test_mae:.3f}")

# Save the chosen model so the dashboard can predict without retraining
joblib.dump(chosen, "model/lmi_share_model.joblib", compress=3)
print("Saved the chosen model to model/lmi_share_model.joblib")

importance = pd.Series(chosen.feature_importances_, index=feature_cols).sort_values(ascending=False)
print("Top 10 features (random forest importance):")
print(importance.head(10).round(3))

# Predictions for every ML row, saved to Postgres
preds = df[["fact_id", "split"]].copy()
preds["actual"] = df["lmi_lending_share"]
preds["predicted"] = chosen.predict(df[feature_cols])
preds["error"] = preds["actual"] - preds["predicted"]
preds["model_name"] = "random_forest"
print("Average miss by split (train looks better than it is):")
print(preds["error"].abs().groupby(preds["split"]).mean().round(3))
preds.to_csv("data/clean/predictions.csv", index=False)

conn = psycopg2.connect(**DB_CONFIG)
cur = conn.cursor()
cur.execute("TRUNCATE predictions CASCADE")
with open("data/clean/predictions.csv") as f:
    cur.copy_expert("COPY predictions (fact_id, split, actual, predicted, error, model_name) FROM STDIN WITH CSV HEADER", f)
print(f"Saved {cur.rowcount} rows to the predictions table")
conn.commit()
conn.close()