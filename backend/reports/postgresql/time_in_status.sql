-- Average hours an application spends in each status before it moves on.
-- Built from the audit log: each status change is paired with the next one.
WITH status_changes AS (
    SELECT
        entity_id,
        to_status,
        occurred_at,
        LEAD(occurred_at) OVER (
            PARTITION BY entity_id
            ORDER BY event_id
        ) AS left_at
    FROM audit_events
    WHERE entity_type = 'APPLICATION'
      AND action <> 'update_checks'      -- edits that do not change the status
)
SELECT
    to_status                                                             AS status,
    COUNT(*)                                                              AS completed_visits,
    ROUND(AVG(EXTRACT(EPOCH FROM left_at - occurred_at) / 3600), 1)::float AS average_hours
FROM status_changes
WHERE left_at IS NOT NULL
GROUP BY to_status
ORDER BY average_hours DESC;
