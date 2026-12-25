"""Find the few moves that make a plan fairer.

A change is a set of (area, new rep) pairs. A plan stays valid if every territory
is in one piece and its number of clinics is inside the workload limit.
"""

from collections import Counter
from collections.abc import Hashable, Mapping
from dataclasses import dataclass

import networkx as nx
import numpy as np

from territory.measures import gap, territory_totals

Move = tuple[Hashable, Hashable]
Change = tuple[Move, ...]
TIE = 1e-9


class MoveError(ValueError):
    """The plan or the numbers cannot be used. The message says why."""


@dataclass(frozen=True)
class City:
    """What the search needs to know: the map, potential, clinics to visit and the limit."""

    graph: nx.Graph
    points: Mapping[Hashable, float]
    work: Mapping[Hashable, float]
    limit: float
    locked: frozenset = frozenset()  # areas that must not change rep

    def work_range(self, reps: int) -> tuple[float, float]:
        average = sum(self.work.values()) / reps
        return average * (1 - self.limit) - TIE, average * (1 + self.limit) + TIE


@dataclass(frozen=True)
class Fix:
    """A suggested change and what it does."""

    change: Change
    plan: dict
    gap: float
    clinics_moved: float
    points_moved: float


def apply_change(plan: Mapping, change: Change) -> dict:
    return {**plan, **dict(change)}


def in_one_piece(plan: Mapping, graph: nx.Graph, reps: set) -> bool:
    """Check only the territories that changed."""
    for rep in reps:
        areas = [area for area, owner in plan.items() if owner == rep]
        if not areas or not nx.is_connected(graph.subgraph(areas)):
            return False
    return True


def check_plan(city: City, plan: Mapping) -> None:
    """Stop with a clear message instead of giving a silent wrong answer."""
    if set(plan) != set(city.graph):
        raise MoveError("The plan and the map do not cover the same areas.")
    for name, values in (("potential", city.points), ("clinics", city.work)):
        if any(area not in values or not values[area] >= 0 for area in plan):  # also catches missing values
            raise MoveError(f"Every area needs a number of zero or more for {name}.")
        if not sum(values[area] for area in plan) > 0:
            raise MoveError(f"There is no {name} anywhere, so nothing can be compared.")
    if len(set(plan.values())) < 2:
        raise MoveError("There must be at least two reps. With one rep there is nothing to compare.")
    if not in_one_piece(plan, city.graph, set(plan.values())):
        raise MoveError("A territory in this plan is in more than one piece. Join it up first.")


def possible_changes(city: City, plan: Mapping, most_moves: int) -> dict[int, list[Change]]:
    """Every set of moves in which each area joins a territory it touches.

    We do not check yet that the losing territory stays in one piece, because a
    later move in the same set can repair that. This reaches every valid plan: the
    areas a rep gains must link back to the ones they kept. A rep who gives up every
    area can start again anywhere, so that case is added separately.
    """
    sizes = Counter(plan.values())
    levels: dict[int, set[Change]] = {0: {()}}
    for size in range(1, most_moves + 1):
        larger: set[Change] = set()
        for change in levels[size - 1]:
            moved = dict(change)
            reached = {}
            if size == 1:
                starts = city.graph.nodes
            else:
                # Only areas next to the last changes open anything new. The rest
                # are combinations of single moves that were possible from the start.
                starts = {n for area in moved for n in city.graph[area]} - moved.keys()
            for area in starts:
                if area in moved or area in city.locked:
                    continue
                reached[area] = {
                    moved.get(n, plan[n]) for n in city.graph[area]
                } - {plan[area]}
            new_moves = {(area, rep) for area, reps in reached.items() for rep in reps}
            if size > 1:
                new_moves |= {move for (move,) in levels[1] if move[0] not in moved}
            given_up = Counter(plan[area] for area in moved)
            for rep, count in given_up.items():
                if count == sizes[rep]:
                    new_moves |= {(a, rep) for a in plan if a not in moved and a not in city.locked}
            for move in new_moves:
                larger.add(tuple(sorted((*change, move))))
        levels[size] = larger
    return {size: sorted(found) for size, found in levels.items()}


