-- SQL Server version of ../postgresql/pipeline_aging.sql.
-- Open applications by status: how many, and how long they have waited.
DECLARE @today date = CAST(GETDATE() AS date);

SELECT
    a.status,
    COUNT(*)                                                                   AS open_count,
    -- DATEDIFF returns int, and AVG of int drops the decimals, so cast first.
    CAST(AVG(CAST(DATEDIFF(DAY, a.submitted_on, @today) AS decimal(10, 2))) AS decimal(10, 1))
                                                                               AS average_age_days,
    MAX(DATEDIFF(DAY, a.submitted_on, @today))                                 AS oldest_age_days
FROM dbo.applications AS a
WHERE a.status IN ('SUBMITTED', 'IN_REVIEW', 'INFO_REQUESTED', 'RECOMMENDED')
GROUP BY a.status
ORDER BY average_age_days DESC;
