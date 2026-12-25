"""Suggest moves for the Dubai plans, explain them, and test them against the simple fix.

Run it with:  python -m territory.suggest   (after python -m territory.rank)
"""

import json
import random
import time
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

import numpy as np
import pandas as pd

from territory.example import example_city
from territory.measures import areas_moved, spread, territory_totals
from territory.moves import City, Fix, best_fixes, in_order, simple_fixes
from territory.paths import RESULTS
from territory.plans import PLAN_NAMES
from territory.rank import MAIN_LIMIT, SEEDS, STEPS, load_run
from territory.sample import gaps, share_fairer, totals_by_plan
from territory.study import Study, load_study

REPS = 6
MOST_MOVES = 3
STRICT_LIMIT = 0.25  # the limit we would have liked, shown beside the main one
CLINIC_LIMITS = (25, 50, 100)
BACKGROUND_PLANS = 200
PASS_MARK = 0.10


def rep_name(rep: int) -> str:
    return f"Rep {'ABCDEFGHIJKLMNOPQRSTUVWXYZ'[rep]}"


def study_city(study: Study, limit: float = MAIN_LIMIT) -> City:
    return City(study.graph, study.points(), study.clinics, limit)


def explain(study: Study, plan: dict[int, int], fix: Fix) -> list[str]:
    """A plain reason for each move, in a workable order, using the totals before any move."""
    points = study.points()
    totals = territory_totals(plan, points)
    order = sorted(totals, key=totals.get)
    places = {order[-1]: "the richest territory", order[0]: "the poorest"}
    ranks = ("second", "third", "fourth", "fifth", "sixth", "seventh", "eighth")
    for position, rep in enumerate(reversed(order[1:-1])):
        places[rep] = f"the {ranks[position]} richest"
    sentences, moved = [], {}
    ordered, step_by_step = in_order(study_city(study), plan, fix.change)
    for area, rep in ordered:
        old = plan[area]
        clinics = study.clinics[area]
        if any(plan[other] == rep for other in study.graph[area]):
            border = f"It already borders {rep_name(rep)}."
        elif first := [study.names[n] for n in study.graph[area] if moved.get(n) == rep]:
            border = f"It borders {rep_name(rep)} once {first[0]} has moved."
        else:
            border = f"It borders {rep_name(rep)} once the other moves are made."
        if not step_by_step:
            border += " All the moves must happen together."
        moved[area] = rep
        sentences.append(
            f"{study.names[area]} goes from {rep_name(old)} to {rep_name(rep)}. "
            f"It moves {points[area]:.1f} points and {clinics} clinic{'' if clinics == 1 else 's'} "
            f"from {places[old]} ({totals[old]:.0f} points) to {places[rep]} ({totals[rep]:.0f}). "
            f"{border}"
        )
    return sentences


@lru_cache
def sampled_gaps(limit: float = MAIN_LIMIT) -> np.ndarray:
    """Gaps of all sampled plans with 6 reps at one workload limit."""
    points = load_study().points()
    found = []
    for seed in SEEDS:
        run = load_run(REPS, limit, seed)
        values = np.array([points[area] for area in run.areas])
        found.append(gaps(totals_by_plan(run.labels, values, REPS)))
    return np.concatenate(found)


def _fix_row(plan_name: str, kind: str, limit: str, study: Study, fix: Fix) -> dict:
    return {
        "plan": plan_name,
        "method": kind,
        "allowed": limit,
        "gap": fix.gap,
        "spread": spread(territory_totals(fix.plan, study.points()).values()),
        "less_fair_than": share_fairer(sampled_gaps(), fix.gap),
        "less_fair_than_strict": share_fairer(sampled_gaps(STRICT_LIMIT), fix.gap),
        "areas_moved": areas_moved(study.plans[f"{plan_name}-{REPS}"], fix.plan),
        "clinics_moved": int(fix.clinics_moved),
        "points_share_moved": fix.points_moved / 1000,
        "moves": "; ".join(f"{area}>{rep}" for area, rep in fix.change),
    }


