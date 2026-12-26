"""What we publish says what results/ says, and follows our own writing rules."""

import re
import subprocess

import pytest

from territory.facts import percent, collect
from territory.paths import ROOT
from territory.report import memo_text, page_body, picture, results_text
from territory.tables import OPTION_HEADER, markdown_table, option_rows


@pytest.fixture(scope="module")
def facts():
    return collect()


def text(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_saved_pages_are_up_to_date(facts):
    assert page_body(facts) in text("docs/index.html")
    assert memo_text(facts) == text("docs/memo.md")
    assert results_text(facts) == text("docs/results.md")
    assert picture(facts) == text("docs/maps.svg")


def test_readme_numbers_match_the_results(facts):
    readme = text("README.md")
    for number in (
        f"{facts['times']:.1f} times",
        f"cuts the gap between the team's highest and lowest rep by {facts['cut']:.0%}",
        f"{facts['clinics_moved']} health facilities",
        f"less fair than {percent(facts['loose'])}",
        f"less fair than {percent(facts['strict'])}",
        f"by {facts['least_cut']:.0%} to {facts['most_cut']:.0%}",
        f"{facts['data']['active_clinics']:,}",
        f"with {facts['fewer_clinics']['clinics_moved']} facilities",
        markdown_table(OPTION_HEADER, option_rows(facts), {1, 2, 3, 4, 5, 6}),
        f"a {facts['even']['number_gap']:.0%} gap in the number of facilities but a {facts['even']['potential_gap']:.0%} gap in "
        f"potential ({facts['even']['least']:.0%} to {facts['even']['most']:.0%} with other weights)",
        f"at 50%, that fell to {next(r for r in facts['reviews']['every_error_at_once'] if r['plan'] == 'district' and r['error'] == 0.5)['fairer_than_today']:.0%}",
        f"{facts['data']['placed_share']:.1%}",
    ):
        assert number in readme, number


def test_published_words_fit_the_reviews(facts):
    """The page once said "80% at most" about a level that 1 case in 10 goes above."""
    page, memo, write_up = page_body(facts), memo_text(facts), results_text(facts)
    assert "at most" not in page.split("Does it still help")[1].split("<h2>")[0]
    assert "1 case in 10 was still above" in page
    assert "fail under two of them" in write_up
    assert facts["reviews"]["one_more_move"]["stopping_point_proven"]
    for text_now in (page, memo):
        assert "seven areas with 200 facilities" in text_now and "526 facilities to 854" in text_now


def test_the_first_things_a_reader_must_know_are_near_the_top(facts):
    """No staff data, and the weights are assumptions. Whose gap the 63% is. No "clinics" for a count of everything."""
    page, memo, readme = page_body(facts), memo_text(facts), text("README.md")
    for shown in (page, memo, readme, results_text(facts)):
        start = shown[: len(shown) // 4]
        assert "There is no staff data" in start and "assumptions" in start
        assert not re.search(r"\d clinics|number of clinics|cuts? that gap", shown)
    for shown in (page, memo, readme):
        assert "highest and lowest rep" in shown[: len(shown) // 3] and "Rep E" in shown


def test_equal_numbers_come_before_the_ranks_and_new_checks_say_they_were_added(facts):
    page = page_body(facts)
    section = page.split("<h2>Is this plan unfair?")[1].split("<h2>")[0]
    assert section.index("Equal numbers aren't enough") < section.index("How this plan ranks") < section.index("Loose rule")
    assert "sampling leans towards some plans" in section and "Added after the results" in section
    choice = page.split("<h2>Your choice")[1].split("<h2>")[0]
    assert "Added after the results" in choice and "at least seven moves" in choice


@pytest.mark.parametrize(
    ("share", "words"), [(0, "0%"), (0.004, "under 1%"), (0.5, "50%"), (0.996, "over 99%"), (1, "100%")]
)
def test_small_shares_are_not_rounded_away(share, words):
    assert percent(share) == words


def tracked_files() -> list[str]:
    found = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=False)
    return found.stdout.split("\n")[:-1]


def test_private_files_are_not_in_git():
    names = tracked_files()
    if not names:
        pytest.skip("not a git folder")
    private = [n for n in names if n.startswith(("data/raw", "data/built")) or n == "docs/learn.md"]
    assert not private and "TERRITORY_PROJECT_PLAN.md" not in names


def test_writing_has_no_em_dashes():
    for name in tracked_files():
        if name.endswith((".md", ".html", ".py", ".sql")):
            assert "\u2014" not in text(name), name
