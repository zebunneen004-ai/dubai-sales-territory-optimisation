"""The upload part of the app: pick a file, check what was read, fix wrong columns."""

from dataclasses import replace

import pandas as pd
import streamlit as st

from territory.app.case import Case, plain, join_pieces, loose_pieces, uploaded_case
from territory.app.locks import lock_problems, pick_locks
from territory.measures import gap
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
        if st.checkbox(f"**“{plain(other)}”** ({counts[other]:,} rows) looks like **“{plain(kept)}”** ({counts[kept]:,} rows). "
                       "Tick if they are the same person.", key=f"same-{pair}"):
            rows = rows.replace(other, kept)
            joined += 1
    return table.assign(**{column: rows}), joined


def _what_was_read(study: Study, found: ReadList, columns: dict) -> None:
    left = len(found.left_out)
    summary = (f"Read {found.rows_used:,} of {found.rows:,} rows: {len(found.reps)} reps in "
               f"{len(study.graph) - len(found.filled)} areas.")
    missing = sorted(set(found.rep_values) - set(found.reps))
    why = f" The rows left out hold {found.value_left_out:.0%} of the total." if found.value_left_out > 0.005 else ""
    if missing:
        st.error(f"{summary}{why} **These reps have no area here: {plain(', '.join(missing))}.** Either their rows were left out, "
                 "or another rep has more in every area they work in. Fix this in your file to carry on.")
    elif found.value_left_out > SMALL_LOSS or found.amounts_unread > SMALL_LOSS * found.rows:
        if found.amounts_unread:
            why += f" {found.amounts_unread:,} rows have no amount we can read, so we don't know what they are worth."
        st.error(f"{summary}{why} **Don't use the result until you have fixed this.**")
    else:
        st.success(summary)
    if columns["value"] is None:
        st.info("You gave no potential, so every row counts as 1. The result shows who has the most rows, "
                "not who has the most to sell to.")
    if columns["visits"] is None:
        st.info("You gave no number of customers, so every row counts as 1 customer.")
    if left:
        with st.expander(f"⚠️ {left:,} {'row was' if left == 1 else 'rows were'} left out. See which and why", expanded=True):
            st.dataframe(found.left_out.rename(columns=str.capitalize), hide_index=True, height="auto" if left < 9 else 300)
    if len(found.shared):
        with st.expander(f"{_areas(len(found.shared))} had more than one rep. See who got them"):
            st.write("Today's numbers below use your list as it is. But a new plan here has one rep per area, so each of "
                     "these goes to the rep with the most potential in it. Those customers count as moved.")
            st.dataframe(found.shared.rename(columns=str.capitalize), hide_index=True)
    if found.filled:
        with st.expander(f"{_areas(len(found.filled), 'was', 'were')} not in your file. See which"):
            st.write("Each was given to the nearest rep, with nothing in it, so the map has no holes.")
            st.write(", ".join(study.names[area] for area in found.filled))


def _areas(number: int, one: str = "", many: str = "") -> str:
    return f"{number} area {one}".strip() if number == 1 else f"{number} areas {many}".strip()


def _today(case: Case) -> None:
    """The answer for the list as it is, before anything is changed."""
    totals, work = case.totals, case.work
    rich, poor = max(totals, key=totals.get), min(totals, key=totals.get)
    times = f"{totals[rich] / totals[poor]:.1f} times the potential of" if totals[poor] else "the most potential and none for"
    st.write(f"**Your list today: {plain(case.reps[rich])} has {times} {plain(case.reps[poor])}.** The gap is {gap(totals.values()):.0%} "
             "of an even share.")
    st.dataframe(pd.DataFrame({"Rep": case.reps, "Potential": list(totals.values()), "Customers": list(work.values())}).round(0),
                 hide_index=True, height="content", column_config={
                     name: st.column_config.NumberColumn(format="localized", step=1) for name in ("Potential", "Customers")})


def upload_view(study: Study) -> tuple[Case, frozenset, tuple[pd.DataFrame, ReadList]] | None:
    """Returns a plan that is ready to use and its locked areas, or None while something is still missing."""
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
    if table.attrs["sheets"] > 1:
        st.info(f"Your file has {table.attrs['sheets']} sheets. We read the first one that has anything in it.")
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
    if set(found.rep_values) - set(found.reps):
        return None
    st.write("**Must some areas stay with their rep?** Lock them here. Nothing moves them, not even tidying up the list.")
    locked = pick_locks(study, case, st)
    if problems := lock_problems(study, case, locked):
        with st.container(border=True):
            _today(case)
            for problem in problems:
                st.error(problem)
        return None
    pieces = loose_pieces(study, case)
    if pieces:
        with st.container(border=True):
            _today(case)
            areas = [area for cut_off in pieces.values() for area in cut_off]
            customers = sum(case.clinics[area] for area in areas)
            st.write(f"**{len(pieces)} {'territory is' if len(pieces) == 1 else 'territories are'} in more than one piece.** "
                     f"We can only suggest moves when each territory is joined up. That means giving {_areas(len(areas))} with "
                     f"{customers:,.0f} customers to a neighbour first. They will be in the list of changes. If one of them must stay, lock it above.")
            with st.expander("See those areas"):
                for rep, cut_off in pieces.items():
                    st.write(f"{plain(case.reps[rep])}: {', '.join(study.names[area] for area in cut_off)}")
            if not st.checkbox("Join them up and suggest moves", key=f"{file.file_id}-join-{case.key}"):
                return None
            case = join_pieces(study, case, locked)
    return case, locked, (table, found)
