-- Data checks. "problems" must be 0 for every check except the last one,
-- which is a known gap we publish.
SELECT 'areas with no rep' AS check_name, COUNT(*) AS problems
FROM (SELECT DISTINCT plan_id FROM assignments) AS p
CROSS JOIN (SELECT area_id FROM areas WHERE in_study) AS a
LEFT JOIN assignments AS s ON s.plan_id = p.plan_id AND s.area_id = a.area_id
WHERE s.rep_id IS NULL

UNION ALL
SELECT 'areas with two reps', COUNT(*)
FROM (
    SELECT plan_id, area_id FROM assignments GROUP BY plan_id, area_id HAVING COUNT(*) > 1
)

UNION ALL
SELECT 'areas in a plan but outside the study', COUNT(*)
FROM assignments AS s
JOIN areas AS a ON a.area_id = s.area_id
WHERE NOT a.in_study

UNION ALL
SELECT 'duplicate clinic IDs', COUNT(*) - COUNT(DISTINCT clinic_id) FROM clinics

UNION ALL
SELECT 'clinics in an area outside the study', COUNT(*)
FROM active_clinics AS c
JOIN areas AS a ON a.area_id = c.area_id
WHERE NOT a.in_study

UNION ALL
SELECT 'clinics with no area', COUNT(*) FROM active_clinics WHERE area_id IS NULL;
