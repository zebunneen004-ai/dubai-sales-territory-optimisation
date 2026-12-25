"""What does each extra move buy? Runs the optimiser on the three Dubai plans.

Run it with:  python -m territory.tradeoff   (after python -m territory.rank, about 15 minutes)
"""

import json
from concurrent.futures import ProcessPoolExecutor

import networkx as nx
import numpy as np
import pandas as pd

from territory.estimate import VERSIONS
from territory.local_search import search
from territory.measures import gap, spread, territory_totals
from territory.moves import Fix, simple_fixes
from territory.neighbours import distance_km
from territory.optimise import BestPlan, solve_one, tidy
from territory.paths import RESULTS
from territory.plans import PLAN_NAMES, furthest_from_average
from territory.sample import share_fairer
from territory.study import Study, load_study
from territory.suggest import PASS_MARK, REPS, STRICT_LIMIT, sampled_gaps, study_city

MOST_MOVES = 10
SECONDS = 120
STOP_BELOW = 0.05  # stop when the next move removes less than this share of today's gap
CLINIC_LIMITS = (50, 100, 200)


def travel_km(study: Study, plan: dict[int, int]) -> float:
    """Average straight-line distance from a rep's home to their clinics, one clinic at a time."""
    homes = study.homes[REPS]
    total = sum(
        study.clinics[area] * distance_km(study.graph, area, homes[rep]) for area, rep in plan.items()
    )
    return total / sum(study.clinics.values())


def where_to_stop(gaps: list[float]) -> int:
    """The first number of moves where one more removes less than 5% of today's gap."""
    for moves in range(len(gaps) - 1):
        if gaps[moves] - gaps[moves + 1] < STOP_BELOW * gaps[0]:
            return moves
    return len(gaps) - 1


def _solve(task: tuple[str, int, float]) -> BestPlan:
    name, moves, clinics = task
    study = load_study()
    city, plan = study_city(study), study.plans[f"{name}-{REPS}"]
    start = search(city, plan, moves, clinics)[moves]
    return solve_one(city, plan, moves, clinics, start, SECONDS)


def read_moves(text: str) -> dict[int, int]:
    """'366>1; 367>1' as {area: new rep}."""
    pairs = (move.split(">") for move in text.split("; ") if move)
    return {int(area): int(rep) for area, rep in pairs}


def read_tradeoff() -> pd.DataFrame:
    """The saved table. An empty clinic_limit means no limit, and only the best plans have a lowest_possible."""
    table = pd.read_csv(RESULTS / "tradeoff.csv", keep_default_na=False)
    return table.assign(lowest_possible=pd.to_numeric(table["lowest_possible"]))


def follows_rules(study: Study, plan: dict[int, int], fix: Fix) -> bool:
    city = study_city(study)
    low, high = city.work_range(REPS)
    inside = all(low <= work <= high for work in territory_totals(fix.plan, city.work).values())
    whole = all(
        nx.is_connected(city.graph.subgraph([a for a, r in fix.plan.items() if r == rep]))
        for rep in range(REPS)
    )
    return inside and whole and set(fix.plan) == set(plan) and set(fix.plan.values()) == set(plan.values())


def _row(study: Study, name: str, method: str, allowed: int, clinics: float, fix: Fix, low: float) -> dict:
    return {
        "plan": name,
        "method": method,
        "moves_allowed": allowed,
        "clinic_limit": "" if clinics == float("inf") else int(clinics),
        "gap": fix.gap,
        "lowest_possible": low,
        "proven": fix.gap <= low + 1e-6,
        "spread": spread(territory_totals(fix.plan, study.points()).values()),
        "less_fair_than": share_fairer(sampled_gaps(), fix.gap),
        "less_fair_than_strict": share_fairer(sampled_gaps(STRICT_LIMIT), fix.gap),
        "areas_moved": len(fix.change),
        "clinics_moved": int(fix.clinics_moved),
        "points_share_moved": fix.points_moved / 1000,
        "furthest_from_average_clinics": furthest_from_average(fix.plan, study.clinics),
        "average_km": travel_km(study, fix.plan),
        "moves": "; ".join(f"{area}>{rep}" for area, rep in fix.change),
    }


