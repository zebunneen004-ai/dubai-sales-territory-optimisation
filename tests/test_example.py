"""The 12-area example must match answers that were worked out separately."""

import networkx as nx
import pytest

from territory.enumerate_plans import all_plans
from territory.example import analyse_example, example_city
from territory.measures import areas_moved, gap, is_connected, spread, territory_totals


@pytest.fixture(scope="module")
def result() -> dict:
    return analyse_example()


def test_number_of_sensible_plans(result):
    assert result["plans"] == 159


def test_current_totals_and_gap(result):
    assert result["totals"] == {"A": 30, "B": 16, "C": 8}
    assert result["gap"] == 22


def test_rank_of_current_plan(result):
    assert (result["fairer"], result["same"], result["less_fair"]) == (130, 6, 23)


def test_best_gap_for_each_number_of_moves(result):
    assert result["best_gap_by_moves"][:7] == [22, 16, 9, 8, 6, 4, 0]


def test_the_two_move_answer():
    graph, potential, current = example_city()
    fixed = {**current, (0, 0): "B", (1, 3): "C"}
    assert territory_totals(fixed, potential) == {"A": 21, "B": 21, "C": 12}
    assert is_connected(fixed, graph)
    assert areas_moved(current, fixed) == 2


def test_every_listed_plan_is_valid_and_unique():
    graph, _, _ = example_city()
    plans = list(all_plans(graph, 3, 3, 5))
    as_sets = {
        frozenset(frozenset(a for a in plan if plan[a] == rep) for rep in range(3)) for plan in plans
    }
    assert len(as_sets) == len(plans)
    for plan in plans:
        assert set(plan) == set(graph.nodes)
        assert is_connected(plan, graph)
        assert all(3 <= list(plan.values()).count(rep) <= 5 for rep in range(3))


def test_swapping_names_is_not_a_move():
    _, _, current = example_city()
    renamed = {area: {"A": "B", "B": "C", "C": "A"}[rep] for area, rep in current.items()}
    assert areas_moved(current, renamed) == 0


def test_diagonal_areas_are_not_neighbours():
    graph = nx.grid_2d_graph(2, 2)
    assert not is_connected({(0, 0): 1, (1, 1): 1, (0, 1): 2, (1, 0): 2}, graph)


def test_gap_and_spread_can_disagree():
    uneven, evener = [8, 8, 20, 20], [8, 14, 14, 20]
    assert gap(uneven) == gap(evener)
    assert spread(evener) < spread(uneven)
