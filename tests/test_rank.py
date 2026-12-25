"""The check that looks for broken plans must actually find them."""

import networkx as nx
import numpy as np

from territory.rank import broken_plans
from territory.sample import SampleRun


class _TinyStudy:
    graph = nx.path_graph(6)
    clinics = dict.fromkeys(range(6), 1)


def _broken(*plans, limit=0.5):
    run = SampleRun(list(range(6)), np.array(plans, dtype=np.int8), seed=0)
    return broken_plans(run, _TinyStudy, reps=2, limit=limit)


def test_good_plans_pass():
    assert _broken([0, 0, 0, 1, 1, 1], [1, 1, 0, 0, 0, 0]) == 0


def test_a_territory_in_two_pieces_is_found():
    assert _broken([0, 1, 1, 1, 0, 0]) == 1


def test_too_much_work_is_found():
    assert _broken([0, 0, 0, 0, 0, 1]) == 1
