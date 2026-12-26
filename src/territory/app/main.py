"""The app's page, from top to bottom. The sums live in case.py and scenarios.py."""

from datetime import date

import pandas as pd
import streamlit as st

from territory.app import exports, scenarios
from territory.app.case import (
    MOST_MOVES, Case, allowed_reps, choose_stop, example_case, move_table, plain, prove, tidying_words, ranks, rules_broken, sampled_gaps_for,
    saved_stop, tradeoff_line,
)
from territory.app.locks import forget_hand_moves, pick_locks
from territory.app.map_view import KEY, show_map
from territory.app.upload_view import upload_view
from territory.facts import percent
from territory.measures import gap, territory_totals
from territory.planning import Workday, read_visits, reps_needed, share_target, visits_needed
from territory.study import Study, load_study
from territory.upload import shown_names

EXAMPLE, OWN = "Ready example", "My own list"


@st.cache_resource(show_spinner=False)
def _study() -> Study:
    study = load_study()
    study.names = shown_names(study)  # only for the screen
    return study


@st.cache_data(show_spinner="Looking for the best moves…", max_entries=30)
def _line(_study: Study, _case: Case, key: tuple, locked: frozenset):
    return tradeoff_line(_study, _case, locked)


@st.cache_data(show_spinner="Comparing with thousands of other ways to split the city…", max_entries=5)
def _sampled(_study: Study, _case: Case, key: str):
    return sampled_gaps_for(_study, _case)


def limit_words(limit: float, things: str) -> str:
    if limit < 1:
        return f"stay within {limit:.0%} of the average number of {things}"
    return f"have at most {1 + limit:.2g} times the average number of {things}"


def _customers_moved(case: Case, after: dict[int, int]) -> float:
    """Everyone who changes rep, compared with the list as given. Tidying up counts too."""
    return sum(customers for *_, customers in case.changes(after))


def headline(case: Case, after: dict[int, int]) -> str:
    """The answer in one sentence. {0} stands for the first rep's name, and so on."""
    now, then = case.totals, territory_totals(after, case.points)
    rich, poor = max(now, key=now.get), min(now, key=now.get)
    before, left = gap(now.values()), gap(then.values())
    if before < 1e-9:
        return "Every rep has the same potential."
    if now[poor] > 0:
        first = f"{{{rich}}} has {now[rich] / now[poor]:.1f} times the potential of {{{poor}}}."
    else:
        first = f"{{{poor}}} has no potential at all, and {{{rich}}} has the most."
    moved = len({area for area, *_ in case.changes(after)})
    if not moved:
        return first
    areas = "1 area" if moved == 1 else f"{moved} areas"
    change = 1 - left / before
    team = "the gap between the team's highest and lowest rep"  # not always the two reps in the first sentence
    second = f"cuts {team} by {change:.0%}" if change >= 0 else f"makes {team} {-change:.0%} bigger"
    return f"{first} Moving {areas} {second}."


def _choose_moves(study: Study, case: Case, locked: frozenset | None):
    """The slider and the locks. Returns the chosen plan and what we know about it.

    For a list the areas are locked further up, before it is tidied up. Then they are passed in here.
    """
    left, right = st.columns([3, 2])
    if locked is None:
        locked = pick_locks(study, case, right)
    else:
        names = ", ".join(sorted(study.names[area] for area in locked))
        right.caption(f"Locked: {plain(names)}. " if locked else "No areas are locked. ")
        right.caption("You can change this above, under what we read from your file.")
    best, simple = _line(study, case, (case.key,), locked)
    stop = saved_stop() if case.is_example and not locked else choose_stop(case, [b.fix.gap for b in best])
    slider = f"moves-{case.key}"
    if slider not in st.session_state:
        st.session_state[slider] = stop
    chosen = left.slider("Most areas to move", 0, MOST_MOVES, key=slider, on_change=forget_hand_moves)
    if stop == 0:
        left.caption(f"No set of up to {MOST_MOVES} moves helps much without breaking a rule.")
    elif stop < MOST_MOVES:
        left.caption(f"A sensible place to stop is {stop}. One more move would remove less than 5% of today's gap"
                     f"{'' if case.is_example and not locked else ', as far as our quick search can tell'}.")
    else:
        left.caption(f"Every move up to {MOST_MOVES} still helps. This plan may need a bigger redesign.")
    left.caption(f"Two rules always hold: each territory stays in one piece, and each rep must "
                 f"{limit_words(case.loose_limit, case.things)}.")
    better = st.session_state.setdefault("better", {}).get((case.key, chosen, locked))
    return better or best[chosen], best, simple, locked, stop


