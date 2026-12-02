-- One row per member and year, built from the raw tables.
-- The model uses the previous year's columns (prior_*) to predict whether the
-- member has a large claim (>= 5,000 EUR) in the current year.
WITH yearly AS (
    SELECT
        member_id,
        year,
        COUNT(*)                                          AS n_claims,
        SUM(amount)                                       AS total_cost,
        MAX(CASE WHEN guarantee = 'hospital' THEN 1 ELSE 0 END) AS had_hospital,
        MAX(CASE WHEN amount >= 5000 THEN 1 ELSE 0 END)   AS had_large
    FROM claims
    GROUP BY member_id, year
)
SELECT
    p.member_id,
    p.year,
    m.age_2023 + (p.year - 2023)                 AS age,
    m.sex,
    m.plan,
    co.sector,
    co.n_members                                 AS company_size,
    COALESCE(y_prev.n_claims, 0)                 AS prior_n_claims,
    COALESCE(y_prev.total_cost, 0)               AS prior_cost,
    COALESCE(y_prev.had_hospital, 0)             AS prior_hospital,
    COALESCE(y_prev.had_large, 0)                AS prior_large,
    COALESCE(y_now.had_large, 0)                 AS large_claim
FROM premiums p
JOIN members m    ON m.member_id = p.member_id
JOIN companies co ON co.company_id = m.company_id
LEFT JOIN yearly y_prev ON y_prev.member_id = p.member_id AND y_prev.year = p.year - 1
LEFT JOIN yearly y_now  ON y_now.member_id  = p.member_id AND y_now.year  = p.year
WHERE p.year > 2023;
