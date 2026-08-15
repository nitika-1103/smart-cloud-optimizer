import math
import os
import random
import time
from typing import Callable


def cpu_bound_work(size: int) -> None:
    # Synthetic CPU load proportional to size.
    n = max(10_000, size * 1_000)
    acc = 0.0
    for i in range(n):
        acc += math.sin(i) * math.cos(i)
    _ = acc


def io_bound_work(size: int) -> None:
    # Simulate IO by sleeping in small chunks.
    total_ms = max(50, size * 2)
    time.sleep(total_ms / 1000.0)


def mixed_work(size: int) -> None:
    cpu_bound_work(size // 2)
    io_bound_work(size // 2)


def ml_mock_work(size: int) -> None:
    # Represents a pretend model inference; heavier than cpu_bound.
    cpu_bound_work(size * 2)


RUNNERS: dict[str, Callable[[int], None]] = {
    "cpu": cpu_bound_work,
    "io": io_bound_work,
    "mixed": mixed_work,
    "ml-mock": ml_mock_work,
}


def run_job(job_type: str, size: int) -> float:
    start = time.time()
    fn = RUNNERS.get(job_type, cpu_bound_work)
    fn(size)
    return (time.time() - start) * 1000.0