def _hand_moves(study: Study, case: Case, after: dict[int, int], locked: frozenset, clicked: int | None) -> None:
    """Move one area by hand. Only moves that keep every rule are offered."""
    st.subheader("Try your own move")
    areas = sorted(study.graph, key=study.names.get)
    chooser = f"area-{case.key}"
    if clicked is not None and st.session_state.get("last_click") != clicked:
        st.session_state[chooser] = clicked
    st.session_state["last_click"] = clicked
    first, second, third = st.columns([2, 2, 1], vertical_alignment="bottom")
    area = first.selectbox("Area (or click it on the second map)", areas, format_func=study.names.get, index=None,
                           key=chooser, placeholder="Choose an area")
    if area is None:
        second.selectbox("Give it to", [], disabled=True, placeholder="Choose an area first", key="no-area")
        return
    options = allowed_reps(study, case, after, area, locked)
    if not options:
        why = "it is locked" if area in locked else "every move would cut a territory in two or break the workload limit"
        second.write(f"{study.names[area]} belongs to {plain(case.reps[after[area]])}. It can't move now: {why}.")
        return
    rep = second.selectbox(f"Now with {plain(case.reps[after[area]])}. Give it to", options, format_func=case.reps.__getitem__,
                           key=f"rep-{case.key}-{area}-{after[area]}")
    if third.button("Move it", type="primary", width="stretch"):
        st.session_state.setdefault("hand", {})[area] = rep
        st.rerun()


def broken_words(now, then) -> str:
    if now.breaks_rule and then.breaks_rule:
        return " (both versions break this rule)"
    if now.breaks_rule or then.breaks_rule:
        return f" ({'today' if now.breaks_rule else 'the new plan'} breaks this rule)"
    return ""


def _notes(case: Case, after: dict, how_sure: str, found) -> tuple[list[str], list[str]]:
    """The lines above and below the table in the memo. Also used in the Excel file."""
    totals = case.totals
    rich, poor = max(totals, key=totals.get), min(totals, key=totals.get)
    average = sum(totals.values()) / len(totals)
    left = gap(territory_totals(after, case.points).values())
    moved = case.changes(after)
    clinics = _customers_moved(case, after)
    above = [
        f"{{{rich}}} has {totals[rich]:,.0f} and {{{poor}}} has {totals[poor]:,.0f}. An even share would be {average:,.0f}. "
        f"The gap between the team's highest and lowest rep is {gap(totals.values()):.0%} of an even share.",
    ]
    if moved:
        then = territory_totals(after, case.points)
        high, low = max(then, key=then.get), min(then, key=then.get)
        above[0] = above[0][:-1] + (f", and would be {left:.0%} after these moves. Then the highest is {{{high}}} "
                                    f"with {then[high]:,.0f} and the lowest is {{{low}}} with {then[low]:,.0f}.")
        above.append(f"{clinics:,.0f} {case.things} would get a new rep, "
                     f"{clinics / sum(case.clinics.values()):.0%} of the total. {how_sure}")
    else:
        above.append("No moves are chosen in this version.")
    above += [line for line in (tidying_words(case), *case.notes) if line]
    below = []
    if found:
        line = "Is today's plan unusual? That depends on how uneven a workload you accept."
        for before, then in reversed(list(zip(ranks(case, None, found), ranks(case, after, found)))):
            line += (f" If every rep must {limit_words(before.limit, case.things)}, today's plan is less fair than "
                     f"{percent(before.share)} of the plans we sampled")
            line += f", and {percent(then.share)} after the moves" if moved else ""
            line += f"{broken_words(before, then)}."
        below.append(line + " These ranks are rough.")
    below += [
        "We have no staff data. Potential comes from the type of each health facility and size weights we chose ourselves. "
        "It is not sales." if case.is_example
        else "The numbers are only as good as the list they came from.",
        "Before you decide: ask the reps about relationships in these areas, and settle open deals, contracts and "
        "commission. None of that is in these numbers. A fairer plan is not proven to sell more.",
    ]
    return above, below