def suggest_for_plan(plan_name: str) -> tuple[list[dict], list[dict], float]:
    """All suggestions for one everyday plan."""
    study = load_study()
    city, plan = study_city(study), study.plans[f"{plan_name}-{REPS}"]
    started = time.perf_counter()
    best = best_fixes(city, plan, MOST_MOVES)
    seconds = time.perf_counter() - started

    rows, reasons = [], []
    for number, (ours, simple) in enumerate(zip(best, simple_fixes(city, plan, MOST_MOVES))):
        rows.append(_fix_row(plan_name, "best", f"{number} moves", study, ours))
        rows.append(_fix_row(plan_name, "simple", f"{number} moves", study, simple))
        reasons += [
            {"plan": plan_name, "allowed": f"{number} moves", "reason": sentence}
            for sentence in explain(study, plan, ours)
        ]
    for clinics in CLINIC_LIMITS:
        fix = best_fixes(city, plan, MOST_MOVES, most_clinics=clinics)[-1]
        limit = f"{MOST_MOVES} moves and {clinics} clinics"
        rows.append(_fix_row(plan_name, "best", limit, study, fix))
        reasons += [
            {"plan": plan_name, "allowed": limit, "reason": sentence}
            for sentence in explain(study, plan, fix)
        ]
    return rows, reasons, seconds


def _improvements(city: City, plan: dict) -> dict[int, float]:
    """How much smaller our gap is than the simple fix's, for 2 and 3 moves."""
    ours, simple = best_fixes(city, plan, MOST_MOVES), simple_fixes(city, plan, MOST_MOVES)
    return {n: 1 - ours[n].gap / simple[n].gap if simple[n].gap > 0 else 0.0 for n in (2, 3)}


def _background_plan(number: int) -> dict[int, float]:
    """One plan from the sample, evenly spaced through the four runs."""
    study = load_study()
    per_run = BACKGROUND_PLANS // len(SEEDS)
    run = load_run(REPS, MAIN_LIMIT, SEEDS[number // per_run])
    labels = run.labels[(number % per_run + 1) * STEPS // per_run - 1]
    return _improvements(study_city(study), {a: int(r) for a, r in zip(run.areas, labels)})


def _random_example(seed: int) -> dict[int, float]:
    """The 12-area map with new made-up values, whole numbers from 1 to 9."""
    graph, _, current = example_city()
    dice = random.Random(seed)
    points = {area: dice.randint(1, 9) for area in sorted(graph)}
    return _improvements(City(graph, points, dict.fromkeys(graph, 1), 0.25), current)


def summarise(improvements: list[dict[int, float]]) -> dict:
    return {
        f"{n} moves": {
            "average": float(np.mean([i[n] for i in improvements])),
            "median": float(np.median([i[n] for i in improvements])),
            "ours_wins": float(np.mean([i[n] > 1e-9 for i in improvements])),
        }
        for n in (2, 3)
    }


def save_histogram() -> None:
    """How many sampled plans have each size of gap, for the chart."""
    edges = np.arange(0, 6.05, 0.1)
    rows = []
    for limit in (MAIN_LIMIT, STRICT_LIMIT):
        counts, _ = np.histogram(sampled_gaps(limit), edges)
        rows += [
            {"limit": limit, "gap_from": round(float(low), 1), "plans": int(count)}
            for low, count in zip(edges, counts)
        ]
    pd.DataFrame(rows).to_csv(RESULTS / "histogram.csv", index=False, lineterminator="\n")


def main() -> None:
    save_histogram()
    names = list(PLAN_NAMES)
    with ProcessPoolExecutor() as pool:
        found = list(pool.map(suggest_for_plan, names))
        background = list(pool.map(_background_plan, range(BACKGROUND_PLANS)))
        examples = list(pool.map(_random_example, range(2000), chunksize=50))

    fixes = pd.DataFrame([row for rows, _, _ in found for row in rows])
    reasons = pd.DataFrame([row for _, rows, _ in found for row in rows])
    fixes.to_csv(RESULTS / "fixes.csv", index=False, float_format="%.6g", lineterminator="\n")
    reasons.to_csv(RESULTS / "reasons.csv", index=False, lineterminator="\n")

    study = load_study()
    dubai = {n: _improvements(study_city(study), study.plans[f"{n}-{REPS}"]) for n in names}
    average = float(np.mean([value for plan in dubai.values() for value in plan.values()]))
    test = {
        "pass_mark": PASS_MARK,
        "average_improvement": average,
        "passed": average >= PASS_MARK,
        "per_plan": {name: {f"{n} moves": v for n, v in plan.items()} for name, plan in dubai.items()},
        "dubai": summarise(list(dubai.values())),
        "background_200_sampled_plans": summarise(background),
        "background_2000_random_12_area_maps": summarise(examples),
        "slowest_search_seconds": round(max(seconds for _, _, seconds in found), 1),
    }
    (RESULTS / "simple_fix_test.json").write_text(json.dumps(test, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(test, indent=2))
    print(fixes.drop(columns="moves").round(3).to_string(index=False))
    print(reasons.to_string(index=False))


if __name__ == "__main__":
    main()
