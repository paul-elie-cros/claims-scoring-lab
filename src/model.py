"""Predict which members will have a large claim (>= 5,000 EUR) next year.

Train on 2024 (features built from 2023), test on 2025 (features from 2024).
The split is by time, not random, because that is how the model would be used.
"""
import sqlite3
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)

NUM = ["age", "company_size", "prior_n_claims", "prior_cost", "prior_hospital", "prior_large"]
CAT = ["sex", "plan", "sector"]


def load():
    sql = (ROOT / "sql" / "04_member_year_features.sql").read_text()
    with sqlite3.connect(ROOT / "data" / "claims.db") as con:
        df = pd.read_sql(sql, con)
    df["log_prior_cost"] = np.log1p(df["prior_cost"])
    return df


def prep():
    return ColumnTransformer([
        ("num", StandardScaler(), [c if c != "prior_cost" else "log_prior_cost" for c in NUM]),
        ("cat", OneHotEncoder(drop="first"), CAT),
    ])


def decile_table(y, p):
    d = pd.DataFrame({"y": y.to_numpy(), "p": p})
    d["decile"] = pd.qcut(d["p"].rank(method="first"), 10, labels=range(1, 11))
    t = d.groupby("decile", observed=True).agg(members=("y", "size"), predicted=("p", "sum"), actual=("y", "sum"))
    t["actual_rate"] = (t["actual"] / t["members"]).round(4)
    t["lift"] = (t["actual_rate"] / d["y"].mean()).round(2)
    return t


def main():
    df = load()
    train, test = df[df.year == 2024], df[df.year == 2025]
    ytr, yte = train["large_claim"], test["large_claim"]
    print(f"train: {len(train)} rows, {ytr.mean():.2%} large | test: {len(test)} rows, {yte.mean():.2%} large")

    models = {
        "baseline (age only)": make_pipeline(
            ColumnTransformer([("a", StandardScaler(), ["age"])]), LogisticRegression()),
        "logistic regression": make_pipeline(prep(), LogisticRegression(max_iter=1000)),
        "decision tree (depth 4)": make_pipeline(prep(), DecisionTreeClassifier(max_depth=4, min_samples_leaf=100, random_state=0)),
        "gradient boosting": make_pipeline(prep(), HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, random_state=0)),
    }
    rows, preds = [], {}
    for name, mdl in models.items():
        mdl.fit(train, ytr)
        p = mdl.predict_proba(test)[:, 1]
        preds[name] = p
        rows.append({"model": name, "AUC": roc_auc_score(yte, p),
                     "avg_precision": average_precision_score(yte, p),
                     "brier": brier_score_loss(yte, p)})
    res = pd.DataFrame(rows).round(4)
    print("\nTest results (2025)\n" + res.to_string(index=False))
    print(f"(avg_precision of a model with no information would be about {yte.mean():.3f})")

    best = preds["logistic regression"]
    print("\nLogistic regression, test set by predicted-risk decile\n" + decile_table(yte, best).to_string())

    lr = models["logistic regression"]
    names = lr[0].get_feature_names_out()
    coef = pd.Series(lr[-1].coef_[0], index=names).sort_values()
    print("\nLogistic regression coefficients (standardised numeric inputs)\n" + coef.round(3).to_string())

    # expected vs actual large claims by age band and plan
    t = test.assign(pred=best, band=pd.cut(test["age"], [0, 30, 40, 50, 70], labels=["<=30", "31-40", "41-50", "51+"]))
    seg = t.groupby("band", observed=True).agg(members=("pred", "size"), predicted=("pred", "sum"), actual=("large_claim", "sum")).round(1)
    print("\nPredicted vs actual large claims by age band\n" + seg.to_string())

    # figures
    fig, ax = plt.subplots(figsize=(6, 4))
    d = decile_table(yte, best)
    ax.bar(d.index.astype(int), d["actual_rate"] * 100, color="#4c72b0")
    ax.axhline(yte.mean() * 100, color="grey", ls="--", lw=1, label="portfolio average")
    ax.set_xlabel("Predicted-risk decile (10 = highest)")
    ax.set_ylabel("Members with a large claim (%)")
    ax.set_title("Test year 2025: observed large-claim rate by decile")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG / "decile_lift.png", dpi=150)

    fig, ax = plt.subplots(figsize=(6, 4))
    coef.plot.barh(ax=ax, color="#55a868")
    ax.set_title("Logistic regression coefficients")
    ax.axvline(0, color="black", lw=0.8)
    fig.tight_layout()
    fig.savefig(FIG / "coefficients.png", dpi=150)
    res.to_csv(ROOT / "figures" / "model_comparison.csv", index=False)


if __name__ == "__main__":
    main()
