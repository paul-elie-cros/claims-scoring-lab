-- Where does the money go? Number of claims, average cost and share of total
-- cost by guarantee, plus how many claims are above 5,000 EUR.
SELECT
    guarantee,
    COUNT(*)                                              AS n_claims,
    ROUND(AVG(amount), 1)                                 AS avg_amount,
    ROUND(SUM(amount))                                    AS total_cost,
    ROUND(100.0 * SUM(amount) / (SELECT SUM(amount) FROM claims), 1) AS pct_of_cost,
    SUM(CASE WHEN amount >= 5000 THEN 1 ELSE 0 END)       AS claims_over_5k
FROM claims
GROUP BY guarantee
ORDER BY total_cost DESC;
