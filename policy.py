import json
import os
from typing import Dict, List, Tuple

import yaml

DEFAULT_NODE_PROFILES = [
    {
        "id": "edge-1",
        "role": "edge",
        "cpu_cores": 1,
        "mem_mb": 512,
        "net_latency_ms": 5,
        "energy_cost": 1.0,
        "capacity_weight": 0.6,
    },
    {
        "id": "fog-1",
        "role": "fog",
        "cpu_cores": 2,
        "mem_mb": 2048,
        "net_latency_ms": 15,
        "energy_cost": 1.2,
        "capacity_weight": 0.8,
    },
    {
        "id": "cloud-1",
        "role": "cloud",
        "cpu_cores": 4,
        "mem_mb": 4096,
        "net_latency_ms": 40,
        "energy_cost": 1.5,
        "capacity_weight": 1.0,
    },
]


def load_node_profiles(path: str = "/configs/nodes.yaml") -> List[Dict]:
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
            if isinstance(cfg, dict) and "nodes" in cfg:
                return cfg["nodes"]
    return DEFAULT_NODE_PROFILES


JOB_TYPE_COST = {
    "cpu": 6.0,
    "io": 2.5,
    "mixed": 4.0,
    "ml-mock": 8.0,
}

QUEUE_WAIT_PER_JOB_MS = 20.0


def estimate_exec_ms(job_request, node: Dict, queue_depth: int) -> float:
    factor = JOB_TYPE_COST.get(job_request.job_type, 5.0)
    cap = max(node.get("capacity_weight", 1.0), 0.1)
    exec_ms = (factor * job_request.size) / cap
    net_penalty = node.get("net_latency_ms", 0)
    wait_ms = queue_depth * QUEUE_WAIT_PER_JOB_MS
    return exec_ms + net_penalty + wait_ms


def evaluate_job(job_request, node: Dict, queue_depth: int) -> Dict:
    deadline_ms = job_request.deadline_ms or job_request.sla_ms
    expected_ms = estimate_exec_ms(job_request, node, queue_depth)
    feasible = True
    slack_ratio = None
    if deadline_ms:
        slack = deadline_ms - expected_ms
        slack_ratio = slack / deadline_ms
        feasible = slack >= -0.05 * deadline_ms  # allow small negative slack margin

    priority_term = job_request.priority / 10.0
    capacity_term = node.get("capacity_weight", 1.0)
    energy_penalty = node.get("energy_cost", 1.0) / 10.0
    latency_penalty = node.get("net_latency_ms", 0) / 100.0
    size_penalty = min(job_request.size / 300.0, 1.5)
    slack_term = 0.0 if slack_ratio is None else max(-1.0, min(slack_ratio, 1.0))

    score = (
        0.30 * priority_term
        + 0.20 * (1.0 - latency_penalty)
        + 0.20 * capacity_term
        + 0.15 * (1.0 - size_penalty)
        + 0.10 * (1.0 - energy_penalty)
        + 0.05 * (0.5 + 0.5 * slack_term)  # map slack_term -1..1 to 0..1
    )

    return {
        "score": score,
        "feasible": feasible,
        "expected_ms": expected_ms,
        "deadline_ms": deadline_ms,
        "slack_ratio": slack_ratio,
    }


def score_job(job_request, node: Dict, queue_depth: int) -> float:
    return evaluate_job(job_request, node, queue_depth)["score"]


class RoundRobinState:
    def __init__(self, nodes: List[Dict]):
        self.nodes = nodes
        self._cursor = 0

    def next(self) -> Dict:
        node = self.nodes[self._cursor % len(self.nodes)]
        self._cursor += 1
        return node


def pick_node(job_request, nodes: List[Dict], queue_depths: Dict[str, int], strategy: str = "research") -> Dict:
    if strategy == "round_robin":
        return RoundRobinState(nodes).next()

    scored: List[Tuple[float, Dict]] = []
    for node in nodes:
        depth = queue_depths.get(node["id"], 0)
        scored.append((score_job(job_request, node, depth), node))
    scored.sort(key=lambda x: x[0], reverse=True)
    return scored[0][1]


def as_json(node: Dict) -> str:
    return json.dumps(node, sort_keys=True)
