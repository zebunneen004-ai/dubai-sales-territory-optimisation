"""Draw the maps and charts as plain SVG, so pages need no extra files and work offline."""

from html import escape

import geopandas as gpd
import numpy as np
import pandas as pd

from territory.load import LOCAL_METRES
from territory.study import Study, load_shapes

# The busy part of the city. Desert areas and Hatta fall outside the picture.
MAP_WEST, MAP_SOUTH, MAP_EAST, MAP_NORTH = 298_000, 2_756_000, 347_000, 2_803_500
MAP_WIDTH = 500


def _map_shapes(study: Study) -> gpd.GeoDataFrame:
    shapes = load_shapes().to_crs(LOCAL_METRES)
    shapes = shapes.clip((MAP_WEST, MAP_SOUTH, MAP_EAST, MAP_NORTH))
    return shapes[shapes["area_id"].isin(study.graph)]


def _path(shape) -> str:
    """One area as SVG path text."""
    scale = MAP_WIDTH / (MAP_EAST - MAP_WEST)
    text = ""
    for part in getattr(shape, "geoms", [shape]):
        if part.geom_type != "Polygon":
            continue
        for ring in (part.exterior, *part.interiors):
            points = np.asarray(ring.coords)
            x, y = (points[:, 0] - MAP_WEST) * scale, (MAP_NORTH - points[:, 1]) * scale
            steps = " ".join(f"{a:.1f},{b:.1f}" for a, b in zip(x, y))
            text += f"M{steps}Z"
    return text


def map_definitions(study: Study) -> str:
    """Every area once, so several maps can reuse the same shapes."""
    paths = "".join(
        f'<path id="a{row.area_id}" d="{_path(row.geometry)}"/>'
        for row in _map_shapes(study).itertuples()
    )
    return f'<svg width="0" height="0" class="hidden" aria-hidden="true"><defs>{paths}</defs></svg>'


def shade(total: float, average: float) -> str:
    """Five steps from well below average to well above."""
    difference = total / average - 1
    if difference < -0.25:
        return "low2"
    if difference < -0.08:
        return "low1"
    if difference <= 0.08:
        return "mid"
    if difference <= 0.25:
        return "high1"
    return "high2"


def territory_map(
    study: Study, plan: dict[int, int], points: dict[int, float], moved: set[int], label: str
) -> str:
    """One map, coloured by how much potential each rep has compared with the average."""
    shapes = _map_shapes(study).assign(rep=lambda t: t["area_id"].map(plan))
    totals = pd.Series(points).groupby(pd.Series(plan)).sum()
    average = totals.mean()
    height = MAP_WIDTH * (MAP_NORTH - MAP_SOUTH) / (MAP_EAST - MAP_WEST)
    scale = MAP_WIDTH / (MAP_EAST - MAP_WEST)

    areas = "".join(
        f'<use href="#a{row.area_id}" class="{shade(totals[row.rep], average)}" '
        f'data-tip="{escape(study.names[row.area_id])}|Rep {chr(65 + row.rep)}, '
        f"{points[row.area_id]:.1f} points, {study.clinics[row.area_id]} clinics\"/>"
        for row in shapes.itertuples()
    )
    outlines, labels = "", ""
    for rep, group in shapes.groupby("rep"):
        whole = group.geometry.buffer(40).union_all().buffer(-40)
        outlines += f'<path class="border" d="{_path(whole)}"/>'
        # Put the label in the busiest part of the territory, not in the middle of the desert.
        weight = group["area_id"].map(study.clinics).to_numpy() + 0.01
        centres = group.geometry.representative_point()
        middle = np.average(centres.x, weights=weight), np.average(centres.y, weights=weight)
        nearest = ((centres.x - middle[0]) ** 2 + (centres.y - middle[1]) ** 2).idxmin()
        x = (centres.x[nearest] - MAP_WEST) * scale
        y = (MAP_NORTH - centres.y[nearest]) * scale
        labels += (
            f'<g class="tag" transform="translate({x:.0f},{y:.0f})"><rect x="-29" y="-12" width="58" '
            f'height="24" rx="12"/><text y="4.5"><tspan class="strong">{chr(65 + rep)}</tspan> '
            f"{totals[rep]:.0f}</text></g>"
        )
    changed = "".join(
        f'<use href="#a{area}" class="moved"/>' for area in sorted(moved & set(shapes["area_id"]))
    )
    return (
        f'<svg class="map" viewBox="0 0 {MAP_WIDTH} {height:.0f}" role="img" aria-label="{escape(label)}">'
        f"{areas}{outlines}{changed}{labels}</svg>"
    )


