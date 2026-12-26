"""Collect every number the page and memo quote, straight from results/.

Text never contains typed-in results. If a number changes, the words change with it.
"""

import json
import math

import pandas as pd

from territory.estimate import VERSIONS
from territory.measures import territory_totals
from territory.moves import in_order
from territory.paths import RESULTS
from territory.plans import furthest_from_average
from territory.study import Study, load_study
from territory.suggest import study_city
from territory.tradeoff import read_moves, read_tradeoff

LEAD_PLAN = "district"  # chosen before any rank was seen, see docs/decisions.md
LOOSE, STRICT = 0.85, 0.25


def count_word(number: int) -> str:
    words = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
    return words[number]


def percent(share: float) -> str:
    """Whole percent, without ever rounding a small share to 0 or a large one to 100."""
    if 0 < share < 0.01:
        return "under 1%"
    if 0.99 < share < 1:
        return "over 99%"
    return f"{share:.0%}"


def at_least(share: float) -> str:
    """Rounded down, so that "at least 92%" is true for 92.9%."""
    return f"{math.floor(share * 100 + 1e-9)}%"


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


def tradeoff_rows(table: pd.DataFrame, plan: str, method: str = "best") -> pd.DataFrame:
    """One line of the trade-off chart: a plan's gap for each number of moves."""
    return table.query("plan == @plan and method == @method and clinic_limit == ''")


def other_versions(values: dict) -> list:
    """The values for the other weights. Leaves out our own weights and the side check where all facilities count the same."""
    return [value for version, value in values.items() if version not in ("main", "equal")]


def even_numbers(found: dict) -> dict:
    """The typical gaps when facilities are shared out evenly, in number and in potential."""
    others = other_versions({version: row["typical_gap"] for version, row in found["potential"].items()})
    return {
        "limit": found["limit"],
        "plans": found["plans"],
        "number_gap": found["facilities"]["typical_gap"],
        "potential_gap": found["potential"]["main"]["typical_gap"],
        "least": min(others),
        "most": max(others),
    }


def collect() -> dict:
    """Everything the page, the memo and the results write-up quote."""
    study: Study = load_study()
    ranking = pd.read_csv(RESULTS / "ranking.csv")
    tradeoff = read_tradeoff()
    tradeoff_checks = read_json("tradeoff_checks.json")
    separate = read_json("separate_sampling.json")
    added = read_json("added_checks.json")

    lead = study.plans[f"{LEAD_PLAN}-6"]
    line = tradeoff_rows(tradeoff, LEAD_PLAN)
    today, chosen = line.iloc[0], line.iloc[tradeoff_checks["where_to_stop"][LEAD_PLAN]]
    change = tuple(sorted(read_moves(chosen["moves"]).items()))
    after = {**lead, **dict(change)}
    totals, after_totals = (territory_totals(plan, study.points()) for plan in (lead, after))
    richest, poorest = max(totals, key=totals.get), min(totals, key=totals.get)
    clinics, clinics_after = (territory_totals(plan, study.clinics) for plan in (lead, after))
    average = sum(clinics.values()) / len(clinics)
    furthest_after = max(clinics_after, key=lambda rep: abs(clinics_after[rep] - average))
    other = pd.read_csv(RESULTS / "fix_other_weights.csv").query("plan == @LEAD_PLAN")
    every = tradeoff.query("method == 'best' and clinic_limit == '' and moves_allowed > 1").reset_index(drop=True)
    simple = tradeoff.query("method == 'simple' and moves_allowed > 1").reset_index(drop=True)
    better = 1 - every["gap"] / simple["gap"]
    few = every["moves_allowed"] <= 5
    cuts = other[~other["version"].isin(["main", "equal"])]["cut"]
    return {
        "study": study,
        "fixes": pd.read_csv(RESULTS / "fixes.csv", keep_default_na=False),
        "ranking": ranking,
        "checks": read_json("sampling_checks.json"),
        "simple_test": read_json("simple_fix_test.json"),
        "separate": separate,
        "stress": pd.read_csv(RESULTS / "stress.csv"),
        "events": pd.read_csv(RESULTS / "events.csv"),
        "stress_checks": read_json("stress_checks.json"),
        "data": read_json("data_report.json"),
        "tradeoff": tradeoff,
        "tradeoff_checks": tradeoff_checks,
        "other_weights": other,
        "lead": lead,
        "after": after,
        "moves": in_order(study_city(study), lead, change)[0],
        "totals": totals,
        "richest": richest,
        "poorest": poorest,
        "after_totals": after_totals,
        "after_richest": max(after_totals, key=after_totals.get),
        "after_poorest": min(after_totals, key=after_totals.get),
        "times": totals[richest] / totals[poorest],
        "after_times": max(after_totals.values()) / min(after_totals.values()),
        "gap": float(today["gap"]),
        "after_gap": float(chosen["gap"]),
        "cut": 1 - float(chosen["gap"]) / float(today["gap"]),
        "least_cut": float(cuts.min()),
        "most_cut": float(cuts.max()),
        "proven": bool(chosen["proven"]),
        "km_before": float(today["average_km"]),
        "km_after": float(chosen["average_km"]),
        "loose": float(rank_of(ranking, LEAD_PLAN, LOOSE)["less_fair_than"]),
        "strict": float(rank_of(ranking, LEAD_PLAN, STRICT)["less_fair_than"]),
        "strict_bigger_gap": float(rank_of(ranking, LEAD_PLAN, STRICT, "bigger_gap")["less_fair_than"]),
        "separate_difference": max(abs(r["published"] - r["separate_code"]) for r in separate),
        "reviews": read_json("review_checks.json"),
        "even": even_numbers(added["equal_numbers"]),
        "strict_option": added["strict_workload"],
        "five_strict": float(chosen["less_fair_than_strict"]),
        "better_few": float(better[few].mean()),
        "better_many": float(better[~few].mean()),
        "better_at_stop": 1 - float(chosen["gap"]) / float(tradeoff_rows(tradeoff, LEAD_PLAN, "simple").iloc[len(change)]["gap"]),
        "fewer_clinics": tradeoff.query("plan == @LEAD_PLAN and clinic_limit == '200'").iloc[0],
        "clinics": clinics,
        "clinics_after": clinics_after,
        "clinics_moved": int(chosen["clinics_moved"]),
        "furthest": furthest_from_average(lead, study.clinics),
        "furthest_after": furthest_from_average(after, study.clinics),
        "furthest_after_rep": furthest_after,
    }
