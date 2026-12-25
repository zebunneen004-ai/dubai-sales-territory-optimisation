"""Helper programs that share out long jobs over the computer's cores."""

from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context


def worker_pool(size: int | None = None) -> ProcessPoolExecutor:
    """Start helpers from scratch, the same way on Windows and Linux.

    The Linux default copies the running program, which can hang if it already has several threads.
    """
    return ProcessPoolExecutor(size, get_context("spawn"))