def _touching(city: City, plan: Mapping, change: Change) -> bool:
    """Every rep that gains or loses areas still has a territory in one piece."""
    reps = {rep for _, rep in change} | {plan[area] for area, _ in change}
    return in_one_piece(apply_change(plan, change), city.graph, reps)


def describe(city: City, plan: Mapping, change: Change) -> Fix:
    after = apply_change(plan, change)
    return Fix(
        change=change,
        plan=after,
        gap=gap(territory_totals(after, city.points).values()),
        clinics_moved=sum(city.work[area] for area, _ in change),
        points_moved=sum(city.points[area] for area, _ in change),
    )


def best_fixes(
    city: City, plan: Mapping, most_moves: int, most_clinics: float = float("inf")
) -> list[Fix]:
    """The fairest valid plan with up to 0, 1, 2, ... moves. Checks every combination.

    Equal gaps are settled by fewer clinics changing rep, then by area code.
    """
    check_plan(city, plan)
    reps = sorted(set(plan.values()))
    column = {rep: number for number, rep in enumerate(reps)}
    lowest, highest = city.work_range(len(reps))
    points = np.array([territory_totals(plan, city.points)[rep] for rep in reps])
    work = np.array([territory_totals(plan, city.work)[rep] for rep in reps])

    best = [describe(city, plan, ())]
    for size, changes in possible_changes(city, plan, most_moves).items():
        if size == 0:
            continue
        new_points = np.tile(points, (len(changes), 1))
        new_work = np.tile(work, (len(changes), 1)).astype(float)
        clinics = np.zeros(len(changes))
        rows = np.arange(len(changes))
        for position in range(size):
            areas = [change[position][0] for change in changes]
            loses = [column[plan[area]] for area in areas]
            gains = [column[change[position][1]] for change in changes]
            area_points = np.array([city.points[area] for area in areas])
            area_work = np.array([city.work[area] for area in areas], dtype=float)
            new_points[rows, loses] -= area_points
            new_points[rows, gains] += area_points
            new_work[rows, loses] -= area_work
            new_work[rows, gains] += area_work
            clinics += area_work
        new_gap = (new_points.max(axis=1) - new_points.min(axis=1)) / points.mean()

        allowed = (
            (new_work >= lowest).all(axis=1)
            & (new_work <= highest).all(axis=1)
            & (clinics <= most_clinics)
            & (new_gap < best[-1].gap - TIE)
        )
        # Fairest first, so the first one that stays in one piece is the best.
        order = np.lexsort((clinics, np.round(new_gap, 9)))
        winner = next(
            (changes[i] for i in order if allowed[i] and _touching(city, plan, changes[i])), None
        )
        best.append(describe(city, plan, winner) if winner else best[-1])
    return best


def simple_fixes(city: City, plan: Mapping, most_moves: int) -> list[Fix]:
    """Repeat the single best move. This is what a careful person would do by hand."""
    fixes, change = [describe(city, plan, ())], dict()
    current = dict(plan)
    for _ in range(most_moves):
        step = best_fixes(city, current, 1)[1]
        for area, rep in step.change:
            change[area] = rep
            if rep == plan[area]:
                del change[area]  # moved back to where it started
        current = apply_change(plan, tuple(change.items()))
        fixes.append(describe(city, plan, tuple(sorted(change.items()))))
    return fixes


def in_order(city: City, plan: Mapping, change: Change) -> tuple[list[Move], bool]:
    """The moves in an order that keeps every territory in one piece at each step.

    Returns False if there is no such order, so they must all happen together.
    """

    def order(current: dict, left: frozenset) -> list[Move] | None:
        if not left:
            return []
        for area, rep in sorted(left):
            after = {**current, area: rep}
            if in_one_piece(after, city.graph, {current[area], rep}):
                rest = order(after, left - {(area, rep)})
                if rest is not None:
                    return [(area, rep), *rest]
        return None

    found = order(dict(plan), frozenset(change))
    return (found, True) if found is not None else (sorted(change), False)
