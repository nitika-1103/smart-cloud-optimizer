import os
import socket
import time
from typing import Dict

import requests

from job_runners import run_job

SCHEDULER_URL = os.environ.get("SCHEDULER_URL", "http://localhost:8000")
WORKER_ID = os.environ.get("NODE_ID") or socket.gethostname()
ROLE = os.environ.get("ROLE", "edge")
BACKOFF_IDLE = float(os.environ.get("BACKOFF_IDLE", "0.5"))
LAT = os.environ.get("LATENCY_MS", "0")
JIT = os.environ.get("LATENCY_JITTER_MS", "0")
LOSS = os.environ.get("LOSS_PCT", "0")


def lease() -> Dict:
    resp = requests.post(f"{SCHEDULER_URL}/lease", json={
        "worker_id": WORKER_ID,
        "role": ROLE,
        "capacity_hint": None,
    })
    if resp.status_code == 204:
        return {}
    resp.raise_for_status()
    return resp.json()


def report_completion(job_id: str, duration_ms: float, success: bool, error: str | None = None) -> None:
    payload = {
        "worker_id": WORKER_ID,
        "job_id": job_id,
        "success": success,
        "duration_ms": int(duration_ms),
        "error": error,
    }
    try:
        requests.post(f"{SCHEDULER_URL}/complete", json=payload, timeout=5).raise_for_status()
    except Exception as exc:  # noqa: BLE001
        print(f"[worker {WORKER_ID}] failed to report completion: {exc}")


def main() -> None:
    print(f"[worker {WORKER_ID}] starting; scheduler={SCHEDULER_URL}; role={ROLE}; netem delay={LAT}ms jitter={JIT}ms loss={LOSS}%")
    while True:
        try:
            lease_info = lease()
            if not lease_info or not lease_info.get("job_id"):
                time.sleep(BACKOFF_IDLE)
                continue
            job_id = lease_info["job_id"]
            job_type = lease_info.get("job_type", "cpu")
            size = int(lease_info.get("size", 100))
            print(f"[worker {WORKER_ID}] running job {job_id} type={job_type} size={size}")
            duration_ms = run_job(job_type, size)
            report_completion(job_id, duration_ms, True, None)
            print(f"[worker {WORKER_ID}] done job {job_id} duration_ms={duration_ms:.1f}")
        except Exception as exc:  # noqa: BLE001
            print(f"[worker {WORKER_ID}] error: {exc}")
            time.sleep(1.0)


if __name__ == "__main__":
    main()
