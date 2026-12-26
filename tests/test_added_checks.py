"""The checks added after the results: getting into the strict workload rule, and equal numbers of facilities."""

import json
from itertools import permutations

import pytest

from territory.added_checks import search_into_rule
from territory.enumerate_plans import all_plans
from territory.example import example_city
from territory.facts import LEAD_PLAN
from territory.measures import gap, is_connected, territory_totals
from territory.moves import City
from territory.optimise import is_possible, solve_one
from territory.paths import RESULTS
from territory.plans import furthest_from_average
from territory.study import load_study
from territory.suggest import study_city
from territory.tradeoff import read_moves



@pytest.fixture(scope="module")
def saved():
    return json.loads((RESULTS / "added_checks.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("sizes", [(1, 1, 10), (1, 2, 9), (2, 2, 8), (1, 4, 7), (3, 3, 6)])
def test_getting_into_a_workload_rule_matches_a_full_list(sizes):
    """Start from uneven plans of the 12-area example. The full list says how few moves fix it, and the best gap."""
    graph, potential, _ = example_city()
    city = City(graph, potential, dict.fromkeys(graph, 1), 0.25)  # 3 to 5 areas each
    every = list(all_plans(graph, 3, 1, 10))
    plan = next(p for p in every if tuple(sorted(list(p.values()).count(rep) for rep in range(3))) == sizes)
    allowed = [p for p in every if all(3 <= list(p.values()).count(rep) <= 5 for rep in range(3))]
    # The list has each split once, so try every way of naming the reps.
    named = [{area: names[rep] for area, rep in p.items()} for p in allowed for names in permutations(range(3))]
    moves = [sum(p[area] != plan[area] for area in plan) for p in named]
    found = search_into_rule(city, plan, 6)
    for most in range(1, 7):
        best = min((gap(territory_totals(p, potential).values()) for p, n in zip(named, moves) if n <= most), default=None)
        assert is_possible(city, plan, most, 20) == (best is not None)
        if best is None:
            assert found[most] is None
        else:
            assert solve_one(city, plan, most, float("inf"), found[most], 20).fix.gap == pytest.approx(best)
            assert found[most].gap >= best - 1e-9


@pytest.mark.parametrize("number", [0, 1])
def test_the_saved_strict_options_keep_every_rule(saved, number):
    study, option = load_study(), saved["strict_workload"]["options"][number]
    plan = study.plans[f"{LEAD_PLAN}-6"]
    after = {**plan, **read_moves(option["moves"])}
    moved = [area for area in plan if plan[area] != after[area]]
    assert len(moved) == option["areas_moved"] == option["moves_allowed"]
    assert sum(study.clinics[area] for area in moved) == option["clinics_moved"]
    assert furthest_from_average(after, study.clinics) <= 0.25 and is_connected(after, study.graph)
    assert gap(territory_totals(after, study.points()).values()) == pytest.approx(option["gap"])


def test_one_move_fewer_is_impossible_and_the_search_agrees(saved):
    fewer = saved["strict_workload"]["one_move_fewer"]
    study = load_study()
    found = search_into_rule(study_city(study, 0.25), study.plans[f"{LEAD_PLAN}-6"], fewer["moves"])
    assert fewer["possible"] is False and found == [None] * (fewer["moves"] + 1)
    assert is_possible(study_city(study, 0.25), study.plans[f"{LEAD_PLAN}-6"], 4, 60) is False


def test_equal_weights_mean_the_same_as_counting_facilities(saved):
    even = saved["equal_numbers"]
    assert even["potential"]["equal"]["typical_gap"] == pytest.approx(even["facilities"]["typical_gap"])
    assert even["plans"] == 200_000
