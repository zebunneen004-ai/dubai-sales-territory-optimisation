"""The sampling follows the rules, repeats exactly and refuses impossible requests."""

import networkx as nx
import numpy as np
import pytest

from territory.measures import is_connected
from territory.small_maps import HARD_MAPS, SMALL_MAPS, check_hard_map, check_small_map
from territory.sample import (
    PlanError,
    effective_sample_size,
    gaps,
    sample_plans,
    share_fairer,
    totals_by_plan,
)

GRID = nx.grid_2d_graph(6, 6)
WORK = {area: 1 + (area[0] * area[1]) % 4 for area in GRID}


def test_every_sampled_plan_follows_the_rules():
    run = sample_plans(GRID, WORK, reps=4, limit=0.25, steps=300, seed=5)
    average = sum(WORK.values()) / 4
    for labels in run.labels:
        plan = dict(zip(run.areas, labels))
        assert is_connected(plan, GRID)
        for rep in range(4):
            work = sum(WORK[area] for area, owner in plan.items() if owner == rep)
            assert abs(work / average - 1) <= 0.25 + 1e-9


def test_same_seed_same_plans_and_other_seed_other_plans():
    first, again, other = (
        sample_plans(GRID, WORK, 4, 0.25, 200, seed).labels for seed in (5, 5, 6)
    )
    assert (first == again).all()
    assert not (first == other).all()


@pytest.mark.parametrize(
    ("graph", "work", "reps", "message"),
    [
        (GRID, WORK, 1, "at least two reps"),
        (nx.path_graph(2), {0: 1, 1: 1}, 3, "only 2 areas"),
        (nx.empty_graph(4), dict.fromkeys(range(4), 1), 2, "separate pieces"),
        (nx.path_graph(4), dict.fromkeys(range(4), 0), 2, "no work"),
        (nx.path_graph(4), {0: 99, 1: 1, 2: 1, 3: 1}, 2, "alone has more work"),
    ],
)
def test_impossible_requests_say_why(graph, work, reps, message):
    with pytest.raises(PlanError, match=message):
        sample_plans(graph, work, reps, 0.25, 10, 1)


def test_ties_are_not_counted_as_fairer():
    assert share_fairer(np.array([1.0, 2.0, 2.0 + 1e-12, 3.0]), 2.0) == 0.25


def test_totals_and_gaps():
    totals = totals_by_plan(np.array([[0, 0, 1], [0, 1, 1]]), np.array([5.0, 3.0, 2.0]), 2)
    assert totals.tolist() == [[8, 2], [5, 5]]
    assert gaps(totals).tolist() == [6 / 5, 0]


def test_effective_sample_size_is_close_to_known_answers():
    dice = np.random.default_rng(1)
    independent = dice.random(20_000) < 0.4
    assert effective_sample_size(independent) == pytest.approx(20_000, rel=0.1)
    # A series that keeps its value with chance 0.9 is worth (1 - 0.9) / (1 + 0.9) of its length.
    sticky = [0.0]
    for _ in range(200_000):
        sticky.append(sticky[-1] if dice.random() < 0.9 else float(dice.random() < 0.5))
    assert effective_sample_size(np.array(sticky)) == pytest.approx(200_000 * 0.1 / 1.9, rel=0.15)
    assert np.isnan(effective_sample_size(np.ones(100)))


@pytest.mark.parametrize("name", list(SMALL_MAPS))
def test_every_small_map_can_be_sampled_and_lands_near_the_full_list(name):
    found = check_small_map(name, seeds=(1,), steps=3000)
    assert abs(found["difference"]) < 0.08  # short run. The real check uses 200,000 plans and 3 points


def test_a_dead_end_at_the_start_is_tried_again():
    """On this map some first cuts leave a remainder that cannot be split. It used to stop there."""
    for task in HARD_MAPS[-2:]:
        for seed in (1, 2, 3, 4):
            check_hard_map(task, (seed,), 20)
