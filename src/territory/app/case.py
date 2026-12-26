"""The plan being looked at (the ready example or an uploaded list) and the questions we ask of it."""

import json
import math
import os
import re
from concurrent.futures.process import BrokenProcessPool
from dataclasses import dataclass, replace
from functools import cached_property
from hashlib import sha256

import networkx as nx
import numpy as np
import pandas as pd

from territory.charts import short_number
from territory.facts import LEAD_PLAN, STRICT, tradeoff_rows
from territory.local_search import search
from territory.measures import gap, territory_totals
from territory.moves import City, Fix, describe, in_order, simple_fixes
from territory.optimise import BestPlan, solve_one, tidy
from territory.paths import RESULTS
from territory.plans import furthest_from_average
from territory.rank import MAIN_LIMIT, load_saved_gaps
from territory.sample import PlanError, gaps, sample_plans, share_fairer, totals_by_plan
from territory.study import Study
from territory.tradeoff import STOP_BELOW, read_moves, read_tradeoff
from territory.upload import ReadList
from territory.workers import worker_pool

MOST_MOVES = 10
QUICK_STEPS, QUICK_RUNS = 5_000, 4
SOLVER_SECONDS = 8


class LockError(ValueError):
    """A locked area can't stay as it is. The message says which one."""


@dataclass(frozen=True)
class Case:
    """A plan with its numbers. Areas are numbered as in the study, reps from 0.

    A real list can have two reps in one area, or a territory in two pieces. Every method here needs one rep
    per area and whole territories, so "plan" is tidied up first. "held" keeps the list as it was: what each rep
    has in each area. Everything we call "now" comes from held, and every customer who changes rep counts as moved.
    """

    is_example: bool
    plan: dict[int, int]
    points: dict[int, float]
    clinics: dict[int, float]
    reps: list[str]
    loose_limit: float
    things: str = "customers"  # what is being visited
    notes: tuple[str, ...] = ()  # what the reader of the memo must know about the list
    held: dict[tuple[int, int], tuple[float, float]] | None = None  # (area, rep): potential and customers
    first_plan: dict[int, int] | None = None  # the rep with the most in each area, before any joining up

    @cached_property
    def key(self) -> str:
        """A short code for this plan and its numbers, so saved answers are never mixed up."""
        text = repr((self.reps, sorted(self.plan.items()), sorted(self.points.items()), sorted(self.clinics.items()),
                     sorted((self.held or {}).items())))
        return sha256(text.encode()).hexdigest()[:16]

    @cached_property
    def holdings(self) -> dict[tuple[int, int], tuple[float, float]]:
        return self.held or {(area, rep): (self.points[area], self.clinics[area]) for area, rep in self.plan.items()}

    @cached_property
    def holders(self) -> dict[int, set[int]]:
        """Who has each area in the list as given. An area that isn't in the list has the rep we gave it to."""
        listed = {area for area, _ in self.holdings}
        found = {area: {rep} for area, rep in self.drawn_plan.items() if area not in listed}
        for area, rep in self.holdings:
            found.setdefault(area, set()).add(rep)
        return found

    @property
    def totals(self) -> dict[int, float]:
        """Each rep's potential now, as in the list."""
        return {rep: sum(p for (_, r), (p, _) in self.holdings.items() if r == rep) for rep in range(len(self.reps))}

    @property
    def work(self) -> dict[int, float]:
        """Each rep's customers now, as in the list."""
        return {rep: sum(w for (_, r), (_, w) in self.holdings.items() if r == rep) for rep in range(len(self.reps))}

    @property
    def drawn_plan(self) -> dict[int, int]:
        """What the map of today shows. An area with two reps is drawn for the one with the most there."""
        return self.first_plan or self.plan

    def changes(self, after: dict[int, int]) -> list[tuple[int, int, float, float]]:
        """Every (area, old rep, potential, customers) that would change rep, compared with the list."""
        found = [(area, rep, p, w) for (area, rep), (p, w) in self.holdings.items() if after[area] != rep]
        listed = {area for area, _ in self.holdings}
        found += [(area, rep, 0.0, 0.0) for area, rep in self.plan.items() if after[area] != rep and area not in listed]
        return sorted(found)

    def city(self, study: Study, locked: frozenset = frozenset()) -> City:
        return City(study.graph, self.points, self.clinics, self.loose_limit, locked)


