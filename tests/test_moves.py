"""The move finder must match the 12-area answers and never break a rule."""

import random
from itertools import product

import networkx as nx
import pytest

from territory.example import example_city
from territory.measures import areas_moved, gap, is_connected, territory_totals
from territory.moves import City, best_fixes, simple_fixes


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


@pytest.mark.parametrize("seed", range(6))
def test_matches_brute_force_on_random_maps(seed):
    """Try every possible plan on small maps with uneven clinics and compare."""
    dice = random.Random(seed)
    graph = nx.grid_2d_graph(3, 3)
    points = {area: dice.randint(0, 9) for area in graph}
    work = {area: dice.randint(0, 5) for area in graph}
    company = {area: area[0] for area in graph}
    city = City(graph, points, work, limit=0.8)
    lowest, highest = city.work_range(3)

    best = {0: gap(territory_totals(company, points).values())}
    for labels in product(range(3), repeat=9):
        plan = dict(zip(sorted(graph), labels))
        moves = sum(plan[a] != company[a] for a in graph)
        keeps_one = all(any(plan[a] == r == company[a] for a in graph) for r in range(3))
        if not 1 <= moves <= 3 or not keeps_one or not is_connected(plan, graph):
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
