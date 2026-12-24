"""Prometheus metrics (NFR-38). No label names a person or a workspace. nginx does not publish /metrics."""
import os
from typing import Any

from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Gauge, Histogram, generate_latest, multiprocess

BUCKETS = (0.01, 0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 1, 2, 5, 10, 30, 120)
REQUESTS = Histogram("crm_request_seconds", "Time to answer, by route", ("method", "route", "status"), buckets=BUCKETS)
JOB_FAILURES = Counter("crm_job_failures_total", "Background job failures", ("job",))
CROSSINGS = Counter("crm_workspace_crossings_total", "Writes stopped because they reached into another workspace")
QUEUE = Gauge("crm_queue_depth", "Work waiting in all workspaces", ("queue",), multiprocess_mode="mostrecent")
POOL = Gauge("crm_db_connections_in_use", "Database connections in use", multiprocess_mode="livesum")

DEDICATED_DOWN = Gauge("crm_dedicated_databases_down", "Workspaces whose own database cannot be reached", multiprocess_mode="mostrecent")


def render(*engines: Any) -> tuple[bytes, str]:
    """All API processes together when PROMETHEUS_MULTIPROC_DIR is set, as in the Docker stack."""
    POOL.set(sum(e.pool.checkedout() for e in engines if hasattr(e.pool, "checkedout")))
    if os.environ.get("PROMETHEUS_MULTIPROC_DIR"):
        registry = CollectorRegistry()
        multiprocess.MultiProcessCollector(registry)
        return generate_latest(registry), CONTENT_TYPE_LATEST
    return generate_latest(), CONTENT_TYPE_LATEST
