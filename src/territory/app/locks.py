"""Areas that must keep their rep. They are chosen before a list is tidied up, so tidying can't move them."""

import streamlit as st

from territory.app.case import Case, loose_pieces, plain
from territory.charts import short_number
from territory.study import Study


def forget_hand_moves() -> None:
    st.session_state["hand"] = {}
    st.session_state["better"] = {}


def pick_locks(study: Study, case: Case, place) -> frozenset:
    """Ask which areas must not change rep. For a list, only the areas in the list can be locked."""
    areas = {area for area, _ in case.holdings}
    return frozenset(place.multiselect(
        "Lock areas that must not change rep", sorted(areas, key=study.names.get), format_func=study.names.get,
        key=f"locked-{case.key}", on_change=forget_hand_moves, placeholder="Choose areas",
    ))


def lock_problems(study: Study, case: Case, locked: frozenset) -> list[str]:
    """Locked areas that a new plan could not leave alone, and what the manager can choose. For the list as given."""
    loose = {area for areas in loose_pieces(study, case).values() for area in areas}
    problems = []
    for area in sorted(locked, key=study.names.get):
        name, reps = plain(study.names[area]), sorted(case.holders[area], key=lambda rep: rep != case.plan[area])
        first = plain(case.reps[case.plan[area]])
        if len(reps) > 1:
            has = [f"{plain(case.reps[rep])} (potential {short_number(potential)}, {case.things} {customers:,.0f})"
                   for rep in reps for potential, customers in [case.holdings[area, rep]]]
            problems.append(
                f"**{name} is locked, but it has {len(reps)} reps in your list:** {', '.join(has)}. A new plan here gives each "
                f"area one rep, so some of those {case.things} would have to move. You can:\n"
                f"- unlock it. All of it then starts with {first}, who has the most there, and it may move again\n"
                f"- give it to one rep in your file, then load the file again\n"
                f"- keep it as it is. Then we can't suggest a plan for this list")
        elif area in loose:
            problems.append(
                f"**{name} is locked, but it is cut off from the rest of {first}'s territory.** We can only suggest moves when "
                f"each territory is in one piece, so {name} would have to move. You can:\n"
                f"- unlock it. It then goes to a neighbour\n"
                f"- give {first} the areas that link it up in your file, then load the file again\n"
                f"- keep it as it is. Then we can't suggest a plan for this list")
    return problems
