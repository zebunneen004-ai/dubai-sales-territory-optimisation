"""The live demo: one web page with the ready example. It needs no server and loads nothing else.

The moves come from the saved study. The page only adds up territories and checks the rules when someone moves an
area by hand. Loading your own list, locks and downloads are in the full app.
"""

import json
from pathlib import Path
from string import Template

import numpy as np

from territory.app.case import example_case, move_table
from territory.charts import MAP_NORTH, MAP_SOUTH, MAP_EAST, MAP_WEST, MAP_WIDTH, map_definitions, map_shapes
from territory.facts import LEAD_PLAN, STRICT, tradeoff_rows
from territory.upload import shown_names

TEMPLATES = Path(__file__).parent / "templates"
SCALE = MAP_WIDTH / (MAP_EAST - MAP_WEST)
TOUCHING_METRES = 15  # saved shapes are rounded, so two sides of one border can be a metre apart


def _line(shape) -> str:
    """A border as SVG path text. Single points, where areas only touch at a corner, are left out."""
    text = ""
    for part in getattr(shape, "geoms", [shape]):
        if part.geom_type == "LineString":
            points = np.asarray(part.coords)
            x, y = (points[:, 0] - MAP_WEST) * SCALE, (MAP_NORTH - points[:, 1]) * SCALE
            text += "M" + " ".join(f"{a:.1f},{b:.1f}" for a, b in zip(x, y))
    return text


def _borders(shapes) -> tuple[list[list], str]:
    """The line between every two areas, and the outer edge of the map. A plan shows the lines between two reps."""
    outline = {row.area_id: row.geometry.boundary for row in shapes.itertuples()}
    wider = {row.area_id: row.geometry.buffer(TOUCHING_METRES) for row in shapes.itertuples()}
    left, right = shapes.sindex.query(shapes.geometry, predicate="dwithin", distance=TOUCHING_METRES)
    codes = shapes["area_id"].to_numpy()
    between = []
    for a, b in sorted({(int(codes[i]), int(codes[j])) for i, j in zip(left, right) if codes[i] < codes[j]}):
        if line := _line(outline[a].intersection(wider[b])):
            between.append([a, b, line])
    whole = shapes.geometry.buffer(40).union_all().buffer(-40)
    return between, _line(whole.boundary)


def live_data(f: dict) -> dict:
    """Everything the page needs, from the study and its saved results."""
    study = f["study"]
    case = example_case(study)
    names, shapes = shown_names(study), map_shapes(study)
    centres = shapes.set_index("area_id").geometry.representative_point()
    between, edge = _borders(shapes)
    longer = f["reviews"]["one_more_move"]  # six moves got more time later, and was proven then
    options = []
    for row in tradeoff_rows(f["tradeoff"], LEAD_PLAN).itertuples():
        moves = [[int(part) for part in move.split(">")] for move in str(row.moves or "").split("; ") if ">" in move]
        table = move_table(study, case, {**case.plan, **dict(moves)})
        when = dict(zip(table["Area"], table["When"]))
        moves.sort(key=lambda move: list(when).index(study.names[move[0]]))
        proven = row.proven or (row.moves_allowed == longer["moves"] and longer["lowest_possible"] > row.gap - 1e-5)
        options.append({"moves": moves, "when": [when[study.names[area]] for area, _ in moves],
                        "gap": row.gap, "proven": bool(proven)})
    return {
        "reps": case.reps,
        "limit": case.loose_limit,
        "strict": STRICT,
        "stop": len(f["moves"]),
        "size": [MAP_WIDTH, round(MAP_WIDTH * (MAP_NORTH - MAP_SOUTH) / (MAP_EAST - MAP_WEST))],
        "areas": {
            area: {
                "name": names[area], "rep": rep, "points": round(case.points[area], 6), "count": case.clinics[area],
                "next": sorted(study.graph[area]),
                "spot": [round((centres[area].x - MAP_WEST) * SCALE, 1), round((MAP_NORTH - centres[area].y) * SCALE, 1)]
                if area in centres.index else None,
            }
            for area, rep in sorted(case.plan.items())
        },
        "options": options,
        "between": between,
        "edge": edge,
    }


def live_page(f: dict) -> str:
    data = json.dumps(live_data(f), ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return Template((TEMPLATES / "live.html").read_text(encoding="utf-8")).substitute(
        map_definitions=map_definitions(f["study"]), data=data,
        rules=(TEMPLATES / "live_rules.js").read_text(encoding="utf-8"),
        screen=(TEMPLATES / "live_screen.js").read_text(encoding="utf-8"),
    )
