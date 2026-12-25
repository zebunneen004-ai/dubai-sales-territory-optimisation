"""Recalculate the 12-area answers a different way, using none of the project's code.

It tries all 3^12 = 531,441 ways to label 12 areas with 3 reps and keeps the
sensible ones. Slower and cruder than the project code, which is the point.

Run it with:  python checks/check_example.py
"""

from itertools import permutations, product

VALUES = [9, 8, 7, 6, 4, 5, 3, 4, 2, 3, 2, 1]
CURRENT = (0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2)


def touching(a: int, b: int) -> bool:
    return abs(a // 4 - b // 4) + abs(a % 4 - b % 4) == 1


def in_one_piece(cells: list[int]) -> bool:
    reached, waiting = {cells[0]}, [cells[0]]
    while waiting:
        cell = waiting.pop()
        for other in cells:
            if other not in reached and touching(cell, other):
                reached.add(other)
                waiting.append(other)
    return len(reached) == len(cells)


def recalculate() -> dict:
    gaps, moves = [], []
    for labels in product(range(3), repeat=12):
        # Keep one version of each plan: reps numbered in order of first appearance.
        if list(dict.fromkeys(labels)) != [0, 1, 2]:
            continue
        groups = [[c for c in range(12) if labels[c] == rep] for rep in range(3)]
        if not all(3 <= len(g) <= 5 and in_one_piece(g) for g in groups):
            continue
        totals = [sum(VALUES[c] for c in g) for g in groups]
        gaps.append(max(totals) - min(totals))
        moves.append(
            min(
                sum(names[label] != old for label, old in zip(labels, CURRENT))
                for names in permutations(range(3))
            )
        )
    return {
        "plans": len(gaps),
        "fairer": sum(g < 22 for g in gaps),
        "same": sum(g == 22 for g in gaps),
        "less_fair": sum(g > 22 for g in gaps),
        "best_gap_by_moves": [
            min(g for g, m in zip(gaps, moves) if m <= limit) for limit in range(7)
        ],
    }


if __name__ == "__main__":
    answer = recalculate()
    print(answer)
    assert answer == {
        "plans": 159,
        "fairer": 130,
        "same": 6,
        "less_fair": 23,
        "best_gap_by_moves": [22, 16, 9, 8, 6, 4, 0],
    }
    print("Matches the project.")
