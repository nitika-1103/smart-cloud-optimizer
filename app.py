import asyncio
import json
import os
import time
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from models import CompletionReport, Job, JobRequest, LeaseRequest
from policy import as_json, evaluate_job, load_node_profiles

app = FastAPI(title="Research Scheduler", version="0.1")

DATA_DIR = Path(os.environ.get("DATA_DIR", "/data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DECISIONS_LOG = DATA_DIR / "decisions.log"
JOBS_LOG = DATA_DIR / "jobs.log"
POLICY = "research"  # single research policy

nodes: List[Dict] = load_node_profiles()
node_index: Dict[str, Dict] = {n["id"]: n for n in nodes}
role_templates: Dict[str, Dict] = {}
for n in nodes:
    if n.get("role") and n.get("role") not in role_templates:
        role_templates[n["role"]] = n

jobs: Dict[str, Job] = {}
queue: List[str] = []  # job ids in FIFO order
round_robin_cursor = 0
lock = asyncio.Lock()


def log_json(path: Path, payload: Dict) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload) + "\n")


@app.get("/health")
def health():
    return {
        "status": "ok",
        "queued": len(queue),
        "nodes": list(node_index.keys()),
        "policy": POLICY,
    }


@app.post("/jobs")
async def submit_job(req: JobRequest):
    job = Job.from_request(req)
    async with lock:
        jobs[job.id] = job
        queue.append(job.id)
    log_json(JOBS_LOG, {
        "event": "submit",
        "job_id": job.id,
        "priority": req.priority,
        "deadline_ms": req.deadline_ms,
        "sla_ms": req.sla_ms,
        "size": req.size,
        "job_type": req.job_type,
        "submitted_at": job.submitted_at,
    })
    return {"job_id": job.id}


@app.post("/lease")
async def lease_job(req: LeaseRequest):
    node = node_index.get(req.worker_id) or node_index.get(req.role)
    if not node:
        template = role_templates.get(req.role)
        if not template:
            raise HTTPException(status_code=400, detail="Unknown worker/node")
        node = {**template, "id": req.worker_id}
        node_index[req.worker_id] = node
        nodes.append(node)

    async with lock:
        if not queue:
            return JSONResponse(status_code=204, content={"job_id": None})

        dropped: List[str] = []
        best_job_id: Optional[str] = None
        best_score = -1.0
        best_eval: Optional[Dict] = None

        for job_id in list(queue):
            job = jobs[job_id]
            eval_res = evaluate_job(job.request, node, len(queue))
            if not eval_res["feasible"]:
                dropped.append(job_id)
                continue
            if eval_res["score"] > best_score:
                best_score = eval_res["score"]
                best_job_id = job_id
                best_eval = eval_res

        for job_id in dropped:
            queue.remove(job_id)
            job = jobs[job_id]
            job.mark_dropped()
            log_json(JOBS_LOG, {
                "event": "drop",
                "job_id": job_id,
                "reason": "deadline_infeasible",
                "policy": POLICY,
            })

        if best_job_id is None:
            return JSONResponse(status_code=204, content={"job_id": None})

        queue.remove(best_job_id)
        job = jobs[best_job_id]
        job.mark_leased(req.worker_id)

    log_json(DECISIONS_LOG, {
        "event": "lease",
        "job_id": job.id,
        "worker_id": req.worker_id,
        "role": req.role,
        "node": as_json(node),
        "leased_at": job.leased_at,
        "policy": POLICY,
        "expected_ms": best_eval.get("expected_ms") if 'best_eval' in locals() else None,
        "deadline_ms": best_eval.get("deadline_ms") if 'best_eval' in locals() else None,
        "slack_ratio": best_eval.get("slack_ratio") if 'best_eval' in locals() else None,
    })
    return {
        "job_id": job.id,
        "job_type": job.request.job_type,
        "size": job.request.size,
        "deadline_ms": job.request.deadline_ms,
        "priority": job.request.priority,
    }


@app.post("/complete")
async def complete(rep: CompletionReport):
    async with lock:
        job = jobs.get(rep.job_id)
        if not job:
            raise HTTPException(status_code=404, detail="unknown job")
        job.mark_done(rep.success)

    queue_ms: Optional[int] = None
    total_ms: Optional[int] = None
    sla_hit: Optional[bool] = None
    if job.leased_at:
        queue_ms = int((job.leased_at - job.submitted_at) * 1000)
    if job.completed_at:
        total_ms = int((job.completed_at - job.submitted_at) * 1000)
    if job.request.sla_ms and total_ms is not None:
        sla_hit = total_ms <= job.request.sla_ms

    log_json(JOBS_LOG, {
        "event": "complete",
        "job_id": rep.job_id,
        "worker_id": rep.worker_id,
        "success": rep.success,
        "duration_ms": rep.duration_ms,
        "error": rep.error,
        "completed_at": job.completed_at,
        "queue_ms": queue_ms,
        "total_ms": total_ms,
        "sla_hit": sla_hit,
        "policy": POLICY,
        "priority": job.request.priority,
        "sla_ms": job.request.sla_ms,
        "deadline_ms": job.request.deadline_ms,
        "job_type": job.request.job_type,
        "size": job.request.size,
    })
    return {"status": "ack"}


@app.get("/status")
async def status():
    async with lock:
        queued = len(queue)
        leased = len([j for j in jobs.values() if j.status == "leased"])
        done = len([j for j in jobs.values() if j.status == "done"])
    return {
        "queued": queued,
        "leased": leased,
        "done": done,
        "nodes": list(node_index.keys()),
        "policy": POLICY,
    }
