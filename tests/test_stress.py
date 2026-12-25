"""The stress tests do what they say, checked on cases we can work out by hand."""

import networkx as nx
import numpy as np
import pytest

from territory.events import hand_over, make_room
from territory.local_search import search
from territory.measures import is_connected, territory_totals
from territory.stress import gaps_in, made_up_truths, random_factors
from territory.study import load_study


def test_random_factors_average_one_with_the_right_spread():
    factors = random_factors(0.3, (200_000,), np.random.default_rng(1))
    assert factors.min() > 0
    assert factors.mean() == pytest.approx(1, abs=0.005)
    assert factors.std() == pytest.approx(0.3, abs=0.005)


@pytest.mark.parametrize("kind", ["separate", "district", "type"])
def test_truths_match_our_estimates_when_the_error_is_tiny(kind):
    study = load_study()
    truths = made_up_truths(study, kind, 1e-9, 3, np.random.default_rng(1))
    ours = np.array([study.points()[area] for area in sorted(study.graph)])
    assert truths / truths.sum(axis=1, keepdims=True) * 1000 == pytest.approx(np.tile(ours, (3, 1)))


def test_shared_errors_really_are_shared():
    study = load_study()
    areas = np.array(sorted(study.graph))
    truth = made_up_truths(study, "district", 0.3, 1, np.random.default_rng(1))[0]
    plain = made_up_truths(study, "district", 1e-12, 1, np.random.default_rng(1))[0]
    factor = np.divide(truth, plain, out=np.zeros_like(truth), where=plain > 0)
    for district in set(areas // 10):
        inside = factor[(areas // 10 == district) & (plain > 0)]
        assert np.ptp(inside) < 1e-6 if len(inside) else True


def test_gaps_by_hand():
    truths = np.array([[1.0] * 6 + [6.0]])
    plan = {**{area: area for area in range(6)}, 6: 0}  # totals 7, 1, 1, 1, 1, 1
    assert gaps_in(truths, [plan], list(range(7)))[0, 0] == pytest.approx(6 / 2)


def test_a_leavers_areas_are_shared_out():
    line = nx.path_graph(6)
    plan = {0: 0, 1: 0, 2: 1, 3: 1, 4: 2, 5: 2}
    points = {0: 1, 1: 1, 2: 5, 3: 4, 4: 9, 5: 9}
    # Rep 0 has 2 and only touches area 2, so takes it (7). Then Rep 0 is still the poorest and takes 3.
    assert hand_over(line, points, plan, 1) == {0: 0, 1: 0, 2: 0, 3: 0, 4: 2, 5: 2}


def test_a_new_rep_gets_a_connected_territory():
    grid = nx.grid_2d_graph(4, 4)
    points = {area: 1.0 for area in grid}
    plan = {area: area[0] // 2 for area in grid}
    after = make_room(grid, points, points, plan)
    totals = territory_totals(after, points)
    assert set(after.values()) == {0, 1, 2} and is_connected(after, grid)
    # Starts at 7, 8 and 1. The rule stops when no single move to the new rep helps.
    assert max(totals.values()) - min(totals.values()) <= 4


def test_the_search_only_collects_valid_plans():
    study = load_study()
    from territory.suggest import study_city

    city, plan, seen = study_city(study), study.plans["district-6"], set()
    search(city, plan, 2, seen=seen)
    low, high = city.work_range(6)
    for change in list(seen)[:200]:
        after = {**plan, **dict(change)}
        assert is_connected(after, study.graph) and len(change) <= 2
        assert all(low <= w <= high for w in territory_totals(after, city.work).values())


def test_ties_between_reps_do_not_depend_on_rounding():
    # 0.1 + 0.2 is a hair above 0.3 on a computer. Both reps have 0.3, so Rep 0 must go first.
    graph = nx.Graph([(0, 1), (1, 2), (2, 3), (1, 4)])
    points = {0: 0.1, 1: 0.2, 2: 5.0, 3: 0.3, 4: 0.0}
    assert hand_over(graph, points, {0: 0, 1: 0, 4: 0, 2: 1, 3: 2}, 1)[2] == 0
