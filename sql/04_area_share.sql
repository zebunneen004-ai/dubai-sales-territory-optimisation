-- Each area's share of its territory, and its rank inside that territory.
-- The window functions look across the other areas of the same territory
-- without collapsing the rows the way GROUP BY would.
WITH area_weight AS (
    SELECT s.plan_id, s.rep_id, s.area_id, COALESCE(SUM(c.size_weight), 0) AS weight
    FROM assignments AS s
    LEFT JOIN active_clinics AS c ON c.area_id = s.area_id
    GROUP BY s.plan_id, s.rep_id, s.area_id
)
SELECT
    w.plan_id,
    w.rep_id,
    a.name,
    w.weight / SUM(w.weight) OVER territory AS share_of_territory,
    RANK() OVER (PARTITION BY w.plan_id, w.rep_id ORDER BY w.weight DESC) AS rank_in_territory
FROM area_weight AS w
JOIN areas AS a ON a.area_id = w.area_id
WINDOW territory AS (PARTITION BY w.plan_id, w.rep_id)
ORDER BY w.plan_id, w.rep_id, rank_in_territory, a.name;
