"""Targets and headcount against sums done by hand."""

import pytest

from territory.planning import Workday, read_visits, reps_needed, share_target


def test_target_by_hand():
    table = share_target({"A": 30, "B": 16, "C": 8}, 540).set_index("rep")
    assert table["target_by_potential"].tolist() == [300, 160, 80]
    assert table["same_for_everyone"].tolist() == [180, 180, 180]
    assert table["difference"].tolist() == [120, -20, -100]


@pytest.mark.parametrize(("potential", "target"), [({"A": 1}, 0), ({"A": 0}, 10), ({"A": 1}, float("nan"))])
def test_impossible_targets_are_refused(potential, target):
    with pytest.raises(ValueError):
        share_target(potential, target)


def test_headcount_by_hand():
    # 100 small clinics 4 times a year and 10 hospitals 48 times is 880 visits. One rep makes 400.
    clinics, visits = {"small": 100, "hospital_large": 10}, {"small": 4, "hospital_large": 48}
    assert reps_needed(clinics, visits, Workday(4, 100)) == pytest.approx(2.2)
    assert reps_needed(clinics, visits, Workday(4, 100, share_covered=0.5)) == pytest.approx(1.1)


def test_headcount_refuses_missing_or_zero_assumptions():
    with pytest.raises(ValueError, match="how often"):
        reps_needed({"small": 1}, {}, Workday())
    with pytest.raises(ValueError, match="some visits"):
        reps_needed({"small": 1}, {"small": 1}, Workday(visits_per_day=0))


def test_every_size_group_has_a_visit_count():
    from territory.estimate import read_weights

    assert set(read_visits().index) == set(read_weights().index)
