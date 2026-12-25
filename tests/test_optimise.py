"""The optimiser matches full lists of every plan on small maps, and never breaks a rule."""

import random

import networkx as nx
import pytest

from territory.enumerate_plans import all_plans
from territory.example import example_city
from territory.measures import gap, is_connected, territory_totals
from territory.moves import City
from territory.optimise import best_plans


def test_matches_the_known_answers():
    graph, potential, current = example_city()
    # The rule here is 3 to 5 areas each. One unit of work per area makes that 25% of 4.
    city = City(graph, potential, dict.fromkeys(graph, 1), 0.25)
    answers = best_plans(city, current, 6)
    average = sum(potential.values()) / 3
    assert [round(a.fix.gap * average) for a in answers] == [22, 16, 9, 8, 6, 4, 0]
    assert all(a.proven for a in answers)


def random_case(seed: int) -> tuple[City, dict, float]:
    """A 3 by 4 map with random points, work, empty areas, locked areas and limits."""
    dice = random.Random(seed)
    graph = nx.grid_2d_graph(3, 4)
    graph.remove_edges_from(dice.sample([e for e in graph.edges], 2))
    if not nx.is_connected(graph):
        graph = nx.grid_2d_graph(3, 4)
    points = {area: float(dice.choice([0, 1, 2, 3, 5, 8, 13])) for area in graph}
    work = {area: dice.choice([0, 1, 1, 2, 3]) for area in graph}
    locked = frozenset(dice.sample(sorted(graph), dice.choice([0, 0, 1, 2])))
    limit = dice.choice([0.3, 0.5, 0.85])
    plans = [
        plan
        for plan in all_plans(graph, 3, 1, 10)
        if all(abs(w / (sum(work.values()) / 3) - 1) <= limit + 1e-9 for w in territory_totals(plan, work).values())
    ]
    return City(graph, points, work, limit, locked), dice.choice(plans), dice.choice([float("inf"), 4, 8])


def every_answer(city: City, plan: dict, most_moves: int, most_clinics: float) -> list[float]:
    """The true best gap for each number of moves, from a full list of labelled plans."""
    from itertools import permutations

    best = [gap(territory_totals(plan, city.points).values())] + [float("inf")] * most_moves
    average = sum(city.work.values()) / 3
    for groups in all_plans(city.graph, 3, 1, 10):
        if any(abs(w / average - 1) > city.limit + 1e-9 for w in territory_totals(groups, city.work).values()):
            continue
        size = gap(territory_totals(groups, city.points).values())
        for names in permutations(sorted(set(plan.values()))):
            moved = [a for a in plan if names[groups[a]] != plan[a]]
            if len(moved) > most_moves or city.locked & set(moved):
                continue
            if sum(city.work[a] for a in moved) <= most_clinics:
                best[len(moved)] = min(best[len(moved)], size)
    return [min(best[: n + 1]) for n in range(most_moves + 1)]


@pytest.mark.parametrize("seed", range(30))
def test_proven_answers_are_exactly_right(seed):
    city, plan, most_clinics = random_case(seed)
    if sum(territory_totals(plan, city.points).values()) == 0:
        pytest.skip("no potential anywhere")
    truth = every_answer(city, plan, 5, most_clinics)
    for answer, true_gap in zip(best_plans(city, plan, 5, most_clinics), truth):
        assert answer.proven
        assert answer.fix.gap == pytest.approx(true_gap, abs=2e-6)
        after = answer.fix.plan
        assert is_connected(after, city.graph) and set(after) == set(plan)
        assert all(after[area] == plan[area] for area in city.locked)
        assert sum(after[a] != plan[a] for a in plan) <= answer.moves_allowed
        assert answer.fix.clinics_moved <= most_clinics
        average = sum(city.work.values()) / 3
        assert all(
            abs(w / average - 1) <= city.limit + 1e-9
            for w in territory_totals(after, city.work).values()
        )
