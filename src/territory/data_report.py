"""Count everything the data report claims, straight from the raw files.

Run it with:  python -m territory.data_report
"""

import json

import pandas as pd

from territory.load import (
    ACTIVE,
    ACTIVE_AEX,
    PLACEHOLDER_LONGITUDE,
    clean_name,
    only_file,
    read_clinics,
    read_communities,
)
from territory.paths import RAW, REFERENCE, RESULTS
from territory.place import UNPLACED, distance_to_named_area, place_clinics, read_aliases


def count_everything() -> dict:
    raw = pd.read_csv(
        only_file(RAW, "*.csv"), dtype=str, encoding="utf-8-sig", keep_default_na=False
    )
    communities = read_communities(only_file(RAW, "*.kml"))
    aliases = read_aliases(REFERENCE / "area_aliases.csv", set(communities["area_id"]))
    active_rows = raw[raw["status"] == ACTIVE]
    clinics = read_clinics(only_file(RAW, "*.csv"))
    placed = place_clinics(clinics, communities, aliases)
    apart = distance_to_named_area(placed, communities)
    has_area = placed[placed["placed_by"] != UNPLACED]
    lost = placed[placed["placed_by"] == UNPLACED]

    districts = (has_area["area_id"] // 10).value_counts()
    both = read_clinics(only_file(RAW, "*.csv"), (ACTIVE, ACTIVE_AEX))
    longitude = pd.to_numeric(raw["ycoordinate"], errors="coerce")
    arabic = active_rows["facilitynamearabic"].str.contains("[\u0600-\u06ff]")
    return {
        "rows_in_file": len(raw),
        "rows_active": len(active_rows),
        "repeated_active_rows": len(active_rows) - len(clinics),
        "active_clinics": len(clinics),
        "clinics_with_aex": len(both),
        "newest_row": raw["load_timestamp"].max()[:10],
        "active_rows_loaded_before_2025": int((clinics["loaded_at"] < "2025").sum()),
        "points_at_90_90": int((clinics["latitude"] == 90).sum()),
        "points_at_placeholder": int(
            ((clinics["longitude"] - PLACEHOLDER_LONGITUDE).abs() < 1e-6).sum()
        ),
        "placeholder_rows_all_statuses": int(((longitude - PLACEHOLDER_LONGITUDE).abs() < 1e-6).sum()),
        "usable_points": int(clinics["good_point"].sum()),
        "no_area_name": int((clinics["area_name"].map(clean_name) == "").sum()),
        "placed": len(has_area),
        "placed_share": len(has_area) / len(placed),
        "placed_by": {k: int(v) for k, v in placed["placed_by"].value_counts().items()},
        "checked_against_points": len(apart),
        "point_agrees_within_600m": float((apart < 600).mean()),
        "point_over_3km_away": int((apart > 3000).sum()),
        "healthcare_city_clinics": int((clinics["area_name"] == "Dubai Healthcare City").sum()),
        "unplaced": len(lost),
        "unplaced_by_area_name": {k or "(blank)": int(v) for k, v in lost["area_name"].value_counts().items()},
        "unplaced_by_type": {k: int(v) for k, v in lost["clinic_type"].value_counts().items()},
        "communities": len(communities),
        "communities_repaired": int(communities["was_repaired"].sum()),
        "communities_with_clinics": int(has_area["area_id"].nunique()),
        "major_districts": {
            f"{d}x": int(n) for d, n in districts.items() if n >= 0.02 * len(has_area)
        },
        "active_rows_with_arabic_names": int(arabic.sum()),
        "broken_arabic_names": int(
            active_rows["facilitynamearabic"].str.contains(r"\?|\ufffd", regex=True).sum()
        ),
    }


def main() -> None:
    numbers = count_everything()
    RESULTS.mkdir(exist_ok=True)
    text = json.dumps(numbers, indent=2, ensure_ascii=False)
    (RESULTS / "data_report.json").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
