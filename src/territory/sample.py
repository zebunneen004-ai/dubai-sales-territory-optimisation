"""Generate thousands of sensible plans with GerryChain's ReCom method.

ReCom repeats one step: merge two neighbouring territories, then split them again
at random so that both halves are connected and inside the workload limit.
"""

import random
from collections.abc import Hashable, Mapping
from dataclasses import dataclass
from functools import partial

import networkx as nx
import numpy as np
from gerrychain import Graph, MarkovChain, Partition, constraints
from gerrychain.partition import recursive_tree_part
from gerrychain.proposals import recom
from gerrychain.tree import PopulationBalanceError, bipartition_tree
from gerrychain.updaters import Tally

WORK = "work"
TRIES_PER_CUT, FRESH_STARTS = 2_000, 25  # for the starting plan only


class PlanError(ValueError):
    """The city cannot be split as asked. The message says why."""


def check_city(graph: nx.Graph, work: Mapping[Hashable, float], reps: int, limit: float) -> None:
    """Stop early, with a clear message, if no sensible plan can exist."""
    if reps < 2:
        raise PlanError("There must be at least two reps. With one rep there is nothing to compare.")
    if len(graph) < reps:
        raise PlanError(f"There are {reps} reps but only {len(graph)} areas.")
    if not nx.is_connected(graph):
        pieces = nx.number_connected_components(graph)
        raise PlanError(f"The map is in {pieces} separate pieces. Add links to join them up.")
    if any(area not in work or not work[area] >= 0 for area in graph):  # also catches missing values
        raise PlanError("Every area needs an amount of work of zero or more.")
    total = sum(work.values())
    if total <= 0:
        raise PlanError("There is no work anywhere, so territories cannot be compared.")
    busiest = max(work, key=work.get)
    if work[busiest] > total / reps * (1 + limit):
        raise PlanError(
            f"Area {busiest} alone has more work than one territory may hold. "
            "Use fewer reps or a looser limit."
        )


@dataclass(frozen=True)
class SampleRun:
    """Every plan from one run. Row = step, column = area, value = territory number."""

    areas: list[Hashable]
    labels: np.ndarray
    seed: int


def _starting_plan(plain: nx.Graph, reps: int, average: float, limit: float, generator: random.Random) -> dict:
    """A random plan that follows the rules.

    It is cut off one territory at a time, and what is left can turn out to be impossible
    to split. So we give up on a dead end early and begin again.
    """
    for _ in range(FRESH_STARTS):
        try:
            return recursive_tree_part(
                Graph.from_networkx(plain), range(reps), average, WORK, limit,
                bipartition_tree_fn=partial(bipartition_tree, max_attempts=TRIES_PER_CUT), rng=generator,
            )
        except (RuntimeError, PopulationBalanceError):
            continue
    raise PlanError(
        f"No starting plan was found with every rep within {limit:.0%} of the average. "
        "Use fewer reps or a looser limit."
    )


def sample_plans(
    graph: nx.Graph, work: Mapping[Hashable, float], reps: int, limit: float, steps: int, seed: int
) -> SampleRun:
    """Run the chain once from its own random starting plan.

    limit is how far a territory's work may be from the average: 0.25 means 25% either side.
    Potential is never passed in, so the sampling cannot favour or avoid equal potential.
    """
    check_city(graph, work, reps, limit)
    # GerryChain numbers areas 0, 1, 2 and so on inside, so we do the same.
    areas = sorted(graph)
    number = {area: column for column, area in enumerate(areas)}
    plain = nx.Graph()
    plain.add_nodes_from((number[area], {WORK: work[area]}) for area in areas)
    plain.add_edges_from(sorted(tuple(sorted((number[a], number[b]))) for a, b in graph.edges))
    average = sum(work.values()) / reps

    generator = random.Random(seed)
    start = _starting_plan(plain, reps, average, limit, generator)
    chain = MarkovChain(
        proposal_fn=partial(recom, pop_col=WORK, pop_target=average, epsilon=limit),
        constraints=[constraints.contiguous],
        initial_partition=Partition(
            Graph.from_networkx(plain), start, updaters={WORK: Tally(WORK, alias=WORK)}
        ),
        total_steps=steps,
        rng=generator,
    )
    labels = np.empty((steps, len(areas)), dtype=np.int8)
    for step, plan in enumerate(chain):
        for column, territory in plan.assignment.items():
            labels[step, column] = territory
    return SampleRun(areas, labels, seed)


def totals_by_plan(labels: np.ndarray, values: np.ndarray, reps: int) -> np.ndarray:
    """Territory totals for every sampled plan. Row = plan, column = territory."""
    return np.column_stack([(labels == rep) @ values for rep in range(reps)])


def gaps(totals: np.ndarray) -> np.ndarray:
    """The gap of every plan."""
    return (totals.max(axis=1) - totals.min(axis=1)) / totals.mean(axis=1)


def spreads(totals: np.ndarray) -> np.ndarray:
    """The spread of every plan."""
    return totals.std(axis=1) / totals.mean(axis=1)


def share_fairer(sampled: np.ndarray, own: float) -> float:
    """Share of sampled plans that are strictly fairer than the company's plan.

    The tiny margin stops rounding from turning a tie into a win.
    """
    return float((sampled < own - 1e-9).mean())


def effective_sample_size(series: np.ndarray) -> float:
    """How many independent samples a run is worth, for one yes-or-no question.

    Plans next to each other in a run are similar, so 50,000 steps carry less
    information than 50,000 separate plans. We add up how strongly each step still
    resembles earlier ones, and stop when that fades out (Geyer's rule: stop when
    two neighbouring correlations no longer add up to more than zero).
    """
    series = np.asarray(series, dtype=float)
    count = len(series)
    centred = series - series.mean()
    if not centred.any():
        return float("nan")  # every plan gave the same answer, so this cannot be judged
    spectrum = np.fft.rfft(centred, 2 * count)
    correlation = np.fft.irfft(spectrum * np.conj(spectrum))[:count]
    correlation /= correlation[0]
    pairs = correlation[: count // 2 * 2].reshape(-1, 2).sum(axis=1)
    faded = np.flatnonzero(pairs <= 0)
    kept = pairs[: faded[0]] if len(faded) else pairs
    return float(min(count, count / (2 * kept.sum() - 1)))


def margin_of_error(shares: list[float], sizes: list[float]) -> float:
    """95% margin for the average of several runs, using their effective sample sizes."""
    variance = [p * (1 - p) / n for p, n in zip(shares, sizes) if n == n]
    return 1.96 * sum(variance) ** 0.5 / len(shares) if variance else float("nan")
