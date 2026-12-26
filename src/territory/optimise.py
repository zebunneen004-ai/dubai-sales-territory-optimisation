"""Find the fairest plan for a set number of moves, and say whether it is proven best.

The maths, in words:
- a yes or no choice for every area and rep: does this rep get this area?
- every area has exactly one rep, and only so many areas may change rep
- every rep's clinics stay inside the workload limit
- make the richest territory minus the poorest as small as possible

"In one piece" is hard to write down for every possible plan, so we add that rule
only for plans that break it, and solve again.
"""

import time
from collections.abc import Mapping
from dataclasses import dataclass

import highspy
import networkx as nx
import numpy as np

from territory.local_search import search
from territory.moves import City, Fix, check_plan, describe
from territory.measures import territory_totals

PROOF = 1e-6  # a gap this close to the lowest possible counts as proven


@dataclass(frozen=True)
class BestPlan:
    """The best plan for up to this many moves, and the lowest gap that could still exist."""

    moves_allowed: int
    fix: Fix
    lowest_possible: float

    @property
    def proven(self) -> bool:
        return self.fix.gap <= self.lowest_possible + PROOF


def reachable(city: City, plan: Mapping, most_moves: int) -> list[tuple]:
    """Each (area, rep) pair worth considering. Leaves out only what cannot happen.

    If a rep has more areas than we may move, they keep at least one. Anything they
    gain must link back to it through other gains, so it is at most that many steps away.
    """
    pairs = []
    for rep in sorted(set(plan.values())):
        own = {area for area, owner in plan.items() if owner == rep}
        near = set(city.graph)
        if len(own) > most_moves:
            steps = nx.multi_source_dijkstra_path_length(city.graph, own, cutoff=most_moves, weight=None)
            near = set(steps)
        pairs += [(area, rep) for area in city.graph if area in own or (area in near and area not in city.locked)]
    return pairs


class _Model:
    """The choices and rules, handed to the HiGHS solver."""

    def __init__(self, city: City, plan: Mapping, most_moves: int, most_clinics: float):
        self.city, self.plan, self.most_moves = city, plan, most_moves
        self.reps = sorted(set(plan.values()))
        self.average = sum(city.points.values()) / len(self.reps)
        self.lowest, self.highest = city.work_range(len(self.reps))
        self.solver = highspy.Highs()
        self.solver.setOptionValue("output_flag", False)
        self.solver.setOptionValue("threads", 1)  # the same answer every time
        self.solver.setOptionValue("mip_rel_gap", 0.0)
        self.solver.setOptionValue("mip_abs_gap", PROOF / 2)

        add = self.solver.addVariable
        self.pick = {pair: add(0, 1, 0, highspy.HighsVarType.kInteger) for pair in reachable(city, plan, most_moves)}
        self.top, self.bottom = add(0, highspy.kHighsInf, 1.0), add(0, highspy.kHighsInf, -1.0)
        for area in city.graph:
            self.rule([(self.pick[area, r], 1) for r in self.reps if (area, r) in self.pick], 1, 1)
        for rep in self.reps:
            own = [(area, var) for (area, r), var in self.pick.items() if r == rep]
            share = [(var, city.points[area] / self.average) for area, var in own]
            self.rule([*share, (self.top, -1)], -highspy.kHighsInf, 0)
            self.rule([*share, (self.bottom, -1)], 0, highspy.kHighsInf)
            self.rule([(var, city.work[area]) for area, var in own], self.lowest, self.highest)
            self.rule([(var, 1) for _, var in own], 1, highspy.kHighsInf)
            for area, _ in own:  # an area alone must touch another area of the same rep
                self.one_piece_rule({area}, area, rep, None)
        stays = [(area, self.pick[area, rep]) for area, rep in plan.items()]
        self.rule([(var, 1) for _, var in stays], len(plan) - most_moves, highspy.kHighsInf)
        if most_clinics < float("inf"):
            total = sum(city.work.values())
            self.rule([(var, city.work[a]) for a, var in stays], total - most_clinics, highspy.kHighsInf)

    def rule(self, terms: list[tuple], low: float, high: float) -> None:
        terms = [(var, value) for var, value in terms if value != 0]
        self.solver.addRow(
            low, high, len(terms), np.array([v.index for v, _ in terms], dtype=np.int32),
            np.array([value for _, value in terms], dtype=float),
        )

    def one_piece_rule(self, piece: set, area, rep, elsewhere) -> None:
        """If rep has this area, rep also has something next to the piece it sits in.

        True whenever the piece is too small to be the whole territory. If it might be
        the whole territory, the rule only applies when rep also has an area elsewhere.
        """
        around = {n for a in piece for n in self.city.graph[a]} - piece
        terms = [(self.pick[n, rep], 1) for n in around if (n, rep) in self.pick]
        terms.append((self.pick[area, rep], -1))
        own = sum(owner == rep for owner in self.plan.values())
        too_small = len(piece) < own - self.most_moves or sum(self.city.work[a] for a in piece) < self.lowest
        if too_small:
            self.rule(terms, 0, highspy.kHighsInf)
        elif elsewhere is not None:
            self.rule([*terms, (self.pick[elsewhere, rep], -1)], -1, highspy.kHighsInf)

    def start_from(self, plan: Mapping) -> None:
        totals = np.array(list(territory_totals(plan, self.city.points).values())) / self.average
        solution = highspy.HighsSolution()
        solution.col_value = [
            *(float(plan[area] == rep) for area, rep in self.pick), totals.max(), totals.min()
        ]
        self.solver.setSolution(solution)

    def solve(self, seconds: float) -> tuple[dict | None, float]:
        """The solver's plan (which may be in pieces) and the lowest gap still possible."""
        self.solver.setOptionValue("time_limit", self.solver.getRunTime() + seconds)
        self.solver.run()
        info = self.solver.getInfo()
        if info.primal_solution_status != highspy.SolutionStatus.kSolutionStatusFeasible:
            return None, max(0.0, info.mip_dual_bound)
        values = self.solver.getSolution().col_value
        plan = {area: rep for (area, rep), var in self.pick.items() if values[var.index] > 0.5}
        return plan, max(0.0, info.mip_dual_bound)

    def pieces_to_join(self, plan: Mapping) -> int:
        """Add a rule for every loose piece. Returns how many there were."""
        added = 0
        for rep in self.reps:
            own = [area for area, owner in plan.items() if owner == rep]
            pieces = sorted(nx.connected_components(self.city.graph.subgraph(own)), key=lambda p: (len(p), min(p)))
            for piece in pieces[:-1]:
                elsewhere = min(pieces[-1])
                for area in sorted(piece):
                    self.one_piece_rule(piece, area, rep, elsewhere)
                added += 1
        return added


