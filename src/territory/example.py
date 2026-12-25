"""The made-up 12-area city. Every number here is invented to explain the idea.

Run it with:  python -m territory.example
"""

import networkx as nx

from territory.enumerate_plans import all_plans
from territory.measures import areas_moved, gap_amount, territory_totals

# AED millions. Made up.
VALUES = [
    [9, 8, 7, 6],  # Rep A
    [4, 5, 3, 4],  # Rep B
    [2, 3, 2, 1],  # Rep C
]
REPS = ["A", "B", "C"]
MIN_AREAS, MAX_AREAS = 3, 5


def example_city() -> tuple[nx.Graph, dict, dict]:
    """The neighbour map, the potential of each area and the current plan."""
    graph = nx.grid_2d_graph(3, 4)  # left, right, up and down, not diagonal
    potential = {(row, col): VALUES[row][col] for row, col in graph.nodes}
    current = {(row, col): REPS[row] for row, col in graph.nodes}
    return graph, potential, current


def analyse_example() -> dict:
    """List every sensible plan, rank the current one, and find the best for each number of moves."""
    graph, potential, current = example_city()
    current_gap = gap_amount(territory_totals(current, potential).values())

    fairer = same = less_fair = 0
    best_by_moves: dict[int, float] = {}
    for plan in all_plans(graph, len(REPS), MIN_AREAS, MAX_AREAS):
        plan_gap = gap_amount(territory_totals(plan, potential).values())
        fairer += plan_gap < current_gap
        same += plan_gap == current_gap
        less_fair += plan_gap > current_gap
        moves = areas_moved(current, plan)
        best_by_moves[moves] = min(plan_gap, best_by_moves.get(moves, plan_gap))

    # "Up to this many moves" can never be worse than fewer moves.
    best_up_to, best = [], float("inf")
    for moves in range(max(best_by_moves) + 1):
        best = min(best, best_by_moves.get(moves, best))
        best_up_to.append(best)

    return {
        "plans": fairer + same + less_fair,
        "totals": territory_totals(current, potential),
        "gap": current_gap,
        "fairer": fairer,
        "same": same,
        "less_fair": less_fair,
        "best_gap_by_moves": best_up_to,
        "best_gap_exact_moves": dict(sorted(best_by_moves.items())),
    }


if __name__ == "__main__":
    for name, value in analyse_example().items():
        print(f"{name}: {value}")
