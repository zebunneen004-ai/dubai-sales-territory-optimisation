"""Turn clinic type into potential points. These are assumptions, not sales figures."""

import pandas as pd

from territory.load import DataError
from territory.paths import REFERENCE

TOTAL_POINTS = 1000  # all of Dubai adds up to this
MAIN = "main"
WITH_AEX = "with_aex"
VERSIONS = {
    MAIN: "Main weights",
    "equal": "Every facility the same (side check)",
    "bigger_gap": "Much bigger gap between small and large",
    "no_big_hospitals": "Hospitals over 100 beds left out",
    "capped": "No facility above a small hospital",
    WITH_AEX: "Facilities with the unexplained status added",
}


def read_weights() -> pd.DataFrame:
    """Each size group with its weights, including the versions worked out from the main one."""
    weights = pd.read_csv(REFERENCE / "weights.csv").set_index("size_group")
    weights["no_big_hospitals"] = weights[MAIN].where(weights.index != "hospital_large", 0.0)
    weights["capped"] = weights[MAIN].clip(upper=weights.loc["hospital_small", MAIN])
    weights[WITH_AEX] = weights[MAIN]
    return weights


def add_size_group(clinics: pd.DataFrame) -> pd.DataFrame:
    """Add size_group from clinic_type. An unknown type stops with a message."""
    types = pd.read_csv(REFERENCE / "clinic_types.csv")
    sized = clinics.assign(
        size_group=clinics["clinic_type"].map(dict(types.itertuples(index=False)))
    )
    unknown = sorted(sized.loc[sized["size_group"].isna(), "clinic_type"].unique())
    if unknown:
        raise DataError(f"Add these clinic types to clinic_types.csv: {', '.join(unknown)}.")
    return sized


def points_by_area(counts: pd.DataFrame, version: str = MAIN) -> pd.Series:
    """Potential points for each area, scaled so all of Dubai adds up to 1,000.

    counts has one row per area, status and size group, with the number of clinics.
    """
    if version != WITH_AEX:
        counts = counts[counts["status"] == "FAC_ACT"]
    size = counts["size_group"].map(read_weights()[version])
    if size.isna().any():
        unknown = sorted(counts.loc[size.isna(), "size_group"].astype(str).unique())
        raise DataError(f"These size groups have no weight: {', '.join(unknown)}.")
    if counts["clinics"].isna().any() or counts["area_id"].isna().any():
        raise DataError("A count of clinics or its area is missing.")
    points = counts["clinics"] * size
    if not points.sum() > 0:
        raise DataError("There is no potential anywhere, so nothing can be compared.")
    per_area = points.groupby(counts["area_id"]).sum()
    return per_area * TOTAL_POINTS / per_area.sum()
