-- Potential and workload for every territory in every plan.
SELECT
    s.plan_id,
    r.label AS rep,
    h.name AS lives_in,
    COUNT(DISTINCT s.area_id) AS areas,
    COUNT(c.clinic_id) AS clinics,
    COALESCE(SUM(c.size_weight), 0) * 1000
        / (SELECT SUM(size_weight) FROM active_clinics WHERE area_id IS NOT NULL) AS potential
FROM assignments AS s
JOIN reps AS r ON r.rep_id = s.rep_id
JOIN areas AS h ON h.area_id = r.home_area_id
LEFT JOIN active_clinics AS c ON c.area_id = s.area_id
GROUP BY s.plan_id, r.label, h.name
ORDER BY s.plan_id, r.label;
