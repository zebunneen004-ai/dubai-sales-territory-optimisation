"""The upload part of the app: pick a file, check what was read, fix wrong columns."""

from dataclasses import replace

import pandas as pd
import streamlit as st

from territory.app.case import Case, join_pieces, loose_pieces, uploaded_case
from territory.measures import territory_totals
from territory.study import Study
from territory.upload import (
    ReadList, UploadError, guess_columns, names_to_check, read_file, read_list, similar_reps,
)

NOT_THERE = "(not in my file)"
SMALL_LOSS = 0.05  # share of the total we may leave out before we say stop
QUESTIONS = {
    "area": "Which column is the area?",
    "rep": "Which column is the rep?",
    "value": "Which column is the sales or potential?",
    "visits": "Which column is the number of customers?",
}


def template_csv(study: Study) -> bytes:
    """A small made-up list that shows the layout. It works as it is."""
    rows = [("Al Karama", "Rep 1", 900, 40), ("Al Raffa", "Rep 1", 300, 25), ("Mirdif", "Rep 2", 250, 20),
            ("Al Qusais First", "Rep 2", 150, 12), ("Dubai Marina", "Rep 3", 400, 30), ("Al Barsha First", "Rep 3", 200, 18)]
    table = pd.DataFrame(rows, columns=["Community", "Rep", "Potential", "Customers"])
    return table.to_csv(index=False).encode("utf-8-sig")


@st.cache_data(show_spinner="Reading your file…", max_entries=3)
def _read(name: str, content: bytes) -> pd.DataFrame:
    return read_file(name, content)


def _columns(table: pd.DataFrame) -> dict[str, str | None]:
    """Which column is which. We guess, the manager can change it, and we remember it for the next file."""
    guesses, headings = guess_columns(table), tuple(table.columns)
    remembered = st.session_state.setdefault("columns", {}).setdefault(headings, {})
    columns = {}
    for place, (meaning, question) in zip(st.columns(4, vertical_alignment="bottom"), QUESTIONS.items()):
        needed = meaning in ("area", "rep")
        options = [*([] if needed else [NOT_THERE]), *headings]
        guess = remembered.get(meaning, guesses[meaning])
        choice = place.selectbox(
            question, options, index=options.index(guess) if guess in options else (None if needed else 0),
            key=f"{'|'.join(headings)}-{meaning}", placeholder="Choose a column",
        )
        remembered[meaning] = choice
        columns[meaning] = None if choice == NOT_THERE else choice
    return columns


def _unknown_areas(study: Study, table: pd.DataFrame, column: str) -> dict[str, int] | None:
    """Ask about area names we do not know. Returns the answers, or None until the manager says go."""
    unknown = names_to_check(study, table[column].str.strip())
    if unknown.empty:
        return {}
    remembered = st.session_state.setdefault("areas", {})
    areas = {name: area for area, name in study.names.items()}
    asked = "|".join(unknown["name"])
    first = [remembered.get(name, study.names.get(area)) for name, area in zip(unknown["name"], unknown["area"])]
    first = st.session_state.setdefault(f"first-{asked}", first)  # the table starts over if this changes
    st.write(f"**We are not sure about {len(unknown)} area names ({unknown['rows'].sum():,} rows).** Everyday names often "
             "cover several official areas. Our guess is in the third column. Click it to change it, or clear it to "
             "leave those rows out.")
    answers = st.data_editor(
        pd.DataFrame({"name": unknown["name"], "rows": unknown["rows"], "area": first, "reason": unknown["reason"]}),
        hide_index=True, width="stretch", disabled=["name", "rows", "reason"], key=f"areas-{asked}",
        column_config={
            "name": "In your file", "rows": "Rows", "reason": "Why we ask",
            "area": st.column_config.SelectboxColumn("Use this area", options=sorted(areas), width="medium"),
        },
    )
    if not st.session_state.get(f"go-{asked}"):
        if not st.button("Use these areas and carry on", type="primary"):
            return None
        st.session_state[f"go-{asked}"] = True
        st.rerun()
    chosen = {name: area for name, area in zip(answers["name"], answers["area"]) if isinstance(area, str)}
    remembered.update(chosen)
    return {name: areas[area] for name, area in chosen.items()}


def _one_name_per_rep(table: pd.DataFrame, column: str) -> tuple[pd.DataFrame, int]:
    """Ask if two very similar names are one person. Returns the table to use and how many names were joined."""
    rows = table[column].str.split().str.join(" ")
    counts, joined = rows[rows != ""].value_counts(), 0
    for pair in similar_reps(sorted(counts.index)):
        kept, other = sorted(pair, key=lambda name: -counts[name])
        if st.checkbox(f"**“{other}”** ({counts[other]:,} rows) looks like **“{kept}”** ({counts[kept]:,} rows). "
                       "Tick if they are the same person.", key=f"same-{pair}"):
            rows = rows.replace(other, kept)
            joined += 1
    return table.assign(**{column: rows}), joined


