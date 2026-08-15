import argparse
import random
import time
from typing import List

import requests

API = "http://localhost:8000"
JOB_TYPES = ["cpu", "io", "mixed", "ml-mock"]


def submit_job(job_type: str, size: int, priority: int) -> None:
    payload = {
        "job_type": job_type,
        "size": size,
        "priority": priority,
        "deadline_ms": random.choice([None, 2000, 5000, 10000]),
        "sla_ms": random.choice([None, 3000, 8000, 15000]),
    }
    resp = requests.post(f"{API}/jobs", json=payload, timeout=5)
    resp.raise_for_status()
    job_id = resp.json()["job_id"]
    print(f"submitted {job_id} type={job_type} size={size} priority={priority}")


def steady_load(count: int, interval: float) -> None:
    for _ in range(count):
        submit_job(random.choice(JOB_TYPES), random.randint(50, 200), random.randint(1, 5))
        time.sleep(interval)


def bursty_load(bursts: int, burst_size: int, gap: float) -> None:
    for _ in range(bursts):
        for _ in range(burst_size):
            submit_job(random.choice(JOB_TYPES), random.randint(80, 250), random.randint(1, 8))
        time.sleep(gap)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://localhost:8000", help="Scheduler base URL")
    parser.add_argument("--mode", choices=["steady", "burst"], default="steady")
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--interval", type=float, default=0.5)
    parser.add_argument("--bursts", type=int, default=5)
    parser.add_argument("--burst-size", type=int, default=5)
    parser.add_argument("--gap", type=float, default=2.0)
    args = parser.parse_args()

    global API
    API = args.api

    if args.mode == "steady":
        steady_load(args.count, args.interval)
    else:
        bursty_load(args.bursts, args.burst_size, args.gap)


if __name__ == "__main__":
    main()
