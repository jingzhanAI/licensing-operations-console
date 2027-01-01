-- Active licenses expiring in each of the next 12 months, by license type.
SELECT
    TO_CHAR(l.expires_on, 'YYYY-MM')                AS month,
    COUNT(*)                                        AS total,
    SUM(CASE WHEN l.type_code = 'AGT' THEN 1 ELSE 0 END) AS sales_agent,
    SUM(CASE WHEN l.type_code = 'BRK' THEN 1 ELSE 0 END) AS broker,
    SUM(CASE WHEN l.type_code = 'INS' THEN 1 ELSE 0 END) AS property_inspector
FROM licenses AS l
WHERE l.status = 'ACTIVE'
  AND l.expires_on >= CURRENT_DATE
  AND l.expires_on < CURRENT_DATE + INTERVAL '12 months'
GROUP BY TO_CHAR(l.expires_on, 'YYYY-MM')
ORDER BY month;