@dataclass(frozen=True)
class Rank:
    """Share of sampled plans that are fairer, under one workload rule."""

    limit: float
    share: float
    plans: int
    breaks_rule: bool
    runs_apart: float | None  # how far the quick runs were from each other


def plain(text: str) -> str:
    """Text from someone's file, safe to put in a page: no links, pictures or bold from odd names."""
    return re.sub(r"([\\`*_{}\[\]()#+!|<>$~:&-])", r"\\\1", text)


def example_case(study: Study) -> Case:
    return Case(
        is_example=True,
        plan=dict(study.plans[f"{LEAD_PLAN}-6"]),
        points=study.points(),
        clinics=study.clinics,
        reps=[f"Rep {letter}" for letter in "ABCDEF"],
        loose_limit=MAIN_LIMIT,
        things="health facilities",
    )


def loose_limit_for(plan: dict[int, int], clinics: dict[int, float]) -> float:
    """The same rule as in the study: 25%, or the next multiple of 5% that the plan fits."""
    return max(STRICT, math.ceil(furthest_from_average(plan, clinics) * 20 - 1e-9) / 20)


def uploaded_case(found: ReadList) -> Case:
    limit = loose_limit_for(found.plan, found.visits)
    number = {name: rep for rep, name in enumerate(found.reps)}
    held = {(area, number[name]): amounts for (area, name), amounts in found.held.items() if name in number}
    return Case(False, dict(found.plan), found.points, found.visits, found.reps, limit, notes=list_notes(found),
                held=held, first_plan=dict(found.plan))


def list_notes(found: ReadList) -> tuple[str, ...]:
    """What was changed or left out when the list was read. It goes in the memo, so the reader knows too."""
    notes = []
    if left := len(found.left_out):
        notes.append(f"{left:,} of the {found.rows:,} rows in the list could not be used. "
                     f"They hold {found.value_left_out:.0%} of its total.")
        if found.amounts_unread:
            notes.append(f"{found.amounts_unread:,} of them had no amount we could read, so the real share is not known.")
    return (" ".join(notes),) if notes else ()


def sensible_stop(gaps: list[float]) -> int:
    """The study's stopping rule. If the first moves can do nothing alone, start from where they begin to help."""
    helps = [n for n, left in enumerate(gaps) if gaps[0] - left >= STOP_BELOW * gaps[0]]
    if not gaps[0] or not helps:
        return 0
    rest = gaps[helps[0] :]
    for extra in range(len(rest) - 1):
        if rest[extra] - rest[extra + 1] < STOP_BELOW * gaps[0]:
            return helps[0] + extra
    return len(gaps) - 1


def tidying_words(case: Case) -> str:
    """What it costs to give each area one rep and join up each territory, before any move. Empty if nothing changed."""
    areas = {area for area, *_ in case.changes(case.plan)}
    if not areas:
        return ""
    count = f"{len(areas)} {'area' if len(areas) == 1 else 'areas'}"
    before, after = gap(case.totals.values()), gap(territory_totals(case.plan, case.points).values())
    return (f"The changes include {count} moved only to give each area one rep and keep each territory in one piece. "
            f"That alone takes the gap from {before:.0%} to {after:.0%}. The other moves start from there.")


def choose_stop(case: Case, gaps: list[float]) -> int:
    """Where the slider starts. It must beat the list as it is today, not only the tidied-up version."""
    stop, today = sensible_stop(gaps), gap(case.totals.values())
    if gaps[stop] < today:
        return stop
    return next((moves for moves, left in enumerate(gaps) if left < (1 - STOP_BELOW) * today), stop)


def with_plan(case: Case, plan: dict[int, int]) -> Case:
    return replace(case, plan=plan, loose_limit=max(case.loose_limit, loose_limit_for(plan, case.clinics)))


def loose_pieces(study: Study, case: Case) -> dict[int, list[int]]:
    """For each rep, the areas cut off from their main territory (the piece with most clinics)."""
    found = {}
    for rep in sorted(set(case.plan.values())):
        own = [area for area, owner in case.plan.items() if owner == rep]
        pieces = list(nx.connected_components(study.graph.subgraph(own)))
        pieces.sort(key=lambda piece: (-sum(case.clinics[a] for a in piece), min(piece)))
        if len(pieces) > 1:
            found[rep] = sorted(area for piece in pieces[1:] for area in piece)
    return found


