"""Two checks added after the results were known, so they have no pass marks. Nothing here changes an earlier result.

1. What would it take to keep every rep within 25% of the average number of health facilities?
2. If every rep has about the same number of facilities, is the potential shared out too?

Run it with:  python -m territory.added_checks   (after python -m territory.tradeoff, about 10 minutes)
"""

import json
from collections.abc import Mapping

import numpy as np

from territory.estimate import VERSIONS
from territory.local_search import next_moves
from territory.measures import gap, territory_totals
from territory.moves import City, Fix, describe
from territory.optimise import is_possible, solve_one
from territory.paths import RESULTS
from territory.plans import furthest_from_average
from territory.rank import SEEDS, load_run
from territory.sample import gaps, share_fairer, totals_by_plan
from territory.study import Study, load_study
from territory.suggest import REPS, STRICT_LIMIT, sampled_gaps, study_city
from territory.workers import worker_pool

LEAD = "district"
STRICT_MOVES = (7, 8)
KEEP = 100  # how many changes to carry on from, for each way of scoring
EVEN_LIMIT = 0.15  # the most even workload rule we had already sampled
SECONDS = 600


def search_into_rule(city: City, plan: Mapping, most_moves: int) -> list[Fix | None]:
    """The fairest plan found for up to 0, 1, 2, ... moves when today's plan breaks the workload rule itself.

    The usual search starts from a plan that keeps the rule. This one also carries the changes that come closest to it.
    None means that no plan within so many moves was found.
    """
    reps = sorted(set(plan.values()))
    column = {rep: number for number, rep in enumerate(reps)}
    lowest, highest = city.work_range(len(reps))
    average_points, average_work = (sum(values.values()) / len(reps) for values in (city.points, city.work))
    best: list[Fix | None] = [None]
    carried = [frozenset()]
    for _ in range(most_moves):
        found: dict[frozenset, tuple] = {}
        for change in carried:
            current = {**plan, **dict(change)}
            before = [np.array([territory_totals(current, values)[rep] for rep in reps], float)
                      for values in (city.points, city.work)]
            for area, rep in next_moves(city, plan, current):
                larger = change | {(area, rep)}
                if larger in found:
                    continue
                points, work = before[0].copy(), before[1].copy()
                for totals, value in ((points, city.points[area]), (work, city.work[area])):
                    totals[column[current[area]]] -= value
                    totals[column[rep]] += value
                outside = (np.clip(lowest - work, 0, None) + np.clip(work - highest, 0, None)).sum() / average_work
                found[larger] = ((points.max() - points.min()) / average_points, outside)
        changes = sorted(found, key=sorted)
        left, outside = (np.array([found[change][part] for change in changes]) for part in (0, 1))
        inside = np.flatnonzero(outside <= 0)
        answers = [describe(city, plan, tuple(sorted(changes[min(inside, key=lambda i: left[i])])))] if len(inside) else []
        best.append(min([*answers, *(fix for fix in best[-1:] if fix)], key=lambda fix: fix.gap, default=None))
        promising = set()
        for score in (left, outside, left + outside, left + 3 * outside):
            promising |= set(np.argsort(score, kind="stable")[:KEEP])
        carried = [changes[i] for i in sorted(promising)]
    return best


def _describe_option(study: Study, plan: dict, fix: Fix) -> dict:
    cuts = {}
    for version in VERSIONS:
        before, after = (gap(territory_totals(p, study.points(version)).values()) for p in (plan, fix.plan))
        cuts[version] = 1 - after / before
    return {
        "gap": fix.gap,
        "areas_moved": len(fix.change),
        "clinics_moved": int(fix.clinics_moved),
        "furthest_from_average_clinics": furthest_from_average(fix.plan, study.clinics),
        "less_fair_than_strict": share_fairer(sampled_gaps(STRICT_LIMIT), fix.gap),
        "cut": cuts,
        "moves": "; ".join(f"{area}>{rep}" for area, rep in fix.change),
    }


def strict_option(moves: int) -> dict:
    """The fairest plan we can find that keeps every rep within 25%. The solver then tries to beat it or prove it."""
    study = load_study()
    city, plan = study_city(study, STRICT_LIMIT), study.plans[f"{LEAD}-{REPS}"]
    start = search_into_rule(city, plan, moves)[moves]
    answer = solve_one(city, plan, moves, float("inf"), start, SECONDS)
    return {"moves_allowed": moves, **_describe_option(study, plan, answer.fix),
            "lowest_possible": answer.lowest_possible, "proven": answer.proven}


def fewest_moves(moves: int) -> dict:
    """Can fewer moves than our smallest option keep every rep within 25%?"""
    study = load_study()
    city, plan = study_city(study, STRICT_LIMIT), study.plans[f"{LEAD}-{REPS}"]
    possible = is_possible(city, plan, moves, SECONDS)
    return {"moves": moves, "possible": possible}


def equal_numbers(_: int = 0) -> dict:
    """The typical gap, in facilities and in potential, of sampled plans that share facilities out almost evenly."""
    study = load_study()
    runs = [load_run(REPS, EVEN_LIMIT, seed) for seed in SEEDS]

    def typical(values: Mapping) -> dict:
        found = [gaps(totals_by_plan(run.labels, np.array([values[a] for a in run.areas]), REPS)) for run in runs]
        middles = [float(np.median(each)) for each in found]
        return {"typical_gap": float(np.median(np.concatenate(found))), "runs_apart": max(middles) - min(middles)}

    return {
        "limit": EVEN_LIMIT,
        "plans": sum(len(run.labels) for run in runs),
        "facilities": typical(study.clinics),
        "potential": {version: typical(study.points(version)) for version in VERSIONS},
    }


def main() -> None:
    with worker_pool() as pool:
        options = pool.map(strict_option, STRICT_MOVES)
        fewest, even = pool.map(fewest_moves, [min(STRICT_MOVES) - 1]), pool.map(equal_numbers, [0])
        found = {
            "added_after_the_results": True,
            "equal_numbers": next(even),
            "strict_workload": {"limit": STRICT_LIMIT, "one_move_fewer": next(fewest), "options": list(options),
                                "seconds_allowed": SECONDS},
        }
    (RESULTS / "added_checks.json").write_text(json.dumps(found, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(found, indent=2))


if __name__ == "__main__":
    main()
