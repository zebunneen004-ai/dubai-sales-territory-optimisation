"""Turn clinic type into potential points. These are assumptions, not sales figures."""

import pandas as pd

from territory.load import DataError
from territory.paths import REFERENCE

TOTAL_POINTS = 1000  # all of Dubai adds up to this
MAIN = "main"


def read_types() -> pd.DataFrame:
    """Each clinic type with its size group."""
    return pd.read_csv(REFERENCE / "clinic_types.csv")


def read_weights() -> pd.DataFrame:
    """Each size group with its weights, including the two versions worked out from the main one."""
    weights = pd.read_csv(REFERENCE / "weights.csv").set_index("size_group")
    weights["no_big_hospitals"] = weights[MAIN].where(weights.index != "hospital_large", 0.0)
    weights["capped"] = weights[MAIN].clip(upper=weights.loc["hospital_small", MAIN])
    return weights


VERSIONS = {
    MAIN: "Main weights",
    "equal": "Every clinic the same (side check)",
    "bigger_gap": "Much bigger gap between small and large",
    "no_big_hospitals": "Hospitals over 100 beds left out",
    "capped": "No clinic above a small hospital",
}


def add_size_group(clinics: pd.DataFrame) -> pd.DataFrame:
    """Add size_group from clinic_type. An unknown type stops with a message."""
    groups = dict(read_types().itertuples(index=False))
    sized = clinics.assign(size_group=clinics["clinic_type"].map(groups))
    unknown = sorted(sized.loc[sized["size_group"].isna(), "clinic_type"].unique())
    if unknown:
        raise DataError(f"Add these clinic types to clinic_types.csv: {', '.join(unknown)}.")
    return sized


def points_per_area(clinics: pd.DataFrame, version: str = MAIN) -> pd.Series:
    """Potential points for each area, scaled so everything adds up to 1,000."""
    weight = clinics["size_group"].map(read_weights()[version])
    per_area = weight.groupby(clinics["area_id"]).sum()
    return per_area * TOTAL_POINTS / per_area.sum()
