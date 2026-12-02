"""Simulate a small employer health portfolio and store it in SQLite.

Everything here is made up. The point is to have tables that look like what
an insurer keeps (companies, members, premiums, claims) so the SQL and the
scoring model can be written against something realistic.
"""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
YEARS = [2023, 2024, 2025]
N_COMPANIES = 200
OUT = Path(__file__).resolve().parents[1] / "data" / "claims.db"

SECTORS = ["services", "industry", "tech", "retail", "public"]
SECTOR_AGE = {"services": 38, "industry": 43, "tech": 33, "retail": 36, "public": 45}
SECTOR_RISK = {"services": 0.0, "industry": 0.3, "tech": -0.15, "retail": 0.05, "public": 0.1}

PLANS = ["basic", "standard", "premium"]
PLAN_PREMIUM = {"basic": 640, "standard": 760, "premium": 1150}
PLAN_REIMB = {"basic": 0.8, "standard": 1.0, "premium": 1.2}

# guarantee: (yearly frequency, log-mean of amount, log-sd of amount)
GUARANTEES = {
    "dental": (0.8, 4.3, 0.7),
    "optical": (0.25, 5.0, 0.5),
    "gp_specialist": (2.5, 3.7, 0.4),
    "pharmacy": (4.0, 3.2, 0.7),
}
HOSPITAL = (0.05, 7.8, 1.1)


def build(rng):
    companies = pd.DataFrame({
        "company_id": np.arange(1, N_COMPANIES + 1),
        "sector": rng.choice(SECTORS, N_COMPANIES, p=[0.3, 0.2, 0.2, 0.2, 0.1]),
        "n_members": np.clip(rng.lognormal(3.9, 0.8, N_COMPANIES).astype(int), 15, 600),
    })

    rows = []
    for c in companies.itertuples():
        age = np.clip(rng.normal(SECTOR_AGE[c.sector], 10, c.n_members), 20, 64).astype(int)
        rows.append(pd.DataFrame({
            "company_id": c.company_id,
            "age_2023": age,
            "sex": rng.choice(["F", "M"], c.n_members),
            "plan": rng.choice(PLANS, c.n_members, p=[0.4, 0.45, 0.15]),
        }))
    members = pd.concat(rows, ignore_index=True)
    members.insert(0, "member_id", np.arange(1, len(members) + 1))
    # a persistent personal risk level, hidden from the model
    members["frailty"] = rng.normal(0, 0.8, len(members))
    return companies, members


def simulate_claims(rng, companies, members):
    sector = companies.set_index("company_id")["sector"]
    m = members.merge(sector.rename("sector"), left_on="company_id", right_index=True)
    claims, premiums = [], []
    for y in YEARS:
        age = m["age_2023"] + (y - 2023)
        prem = m["plan"].map(PLAN_PREMIUM) * (1 + 0.012 * (age - 40))
        premiums.append(pd.DataFrame({"member_id": m["member_id"], "year": y, "premium": prem.round(2)}))
        reimb = m["plan"].map(PLAN_REIMB).to_numpy()
        age_eff = np.exp(0.015 * (age - 40)).to_numpy()
        for g, (freq, mu, sd) in GUARANTEES.items():
            lam = freq * age_eff * np.exp(0.3 * m["frailty"].to_numpy())
            n = rng.poisson(lam)
            idx = np.repeat(np.arange(len(m)), n)
            amt = rng.lognormal(mu, sd, len(idx)) * reimb[idx]
            claims.append(pd.DataFrame({"member_id": m["member_id"].to_numpy()[idx],
                                        "year": y, "guarantee": g, "amount": amt.round(2)}))
        f, mu, sd = HOSPITAL
        risk = m["sector"].map(SECTOR_RISK).to_numpy()
        lam = f * np.exp(0.035 * (age - 40).to_numpy() + risk + m["frailty"].to_numpy())
        n = rng.poisson(lam)
        idx = np.repeat(np.arange(len(m)), n)
        amt = rng.lognormal(mu, sd, len(idx)) * reimb[idx]
        claims.append(pd.DataFrame({"member_id": m["member_id"].to_numpy()[idx],
                                    "year": y, "guarantee": "hospital", "amount": amt.round(2)}))
    claims = pd.concat(claims, ignore_index=True)
    claims.insert(0, "claim_id", np.arange(1, len(claims) + 1))
    return claims, pd.concat(premiums, ignore_index=True)


def main():
    rng = np.random.default_rng(SEED)
    companies, members = build(rng)
    claims, premiums = simulate_claims(rng, companies, members)

    OUT.parent.mkdir(exist_ok=True)
    if OUT.exists():
        OUT.unlink()
    with sqlite3.connect(OUT) as con:
        companies.to_sql("companies", con, index=False)
        # frailty stays out of the database: an insurer would not observe it
        members.drop(columns="frailty").to_sql("members", con, index=False)
        premiums.to_sql("premiums", con, index=False)
        claims.to_sql("claims", con, index=False)
        con.execute("CREATE INDEX ix_claims_member_year ON claims(member_id, year)")
    print(f"{len(companies)} companies, {len(members)} members, {len(claims)} claims -> {OUT}")


if __name__ == "__main__":
    main()
