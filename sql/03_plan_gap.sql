-- The gap for every plan: richest territory minus poorest, divided by the average.
WITH area_weight AS (
    SELECT area_id, SUM(size_weight) AS weight
    FROM active_clinics
    WHERE area_id IS NOT NULL
    GROUP BY area_id
),
territory AS (
    SELECT s.plan_id, s.rep_id, COALESCE(SUM(w.weight), 0) AS weight
    FROM assignments AS s
    LEFT JOIN area_weight AS w ON w.area_id = s.area_id
    GROUP BY s.plan_id, s.rep_id
)
SELECT
    plan_id,
    COUNT(*) AS reps,
    (MAX(weight) - MIN(weight)) / AVG(weight) AS gap,
    STDDEV_POP(weight) / AVG(weight) AS spread
FROM territory
GROUP BY plan_id
ORDER BY plan_id;
