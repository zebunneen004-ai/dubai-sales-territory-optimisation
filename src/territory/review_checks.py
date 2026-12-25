"""Extra checks added after the AI reviews. They have no pass marks, because we had already seen the results.

Run it with:  python -m territory.review_checks   (after python -m territory.stress, about 20 minutes)
"""

import json
import random
from concurrent.futures import ProcessPoolExecutor

import networkx as nx
import numpy as np

from territory.enumerate_plans import all_plans
from territory.estimate import MAIN
from territory.measures import gap, territory_totals
from territory.moves import describe
from territory.optimise import solve_one
from territory.paths import RESULTS
from territory.plans import PLAN_NAMES, furthest_from_average
from territory.rank import MAIN_LIMIT, SEEDS, STRICT_LIMIT, load_run
from territory.sample import gaps, sample_plans, share_fairer, totals_by_plan
from territory.stress import BAD_CASE, TO_JUDGE, gaps_in, made_up_truths
from territory.study import load_study
from territory.suggest import REPS, study_city
from territory.tradeoff import STOP_BELOW, read_moves, read_tradeoff

LEAD = "district"
CAPS = (0.85, 0.75, 0.65, 0.55, 0.45)
NEARBY = 0.05  # "as uneven as this plan" means within 5 points
BIG_ERRORS = (0.30, 0.50)
RANDOM_MAPS, RANDOM_MAP_STEPS = 40, 20_000
LONG_SOLVE = 900  # seconds


def rank_by_unevenness(_: int = 0) -> dict:
    """How the lead plan's rank changes if we only keep sampled plans that share out clinics more evenly.

    The loose rule lets in very uneven plans. This shows how much of the rank comes from that.
    """
    study = load_study()
    plan = study.plans[f"{LEAD}-{REPS}"]
    own, uneven = gap(territory_totals(plan, study.points(MAIN)).values()), furthest_from_average(plan, study.clinics)
    runs = [load_run(REPS, MAIN_LIMIT, seed) for seed in SEEDS]
    areas = runs[0].areas
    points, work = (np.array([values[a] for a in areas]) for values in (study.points(MAIN), study.clinics))
    found = np.concatenate([gaps(totals_by_plan(run.labels, points, REPS)) for run in runs])
    totals = np.concatenate([totals_by_plan(run.labels, work, REPS) for run in runs])
    furthest = np.abs(totals / totals.mean(axis=1, keepdims=True) - 1).max(axis=1)
    alike = np.abs(furthest - uneven) <= NEARBY
    return {
        "own_unevenness": uneven,
        "typical_unevenness": float(np.median(furthest)),
        "curve": [
            {"cap": cap, "rank": share_fairer(found[furthest <= cap + 1e-9], own), "plans": int((furthest <= cap + 1e-9).sum())}
            for cap in CAPS
        ],
        "as_uneven_as_this_plan": {"rank": share_fairer(found[alike], own), "plans": int(alike.sum())},
    }


def every_error_at_once(_: int = 0) -> list[dict]:
    """Clinic, district and type errors together, up to 50%."""
    study = load_study()
    areas, tradeoff = sorted(study.graph), read_tradeoff()
    stops = json.loads((RESULTS / "tradeoff_checks.json").read_text(encoding="utf-8"))["where_to_stop"]
    dice, rows = np.random.default_rng(3), []
    for error in BIG_ERRORS:
        truths = made_up_truths(study, "all", error, TO_JUDGE, dice)
        for name in PLAN_NAMES:
            today, stop = study.plans[f"{name}-{REPS}"], stops[name]
            line = tradeoff.query("plan == @name and method == 'best' and clinic_limit == '' and moves_allowed == @stop")
            before, after = gaps_in(truths, [today, {**today, **read_moves(line["moves"].iloc[0])}], areas).T
            rows.append(
                {
                    "plan": name,
                    "error": error,
                    "today_typical": float(np.median(before)),
                    "after_typical": float(np.median(after)),
                    "after_bad_case": float(np.percentile(after, BAD_CASE)),
                    "fairer_than_today": float(np.mean(after < before)),
                    "typical_cut": float(np.median(1 - after / before)),
                }
            )
    return rows


