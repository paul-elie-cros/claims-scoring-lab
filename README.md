# claims-scoring-lab

[![pipeline](https://github.com/paul-elie-cros/claims-scoring-lab/actions/workflows/pipeline.yml/badge.svg)](https://github.com/paul-elie-cros/claims-scoring-lab/actions/workflows/pipeline.yml)

A small project I built after the Scoring course of my M2 (Economics of Global Risks, TSE). In the course we modelled default risk with logistic regression and trees. I wanted to try the same tools on something closer to insurance, so I took a health portfolio of employer clients and asked which members are likely to have a large claim next year.

**The data is simulated.** I do not have access to real claims, so `src/simulate.py` generates a fake portfolio: 200 client companies, 13,886 members and about 324,000 claims over 2023 to 2025. I wrote the rules, so the results say how the methods behave, not how real insurers' portfolios behave.

## What is in the repo

```
src/simulate.py      builds the portfolio and loads it into SQLite (data/claims.db)
sql/                 four queries: loss ratios, cost by guarantee, model features
src/run_sql.py       runs the exploratory queries and prints the tables
src/model.py         trains the models, prints results, saves the figures
figures/             decile chart, coefficients, model comparison
```

Tables in the database: `companies` (sector, size), `members` (age, sex, plan, company), `premiums` (one row per member and year) and `claims` (one row per claim, with guarantee and amount).

## Run it

```
pip install -r requirements.txt
python src/simulate.py
python src/run_sql.py
python src/model.py
```

The random seed is fixed, so you should get the same numbers as below.

## What the SQL shows

- **Cost is concentrated.** Hospital claims are 1% of all claims but 47.6% of the total cost. Every claim above 5,000 EUR is a hospital claim (730 of them). Pharmacy has 170,000 claims and 18.6% of cost.
- **Loss ratio by plan (2025).** Basic 0.95, standard 0.94, premium 0.71. The gap comes from the premiums I chose in the simulation, so I would not read anything into it.
- **Small companies are noisy.** The worst loss ratio in 2025 belongs to a 52-member company at 3.3. With so few people, one or two hospital stays move the ratio a lot. That is why query 2 ignores companies under 50 members.

## The model

**Target:** does the member have at least one claim of 5,000 EUR or more in a given year? That happens for 1.8% of member-years, about 250 members in each year.

**Inputs:** age, sex, plan, sector, company size, and the member's claims from the previous year (number of claims, total cost, hospital stay, large claim).

**Split:** trained on 2024 (inputs from 2023), tested on 2025 (inputs from 2024). I split by time because that is how a model like this would be used.

| Model | AUC | Average precision | Brier |
|---|---|---|---|
| Age only | 0.643 | 0.033 | 0.0179 |
| Logistic regression | 0.684 | 0.047 | 0.0178 |
| Decision tree (depth 4) | 0.656 | 0.039 | 0.0178 |
| Gradient boosting | 0.689 | 0.044 | 0.0178 |

A model with no information would score about 0.018 on average precision.

![Large-claim rate by predicted-risk decile](figures/decile_lift.png)

In the top decile of predicted risk, 5.6% of members had a large claim, against 1.8% overall. The top three deciles hold 149 of the 254 large claims in the test year, about 59%. In the bottom five deciles the rate is between 0.8% and 1.1%.

## What I noticed

- **The model is useful but not sharp.** An AUC of 0.68 ranks members better than age alone (0.64), and the top decile is worth looking at, but most large claims still come from members the model rated as ordinary. Large claims are rare and random, and part of the risk in my simulation is a personal trait the model never sees.
- **Gradient boosting barely beats logistic regression** (0.689 against 0.684), and the tree is worse. With 250 events a year there is not enough signal for a more flexible model to pay off.
- **Be careful with the coefficients.** The number of past claims has a positive coefficient and the log of their total cost has a negative one. The two inputs move together, so each coefficient alone tells you little. The model also gives a positive coefficient to male members, although I did not build any sex effect into the simulation, and a negative one to company size, which I did not build in either. That is what noise looks like with about 250 events, and it is a good reminder not to explain every coefficient.
- **Calibration by age band is decent.** Predicted and actual large claims are close for ages 41 and over (90 against 98, 69 against 74) and a bit too high for the 40 and under (about 102 predicted against 82 actual).

## Limits

- One simulated dataset, one seed. I did not test how stable the results are across seeds.
- Members stay in the portfolio for all three years, with no churn, and premiums do not change with experience.
- I only predict whether a large claim happens, not how large it is.
- No real insurer data, and no claim that these figures match any real one.

## Next

I take Extreme Risk Analysis in January. The hospital claims are the heavy tail here, so I want to fit a tail model to them and look at what a stop-loss or excess-of-loss cover would change. This is planned, not done.
