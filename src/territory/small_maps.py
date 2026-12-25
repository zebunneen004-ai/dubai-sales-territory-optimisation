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


def compare(name: str, city: tuple, reps: int, limit: float, plans: list[dict], seeds: tuple[int, ...], steps: int) -> dict:
    """Share of plans fairer than the company's plan: the exact answer and the sampled one."""
    graph, potential, work, company = city
    own = gap(territory_totals(company, potential).values())
    exact = share_fairer(np.array([gap(territory_totals(p, potential).values()) for p in plans]), own)
    sampled = []
    for seed in seeds:
        run = sample_plans(graph, work, reps, limit, steps, seed)
        values = np.array([potential[area] for area in run.areas])
        sampled.append(share_fairer(gaps(totals_by_plan(run.labels, values, reps)), own))
    average = float(np.mean(sampled))
    return {
        "map": name,
        "plans": len(plans),
        "exact": exact,
        "sampled": average,
        "runs": sampled,
        "difference": average - exact,
    }


def check_small_map(name: str, seeds: tuple[int, ...], steps: int) -> dict:
    """One of the three maps in the test plan. Every area has the same work."""
    build, reps, fewest, most = SMALL_MAPS[name]
    graph, potential, company = build()
    average_areas = len(graph) / reps
    limit = (most - average_areas) / average_areas  # written this way 0.2 stays 0.2, not 0.19999999999999996
    plans = list(all_plans(graph, reps, fewest, most))
    city = graph, potential, dict.fromkeys(graph, 1), company
    return compare(name, city, reps, limit, plans, seeds, steps)


# Added after a review pointed out that the maps above are easier than Dubai.
# Here the work is uneven, under both of the limits we use for Dubai.
HARD_MAPS = [
    (rows, 4, seed, limit)
    for limit in (0.85, 0.25)
    for rows, seeds in ((3, (1, 2, 3, 4)), (4, (1, 2)))
    for seed in seeds
]


def check_hard_map(task: tuple[int, int, int, float], seeds: tuple[int, ...], steps: int) -> dict:
    """The same comparison with whole-number work from 1 to 9."""
    rows, columns, seed, limit = task
    graph = nx.grid_2d_graph(rows, columns)
    dice = random.Random(seed)
    potential = {area: dice.randint(1, 9) for area in sorted(graph)}
    work = {area: dice.randint(1, 9) for area in sorted(graph)}
    company = {area: area[0] for area in graph}
    average = sum(work.values()) / rows
    plans = [
        plan
        for plan in all_plans(graph, rows, 1, len(graph))
        if all(abs(w / average - 1) <= limit + 1e-9 for w in territory_totals(plan, work).values())
    ]
    name = f"{rows * columns} areas, {rows} reps, seed {seed}"
    city = graph, potential, work, company
    return {"limit": limit, **compare(name, city, rows, limit, plans, seeds, steps)}
