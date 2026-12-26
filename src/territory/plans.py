"""Three everyday ways a manager might split the city. Recipes are in docs/decisions.md."""

from collections import Counter

import networkx as nx
import numpy as np
from scipy.optimize import linear_sum_assignment

from territory.neighbours import distance_km

HOME_SPACING_KM = 5
PLAN_NAMES = {
    "district": "By city district",
    "nearest": "Nearest rep",
    "equal": "Equal facilities",
}


def choose_homes(graph: nx.Graph, clinics: dict[int, int], reps: int) -> list[int]:
    """Busy areas that are not close to each other."""
    homes: list[int] = []
    for area in sorted(graph, key=lambda a: (-clinics[a], a)):
        if all(distance_km(graph, area, home) >= HOME_SPACING_KM for home in homes):
            homes.append(area)
        if len(homes) == reps:
            return homes
    raise ValueError(f"Could not find {reps} homes at least {HOME_SPACING_KM} km apart.")


def nearest_plan(graph: nx.Graph, homes: list[int]) -> dict[int, int]:
    """Each area goes to the rep with the shortest trip through neighbouring areas."""
    _, paths = nx.multi_source_dijkstra(graph, homes, weight="km")
    return {area: homes.index(paths[area][0]) for area in graph}


def equal_plan(graph: nx.Graph, homes: list[int], clinics: dict[int, int]) -> dict[int, int]:
    """The rep with the fewest clinics takes the nearest free area next to their territory."""
    plan = {home: rep for rep, home in enumerate(homes)}
    totals = [clinics[home] for home in homes]
    while len(plan) < len(graph):
        for rep in sorted(range(len(homes)), key=lambda r: (totals[r], r)):
            free = {
                other
                for area, owner in plan.items()
                if owner == rep
                for other in graph[area]
                if other not in plan
            }
            if free:
                area = min(free, key=lambda a: (distance_km(graph, a, homes[rep]), a))
                plan[area] = rep
                totals[rep] += clinics[area]
                break
    return plan


def district_plan(graph: nx.Graph, homes: list[int], clinics: dict[int, int]) -> dict[int, int]:
    """Join the smallest neighbouring city districts until there is one group per rep."""
    groups: dict[int, set[int]] = {}
    for district in {area // 10 for area in graph}:
        areas = [area for area in graph if area // 10 == district]
        for piece in nx.connected_components(graph.subgraph(areas)):
            groups[min(piece)] = set(piece)

    def size(key: int) -> tuple[int, int]:
        return sum(clinics[area] for area in groups[key]), key

    if len(groups) < len(homes):
        raise ValueError(f"There are {len(homes)} reps but only {len(groups)} city districts.")
    while len(groups) > len(homes):
        smallest = min(groups, key=size)
        touching = {
            key
            for key, areas in groups.items()
            if key != smallest and any(n in areas for a in groups[smallest] for n in graph[a])
        }
        partner = min(touching, key=size)
        groups[partner] |= groups.pop(smallest)

    keys = sorted(groups)
    distance = np.array(
        [[min(distance_km(graph, a, home) for a in groups[key]) for home in homes] for key in keys]
    )
    rows, reps = linear_sum_assignment(distance)
    return {area: int(rep) for row, rep in zip(rows, reps) for area in groups[keys[row]]}


def everyday_plans(graph: nx.Graph, clinics: dict[int, int], reps: int) -> tuple[list[int], dict]:
    """The rep homes and all three plans."""
    if not nx.is_connected(graph):
        raise ValueError("Some areas cannot be reached from the others. Add links to join them up.")
    homes = choose_homes(graph, clinics, reps)
    return homes, {
        "district": district_plan(graph, homes, clinics),
        "nearest": nearest_plan(graph, homes),
        "equal": equal_plan(graph, homes, clinics),
    }


def furthest_from_average(plan: dict[int, int], clinics: dict[int, int]) -> float:
    """How far the most uneven territory is from the average number of clinics. 0.25 means 25%."""
    totals = Counter()
    for area, rep in plan.items():
        totals[rep] += clinics[area]
    average = sum(totals.values()) / len(totals)
    return max(abs(total / average - 1) for total in totals.values())