def _trees(graph: nx.Graph, plan: dict) -> float:
    """Logarithm of how many spanning trees the plan's territories have, multiplied together."""
    total = 0.0
    for rep in set(plan.values()):
        part = graph.subgraph([area for area, owner in plan.items() if owner == rep])
        if len(part) > 1:
            total += np.linalg.slogdet(nx.laplacian_matrix(part).toarray()[1:, 1:].astype(float))[1]
    return total


def random_map(task: tuple[int, float]) -> dict:
    """One small map with uneven work. The plan to rank is picked at random from the full list."""
    seed, limit = task
    dice = random.Random(1000 + seed)
    graph = nx.grid_2d_graph(3, 4)
    potential, work = ({area: dice.randint(1, 9) for area in sorted(graph)} for _ in range(2))
    average = sum(work.values()) / 3
    plans = [
        plan for plan in all_plans(graph, 3, 1, len(graph))
        if all(abs(w / average - 1) <= limit + 1e-9 for w in territory_totals(plan, work).values())
    ]
    found = np.array([gap(territory_totals(plan, potential).values()) for plan in plans])
    own = found[dice.randrange(len(plans))]
    run = sample_plans(graph, work, 3, limit, RANDOM_MAP_STEPS, seed)
    values = np.array([potential[area] for area in run.areas])
    trees = np.array([_trees(graph, plan) for plan in plans])
    weight = np.exp(trees - trees.max())
    return {
        "limit": limit,
        "exact": share_fairer(found, own),
        "sampled": share_fairer(gaps(totals_by_plan(run.labels, values, 3)), own),
        "expected_from_trees": float(weight[found < own - 1e-9].sum() / weight.sum()),
    }


def summarise_maps(maps: list[dict]) -> list[dict]:
    rows = []
    for limit in (MAIN_LIMIT, STRICT_LIMIT):
        some = [m for m in maps if m["limit"] == limit]
        off = np.array([m["sampled"] - m["exact"] for m in some])
        explained = np.array([m["sampled"] - m["expected_from_trees"] for m in some])
        rows.append(
            {
                "limit": limit,
                "maps": len(some),
                "too_low": float((off < 0).mean()),
                "missed_3_points": float((np.abs(off) > 0.03).mean()),
                "typical_miss": float(np.median(np.abs(off))),
                "worst_miss": float(np.abs(off).max()),
                "typical_miss_once_trees_are_counted": float(np.median(np.abs(explained))),
            }
        )
    return rows


def can_one_more_move_help(_: int = 0) -> dict:
    """Is there really no six-move plan that beats our stopping rule? The solver gets longer to answer."""
    study, table = load_study(), read_tradeoff()
    city, plan = study_city(study), study.plans[f"{LEAD}-{REPS}"]
    line = table.query("plan == @LEAD and method == 'best' and clinic_limit == ''")
    stop = json.loads((RESULTS / "tradeoff_checks.json").read_text(encoding="utf-8"))["where_to_stop"][LEAD]
    at_stop, today = line["gap"].iloc[stop], line["gap"].iloc[0]
    start = describe(city, plan, tuple(sorted(read_moves(line["moves"].iloc[stop + 1]).items())))
    answer = solve_one(city, plan, stop + 1, float("inf"), start, LONG_SOLVE)
    needed = at_stop - STOP_BELOW * today
    return {
        "moves": stop + 1,
        "gap": answer.fix.gap,
        "lowest_possible": answer.lowest_possible,
        "gap_needed_to_continue": float(needed),
        "stopping_point_proven": bool(answer.lowest_possible > needed),
        "seconds_allowed": LONG_SOLVE,
    }


def main() -> None:
    tasks = [(seed, limit) for limit in (MAIN_LIMIT, STRICT_LIMIT) for seed in range(RANDOM_MAPS)]
    with ProcessPoolExecutor() as pool:
        maps = pool.map(random_map, tasks)
        curve, errors = pool.map(rank_by_unevenness, [0]), pool.map(every_error_at_once, [0])
        found = {
            "rank_by_unevenness": next(curve),
            "every_error_at_once": next(errors),
            "random_small_maps": summarise_maps(list(maps)),
        }
    found["one_more_move"] = can_one_more_move_help()  # last and alone, so nothing slows the solver down
    (RESULTS / "review_checks.json").write_text(json.dumps(found, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(found, indent=2))


if __name__ == "__main__":
    main()
