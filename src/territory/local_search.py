"""Find good plans quickly by keeping the most promising ones after each move.

This is a search, not a proof. The optimiser starts from what it finds.
"""

from collections.abc import Mapping

import networkx as nx
import numpy as np

from territory.moves import City, Fix, describe
from territory.measures import territory_totals

KEEP = 150  # how many plans to carry from one move to the next, for each way of scoring


def next_moves(city: City, original: Mapping, plan: Mapping) -> list[tuple]:
    """Every single move that keeps all territories in one piece and does not undo a move."""
    stuck = set()  # areas whose territory would fall apart, or vanish, without them
    for rep in set(plan.values()):
        areas = [area for area, owner in plan.items() if owner == rep]
        if len(areas) == 1:
            stuck.update(areas)
        else:
            stuck.update(nx.articulation_points(city.graph.subgraph(areas)))
    return [
        (area, rep)
        for area, owner in plan.items()
        if owner == original[area] and area not in stuck and area not in city.locked
        for rep in sorted({plan[other] for other in city.graph[area]} - {owner})
    ]


def search(
    city: City,
    plan: Mapping,
    most_moves: int,
    most_clinics: float = float("inf"),
    seen: set[frozenset] | None = None,
) -> list[Fix]:
    """The best plan found with up to 0, 1, 2, ... moves.

    Pass a set as seen to collect every change that follows the rules along the way.
    """
    reps = sorted(set(plan.values()))
    column = {rep: number for number, rep in enumerate(reps)}
    lowest, highest = city.work_range(len(reps))
    points = territory_totals(plan, city.points)
    work = territory_totals(plan, city.work)
    average = sum(points.values()) / len(reps)
    start = (np.array([points[r] for r in reps], float), np.array([work[r] for r in reps], float))

    best = [describe(city, plan, ())]
    carried = {frozenset(): start}
    for _ in range(most_moves):
        found: dict[frozenset, tuple] = {}
        for change, (old_points, old_work) in carried.items():
            current = {**plan, **dict(change)}
            clinics = sum(city.work[area] for area, _ in change)
            for area, rep in next_moves(city, plan, current):
                larger = change | {(area, rep)}
                if larger in found or clinics + city.work[area] > most_clinics:
                    continue
                new_points, new_work = old_points.copy(), old_work.copy()
                for totals, value in ((new_points, city.points[area]), (new_work, city.work[area])):
                    totals[column[current[area]]] -= value
                    totals[column[rep]] += value
                found[larger] = (new_points, new_work)
        if not found:
            best.append(best[-1])
            continue
        changes = sorted(found, key=sorted)
        all_points = np.array([found[change][0] for change in changes])
        all_work = np.array([found[change][1] for change in changes])
        gaps = (all_points.max(axis=1) - all_points.min(axis=1)) / average
        spreads = all_points.std(axis=1)
        inside = ((all_work >= lowest) & (all_work <= highest)).all(axis=1)

        if seen is not None:
            seen.update(changes[i] for i in np.flatnonzero(inside))
        winner = min(np.flatnonzero(inside), key=lambda i: gaps[i], default=None)
        if winner is not None and gaps[winner] < best[-1].gap - 1e-9:
            best.append(describe(city, plan, tuple(sorted(changes[winner]))))
        else:
            best.append(best[-1])
        promising = set(np.argsort(gaps, kind="stable")[:KEEP])
        promising |= set(np.argsort(spreads, kind="stable")[:KEEP])
        carried = {changes[i]: found[changes[i]] for i in sorted(promising)}
    return best
