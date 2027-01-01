-- Open applications by status: how many, and how long they have waited.
SELECT
    a.status,
    COUNT(*)                                            AS open_count,
    ROUND(AVG(CURRENT_DATE - a.submitted_on), 1)::float AS average_age_days,
    MAX(CURRENT_DATE - a.submitted_on)                  AS oldest_age_days
FROM applications AS a
WHERE a.status IN ('SUBMITTED', 'IN_REVIEW', 'INFO_REQUESTED', 'RECOMMENDED')
GROUP BY a.status
ORDER BY average_age_days DESC;
