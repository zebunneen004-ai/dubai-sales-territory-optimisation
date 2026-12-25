"""Rank the everyday plans against the sampled ones, and check the sampling is sound.

Run it with:  python -m territory.rank          (about 10 minutes)
         or:  python -m territory.rank --reuse  (keeps the samples already drawn)
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.sparse import coo_array
from scipy.sparse.csgraph import connected_components

from territory.estimate import MAIN, VERSIONS
from territory.measures import gap, spread, territory_totals
from territory.paths import BUILT, RESULTS, STUDY
from territory.plans import furthest_from_average
from territory.sample import (
    SampleRun,
    effective_sample_size,
    gaps,
    margin_of_error,
    sample_plans,
    share_fairer,
    spreads,
    totals_by_plan,
)
from territory.small_maps import HARD_MAPS, SMALL_MAPS, check_hard_map, check_small_map
from territory.study import Study, load_study

MAIN_LIMIT, STRICT_LIMIT = 0.85, 0.25
STEPS = 50_000
SEEDS = (1, 2, 3, 4)
SETTINGS = [(6, MAIN_LIMIT), (6, 0.15), (6, 0.25), (6, 0.35), (4, MAIN_LIMIT), (8, MAIN_LIMIT)]
SAMPLES = BUILT / "samples"
SAVED_GAPS = STUDY / "sampled_gaps.npz"


def sample_file(reps: int, limit: float, seed: int):
    return SAMPLES / f"reps{reps}_limit{round(limit * 100)}_seed{seed}.npz"


def _run_and_save(task: tuple[int, float, int]) -> None:
    reps, limit, seed = task
    study = load_study()
    run = sample_plans(study.graph, study.clinics, reps, limit, STEPS, seed)
    np.savez_compressed(sample_file(*task), labels=run.labels, areas=np.array(run.areas))


def load_run(reps: int, limit: float, seed: int) -> SampleRun:
    saved = np.load(sample_file(reps, limit, seed))
    return SampleRun([int(area) for area in saved["areas"]], saved["labels"], seed)


def broken_plans(run: SampleRun, study: Study, reps: int, limit: float) -> int:
    """How many sampled plans break a rule. Must be 0.

    A plan with all territories in one piece has exactly as many pieces as reps.
    """
    work = np.array([study.clinics[area] for area in run.areas])
    totals = totals_by_plan(run.labels, work, reps)
    average = work.sum() / reps
    outside = (np.abs(totals / average - 1) > limit + 1e-9).any(axis=1)

    position = {area: column for column, area in enumerate(run.areas)}
    ends = np.array([(position[a], position[b]) for a, b in study.graph.edges])
    plans = np.unique(run.labels, axis=0)
    in_pieces = 0
    for start in range(0, len(plans), 2000):  # many plans at once, side by side in one big network
        batch = plans[start : start + 2000]
        number, link = np.nonzero(batch[:, ends[:, 0]] == batch[:, ends[:, 1]])
        first = number * batch.shape[1] + ends[link, 0]
        second = number * batch.shape[1] + ends[link, 1]
        network = coo_array((np.ones(len(first)), (first, second)), shape=(batch.size, batch.size))
        _, piece = connected_components(network, directed=False)
        pieces = [len(np.unique(row)) for row in piece.reshape(batch.shape)]
        in_pieces += sum(count != reps for count in pieces)
    return int(outside.sum()) + in_pieces


def rank_setting(setting: tuple[int, float]) -> tuple[list[dict], list[dict]]:
    """Rank all three plans in one setting, with every version of potential and both measures."""
    reps, limit = setting
    study = load_study()
    runs = [load_run(reps, limit, seed) for seed in SEEDS]
    rows, settling = [], []
    for version in VERSIONS:
        points = study.points(version)
        values = np.array([points[area] for area in runs[0].areas])
        totals = [totals_by_plan(run.labels, values, reps) for run in runs]
        for measure, of_sample, of_plan in (("gap", gaps, gap), ("spread", spreads, spread)):
            sampled = [of_sample(t) for t in totals]
            for plan_name in ("district", "nearest", "equal"):
                plan = study.plans[f"{plan_name}-{reps}"]
                own = of_plan(territory_totals(plan, points).values())
                shares = [share_fairer(s, own) for s in sampled]
                sizes = [effective_sample_size(s < own - 1e-9) for s in sampled]
                rows.append(
                    {
                        "reps": reps,
                        "limit": limit,
                        "version": version,
                        "measure": measure,
                        "plan": plan_name,
                        "value": own,
                        "sample_median": float(np.median(np.concatenate(sampled))),
                        "less_fair_than": float(np.mean(shares)),
                        "margin": margin_of_error(shares, sizes),
                        **{f"run_{seed}": share for seed, share in zip(SEEDS, shares)},
                        "run_range": max(shares) - min(shares),
                        "smallest_ess": float(np.nanmin(sizes)) if not all(np.isnan(sizes)) else None,
                        "breaks_limit": furthest_from_average(plan, study.clinics) > limit,
                    }
                )
                if (reps, limit, version, measure) == (6, MAIN_LIMIT, MAIN, "gap"):
                    steps = np.unique(np.geomspace(100, STEPS, 60).astype(int))
                    for seed, series in zip(SEEDS, sampled):
                        running = np.cumsum(series < own - 1e-9) / np.arange(1, STEPS + 1)
                        settling += [
                            {"plan": plan_name, "seed": seed, "plans": int(n), "rank": running[n - 1]}
                            for n in steps
                        ]
    return rows, settling


def _check_run(task: tuple[int, float, int]) -> int:
    reps, limit, seed = task
    return broken_plans(load_run(reps, limit, seed), load_study(), reps, limit)


def _check_map(name: str) -> dict:
    return check_small_map(name, SEEDS, STEPS)


def _check_hard_map(task: tuple[int, int, int, float]) -> dict:
    return check_hard_map(task, SEEDS, STEPS)


def _uneven_share(_: int) -> float:
    """Share of the sampled plans whose workload is more uneven than the lead plan's."""
    study = load_study()
    own = furthest_from_average(study.plans["district-6"], study.clinics)
    shares = []
    for seed in SEEDS:
        run = load_run(6, MAIN_LIMIT, seed)
        work = np.array([study.clinics[area] for area in run.areas])
        totals = totals_by_plan(run.labels, work, 6)
        furthest = np.abs(totals / totals.mean(axis=1, keepdims=True) - 1).max(axis=1)
        shares.append(float((furthest > own + 1e-9).mean()))
    return float(np.mean(shares))