def histogram(bins: pd.DataFrame, markers: list[tuple[str, float]], label: str) -> str:
    """How many sampled plans have each size of gap, with lines for our own plans."""
    width, height, left, right, top, bottom = 440, 210, 10, 10, 44, 38
    largest_gap = 2.4
    bins = bins[bins["gap_from"] < largest_gap - 1e-9]
    tallest, total = bins["plans"].max(), bins["plans"].sum()

    def across(value: float) -> float:
        return left + value / largest_gap * (width - left - right)

    floor = height - bottom
    bars = ""
    for row in bins.itertuples():
        size = row.plans / tallest * (floor - top - 6)
        if row.plans == 0:
            continue
        x, w = across(row.gap_from) + 1, across(0.1) - across(0) - 2
        bars += (
            f'<g data-tip="{row.plans / total:.1%} of plans|have a gap of {row.gap_from:.0%} to '
            f'{row.gap_from + 0.1:.0%}"><rect class="hit" x="{x - 1:.1f}" y="{top}" '
            f'width="{w + 2:.1f}" height="{floor - top}"/><rect class="bar" x="{x:.1f}" '
            f'y="{floor - size:.1f}" width="{w:.1f}" height="{size:.1f}" rx="2"/></g>'
        )
    ticks = "".join(
        f'<text class="tick" x="{across(v):.1f}" y="{floor + 16}">{v:.0%}</text>'
        for v in (0, 0.5, 1, 1.5, 2)
    )
    lines = ""
    for number, (name, value) in enumerate(markers):
        x, y = across(value), 13 + 15 * number
        side = "end" if value > largest_gap * 0.6 else "start"
        shift = -5 if side == "end" else 5
        lines += (
            f'<line class="marker" x1="{x:.1f}" x2="{x:.1f}" y1="{y - 9}" y2="{floor}"/>'
            f'<text class="note" x="{x + shift:.1f}" y="{y}" text-anchor="{side}">{escape(name)}</text>'
        )
    return (
        f'<svg class="chart" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}">'
        f'{bars}<line class="axis" x1="{left}" x2="{width - right}" y1="{floor}" y2="{floor}"/>{ticks}'
        f'<text class="tick" x="{width / 2}" y="{height - 4}">Gap between richest and poorest rep</text>'
        f"{lines}</svg>"
    )


