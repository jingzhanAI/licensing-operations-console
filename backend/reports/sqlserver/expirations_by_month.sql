-- SQL Server version of ../postgresql/expirations_by_month.sql.
-- Active licenses expiring in each of the next 12 months, by license type.
DECLARE @today date = CAST(GETDATE() AS date);

SELECT
    CONVERT(char(7), l.expires_on, 126)                  AS month,
    COUNT(*)                                             AS total,
    SUM(CASE WHEN l.type_code = 'AGT' THEN 1 ELSE 0 END) AS sales_agent,
    SUM(CASE WHEN l.type_code = 'BRK' THEN 1 ELSE 0 END) AS broker,
    SUM(CASE WHEN l.type_code = 'INS' THEN 1 ELSE 0 END) AS property_inspector
FROM dbo.licenses AS l
WHERE l.status = 'ACTIVE'
  AND l.expires_on >= @today
  AND l.expires_on < DATEADD(MONTH, 12, @today)
GROUP BY CONVERT(char(7), l.expires_on, 126)
ORDER BY month;
