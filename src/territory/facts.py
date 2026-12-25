"""Collect every number the page and memo quote, straight from results/.

Text never contains typed-in results. If a number changes, the words change with it.
"""

import json

import numpy as np
import pandas as pd

from territory.estimate import VERSIONS
from territory.measures import territory_totals
from territory.paths import RESULTS
from territory.study import Study, load_study

LEAD_PLAN = "district"  # chosen before any rank was seen, see docs/decisions.md
LOOSE, STRICT = 0.85, 0.25


def percent(share: float) -> str:
    """Whole percent, without ever rounding a small share to 0 or a large one to 100."""
    if 0 < share < 0.01:
        return "under 1%"
    if 0.99 < share < 1:
        return "over 99%"
    return f"{share:.0%}"


def read_json(name: str) -> dict:
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def rank_of(ranking: pd.DataFrame, plan: str, limit: float, version: str = "main", reps: int = 6,
            measure: str = "gap") -> pd.Series:
    """One row of the ranking table."""
    row = ranking.query(
        "plan == @plan and limit == @limit and version == @version and reps == @reps and measure == @measure"
    )
    return row.iloc[0]


def largest_swing(ranking: pd.DataFrame, plan: str, limit: float) -> float:
    """The most a plan's rank moves under the other estimates. The equal-weights side check is left out."""
    main = rank_of(ranking, plan, limit)["less_fair_than"]
    others = [version for version in VERSIONS if version not in ("main", "equal")]
    return max(abs(rank_of(ranking, plan, limit, v)["less_fair_than"] - main) for v in others)


def stage_one() -> dict:
    """Everything stage 1 publishes."""
    study: Study = load_study()
    fixes = pd.read_csv(RESULTS / "fixes.csv", keep_default_na=False)
    ranking = pd.read_csv(RESULTS / "ranking.csv")
    lead = study.plans[f"{LEAD_PLAN}-6"]
    totals = territory_totals(lead, study.points())
    chosen = fixes.query("plan == @LEAD_PLAN and method == 'best' and allowed == '3 moves'").iloc[0]
    moves = [tuple(int(part) for part in move.split(">")) for move in chosen["moves"].split("; ")]
    after = {**lead, **dict(moves)}
    after_totals = territory_totals(after, study.points())
    separate = read_json("separate_sampling.json")
    richest, poorest = max(totals, key=totals.get), min(totals, key=totals.get)
    return {
        "study": study,
        "fixes": fixes,
        "ranking": ranking,
        "reasons": pd.read_csv(RESULTS / "reasons.csv"),
        "checks": read_json("sampling_checks.json"),
        "simple_test": read_json("simple_fix_test.json"),
        "separate": separate,
        "data": read_json("data_report.json"),
        "lead": lead,
        "after": after,
        "moves": moves,
        "totals": totals,
        "after_totals": after_totals,
        "richest": richest,
        "poorest": poorest,
        "times": totals[richest] / totals[poorest],
        "after_times": max(after_totals.values()) / min(after_totals.values()),
        "gap": chosen_gap(fixes, "0 moves"),
        "after_gap": float(chosen["gap"]),
        "cut": 1 - float(chosen["gap"]) / chosen_gap(fixes, "0 moves"),
        "loose": float(rank_of(ranking, LEAD_PLAN, LOOSE)["less_fair_than"]),
        "strict": float(rank_of(ranking, LEAD_PLAN, STRICT)["less_fair_than"]),
        "strict_bigger_gap": float(rank_of(ranking, LEAD_PLAN, STRICT, "bigger_gap")["less_fair_than"]),
        "separate_difference": max(abs(r["published"] - r["separate_code"]) for r in separate),
        "after_loose": float(chosen["less_fair_than"]),
        "after_strict": float(chosen["less_fair_than_strict"]),
        "clinics_moved": int(chosen["clinics_moved"]),
        "points_moved": float(chosen["points_share_moved"]),
        "furthest": float(np.max(np.abs(_work(study, lead) / _work(study, lead).mean() - 1))),
    }


def chosen_gap(fixes: pd.DataFrame, allowed: str) -> float:
    row = fixes.query("plan == @LEAD_PLAN and method == 'best' and allowed == @allowed")
    return float(row.iloc[0]["gap"])


def _work(study: Study, plan: dict[int, int]) -> np.ndarray:
    return np.array(list(territory_totals(plan, study.clinics).values()))