def _what_was_read(study: Study, found: ReadList, columns: dict) -> None:
    left = len(found.left_out)
    summary = (f"Read {found.rows_used:,} of {found.rows:,} rows: {len(found.reps)} reps in "
               f"{len(study.graph) - len(found.filled)} areas.")
    missing = sorted(set(found.rep_values) - set(found.reps))
    if found.value_left_out > SMALL_LOSS or missing:
        why = f" The rows left out hold {found.value_left_out:.0%} of the total." if left else ""
        why += f" Missing below: {', '.join(missing)}." if missing else ""
        st.error(f"{summary}{why} **Don't use the result until you have fixed this.**")
    else:
        st.success(summary)
    if columns["value"] is None:
        st.info("You gave no potential, so every row counts as 1. The result shows who has the most rows, "
                "not who has the most to sell to.")
    if columns["visits"] is None:
        st.info("You gave no number of customers, so every row counts as 1 customer.")
    if left:
        with st.expander(f"⚠️ {left:,} rows were left out. See which and why", expanded=True):
            st.dataframe(found.left_out.rename(columns=str.capitalize), hide_index=True, height="auto" if left < 9 else 300)
    if len(found.shared):
        with st.expander(f"{len(found.shared)} areas had more than one rep. See who got them"):
            st.write("Each area can have one rep here. It goes to the rep with the most potential in it.")
            st.dataframe(found.shared.rename(columns=str.capitalize), hide_index=True)
    used = territory_totals(found.plan, found.points)
    here = {name: used.get(number, 0.0) for number, name in enumerate(found.reps)}
    changed = [(name, value, here.get(name, 0.0)) for name, value in sorted(found.rep_values.items())
               if abs(here.get(name, 0.0) - value) > SMALL_LOSS * max(value, 1e-9)]
    if changed:
        with st.expander("Some reps have a different total here than in your file", expanded=True):
            st.dataframe(pd.DataFrame(changed, columns=["Rep", "In your file", "Used here"]).round(1), hide_index=True)
    if found.filled:
        with st.expander(f"{len(found.filled)} areas were not in your file. See which"):
            st.write("Each was given to the nearest rep, with nothing in it, so the map has no holes.")
            st.write(", ".join(study.names[area] for area in found.filled))


def upload_view(study: Study) -> tuple[Case, tuple[pd.DataFrame, ReadList]] | None:
    """Returns a plan that is ready to use, or None while something is still missing."""
    st.title("Is your plan fair?")
    st.write("Give one row for each customer, or one for each area. It needs a column for the area of Dubai "
             "and one for the rep. The file stays on this computer.")
    st.download_button("Get an example file to fill in", template_csv(study), "territory_list_example.csv", "text/csv",
                       on_click="ignore")
    file = st.file_uploader("Your list (CSV or Excel)", type=["csv", "txt", "xlsx", "xlsm"])
    if file is None:
        return None
    try:
        table = _read(file.name, file.getvalue())
    except UploadError as problem:
        st.error(str(problem))
        return None

    st.subheader("Check what we read")
    columns = _columns(table)
    with st.expander("The first rows of your file"):
        st.dataframe(table.head(8), hide_index=True)
    if columns["area"] is None or columns["rep"] is None:
        st.warning("Choose the area and rep columns to carry on.")
        return None
    answers = _unknown_areas(study, table, columns["area"])
    if answers is None:
        return None
    to_read, joined_names = _one_name_per_rep(table, columns["rep"])
    try:
        found = read_list(study, to_read, columns, answers)
    except UploadError as problem:
        st.error(str(problem))
        return None
    _what_was_read(study, found, columns)

    case = uploaded_case(found)
    if joined_names:
        case = replace(case, notes=(*case.notes, f"{joined_names} rep spelled two ways is counted as one person."
                                    if joined_names == 1 else f"{joined_names} reps spelled two ways are counted as one person each."))
    pieces = loose_pieces(study, case)
    if pieces:
        count = sum(len(areas) for areas in pieces.values())
        with st.container(border=True):
            st.write(f"**{len(pieces)} territories are in more than one piece.** To suggest moves, each territory "
                     f"must be joined up. We can give the {count} cut-off areas to the nearest territory first.")
            with st.expander("See the cut-off areas"):
                for rep, areas in pieces.items():
                    st.write(f"{case.reps[rep]}: {', '.join(study.names[area] for area in areas)}")
            joined = join_pieces(study, case)
            if not st.checkbox("Join them up and carry on", key=f"{file.file_id}-join-{case.key}"):
                return None
            case = replace(joined, notes=(*case.notes, f"{count} cut-off areas were given to the nearest territory first."))
            st.write("From here on, “now” means your plan with those areas joined up.")
    return case, (table, found)
