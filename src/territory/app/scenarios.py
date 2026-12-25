"""What would happen to the plan if something changed? Used by the "What if" part of the app."""

import numpy as np
import pandas as pd

from territory.app.case import Case
from territory.events import big_hospital_closes, hand_over, make_room, one_type_shrinks
from territory.measures import gap, territory_totals
from territory.study import Study

VERSIONS_OF_THE_TRUTH = 1000


def a_rep_leaves(study: Study, case: Case, plan: dict[int, int], leaver: int) -> float:
    after = hand_over(study.graph, case.points, plan, leaver)
    return gap(territory_totals(after, case.points).values())


def a_rep_joins(study: Study, case: Case, plan: dict[int, int]) -> float:
    try:
        after = make_room(study.graph, case.points, case.clinics, plan)
    except ValueError:  # every rep has a single area
        return float("nan")
    return gap(territory_totals(after, case.points).values())


def events(study: Study, case: Case, plans: dict[str, dict[int, int]]) -> pd.DataFrame:
    """The gap after each event, for each plan."""
    rows = []
    if len(case.reps) > 2:
        for number, name in enumerate(case.reps):
            found = {title: a_rep_leaves(study, case, plan, number) for title, plan in plans.items()}
            rows.append({"If this happens": f"{name} leaves", **found})
    rows.append({"If this happens": "A new rep joins", **{t: a_rep_joins(study, case, p) for t, p in plans.items()}})
    if case.is_example:
        for event in (big_hospital_closes, one_type_shrinks):
            by_plan = {title: dict(event(study, plan)) for title, plan in plans.items()}
            cases = list(next(iter(by_plan.values())))
            if event is big_hospital_closes:  # one row: the case that hurts each plan most, as on the results page
                rows.append({"If this happens": "The worst single large hospital closes",
                             **{t: max(found.values()) for t, found in by_plan.items()}})
            else:
                labels = {"hospital_large": "Large hospitals", "small": "Small clinics and pharmacies",
                          "polyclinic": "Polyclinics", "medium": "General and dental clinics"}
                rows += [
                    {"If this happens": f"{label} are worth half as much",
                     **{t: found[f"{group} counts for half"] for t, found in by_plan.items()}}
                    for group, label in labels.items()
                ]
    return pd.DataFrame(rows)


def wrong_numbers(case: Case, plans: dict[str, dict[int, int]], error: float) -> pd.DataFrame:
    """The gap if each area's potential is wrong by about this much, at random."""
    areas = sorted(case.points)
    values = np.array([case.points[area] for area in areas])
    sigma = np.sqrt(np.log(1 + error**2))
    factors = np.random.default_rng(1).lognormal(-(sigma**2) / 2, sigma, (VERSIONS_OF_THE_TRUTH, len(areas)))
    truths = values * factors
    rows, found = [], {}
    for title, plan in plans.items():
        owner = np.array([plan[area] for area in areas])
        totals = np.stack([truths[:, owner == rep].sum(axis=1) for rep in sorted(set(owner))], axis=1)
        found[title] = (totals.max(axis=1) - totals.min(axis=1)) / totals.mean(axis=1)
        rows.append(
            {
                "Plan": title,
                "Gap if our numbers are right": gap(territory_totals(plan, case.points).values()),
                "Typical gap": float(np.median(found[title])),
                "Bad case (1 in 10 is worse)": float(np.percentile(found[title], 90)),
            }
        )
    first, last = list(found)[0], list(found)[-1]
    table = pd.DataFrame(rows)
    table.attrs["still_fairer"] = float(np.mean(found[last] < found[first]))
    return table
