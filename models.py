from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Dict, Optional

from pydantic import BaseModel, Field


class JobRequest(BaseModel):
    job_type: str = Field(..., description="cpu|io|mixed|ml-mock")
    size: int = Field(..., ge=1, description="Arbitrary size units; maps to runtime")
    priority: int = Field(1, ge=1, le=10)
    deadline_ms: Optional[int] = Field(None, ge=1)
    sla_ms: Optional[int] = Field(None, ge=1)
    data_location: Optional[str] = None
    payload_hint: Optional[str] = Field(None, description="Freeform hint like model=A or dataset=X")


class LeaseRequest(BaseModel):
    worker_id: str
    role: str = Field(..., description="edge|fog|cloud")
    capacity_hint: Optional[Dict[str, float]] = None  # e.g., {"cpu_cores": 1, "mem_mb": 512}


class CompletionReport(BaseModel):
    worker_id: str
    job_id: str
    success: bool = True
    duration_ms: int
    error: Optional[str] = None


@dataclass
class Job:
    id: str
    request: JobRequest
    submitted_at: float = field(default_factory=time.time)
    status: str = "queued"  # queued|leased|done|failed
    leased_at: Optional[float] = None
    completed_at: Optional[float] = None
    worker_id: Optional[str] = None

    @classmethod
    def from_request(cls, req: JobRequest) -> "Job":
        return cls(id=str(uuid.uuid4()), request=req)

    def mark_leased(self, worker_id: str) -> None:
        self.status = "leased"
        self.worker_id = worker_id
        self.leased_at = time.time()

    def mark_done(self, success: bool) -> None:
        self.status = "done" if success else "failed"
        self.completed_at = time.time()

    def mark_dropped(self) -> None:
        self.status = "failed"
        self.completed_at = time.time()
