"""Check the sampling on maps small enough to list every plan."""

import random
from collections.abc import Callable

import networkx as nx
import numpy as np

from territory.enumerate_plans import all_plans
from territory.example import example_city
from territory.measures import gap, territory_totals
from territory.sample import gaps, sample_plans, share_fairer, totals_by_plan


def _made_up_grid(rows: int, columns: int, seed: int) -> tuple[nx.Graph, dict, dict]:
    graph = nx.grid_2d_graph(rows, columns)
    dice = random.Random(seed)
    potential = {area: dice.randint(1, 9) for area in sorted(graph)}
    return graph, potential, {area: area[0] for area in graph}


SMALL_MAPS: dict[str, tuple[Callable, int, int, int]] = {
    # name: (how to build it, reps, fewest areas, most areas)
    "Map 1: the 12-area example": (example_city, 3, 3, 5),
    "Map 2: 16 areas, 4 reps": (lambda: _made_up_grid(4, 4, 2), 4, 3, 5),
    "Map 3: 15 areas, 3 reps": (lambda: _made_up_grid(3, 5, 3), 3, 4, 6),
}


def check_small_map(name: str, seeds: tuple[int, ...], steps: int) -> dict:
    """Share of plans fairer than the company's plan: the exact answer and the sampled one."""
    build, reps, fewest, most = SMALL_MAPS[name]
    graph, potential, company = build()
    own = gap(territory_totals(company, potential).values())
    every_gap = np.array(
        [
            gap(territory_totals(plan, potential).values())
            for plan in all_plans(graph, reps, fewest, most)
        ]
    )
    average_areas = len(graph) / reps
    limit = (most - average_areas) / average_areas
    sampled = []
    for seed in seeds:
        run = sample_plans(graph, dict.fromkeys(graph, 1), reps, limit, steps, seed)
        values = np.array([potential[area] for area in run.areas])
        sampled.append(share_fairer(gaps(totals_by_plan(run.labels, values, reps)), own))
    exact = share_fairer(every_gap, own)
    return {
        "map": name,
        "plans": len(every_gap),
        "exact": exact,
        "sampled": float(np.mean(sampled)),
        "runs": sampled,
        "difference": float(np.mean(sampled)) - exact,
    }
