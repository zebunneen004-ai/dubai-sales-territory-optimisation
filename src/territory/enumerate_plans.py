"""List every sensible plan. Only possible on very small maps."""

from collections.abc import Hashable, Iterator

import networkx as nx


def connected_groups(
    graph: nx.Graph, start: Hashable, allowed: frozenset, min_size: int, max_size: int
) -> Iterator[frozenset]:
    """Every connected group of allowed areas that contains `start`, each listed once."""
    current = {frozenset([start])}
    for size in range(1, max_size + 1):
        if size >= min_size:
            yield from current
        current = {
            group | {neighbour}
            for group in current
            for area in group
            for neighbour in graph[area]
            if neighbour in allowed and neighbour not in group
        }


def all_plans(
    graph: nx.Graph, reps: int, min_size: int, max_size: int
) -> Iterator[dict[Hashable, int]]:
    """Every way to split the map into connected territories of an allowed size.

    The first unassigned area always starts the next territory. That way plans
    that only swap the reps' names are never listed twice.
    """
    order = sorted(graph.nodes)

    def split(left: frozenset, reps_left: int) -> Iterator[list[frozenset]]:
        if reps_left == 0:
            if not left:
                yield []
            return
        if not reps_left * min_size <= len(left) <= reps_left * max_size:
            return
        start = next(area for area in order if area in left)
        for group in connected_groups(graph, start, left, min_size, max_size):
            for rest in split(left - group, reps_left - 1):
                yield [group, *rest]

    for groups in split(frozenset(order), reps):
        yield {area: number for number, group in enumerate(groups) for area in group}
