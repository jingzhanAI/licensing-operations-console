-- SQL Server version of ../postgresql/time_in_status.sql.
-- Average hours an application spends in each status before it moves on.
WITH status_changes AS (
    SELECT
        entity_id,
        to_status,
        occurred_at,
        LEAD(occurred_at) OVER (
            PARTITION BY entity_id
            ORDER BY event_id
        ) AS left_at
    FROM dbo.audit_events
    WHERE entity_type = 'APPLICATION'
      AND action <> 'update_checks'      -- edits that do not change the status
)
SELECT
    to_status                                                                     AS status,
    COUNT(*)                                                                      AS completed_visits,
    CAST(AVG(DATEDIFF(MINUTE, occurred_at, left_at) / 60.0) AS decimal(10, 1))    AS average_hours
FROM status_changes
WHERE left_at IS NOT NULL
GROUP BY to_status
ORDER BY average_hours DESC;
