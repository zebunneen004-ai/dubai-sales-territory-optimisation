-- How many clinics and how much potential does each area have?
-- Potential is scaled so that all placed clinics add up to 1,000 points.
SELECT
    a.area_id,
    a.name,
    COUNT(c.clinic_id) AS clinics,
    COALESCE(SUM(c.size_weight), 0) * 1000
        / (SELECT SUM(size_weight) FROM active_clinics WHERE area_id IS NOT NULL) AS potential
FROM areas AS a
LEFT JOIN active_clinics AS c ON c.area_id = a.area_id
WHERE a.in_study
GROUP BY a.area_id, a.name
ORDER BY potential DESC, a.area_id;
