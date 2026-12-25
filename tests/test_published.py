"""What we publish says what results/ says, and follows our own writing rules."""

import subprocess

import pytest

from territory.facts import percent, collect
from territory.paths import ROOT
from territory.report import memo_text, page_body, picture, results_text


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
        f"by {facts['cut']:.0%}",
        f"{facts['clinics_moved']} clinics",
        f"less fair than {percent(facts['loose'])}",
        f"less fair than {percent(facts['strict'])}",
        f"by {facts['least_cut']:.0%} to {facts['most_cut']:.0%}",
        f"{facts['data']['active_clinics']:,}",
        f"with {facts['fewer_clinics']['clinics_moved']} clinics",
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
        assert "seven areas with 200 clinics" in text_now and "526 clinics to 854" in text_now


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