def moved_locks(case: Case, after: dict[int, int], locked: frozenset) -> list[int]:
    """Locked areas where someone in the list as given would lose customers. Tidying up counts as moving."""
    return [area for area in sorted(locked) if case.holders[area] != {after[area]}]


def check_locks(study: Study, case: Case, after: dict[int, int], locked: frozenset) -> None:
    if moved := moved_locks(case, after, locked):
        raise LockError(f"Locked areas would move: {', '.join(study.names[area] for area in moved)}.")


def join_pieces(study: Study, case: Case, locked: frozenset = frozenset()) -> Case:
    """Give each cut-off area to the nearest main territory. Stops if that would move a locked area."""
    cut_off = {area for areas in loose_pieces(study, case).values() for area in areas}
    kept = {area: rep for area, rep in case.plan.items() if area not in cut_off}
    _, paths = nx.multi_source_dijkstra(study.graph, set(kept), weight="km")
    joined = {area: kept[paths[area][0]] for area in study.graph}
    check_locks(study, case, joined, locked)
    return with_plan(case, joined)


def allowed_reps(study: Study, case: Case, after: dict[int, int], area: int, locked: frozenset) -> list[int]:
    """Reps this one area could go to without breaking a rule."""
    if area in locked:
        return []
    others = {after[n] for n in study.graph[area]} | {case.plan[area]}
    return [
        rep for rep in sorted(others - {after[area]}) if not rules_broken(study, case, {**after, area: rep}, locked)
    ]


def _quick_run(task: tuple) -> np.ndarray | None:
    graph, clinics, points, reps, limit, seed = task
    try:
        run = sample_plans(graph, clinics, reps, limit, QUICK_STEPS, seed)
    except PlanError:
        return None  # no plan fits this rule
    return gaps(totals_by_plan(run.labels, np.array([points[area] for area in run.areas]), reps))


def sampled_gaps_for(study: Study, case: Case) -> dict[float, list[np.ndarray]]:
    """Gaps of sampled plans under each rule. Saved for the example, drawn now for a list."""
    if case.is_example:
        return {limit: [load_saved_gaps(limit)] for limit in (MAIN_LIMIT, STRICT)}
    limits = sorted({case.loose_limit, STRICT}, reverse=True)
    tasks = [
        (study.graph, case.clinics, case.points, len(case.reps), limit, seed)
        for limit in limits
        for seed in range(1, QUICK_RUNS + 1)
    ]
    try:
        # "spawn" starts clean helpers, the way Windows always does.
        with worker_pool(min(len(tasks), os.cpu_count() or 1)) as pool:
            found = list(pool.map(_quick_run, tasks))
    except BrokenProcessPool:  # some computers do not allow helpers, so do it one by one
        found = [_quick_run(task) for task in tasks]
    by_limit = {limit: found[i * QUICK_RUNS : (i + 1) * QUICK_RUNS] for i, limit in enumerate(limits)}
    return {limit: runs for limit, runs in by_limit.items() if all(run is not None for run in runs)}


def ranks(case: Case, plan: dict[int, int] | None, sampled: dict[float, list[np.ndarray]]) -> list[Rank]:
    """How a plan compares with the sampled ones. No plan means today's list."""
    totals = territory_totals(plan, case.points) if plan else case.totals
    work = territory_totals(plan, case.clinics) if plan else case.work
    own, average = gap(totals.values()), sum(work.values()) / len(work)
    furthest = max(abs(w / average - 1) for w in work.values())
    found = []
    for limit, runs in sampled.items():
        shares = [share_fairer(run, own) for run in runs]
        found.append(
            Rank(
                limit=limit,
                share=float(np.mean(shares)),
                plans=sum(len(run) for run in runs),
                breaks_rule=furthest > limit + 1e-9,
                runs_apart=max(shares) - min(shares) if len(shares) > 1 else None,
            )
        )
    return found


def tradeoff_line(study: Study, case: Case, locked: frozenset = frozenset()) -> tuple[list[BestPlan], list[Fix]]:
    """The best plan for 0 to 10 moves, and the simple fix for the same.

    The example uses the saved, longer runs. A list uses the quick search, so nothing is proven yet.
    """
    check_locks(study, case, case.plan, locked)
    city = case.city(study, locked)
    simple = simple_fixes(city, case.plan, MOST_MOVES)
    if case.is_example and not locked:
        table = read_tradeoff()
        best = [
            BestPlan(row.moves_allowed, describe(city, case.plan, tuple(sorted(read_moves(row.moves).items()))), row.lowest_possible)
            for row in tradeoff_rows(table, LEAD_PLAN).itertuples()
        ]
        return best, simple
    found = search(city, case.plan, MOST_MOVES)
    return tidy([BestPlan(n, fix, fix.gap if n == 0 else 0.0) for n, fix in enumerate(found)]), simple