def _other_weights(study: Study, table: pd.DataFrame, stops: dict[str, int]) -> pd.DataFrame:
    """Does the recommended change still help if the estimates are different?"""
    rows = []
    for name, stop in stops.items():
        plan = study.plans[f"{name}-{REPS}"]
        line = table.query("plan == @name and method == 'best' and clinic_limit == '' and moves_allowed == @stop")
        after = {**plan, **read_moves(line["moves"].iloc[0])}
        for version in VERSIONS:
            points = study.points(version)
            before_gap, after_gap = (gap(territory_totals(p, points).values()) for p in (plan, after))
            rows.append(
                {"plan": name, "version": version, "before": before_gap, "after": after_gap,
                 "cut": 1 - after_gap / before_gap}
            )
    return pd.DataFrame(rows)


def main() -> None:
    study = load_study()
    city = study_city(study)
    tasks = [(name, moves, float("inf")) for name in PLAN_NAMES for moves in range(1, MOST_MOVES + 1)]
    limited = [(name, MOST_MOVES, clinics) for name in PLAN_NAMES for clinics in CLINIC_LIMITS]
    with ProcessPoolExecutor() as pool:
        solved = dict(zip(tasks + limited, pool.map(_solve, tasks + limited)))

    rows, broken = [], 0
    improvements, differences = [], []
    stops = {}
    for name in PLAN_NAMES:
        plan = study.plans[f"{name}-{REPS}"]
        simple = simple_fixes(city, plan, MOST_MOVES)
        today = BestPlan(0, simple[0], simple[0].gap)
        best = tidy([today] + [solved[name, moves, float("inf")] for moves in range(1, MOST_MOVES + 1)])
        stops[name] = where_to_stop([answer.fix.gap for answer in best])
        for answer, plain in zip(best, simple):
            allowed = answer.moves_allowed
            rows.append(_row(study, name, "best", allowed, float("inf"), answer.fix, answer.lowest_possible))
            rows.append(_row(study, name, "simple", allowed, float("inf"), plain, float("nan")))
            broken += not follows_rules(study, plan, answer.fix)
            if allowed >= 2:
                improvements.append(1 - answer.fix.gap / plain.gap)
                differences.append(plain.gap - answer.fix.gap)
        for clinics in CLINIC_LIMITS:
            answer = solved[name, MOST_MOVES, clinics]
            rows.append(_row(study, name, "best", MOST_MOVES, clinics, answer.fix, answer.lowest_possible))
            broken += not follows_rules(study, plan, answer.fix) or answer.fix.clinics_moved > clinics

    table = pd.DataFrame(rows)
    table.to_csv(RESULTS / "tradeoff.csv", index=False, float_format="%.6g", lineterminator="\n")
    stage_one = pd.read_csv(RESULTS / "fixes.csv", keep_default_na=False).query("method == 'best'")
    ours = table[(table["method"] == "best") & (table["clinic_limit"] == "")]
    same = [
        abs(
            float(stage_one.query("plan == @name and allowed == @text")["gap"].iloc[0])
            - float(ours.query("plan == @name and moves_allowed == @moves")["gap"].iloc[0])
        ) < 1e-5
        for name in PLAN_NAMES
        for moves in (1, 2, 3)
        for text in [f"{moves} moves"]
    ]
    _other_weights(study, table, stops).to_csv(
        RESULTS / "fix_other_weights.csv", index=False, float_format="%.6g", lineterminator="\n"
    )
    checks = {
        "matches_stage_one_search": all(same),
        "plans_breaking_a_rule": int(broken),
        "average_improvement": float(np.mean(improvements)),
        "median_improvement": float(np.median(improvements)),
        "average_difference_in_gap": float(np.mean(differences)),
        "ours_wins": float(np.mean([d > 1e-9 for d in differences])),
        "pass_mark": PASS_MARK,
        "passed": float(np.mean(improvements)) >= PASS_MARK,
        "answers_proven": int(ours["proven"].sum()) - len(PLAN_NAMES),
        "answers": len(tasks),
        "where_to_stop": stops,
        "seconds_allowed": SECONDS,
    }
    (RESULTS / "tradeoff_checks.json").write_text(json.dumps(checks, indent=2) + "\n", encoding="utf-8")
    print(table.drop(columns="moves").round(3).to_string(index=False))
    print(json.dumps(checks, indent=2))


if __name__ == "__main__":
    main()
