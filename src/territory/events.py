"""What happens to a plan when something changes. Each event returns (case, new gap) pairs."""

import networkx as nx

from territory.estimate import read_weights
from territory.measures import gap, territory_totals
from territory.study import Study
from territory.suggest import rep_name

Cases = list[tuple[str, float]]


def hand_over(graph: nx.Graph, points: dict, plan: dict[int, int], leaver: int) -> dict[int, int]:
    """Share out a leaver's areas. The poorest rep who touches a free area takes the largest one.

    Totals are rounded so that a tie is settled by rep order, not by the last digit of a float.
    """
    after = {area: rep for area, rep in plan.items() if rep != leaver}
    totals = territory_totals(after, points)
    free = set(plan) - set(after)
    while free:
        for rep in sorted(totals, key=lambda r: (round(totals[r], 6), r)):
            touching = {area for area in free if any(after.get(n) == rep for n in graph[area])}
            if touching:
                area = max(sorted(touching), key=lambda a: points[a])
                after[area] = rep
                totals[rep] += points[area]
                free.remove(area)
                break
    return after


def rep_leaves(study: Study, plan: dict[int, int]) -> Cases:
    points = study.points()
    return [
        (f"{rep_name(leaver)} leaves", gap(territory_totals(hand_over(study.graph, points, plan, leaver), points).values()))
        for leaver in sorted(set(plan.values()))
    ]


def make_room(graph: nx.Graph, points: dict, clinics: dict, plan: dict[int, int]) -> dict[int, int]:
    """Give a new rep a territory, one best move at a time.

    They start in the busiest area that the richest rep can give up. If that rep has only one area, the next richest gives.
    """
    totals, newcomer = territory_totals(plan, points), max(plan.values()) + 1

    def may_leave(after: dict, area: int) -> bool:
        rest = [a for a, rep in after.items() if rep == after[area] and a != area]
        return bool(rest) and nx.is_connected(graph.subgraph(rest))

    after = dict(plan)
    for giver in sorted(totals, key=lambda rep: (-totals[rep], rep)):
        if starts := [a for a, rep in plan.items() if rep == giver and may_leave(plan, a)]:
            break
    else:
        raise ValueError("No rep can give up an area.")
    after[max(sorted(starts), key=lambda a: clinics[a])] = newcomer
    while True:
        now = gap(territory_totals(after, points).values())
        options = [
            (round(gap(territory_totals({**after, area: newcomer}, points).values()), 9), area)
            for area, rep in after.items()
            if rep != newcomer and any(after[n] == newcomer for n in graph[area]) and may_leave(after, area)
        ]
        smallest, area = min(options, default=(now, None))
        if smallest >= now - 1e-9:
            return after
        after[area] = newcomer


def new_rep_joins(study: Study, plan: dict[int, int]) -> Cases:
    points = study.points()
    after = make_room(study.graph, points, study.clinics, plan)
    return [("A new rep joins", gap(territory_totals(after, points).values()))]


def _active(study: Study):
    return study.counts[(study.counts["status"] == "FAC_ACT") & study.counts["area_id"].isin(set(study.graph))]


def _gap_with(study: Study, plan: dict[int, int], counts, weights) -> float:
    value = (counts["clinics"] * counts["size_group"].map(weights)).groupby(counts["area_id"]).sum()
    return gap(territory_totals(plan, {area: float(value.get(area, 0.0)) for area in plan}).values())


def big_hospital_closes(study: Study, plan: dict[int, int]) -> Cases:
    counts, weights = _active(study), read_weights()["main"]
    cases = []
    for index, row in counts[counts["size_group"] == "hospital_large"].iterrows():
        fewer = counts.copy()
        fewer.loc[index, "clinics"] -= 1
        cases.append((f"A large hospital closes in {study.names[row['area_id']]}", _gap_with(study, plan, fewer, weights)))
    return cases


def one_type_shrinks(study: Study, plan: dict[int, int]) -> Cases:
    counts, weights = _active(study), read_weights()["main"]
    return [
        (f"{group} counts for half", _gap_with(study, plan, counts, weights.where(weights.index != group, weights / 2)))
        for group in weights.index
    ]