def settling_chart(settling: pd.DataFrame, plan: str) -> str:
    """The rank as each run gets longer. The four lines should come together."""
    width, height, left, right, top, bottom = 440, 220, 44, 12, 12, 40
    data = settling[settling["plan"] == plan]
    low, high = np.log10(data["plans"].min()), np.log10(data["plans"].max())
    ceiling = np.ceil(data["rank"].max() * 20) / 20

    def across(count: float) -> float:
        return left + (np.log10(count) - low) / (high - low) * (width - left - right)

    def up(rank: float) -> float:
        return height - bottom - rank / ceiling * (height - top - bottom)

    grid = "".join(
        f'<line class="grid" x1="{left}" x2="{width - right}" y1="{up(v):.1f}" y2="{up(v):.1f}"/>'
        f'<text class="tick side" x="{left - 6}" y="{up(v) + 4:.1f}">{v:.0%}</text>'
        for v in np.linspace(0, ceiling, 6)
    )
    ticks = "".join(
        f'<text class="tick" x="{across(n):.1f}" y="{height - bottom + 17}">{n:,}</text>'
        for n in (100, 1_000, 10_000)
    )
    lines = "".join(
        '<polyline class="run" points="'
        + " ".join(f"{across(r.plans):.1f},{up(r.rank):.1f}" for r in run.itertuples())
        + '"/>'
        for _, run in data.groupby("seed")
    )
    return (
        f'<svg class="chart small" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="Rank as each run gets longer">{grid}{lines}{ticks}'
        f'<text class="tick" x="{(left + width) / 2}" y="{height - 4}">Plans sampled so far in each run</text>'
        "</svg>"
    )


def tradeoff_chart(best: pd.DataFrame, simple: pd.DataFrame, stop: int) -> str:
    """The gap left after each extra move, for the best plan and for the simple fix."""
    width, height, left, right, top, bottom = 640, 300, 48, 92, 16, 44
    ceiling = np.ceil(best["gap"].max() * 5) / 5
    most = int(best["moves_allowed"].max())

    def across(moves: float) -> float:
        return left + moves / most * (width - left - right)

    def up(gap: float) -> float:
        return height - bottom - gap / ceiling * (height - top - bottom)

    grid = "".join(
        f'<line class="grid" x1="{left}" x2="{width - right}" y1="{up(v):.1f}" y2="{up(v):.1f}"/>'
        f'<text class="tick side" x="{left - 8}" y="{up(v) + 4:.1f}">{v:.0%}</text>'
        for v in np.linspace(0, ceiling, 6)
    )
    ticks = "".join(
        f'<text class="tick" x="{across(m):.1f}" y="{height - bottom + 18}">{m}</text>'
        for m in range(most + 1)
    )
    lines, dots = "", ""
    for name, rows in (("simple", simple), ("best", best)):
        path = " ".join(f"{across(r.moves_allowed):.1f},{up(r.gap):.1f}" for r in rows.itertuples())
        lines += f'<polyline class="line {name}" points="{path}"/>'
        for r in rows.itertuples():
            proof = ("proven best" if r.proven else "best found") if name == "best" else "simple fix"
            dots += (
                f'<g data-tip="{r.moves_allowed} moves, gap {r.gap:.0%}|{proof}, {r.clinics_moved} clinics '
                f'change rep"><circle class="hit" cx="{across(r.moves_allowed):.1f}" cy="{up(r.gap):.1f}" '
                f'r="12"/><circle class="dot {name}{"" if name == "simple" or r.proven else " open"}" '
                f'cx="{across(r.moves_allowed):.1f}" cy="{up(r.gap):.1f}" r="4.5"/></g>'
            )
    # Name each line at its right-hand end, and keep the two names apart.
    ends = {"best": up(best["gap"].iloc[-1]), "simple": up(simple["gap"].iloc[-1])}
    ends["simple"] = min(ends["simple"], ends["best"] - 16)
    names = "".join(
        f'<text class="note" x="{width - right + 10}" y="{ends[key] + 4:.1f}">{label}</text>'
        for key, label in (("best", "Best plan"), ("simple", "Simple fix"))
    )
    x = across(stop)
    mark = (
        f'<line class="marker stop" x1="{x:.1f}" x2="{x:.1f}" y1="{top}" y2="{height - bottom}"/>'
        f'<text class="note" x="{x + 7:.1f}" y="{top + 10}">A sensible place to stop</text>'
    )
    return (
        f'<svg class="chart wide" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="Gap left after each extra move">{grid}{mark}{lines}{dots}{names}{ticks}'
        f'<text class="tick" x="{(left + width - right) / 2}" y="{height - 6}">Areas moved</text></svg>'
    )