def _downloads(study: Study, case: Case, after: dict, title: str, how_sure: str, found, uploaded) -> None:
    above, below = _notes(case, after, how_sure, found)
    today = f"{date.today():%d %B %Y}".lstrip("0")
    st.subheader("Take it with you")
    one, two, three = st.columns(3)
    one.download_button("Download the memo (PDF)", lambda: exports.memo_pdf(study, case, after, title, above, below, today),
                        "territory_memo.pdf", "application/pdf", type="primary", width="stretch", on_click="ignore")
    two.download_button("Download the moves (Excel)", lambda: exports.moves_excel(study, case, after, [title, *above, *below], uploaded),
                        "territory_moves.xlsx", width="stretch", on_click="ignore",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    three.download_button("Download the new list (CSV)", lambda: exports.crm_csv(study, case, after, uploaded),
                          "territory_new_list.csv", "text/csv", width="stretch", on_click="ignore")
    st.caption("The CSV has the old and the new rep for each row, so it can be loaded into a CRM. Nothing is sent anywhere.")


def _rank_section(study: Study, case: Case, after: dict) -> dict | None:
    st.subheader("Is today's plan unusual?")
    wanted = f"rank-{case.key}"
    if not case.is_example and not st.session_state.get(wanted):
        st.write("We can compare your plan with 40,000 other ways to split the city, 20,000 for each of two rules. It takes about half a minute, or longer for a short list.")
        if st.button("Compare my plan"):
            st.session_state[wanted] = True
            st.rerun()
        return None
    found = _sampled(study, case, case.key)
    if not found:
        st.warning("No other plans could be drawn for this list. Usually one area holds too much of the workload.")
        return None
    rows, broken = [], False
    for now, then in zip(ranks(case, None, found), ranks(case, after, found)):
        mark, after_mark = " *" if now.breaks_rule else "", " *" if then.breaks_rule else ""
        broken = broken or now.breaks_rule or then.breaks_rule
        row = {"If every rep must": limit_words(now.limit, case.things),
               "Now: less fair than": percent(now.share) + mark, "After: less fair than": percent(then.share) + after_mark,
               "Plans compared": f"{now.plans:,}"}
        if now.runs_apart is not None:
            row["Four runs differ by up to"] = f"{max(now.runs_apart, then.runs_apart) * 100:.0f} points"
        rows.append(row)
    st.write("**That depends on how uneven a workload you accept.** The city is uneven, so any plan has a gap. "
             "We made thousands of other plans at random and counted how many are fairer than this one.")
    st.table(pd.DataFrame(rows[::-1]).set_index("If every rep must"))
    text = "Less fair than 90% means that 90% of the plans we sampled have a smaller gap. "
    text += "* This plan breaks that rule itself. " if broken else ""
    text += ("The method draws some kinds of plan more often than others, so read these as rough. On small test maps "
             "a rank was up to 22 points too low.")
    if not case.is_example:
        text += " This quick version uses fewer plans than the study."
    st.caption(text)
    return found


def _targets(case: Case, after: dict) -> None:
    st.write("Share a company target by potential, next to giving everyone the same number.")
    left, right = st.columns([1, 2])
    target = left.number_input("Company target", min_value=1.0, value=1_000_000.0, step=50_000.0, format="%.0f",
                               help="A made-up starting number. Use your own, in any currency.")
    which = left.radio("Use which plan?", ["After the moves", "Now"])
    totals = territory_totals(after, case.points) if which == "After the moves" else case.totals
    table = share_target({case.reps[r]: totals[r] for r in sorted(totals)}, target)
    right.dataframe(
        table.assign(share_of_potential=table["share_of_potential"] * 100).round(
            {"target_by_potential": 0, "same_for_everyone": 0, "difference": 0}), hide_index=True, width="stretch", height="content",
        column_config={
            "rep": "Rep",
            "share_of_potential": st.column_config.NumberColumn("Share of potential", format="%.1f%%"),
            "target_by_potential": st.column_config.NumberColumn("Target by potential", format="localized", step=1),
            "same_for_everyone": st.column_config.NumberColumn("Same for everyone", format="localized", step=1),
            "difference": st.column_config.NumberColumn("Difference", format="localized", step=1),
        },
    )
    st.caption("A target by potential is only as good as the potential numbers behind it.")


def _headcount(study: Study, case: Case, after: dict) -> None:
    st.write("How many reps does the workload need? Every assumption is below, and you can change them all. "
             "**They are our guesses, not facts.**")
    one, two, three = st.columns(3)
    day = Workday(
        one.number_input("Visits a rep makes per day", 1.0, 30.0, 8.0, 1.0, format="%.0f"),
        two.number_input("Selling days per year", 1.0, 366.0, 200.0, 5.0, format="%.0f"),
        three.slider(f"Share of {case.things} you want to visit", 5, 100, 100, 5, format="%d%%") / 100,
    )
    if case.is_example:
        active = study.counts[(study.counts["status"] == "FAC_ACT") & study.counts["area_id"].isin(set(study.graph))]
        assumed = read_visits().assign(clinics=active.groupby("size_group")["clinics"].sum())
        edited = st.data_editor(
            assumed[["label", "clinics", "visits_per_year", "reason"]], hide_index=True, width="stretch",
            disabled=["label", "clinics", "reason"], key="visits",
            column_config={"label": "Type and size", "clinics": "Health facilities", "reason": "Our reason",
                           "visits_per_year": st.column_config.NumberColumn("Visits a year (edit)", min_value=0, max_value=365, required=True)},
        )
        visits = edited["visits_per_year"].to_dict()
        per_rep = active.assign(rep=active["area_id"].map(after)).groupby(["rep", "size_group"])["clinics"].sum()
        needed = {rep: visits_needed(per_rep[rep].to_dict(), visits, day) for rep in range(len(case.reps))}
    else:
        each = st.number_input("Visits to each customer per year", 0.0, 365.0, 6.0, 1.0, format="%.0f")
        work = territory_totals(after, case.clinics)
        needed = {rep: visits_needed({"clinic": work[rep]}, {"clinic": each}, day) for rep in range(len(case.reps))}
    total = reps_needed({"all": sum(needed.values()) / day.share_covered}, {"all": 1.0}, day)
    st.metric("Reps needed", f"{total:.1f}", help="Visits needed in a year, divided by the visits one rep can make.")
    st.write(f"{sum(needed.values()):,.0f} visits a year, and one rep can make {day.visits_per_year:,.0f}.")
    if total > len(case.reps):
        st.write(f"**Your {len(case.reps)} reps can make {len(case.reps) / total:.0%} of those visits.** So they would need to "
                 "visit less often, or skip some.")
    table = pd.DataFrame({
        "Rep": case.reps, "Visits needed": [round(needed[r]) for r in range(len(case.reps))],
        "Share of a full year": [100 * needed[r] / day.visits_per_year for r in range(len(case.reps))],
    })
    st.dataframe(table, hide_index=True, height="content", column_config={
        "Visits needed": st.column_config.NumberColumn(format="localized", step=1),
        "Share of a full year": st.column_config.NumberColumn(format="%.0f%%", help="Over 100% means more visits than one rep can make."),
    })


def _what_if(study: Study, case: Case, after: dict) -> None:
    now = "Now" if case.drawn_plan == case.plan and len(case.holdings) <= len(case.plan) else "Now, tidied up"
    plans = {now: case.plan} | ({"After the moves": after} if after != case.plan else {})
    st.write("**If our numbers are wrong.** We change every area's potential at random, 1,000 times.")
    error = st.select_slider("Typical error for each area", [10, 20, 30, 40, 50], 20, format_func=lambda e: f"{e}%")
    table = scenarios.wrong_numbers(case, plans, error / 100)
    percent_column = st.column_config.NumberColumn(format="%.0f%%")
    still = table.attrs["still_fairer"]
    table[table.columns[1:]] *= 100
    st.dataframe(table, hide_index=True, column_config={c: percent_column for c in table.columns[1:]})
    if len(plans) > 1:
        st.write(f"The moves still make the plan fairer in {percent(still)} of those cases.")
    st.write("**If something changes.** The gap after each event, in percent of an even share.")
    found = scenarios.events(study, case, plans)
    found[found.columns[1:]] *= 100
    st.dataframe(found, hide_index=True, height="content", column_config={c: percent_column for c in found.columns[1:]})
    st.caption("When a rep leaves, the neighbours share out the areas, poorest rep first. A new rep starts in the busiest "
               "area the richest rep can give up, and takes areas while that shrinks the gap. The workload limit is not applied.")


def show(study: Study, case: Case, locked: frozenset | None = None, uploaded=None) -> None:
    """Everything below the upload."""
    if st.session_state.get("case") != case.key:
        st.session_state["case"] = case.key
        forget_hand_moves()
    top = st.container()
    answer, best, simple, locked, stop = _choose_moves(study, case, locked)
    after = {**answer.fix.plan, **st.session_state.get("hand", {})}
    by_hand = after != answer.fix.plan
    changes = case.changes(after)
    moved = frozenset(area for area, *_ in changes)
    title = headline(case, after)

    with top:
        if case.is_example:
            st.caption("Real Dubai health facilities (clinics, pharmacies, opticians, hospitals and more) and communities. Fictional "
                       "company. **Potential is our estimate** of how much a rep could sell. We have no staff data. It comes from "
                       "the type of facility and size weights we chose ourselves. All of Dubai adds up to 1,000 points.")
        st.title(title.format(*map(plain, case.reps)))

    left, right = st.columns(2)
    with left:
        st.markdown("**Now**")
        show_map(study, case, case.drawn_plan, "Now", locked=locked, today=True)
    with right:
        st.markdown("**After the moves** (thick outline: changes)")
        clicked = show_map(study, case, after, "After", moved=moved, locked=locked, pick=True)
    st.html(KEY)

    broken = rules_broken(study, case, after, locked)
    for problem in broken:
        st.error(plain(problem))
    numbers = st.columns(4)
    now_gap, then_gap = gap(case.totals.values()), gap(territory_totals(after, case.points).values())
    numbers[0].metric("Gap now", f"{now_gap:.0%}", help="Richest rep minus poorest rep, as a share of an even split.")
    change = f"{abs(1 - then_gap / now_gap):.0%} {'smaller' if then_gap <= now_gap else 'bigger'}" if moved and now_gap else None
    numbers[1].metric("Gap after", f"{then_gap:.0%}", change, delta_arrow="off",
                      delta_color="green" if then_gap <= now_gap else "red")
    numbers[2].metric("Areas moved", len(moved))
    numbers[3].metric(f"{case.things.capitalize()} that change rep", f"{_customers_moved(case, after):,.0f}")
    st.caption("The gap is the richest rep minus the poorest, as a share of an even split. 0% would be perfectly even.")
    if tidying := tidying_words(case):
        st.info(tidying)
    if then_gap > now_gap + 1e-9:
        st.error("**This plan is less fair than what you have today.** Don't use it. Try more moves, or keep your plan.")
    allowed = answer.moves_allowed
    if by_hand:
        how_sure = "You changed these moves by hand, so they are not checked to be the best."
        st.info(how_sure)
        if st.button("Undo my own moves"):
            forget_hand_moves()
            st.rerun()
    elif allowed == 0:
        how_sure = "No moves are suggested."
    elif answer.proven:
        how_sure = f"This is proven to be the fairest plan within {allowed} moves." if allowed > 1 else \
            "This is proven to be the best single move."
        st.success(how_sure)
    else:
        how_sure = f"This is the best plan we found with up to {allowed} moves. It is not proven to be the best." \
            if allowed > 1 else "This is the best single move we found. It is not proven to be the best."
        if answer.lowest_possible > 0.001:
            how_sure += f" The gap could not go below {answer.lowest_possible:.0%}."
        st.info(how_sure)
        tried = (case.key, allowed, locked) in st.session_state["better"]
        if not tried and st.button("Try to prove it (up to 8 seconds)"):
            with st.spinner("Checking whether a fairer plan exists…"):
                st.session_state["better"][case.key, allowed, locked] = prove(study, case, answer, locked)
            st.rerun()

    moves = move_table(study, case, after)
    if len(moves):
        st.subheader("The changes, in order")
        st.dataframe(moves, hide_index=True, height="content", column_config={
            "Potential": st.column_config.NumberColumn(format="localized", step=10.0 ** -exports.potential_decimals(case)),
            "What it does": st.column_config.TextColumn(width="large"),
        })
        st.markdown("**What it means for each rep**")
        reps = exports.rep_table(case, after).round(0)  # the table would cut decimals off, not round them
        st.dataframe(reps, hide_index=True, height="content", column_config={
            column: st.column_config.NumberColumn(format="localized", step=1) for column in reps.columns[1:]})
    download_place = st.container()
    _hand_moves(study, case, after, locked, clicked)

    with st.expander("What each extra move buys"):
        st.dataframe(pd.DataFrame({
            "Moves": [b.moves_allowed for b in best], "Best gap": [100 * b.fix.gap for b in best],
            "How sure": ["Proven best" if b.proven else "Best found" for b in best],
            "Simple fix": [100 * s.gap for s in simple], f"{case.things.capitalize()} moved": [_customers_moved(case, b.fix.plan) for b in best],
        }), hide_index=True, height="content", column_config={
            "Best gap": st.column_config.NumberColumn(format="%.0f%%"),
            "Simple fix": st.column_config.NumberColumn(format="%.0f%%")})
        st.caption("The simple fix makes the single best move, again and again.")
        if tidying:
            st.caption(f"{case.things.capitalize()} moved compares each plan with your list as given, so it includes tidying up "
                       f"({_customers_moved(case, case.plan):,.0f} before any other move). The number of moves leaves tidying out.")
    found = _rank_section(study, case, after)
    with download_place:
        _downloads(study, case, after, title, how_sure, found, uploaded)

    st.subheader("Plan ahead")
    targets, headcount, what_if = st.tabs(["Targets", "Headcount", "What if"])
    with targets:
        _targets(case, after)
    with headcount:
        _headcount(study, case, after)
    with what_if:
        _what_if(study, case, after)


def main() -> None:
    st.set_page_config("Dubai Sales Territory Optimisation", layout="wide")
    study = _study()
    st.markdown("**Dubai Sales Territory Optimisation** checks if sales territories are fair, and finds the few moves that fix them.")
    source = st.segmented_control("Start with", [EXAMPLE, OWN], default=EXAMPLE, required=True)
    if source == EXAMPLE:
        show(study, example_case(study))
    elif ready := upload_view(study):
        st.divider()
        show(study, *ready)


if __name__ == "__main__":
    main()