def solve_one(city: City, plan: Mapping, most_moves: int, most_clinics: float, start: Fix, seconds: float) -> BestPlan:
    """The best plan for one number of moves, starting from a plan we already have."""
    deadline = time.perf_counter() + seconds
    model = _Model(city, plan, most_moves, most_clinics)
    best, bound = start, 0.0
    model.start_from(start.plan)
    while (left := deadline - time.perf_counter()) > 0.1:
        answer, low = model.solve(left)
        # Rules are only ever added, so the lowest possible gap can only go up.
        bound = max(bound, low)
        if answer is None:
            break
        if model.pieces_to_join(answer) == 0:
            change = tuple(sorted((a, r) for a, r in answer.items() if r != plan[a]))
            found = describe(city, plan, change)
            best = min(best, found, key=lambda fix: fix.gap)
            break
        model.start_from(best.plan)
    return BestPlan(most_moves, best, min(bound, best.gap))


def is_possible(city: City, plan: Mapping, most_moves: int, seconds: float) -> bool | None:
    """Is there any plan at all within this many moves that keeps every rule? None means we ran out of time."""
    deadline = time.perf_counter() + seconds
    model = _Model(city, plan, most_moves, float("inf"))
    for var in (model.top, model.bottom):
        model.solver.changeColCost(var.index, 0.0)  # any plan will do, so don't look for a fair one
    while (left := deadline - time.perf_counter()) > 0.1:
        answer, _ = model.solve(left)
        if answer is None:
            return False if model.solver.getModelStatus() == highspy.HighsModelStatus.kInfeasible else None
        if model.pieces_to_join(answer) == 0:
            return True
    return None


def tidy(answers: list[BestPlan]) -> list[BestPlan]:
    """More moves can never be worse, and a gap impossible with 5 moves is impossible with 4."""
    tidied = list(answers)
    for i in range(1, len(tidied)):
        fix = min(tidied[i].fix, tidied[i - 1].fix, key=lambda f: f.gap)
        tidied[i] = BestPlan(i, fix, min(tidied[i].lowest_possible, fix.gap))
    for i in range(len(tidied) - 2, 0, -1):
        fix, after = tidied[i].fix, min(tidied[i + 1].lowest_possible, tidied[i].fix.gap)
        tidied[i] = BestPlan(i, fix, max(tidied[i].lowest_possible, after))
    return tidied


def best_plans(
    city: City,
    plan: Mapping,
    most_moves: int,
    most_clinics: float = float("inf"),
    seconds: float = 120,
) -> list[BestPlan]:
    """The best plan for up to 0, 1, 2, ... moves."""
    check_plan(city, plan)
    starts = search(city, plan, most_moves, most_clinics)
    answers = [BestPlan(0, starts[0], starts[0].gap)]
    for moves in range(1, most_moves + 1):
        start = min(starts[moves], answers[-1].fix, key=lambda fix: fix.gap)
        answers.append(solve_one(city, plan, moves, most_clinics, start, seconds))
    return tidy(answers)
