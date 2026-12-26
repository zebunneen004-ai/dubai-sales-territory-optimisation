"""Rebuild everything with one command.

python -m territory           start from the raw files, or from data/study if they are not here
python -m territory --reuse   keep the plans already sampled, which saves most of the time
"""

import subprocess
import sys
import time

from territory import added_checks, data_report, database, rank, report, review_checks, stress, suggest, tradeoff
from territory.example import analyse_example
from territory.paths import BUILT, RAW, ROOT
from territory.study import export_study


def step(name: str, work) -> None:
    print(f"\n=== {name}", flush=True)
    started = time.perf_counter()
    work()
    print(f"=== done in {time.perf_counter() - started:.0f} seconds", flush=True)


def separate_check() -> None:
    """Runs on its own, so it cannot share anything with the project's code."""
    subprocess.run([sys.executable, str(ROOT / "checks" / "check_dubai.py")], check=True)


def rebuild(reuse: bool) -> None:
    BUILT.mkdir(parents=True, exist_ok=True)
    if any(RAW.glob("*.csv")) and any(RAW.glob("*.kml")):
        step("Data report", data_report.main)
        step("Database", database.main)
        step("Counts per community", export_study)
    else:
        print("The raw files are not in data/raw, so this uses the saved counts in data/study.")
    step("The 12-area example", lambda: print(analyse_example()))
    step("Ranking against sampled plans", lambda: rank.main(reuse))
    step("Suggested moves", suggest.main)
    step("What each extra move buys", tradeoff.main)
    step("What if we are wrong, or something changes", stress.main)
    step("Extra checks asked for by the reviews", review_checks.main)
    step("Checks added after the results: strict workload and equal numbers", added_checks.main)
    step("Everything again with separate code", separate_check)
    step("Page, memo and results", report.main)


if __name__ == "__main__":
    rebuild(reuse="--reuse" in sys.argv)
