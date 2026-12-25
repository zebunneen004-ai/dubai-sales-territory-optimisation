"""Ways to measure a plan.

A plan is a dictionary: area id -> rep id.
Potential is a dictionary: area id -> number.
"""

from collections import defaultdict
from collections.abc import Hashable, Iterable, Mapping

import networkx as nx
import numpy as np
from scipy.optimize import linear_sum_assignment

Plan = Mapping[Hashable, Hashable]


def territory_totals(plan: Plan, values: Mapping[Hashable, float]) -> dict[Hashable, float]:
    """Add up a value (potential, clinics) for each rep."""
    totals: dict[Hashable, float] = defaultdict(float)
    for area, rep in plan.items():
        totals[rep] += values[area]
    return dict(totals)


def gap_amount(totals: Iterable[float]) -> float:
    """Richest territory minus poorest, in the original units."""
    totals = list(totals)
    return max(totals) - min(totals)


def gap(totals: Iterable[float]) -> float:
    """Richest minus poorest, divided by the average territory."""
    totals = list(totals)
    return gap_amount(totals) / (sum(totals) / len(totals))


def spread(totals: Iterable[float]) -> float:
    """Standard deviation divided by average. Looks at every territory, not just two."""
    totals = np.array(list(totals), dtype=float)
    return float(totals.std() / totals.mean())


def is_connected(plan: Plan, graph: nx.Graph) -> bool:
    """True if every territory is in one piece on the neighbour map."""
    members: dict[Hashable, list] = defaultdict(list)
    for area, rep in plan.items():
        members[rep].append(area)
    return all(nx.is_connected(graph.subgraph(areas)) for areas in members.values())


def areas_moved(before: Plan, after: Plan) -> int:
    """Fewest areas that change rep.

    Swapping two reps' names is not a real change, so we first match each new
    territory to the old rep it overlaps most (an assignment problem).
    """
    old_reps = sorted(set(before.values()), key=str)
    new_reps = sorted(set(after.values()), key=str)
    overlap = np.zeros((len(old_reps), len(new_reps)))
    for area, rep in before.items():
        overlap[old_reps.index(rep), new_reps.index(after[area])] += 1
    rows, columns = linear_sum_assignment(-overlap)
    return len(before) - int(overlap[rows, columns].sum())