def save_gaps_for_app() -> None:
    """The gaps behind the two headline ranks, small enough for git. The app needs nothing else."""
    study = load_study()
    kept = {}
    for limit in (MAIN_LIMIT, STRICT_LIMIT):
        runs = [load_run(6, limit, seed) for seed in SEEDS]
        values = np.array([study.points()[area] for area in runs[0].areas])
        found = np.concatenate([gaps(totals_by_plan(run.labels, values, 6)) for run in runs])
        name = f"limit{round(limit * 100)}"
        kept[f"{name}_gap"], kept[f"{name}_plans"] = np.unique(found.round(10), return_counts=True)
    np.savez_compressed(SAVED_GAPS, **kept)


def load_saved_gaps(limit: float) -> np.ndarray:
    saved, name = np.load(SAVED_GAPS), f"limit{round(limit * 100)}"
    return np.repeat(saved[f"{name}_gap"], saved[f"{name}_plans"])


def _same_seed_twice(_: int) -> bool:
    study = load_study()
    again = sample_plans(study.graph, study.clinics, 6, MAIN_LIMIT, STEPS, SEEDS[0])
    return bool((again.labels == load_run(6, MAIN_LIMIT, SEEDS[0]).labels).all())


def main(reuse: bool = False) -> None:
    """Draw the samples, check them and rank the plans. reuse=True keeps saved samples."""
    SAMPLES.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    tasks = [(reps, limit, seed) for reps, limit in SETTINGS for seed in SEEDS]
    with ProcessPoolExecutor() as pool:
        if not reuse:
            list(pool.map(_run_and_save, tasks))
        small_maps = pool.map(_check_map, SMALL_MAPS)
        hard_maps = pool.map(_check_hard_map, HARD_MAPS)
        repeatable = pool.map(_same_seed_twice, [0])
        uneven = pool.map(_uneven_share, [0])
        broken = list(pool.map(_check_run, tasks))
        ranked = list(pool.map(rank_setting, SETTINGS))
        small_maps, hard_maps = list(small_maps), list(hard_maps)
        repeatable, uneven = next(repeatable), next(uneven)

    save_gaps_for_app()
    ranking = pd.DataFrame([row for rows, _ in ranked for row in rows])
    settling = [row for _, rows in ranked for row in rows]
    ranking.to_csv(RESULTS / "ranking.csv", index=False, float_format="%.6g", lineterminator="\n")
    pd.DataFrame(settling).to_csv(
        RESULTS / "settling.csv", index=False, float_format="%.6g", lineterminator="\n"
    )

    head = ranking.query("reps == 6 and limit == @MAIN_LIMIT and version == 'main' and measure == 'gap'")
    checks = {
        "small_maps": small_maps,
        "small_maps_pass": [bool(abs(m["difference"]) <= 0.03) for m in small_maps],
        "largest_difference_between_runs": float(head["run_range"].max()),
        "runs_agree_pass": bool(head["run_range"].max() <= 0.02),
        "smallest_effective_sample_size": float(head["smallest_ess"].min()),
        "effective_sample_size_pass": bool(head["smallest_ess"].min() >= 1000),
        "same_seed_same_result_pass": repeatable,
        "plans_checked": len(tasks) * STEPS,
        "plans_breaking_a_rule": sum(broken),
        "no_broken_plans_pass": sum(broken) == 0,
        "hard_maps_added_after_review": hard_maps,
        "hard_maps_within_3_points": [bool(abs(m["difference"]) <= 0.03) for m in hard_maps],
        "sampled_plans_with_more_uneven_work": uneven,
    }
    (RESULTS / "sampling_checks.json").write_text(json.dumps(checks, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(checks, indent=2))
    print(head[["plan", "value", "less_fair_than", "margin", "run_range", "smallest_ess"]].to_string(index=False))


if __name__ == "__main__":
    main(reuse="--reuse" in sys.argv)
