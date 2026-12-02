-- Loss ratio (claims paid / premiums) by plan and year.
SELECT
    p.year,
    m.plan,
    COUNT(DISTINCT p.member_id)              AS members,
    ROUND(SUM(p.premium))                    AS premiums,
    ROUND(COALESCE(SUM(c.paid), 0))          AS claims,
    ROUND(COALESCE(SUM(c.paid), 0) / SUM(p.premium), 3) AS loss_ratio
FROM premiums p
JOIN members m ON m.member_id = p.member_id
LEFT JOIN (
    SELECT member_id, year, SUM(amount) AS paid
    FROM claims
    GROUP BY member_id, year
) c ON c.member_id = p.member_id AND c.year = p.year
GROUP BY p.year, m.plan
ORDER BY p.year, m.plan;
