"""The helpers around the optimiser."""

import pytest

from territory.example import example_city
from territory.local_search import search
from territory.moves import City, Fix, simple_fixes
from territory.optimise import BestPlan, tidy
from territory.tradeoff import where_to_stop


def fix(gap: float) -> Fix:
    return Fix((), {}, gap, 0, 0)


@pytest.mark.parametrize(
    ("gaps", "stop"),
    [([1.0, 0.7, 0.5, 0.48, 0.2], 2), ([1.0, 0.99], 0), ([1.0, 0.9, 0.8], 2), ([1.0], 0)],
)
def test_where_to_stop(gaps, stop):
    assert where_to_stop(gaps) == stop


def test_tidy_carries_plans_forward_and_proofs_back():
    answers = tidy([BestPlan(0, fix(1.0), 1.0), BestPlan(1, fix(0.5), 0.1), BestPlan(2, fix(0.6), 0.4)])
    assert [a.fix.gap for a in answers] == [1.0, 0.5, 0.5]  # two moves allowed, one is enough
    assert [a.lowest_possible for a in answers] == [1.0, 0.4, 0.4]
    assert [a.proven for a in answers] == [True, False, False]


def test_the_search_is_never_worse_than_the_simple_fix():
    graph, potential, current = example_city()
    city = City(graph, potential, dict.fromkeys(graph, 1), 0.25)
    for ours, simple in zip(search(city, current, 6), simple_fixes(city, current, 6)):
        assert ours.gap <= simple.gap + 1e-9


def test_locked_areas_and_clinic_limits_hold_in_the_search():
    graph, potential, current = example_city()
    locked = frozenset({(0, 0), (1, 3)})
    city = City(graph, potential, dict.fromkeys(graph, 1), 0.25, locked)
    for answer in search(city, current, 5, most_clinics=2):
        assert all(answer.plan[area] == current[area] for area in locked)
        assert answer.clinics_moved <= 2
