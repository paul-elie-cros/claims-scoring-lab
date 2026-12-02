-- Loss ratio by client company over the last year, worst first.
-- Companies with fewer than 50 members are left out: their ratio is mostly noise.
WITH member_year AS (
    SELECT p.member_id, p.premium, COALESCE(SUM(c.amount), 0) AS paid
    FROM premiums p
    LEFT JOIN claims c ON c.member_id = p.member_id AND c.year = p.year
    WHERE p.year = 2025
    GROUP BY p.member_id, p.premium
)
SELECT
    co.company_id,
    co.sector,
    COUNT(*)                                   AS members,
    ROUND(SUM(my.premium))                     AS premiums,
    ROUND(SUM(my.paid))                        AS claims,
    ROUND(SUM(my.paid) / SUM(my.premium), 3)   AS loss_ratio
FROM member_year my
JOIN members m   ON m.member_id = my.member_id
JOIN companies co ON co.company_id = m.company_id
GROUP BY co.company_id, co.sector
HAVING COUNT(*) >= 50
ORDER BY loss_ratio DESC
LIMIT 15;