def prove(study: Study, case: Case, start: BestPlan, locked: frozenset) -> BestPlan:
    """Give the solver a few seconds to improve or prove one answer."""
    if start.proven or start.moves_allowed == 0:
        return start
    city = case.city(study, locked)
    answer = solve_one(city, case.plan, start.moves_allowed, float("inf"), start.fix, SOLVER_SECONDS)
    known = min(max(start.lowest_possible, answer.lowest_possible), answer.fix.gap)  # never forget what we knew
    return replace(answer, lowest_possible=known)


def change_between(before: dict[int, int], after: dict[int, int]) -> tuple:
    return tuple(sorted((area, rep) for area, rep in after.items() if before[area] != rep))


def move_table(study: Study, case: Case, after: dict[int, int]) -> pd.DataFrame:
    """Everything that changes rep, in a workable order, with each rep's running total."""
    ordered, step_by_step = in_order(case.city(study), case.plan, change_between(case.plan, after))
    when, moved = {}, {}
    for area, rep in ordered:
        first = [study.names[n] for n in study.graph[area] if moved.get(n) == rep]
        touches_now = any(case.plan[n] == rep for n in study.graph[area])
        when[area] = "Any time" if touches_now else f"After {first[0]}" if first else "With the others"
        if not step_by_step:
            when[area] = "All together"
        moved[area] = rep

    # Tidying up comes first: areas with two reps, and areas cut off from the rest of a territory.
    place = {area: number for number, area in enumerate(when)}
    changes = sorted(case.changes(after), key=lambda c: (place.get(c[0], -1), c[0], c[1]))
    running, rows = case.totals, []
    for area, old, potential, customers in changes:
        new = after[area]
        before = short_number(running[old]), short_number(running[new])
        running[old] -= potential
        running[new] += potential
        what = (f"{case.reps[old]}: {before[0]} to {short_number(max(running[old], 0))}. "
                f"{case.reps[new]}: {before[1]} to {short_number(running[new])}")
        shared = len(case.holders[area]) > 1
        if not potential:
            waiting = [study.names[other] for other, text in when.items() if text == f"After {study.names[area]}"]
            what = f"Links {case.reps[new]} to {waiting[0]}" if waiting else \
                "Gives the area one rep" if shared else "Keeps a territory in one piece"
        rows.append(
            {
                "Area": study.names[area],
                "From": case.reps[old],
                "To": case.reps[new],
                "Potential": round(potential, 1),
                case.things.capitalize(): customers,
                "When": when.get(area) or ("First: one rep per area" if shared else "First: joins a territory up"),
                "What it does": what,
            }
        )
    columns = ["Area", "From", "To", "Potential", case.things.capitalize(), "When", "What it does"]
    return pd.DataFrame(rows, columns=columns)


def rules_broken(study: Study, case: Case, after: dict[int, int], locked: frozenset) -> list[str]:
    """What is wrong with a plan made by hand. Empty means nothing."""
    problems = []
    for rep, areas in loose_pieces(study, replace(case, plan=after)).items():
        names = ", ".join(study.names[a] for a in areas[:3]) + ("…" if len(areas) > 3 else "")
        problems.append(f"{case.reps[rep]}'s territory is in more than one piece. Cut off: {names}.")
    missing = set(case.plan.values()) - set(after.values())
    problems += [f"{case.reps[rep]} has no areas left." for rep in sorted(missing)]
    if not missing and furthest_from_average(after, case.clinics) > case.loose_limit + 1e-9:
        problems.append(f"A rep is more than {case.loose_limit:.0%} away from the average number of {case.things}.")
    if moved := moved_locks(case, after, locked):
        problems.append(f"Locked areas have moved: {', '.join(study.names[area] for area in moved)}.")
    return problems


def saved_stop() -> int:
    """The stopping point worked out in the study for the example."""
    checks = json.loads((RESULTS / "tradeoff_checks.json").read_text(encoding="utf-8"))
    return int(checks["where_to_stop"][LEAD_PLAN])
