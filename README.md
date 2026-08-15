# Smart Cloud Resource Optimization System (Research Prototype)

Minimal local prototype to emulate cloud/edge/fog scheduling without paid cloud. Focus: research-grade scheduler + metrics for Review 1.

## Quick start (local, docker-compose)
- Prereqs: Docker, docker-compose, Python 3.11 (for local runs).
- Bring up stack (scheduler + workers):
  - `docker compose up --build -d` (single `research` heuristic)
  - Scale dynamically: `docker compose up -d --scale worker_edge=2 --scale worker_fog=2 --scale worker_cloud=1` (worker IDs derive from container hostname and auto-register).
- Submit workloads:
  - `python experiments/workload_generator.py --mode steady --count 25 --api http://localhost:8000` (requires `pip install -r services/worker/requirements.txt` locally or use container exec).
- Logs: scheduler writes `data/decisions.log`, `data/jobs.log` (includes deadlines, job_type, size, SLA hit, drops); workers log execution durations.
- Plots: `pip install -r experiments/requirements.txt` then `python experiments/analyze.py --jobs-log data/jobs.log --out data/latency.png`.
- Dashboard (Altair): `streamlit run experiments/dashboard.py` for SLA trend, latency histogram, lease timeline, and recent completions.

## Components
- Scheduler (FastAPI): accepts jobs, performs feasibility check (deadline/SLA); drops infeasible; scores feasible jobs with a multi-objective heuristic (priority, latency penalty, capacity, size penalty, energy proxy, slack) and leases tasks; logs decisions and completions with SLA hit/miss.
- Workers: poll scheduler for leases, execute synthetic jobs (CPU/IO/mixed/ml-mock), report completion; derive ID from hostname for scaling.
- Netem: workers apply per-role latency/loss via `LATENCY_MS`, `LATENCY_JITTER_MS`, `LOSS_PCT` (see docker-compose).
- Experiments: workload generator, analyzer script (latency CDF/SLA stats), and Streamlit dashboard (Altair visuals).

## Phase 1 (Review 1 goals)
- Research policy only (multi-objective + feasibility/drop logic).
- Synthetic heterogeneity via Docker resource caps and netem latency shaping.
- Metrics: decisions, drops, latency/SLA hit rate; logs ready for plots and dashboard.

## Phase 2 (after Review 1)
- Data lake via MinIO + Parquet logs; bind Power BI to MinIO S3 endpoint.
- Bandit/online learning for policy adaptation; carbon-aware scheduling.
- Grafana/Power BI dashboards over lake data; richer fault injection.

## Repo layout
- `configs/` node profiles and netem hints.
- `services/scheduler/` FastAPI scheduler, policy, models.
- `services/worker/` polling worker and synthetic workloads.
- `experiments/` workload generator, analyzer, dashboard.
- `data/` runtime logs and outputs (gitignored).

## Notes
- All code is local and cloud-cost-free; architecture remains cloud-ready (containers, S3-compatible lake later).
- This is a research prototype: expect instrumentation and comparison against baselines rather than product hardening.
