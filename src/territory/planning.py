"""Targets and headcount. Plain sums, with every assumption passed in and visible."""

from collections.abc import Mapping
from dataclasses import dataclass

import pandas as pd

from territory.paths import REFERENCE


def share_target(potential: Mapping, target: float) -> pd.DataFrame:
    """Split a company target by potential, beside giving everyone the same number."""
    total = sum(potential.values())
    if not target > 0:
        raise ValueError("The company target must be more than zero.")
    if not total > 0:
        raise ValueError("There is no potential to share the target by.")
    equal = target / len(potential)
    rows = []
    for rep, value in potential.items():
        fair = target * value / total
        rows.append(
            {
                "rep": rep,
                "share_of_potential": value / total,
                "target_by_potential": fair,
                "same_for_everyone": equal,
                "difference": fair - equal,
            }
        )
    return pd.DataFrame(rows)


@dataclass(frozen=True)
class Workday:
    """Assumptions about one rep. They are ours, not facts."""

    visits_per_day: float = 8
    selling_days: float = 200
    share_covered: float = 1.0  # how many of the clinics you plan to visit at all

    @property
    def visits_per_year(self) -> float:
        return self.visits_per_day * self.selling_days


def read_visits() -> pd.DataFrame:
    """How often each size of clinic is visited, with a reason for each."""
    return pd.read_csv(REFERENCE / "visits.csv").set_index("size_group")


def visits_needed(clinics: Mapping[str, float], visits: Mapping[str, float], workday: Workday) -> float:
    """Visits a year. Both mappings use the size group as the key."""
    missing = sorted(set(clinics) - set(visits))
    if missing:
        raise ValueError(f"Say how often to visit: {', '.join(missing)}.")
    return sum(count * visits[group] for group, count in clinics.items()) * workday.share_covered


def reps_needed(clinics: Mapping[str, float], visits: Mapping[str, float], workday: Workday) -> float:
    """Reps needed, not rounded. 7.2 means seven full reps and a fifth of another."""
    if not workday.visits_per_year > 0:
        raise ValueError("A rep must be able to make at least some visits.")
    return visits_needed(clinics, visits, workday) / workday.visits_per_year
