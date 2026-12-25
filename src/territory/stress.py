"""Do the plans hold up if our estimates are wrong, or if something changes?

Run it with:  python -m territory.stress   (after python -m territory.tradeoff)
"""

import json

import numpy as np
import pandas as pd

from territory.estimate import read_weights
from territory.events import big_hospital_closes, new_rep_joins, one_type_shrinks, rep_leaves
from territory.local_search import search
from territory.moves import describe
from territory.paths import RESULTS
from territory.plans import PLAN_NAMES
from territory.study import Study, load_study
from territory.suggest import REPS, study_city
from territory.tradeoff import follows_rules, read_moves, read_tradeoff

KINDS = {"separate": "Each clinic separately", "district": "Whole districts", "type": "Whole clinic types"}
ERRORS = (0.10, 0.20, 0.30)
TO_CHOOSE, TO_JUDGE = 200, 1000  # versions of the truth for each setting
CHOOSE_SEED, JUDGE_SEED = 1, 2
BAD_CASE = 90  # percentile
LESS_BAD, MORE_TYPICAL = 0.10, 0.05  # the pass marks


def random_factors(error: float, shape: tuple, dice: np.random.Generator) -> np.ndarray:
    """Positive factors that average 1, with the given standard deviation."""
    sigma = np.sqrt(np.log(1 + error**2))
    return dice.lognormal(-(sigma**2) / 2, sigma, shape)


def made_up_truths(study: Study, kind: str, error: float, count: int, dice: np.random.Generator) -> np.ndarray:
    """Potential of every area in many versions of the truth. One row for each version.

    kind "all" puts the three kinds of error on top of each other.
    """
    areas = sorted(study.graph)
    column = {area: number for number, area in enumerate(areas)}
    counts = study.counts[(study.counts["status"] == "FAC_ACT") & study.counts["area_id"].isin(column)]
    place = counts["area_id"].map(column).to_numpy()
    clinics = counts["clinics"].to_numpy()
    weight = counts["size_group"].map(read_weights()["main"]).to_numpy()

    value = np.tile(clinics * weight, (count, 1))
    if kind in ("separate", "all"):
        each = random_factors(error, (count, clinics.sum()), dice)
        starts = np.concatenate([[0], np.cumsum(clinics)[:-1]])
        value = np.add.reduceat(each, starts, axis=1) * weight
    for shared, group in (("district", counts["area_id"] // 10), ("type", counts["size_group"])):
        if kind in (shared, "all"):
            number, names = pd.factorize(group, sort=True)
            value = random_factors(error, (count, len(names)), dice)[:, number] * value
    truths = np.zeros((count, len(areas)))
    np.add.at(truths.T, place, value.T)
    return truths


def gaps_in(truths: np.ndarray, plans: list[dict], areas: list[int]) -> np.ndarray:
    """The gap of each plan (columns) in each version of the truth (rows)."""
    found = np.empty((len(truths), len(plans)))
    for number, plan in enumerate(plans):
        owner = np.array([plan[area] for area in areas])
        totals = np.stack([truths[:, owner == rep].sum(axis=1) for rep in range(REPS)], axis=1)
        found[:, number] = (totals.max(axis=1) - totals.min(axis=1)) / totals.mean(axis=1)
    return found


def settings() -> list[tuple[str, float]]:
    return [(kind, error) for kind in KINDS for error in ERRORS]


def safer_plan(study: Study, plan: dict[int, int], moves: int) -> tuple[dict[int, int], int]:
    """The plan with the lowest bad-case gap, and how many plans it was chosen from."""
    city, seen = study_city(study), {frozenset()}
    search(city, plan, moves, seen=seen)
    changes = sorted(seen, key=sorted)
    candidates = [{**plan, **dict(change)} for change in changes]
    dice = np.random.default_rng(CHOOSE_SEED)
    areas = sorted(study.graph)
    bad = np.zeros(len(candidates))
    for kind, error in settings():
        truths = made_up_truths(study, kind, error, TO_CHOOSE, dice)
        bad += np.percentile(gaps_in(truths, candidates, areas), BAD_CASE, axis=0)
    return candidates[int(np.argmin(bad))], len(candidates)


def main() -> None:
    study = load_study()
    areas = sorted(study.graph)
    tradeoff = read_tradeoff()
    stops = json.loads((RESULTS / "tradeoff_checks.json").read_text(encoding="utf-8"))["where_to_stop"]

    plans, chosen_from, moves_text, broken = {}, {}, {}, 0
    for name in PLAN_NAMES:
        today, stop = study.plans[f"{name}-{REPS}"], stops[name]
        line = tradeoff.query("plan == @name and method == 'best' and clinic_limit == '' and moves_allowed == @stop")
        best = {**today, **read_moves(line["moves"].iloc[0])}
        safer, chosen_from[name] = safer_plan(study, today, stop)
        plans[name] = {"today": today, "best": best, "safer": safer}
        change = tuple(sorted((a, r) for a, r in safer.items() if today[a] != r))
        fix = describe(study_city(study), today, change)
        broken += not follows_rules(study, today, fix)
        moves_text[name] = "; ".join(f"{area}>{rep}" for area, rep in change)

    rows = []
    dice = np.random.default_rng(JUDGE_SEED)
    for kind, error in settings():
        truths = made_up_truths(study, kind, error, TO_JUDGE, dice)
        for name, versions in plans.items():
            found = gaps_in(truths, list(versions.values()), areas)
            for number, version in enumerate(versions):
                rows.append(
                    {
                        "plan": name,
                        "version": version,
                        "kind": kind,
                        "error": error,
                        "typical": float(np.median(found[:, number])),
                        "bad_case": float(np.percentile(found[:, number], BAD_CASE)),
                        "fairer_than_today": float(np.mean(found[:, number] < found[:, 0])),
                    }
                )
    table = pd.DataFrame(rows)
    table.to_csv(RESULTS / "stress.csv", index=False, float_format="%.6g", lineterminator="\n")

    events = []
    for name, versions in plans.items():
        for version, plan in versions.items():
            for event in (rep_leaves, new_rep_joins, big_hospital_closes, one_type_shrinks):
                for case, size in event(study, plan):
                    events.append({"plan": name, "version": version, "event": event.__name__, "case": case, "gap": size})
    pd.DataFrame(events).to_csv(RESULTS / "events.csv", index=False, float_format="%.6g", lineterminator="\n")

    wide = table.pivot_table(index=["plan", "kind", "error"], columns="version", values=["typical", "bad_case"])
    less_bad = 1 - wide["bad_case", "safer"] / wide["bad_case", "best"]
    more_typical = wide["typical", "safer"] / wide["typical", "best"] - 1
    checks = {
        "less_bad": float(less_bad.mean()),
        "more_typical": float(more_typical.mean()),
        "passed": bool(less_bad.mean() >= LESS_BAD and more_typical.mean() <= MORE_TYPICAL),
        "plans_considered": chosen_from,
        "safer_moves": moves_text,
        "safer_is_the_same_plan": {name: v["safer"] == v["best"] for name, v in plans.items()},
        "plans_breaking_a_rule": int(broken),
        "best_beats_today_at_least": float(table.query("version == 'best'")["fairer_than_today"].min()),
    }
    (RESULTS / "stress_checks.json").write_text(json.dumps(checks, indent=2) + "\n", encoding="utf-8")
    print(table.round(3).to_string(index=False))
    print(pd.DataFrame(events).groupby(["plan", "event", "version"])["gap"].agg(["median", "max"]).round(3))
    print(json.dumps(checks, indent=2))


if __name__ == "__main__":
    main()
