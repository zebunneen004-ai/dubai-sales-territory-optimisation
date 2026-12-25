"""The upload part of the app: pick a file, check what was read, fix wrong columns."""

import pandas as pd
import streamlit as st

from territory.app.case import Case, join_pieces, loose_pieces, uploaded_case
from territory.study import Study
from territory.upload import ReadList, UploadError, guess_columns, read_file, read_list

NOT_THERE = "(not in my file)"
QUESTIONS = {
    "area": "Which column is the area?",
    "rep": "Which column is the rep?",
    "value": "Which column is the potential or value?",
    "visits": "Which column is the clinic count?",
}


def template_csv(study: Study) -> bytes:
    """A small made-up list that shows the layout. It works as it is."""
    rows = [("Al Karama", "Rep 1", 900, 40), ("Al Raffa", "Rep 1", 300, 25), ("Mirdif", "Rep 2", 250, 20),
            ("Al Qusais First", "Rep 2", 150, 12), ("Dubai Marina", "Rep 3", 400, 30), ("Al Barsha First", "Rep 3", 200, 18)]
    table = pd.DataFrame(rows, columns=["Community", "Rep", "Potential", "Clinics"])
    return table.to_csv(index=False).encode("utf-8-sig")


@st.cache_data(show_spinner="Reading your file…", max_entries=3)
def _read(name: str, content: bytes) -> pd.DataFrame:
    return read_file(name, content)


def _what_was_read(study: Study, found: ReadList, columns: dict) -> None:
    left = len(found.left_out)
    st.success(
        f"Read {found.rows_used:,} of {found.rows:,} rows: {len(found.reps)} reps in "
        f"{len(study.graph) - len(found.filled)} areas."
    )
    if columns["value"] is None:
        st.info("You gave no potential, so every row counts as 1. The result shows who has the most rows, "
                "not who has the most to sell to.")
    if columns["visits"] is None:
        st.info("You gave no number of clinics, so every row counts as 1 clinic.")
    if left:
        with st.expander(f"⚠️ {left:,} rows were left out. See which and why", expanded=True):
            st.dataframe(found.left_out.rename(columns=str.capitalize), hide_index=True, height="auto" if left < 9 else 300)
    if len(found.shared):
        with st.expander(f"{len(found.shared)} areas had more than one rep. See who got them"):
            st.write("Each area can have one rep here. It goes to the rep with the most potential in it.")
            st.dataframe(found.shared.rename(columns=str.capitalize), hide_index=True)
    if found.filled:
        with st.expander(f"{len(found.filled)} areas were not in your file. See which"):
            st.write("Each was given to the nearest rep, with zero potential and zero clinics, so the map has no holes.")
            st.write(", ".join(study.names[area] for area in found.filled))


def upload_view(study: Study) -> tuple[Case, tuple[pd.DataFrame, ReadList]] | None:
    """Returns a plan that is ready to use, or None while something is still missing."""
    st.title("Is your plan fair?")
    st.write("Give one row for each area, or one for each customer. It needs a column for the Dubai community "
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

    guesses = guess_columns(table)
    columns = {}
    st.subheader("Check what we read")
    for place, (meaning, question) in zip(st.columns(4, vertical_alignment="bottom"), QUESTIONS.items()):
        needed = meaning in ("area", "rep")
        options = [*([] if needed else [NOT_THERE]), *table.columns]
        guess = guesses[meaning]
        choice = place.selectbox(
            question, options, index=options.index(guess) if guess in options else (None if needed else 0),
            key=f"{file.file_id}-{meaning}", placeholder="Choose a column",
        )
        columns[meaning] = None if choice == NOT_THERE else choice
    with st.expander("The first rows of your file"):
        st.dataframe(table.head(8), hide_index=True)
    if columns["area"] is None or columns["rep"] is None:
        st.warning("Choose the area and rep columns to carry on.")
        return None
    try:
        found = read_list(study, table, columns)
    except UploadError as problem:
        st.error(str(problem))
        return None
    _what_was_read(study, found, columns)

    case = uploaded_case(found)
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
            case = joined
            st.write("From here on, “now” means your plan with those areas joined up.")
    return case, (table, found)
