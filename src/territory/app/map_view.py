"""A map you can click. Drawn by our own code, so nothing is fetched from the internet."""

import streamlit as st

from territory.app.case import Case
from territory.charts import map_definitions, territory_map
from territory.study import Study

CSS = """
.box { font-family: system-ui, sans-serif; position: relative; }
svg { display: block; width: 100%; height: auto; } svg.hidden { position: absolute; width: 0; height: 0; }
.low2 { fill: #dc5c5d; } .low1 { fill: #f4b3b3; } .mid { fill: #dedede; } .high1 { fill: #9dc8f7; } .high2 { fill: #257de0; }
use { stroke: #fff; stroke-width: .6; } .pick use[data-area] { cursor: pointer; } .pick use[data-area]:hover { opacity: .75; }
.border { fill: none; stroke: #191919; stroke-width: 2.2; stroke-linejoin: round; pointer-events: none; }
use.moved { fill: none; stroke: #191919; stroke-width: 3.4; pointer-events: none; }
use.locked { fill: none; stroke: #191919; stroke-width: 1.6; stroke-dasharray: 3 3; pointer-events: none; }
.tag { pointer-events: none; } .tag rect { fill: #fff; stroke: #191919; } .tag text { fill: #191919; font-size: 13.5px; text-anchor: middle; }
.strong { font-weight: 700; }
.tip { min-height: 2.6em; font-size: 14px; color: #5f5f5f; padding-top: 4px; }
"""
SCRIPT = """
export default function({ parentElement, data, setTriggerValue }) {
  const box = parentElement.querySelector(".box"), tip = parentElement.querySelector(".tip");
  box.innerHTML = data.svg;
  box.classList.toggle("pick", data.pick);
  tip.textContent = data.hint;
  box.onpointermove = (event) => {
    const mark = event.target.closest("[data-tip]");
    tip.textContent = mark ? mark.dataset.tip.replace("|", ": ") : data.hint;
  };
  box.onclick = (event) => {
    const mark = event.target.closest("[data-area]");
    if (mark && data.pick) setTriggerValue("picked", Number(mark.dataset.area));
  };
}
"""
KEY = (
    '<div style="display:flex;flex-wrap:wrap;gap:4px 16px;font-size:14px;color:#5f5f5f">'
    + "".join(
        f'<span><i style="display:inline-block;width:12px;height:12px;border-radius:3px;background:{colour}"></i> {words}</span>'
        for colour, words in (
            ("#dc5c5d", "over 25% below average"), ("#f4b3b3", "below"), ("#dedede", "about average"),
            ("#9dc8f7", "above"), ("#257de0", "over 25% above"),
        )
    )
    + "</div>"
)


@st.cache_resource
def _component():
    return st.components.v2.component(
        "territory_map", html='<div class="box"></div><div class="tip"></div>', css=CSS, js=SCRIPT
    )


@st.cache_data(show_spinner=False, max_entries=60)
def _svg(
    _study: Study, _case: Case, key: tuple, plan: tuple, moved: frozenset, locked: frozenset, label: str, today: bool
) -> str:
    drawing = map_definitions(_study) + territory_map(
        _study, dict(plan), _case.points, set(moved), label, _case.reps, _case.clinics,
        ("points" if _case.is_example else "potential", _case.things), _case.totals if today else None,
    )
    outlines = "".join(f'<use href="#a{area}" class="locked"/>' for area in sorted(locked))
    return drawing.replace('<g class="tag"', outlines + '<g class="tag"', 1)


def show_map(
    study: Study, case: Case, plan: dict[int, int], label: str, moved: frozenset = frozenset(),
    locked: frozenset = frozenset(), pick: bool = False, today: bool = False,
) -> int | None:
    """Draw a map. Returns the area that was clicked just now, if any. today=True labels it with the list's totals."""
    svg = _svg(study, case, case.key, tuple(sorted(plan.items())), moved, locked, label, today)
    hint = "Click an area to choose it below." if pick else "Point at an area to see its numbers."
    result = _component()(
        data={"svg": svg, "pick": pick, "hint": hint}, key=f"map-{label}", on_picked_change=lambda: None
    )
    return int(result.picked) if result.picked is not None else None
