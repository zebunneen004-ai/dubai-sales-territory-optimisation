"""The move finder must match the 12-area answers and never break a rule."""

import random
from itertools import product

import networkx as nx
import pytest

from territory.enumerate_plans import all_plans
from territory.example import example_city
from territory.measures import areas_moved, gap, is_connected, territory_totals
from territory.moves import City, MoveError, best_fixes, simple_fixes


@pytest.fixture(scope="module")
def example() -> tuple[City, dict]:
    graph, potential, current = example_city()
    return City(graph, potential, dict.fromkeys(graph, 1), limit=0.25), current


def _in_millions(fixes) -> list[float]:
    return [round(fix.gap * 54 / 3, 6) for fix in fixes]  # 54 in total, 3 reps


def test_best_fix_matches_known_answers(example):
    assert _in_millions(best_fixes(*example, 3)) == [22, 16, 9, 8]


def test_simple_fix_matches_known_answers(example):
    assert _in_millions(simple_fixes(*example, 3)) == [22, 16, 12, 12]


def test_locked_areas_never_move(example):
    city, current = example
    locked = City(city.graph, city.points, city.work, city.limit, frozenset({(0, 0), (1, 3)}))
    for fix in best_fixes(locked, current, 3):
        assert not {(0, 0), (1, 3)} & {area for area, _ in fix.change}


def test_clinic_limit_is_respected(example):
    city, current = example
    fixes = best_fixes(city, current, 3, most_clinics=2)
    assert all(fix.clinics_moved <= 2 for fix in fixes)
    assert _in_millions(fixes) == [22, 16, 9, 9]


@pytest.mark.parametrize("seed", range(24))
def test_matches_brute_force_on_random_maps(seed):
    """Try every possible plan on small maps with uneven clinics and compare.

    From seed 6 the starting plan is random too, so some reps have only one area
    and may give it up to start again somewhere else.
    """
    dice = random.Random(seed)
    graph = nx.grid_2d_graph(3, 3)
    points = {area: dice.randint(0, 9) for area in graph}
    work = {area: dice.randint(0, 5) for area in graph}
    company = {area: area[0] for area in graph}
    if seed >= 6:
        company = dice.choice(list(all_plans(graph, 3, 1, 7)))
    city = City(graph, points, work, limit=0.8 if seed < 6 else 3)
    lowest, highest = city.work_range(3)

    best = {0: gap(territory_totals(company, points).values())}
    for labels in product(range(3), repeat=9):
        plan = dict(zip(sorted(graph), labels))
        moves = sum(plan[a] != company[a] for a in graph)
        if not 1 <= moves <= 3 or len(set(labels)) < 3 or not is_connected(plan, graph):
            continue
        totals = territory_totals(plan, work).values()
        if all(lowest <= t <= highest for t in totals):
            best[moves] = min(best.get(moves, 99), gap(territory_totals(plan, points).values()))
    expected = [min(best.get(m, 99) for m in range(limit + 1)) for limit in range(4)]

    fixes = best_fixes(city, company, 3)
    assert [fix.gap for fix in fixes] == pytest.approx(expected)
    for number, fix in enumerate(fixes):
        assert is_connected(fix.plan, graph)
        assert areas_moved(company, fix.plan) <= number


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"points": {0: 1, 1: float("nan"), 2: 1, 3: 1}}, "zero or more for potential"),
        ({"work": {0: 1, 1: 1, 2: 1}}, "zero or more for clinics"),
        ({"points": dict.fromkeys(range(4), 0)}, "no potential anywhere"),
        ({"plan": {0: 0, 1: 1, 2: 0, 3: 1}}, "more than one piece"),
        ({"plan": dict.fromkeys(range(4), 0)}, "at least two reps"),
        ({"plan": {0: 0, 1: 1}}, "same areas"),
    ],
)
def test_unusable_plans_say_why(change, message):
    parts = {"points": dict.fromkeys(range(4), 1), "work": dict.fromkeys(range(4), 1),
             "plan": {0: 0, 1: 0, 2: 1, 3: 1}} | change
    city = City(nx.path_graph(4), parts["points"], parts["work"], 0.5)
    with pytest.raises(MoveError, match=message):
        best_fixes(city, parts["plan"], 2)
