"""M20 Persistent Processing Scheduler with dependencies, cancellation, checkpoints, and crash recovery."""
from __future__ import annotations

import logging
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from sqlalchemy.orm import Session

from backend.core.config import get_config
from backend.database.models import JobDependency, ProcessingJob
from backend.database.session import get_session_factory

logger = logging.getLogger("dsai.scheduler")

VALID_JOB_STATES = {
    "QUEUED",
    "BLOCKED",
    "RUNNING",
    "PAUSED",
    "COMPLETED",
    "FAILED",
    "CANCELLED",
    "REVIEW_REQUIRED",
}


class JobCancelledError(Exception):
    """Raised when a running job observes a cancellation request."""


@dataclass
class JobExecutionContext:
    job_id: str
    cancel_event: threading.Event = field(default_factory=threading.Event)
    active_processes: list[subprocess.Popen[Any]] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def register_process(self, proc: subprocess.Popen[Any]) -> None:
        with self._lock:
            self.active_processes.append(proc)

    def terminate_processes(self) -> None:
        with self._lock:
            for proc in self.active_processes:
                if proc.poll() is None:
                    try:
                        proc.terminate()
                        proc.wait(timeout=3)
                    except Exception:
                        try:
                            proc.kill()
                        except Exception:
                            pass

    def is_cancelled(self) -> bool:
        return self.cancel_event.is_set()

    def check_cancelled(self) -> None:
        if self.cancel_event.is_set():
            self.terminate_processes()
            raise JobCancelledError(f"Job {self.job_id} cancelled by request.")

    def update_progress(
        self,
        progress: float,
        *,
        log_line: str | None = None,
        checkpoint: dict[str, Any] | None = None,
        metrics: dict[str, Any] | None = None,
    ) -> None:
        factory = get_session_factory()
        with factory() as db:
            job = db.get(ProcessingJob, self.job_id)
            if not job:
                return
            job.progress = max(0.0, min(100.0, float(progress)))
            if log_line:
                ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
                job.logs_text = (job.logs_text or "") + f"[{ts}] {log_line}\n"
            if checkpoint is not None:
                merged = dict(job.checkpoints_json or {})
                merged.update(checkpoint)
                job.checkpoints_json = merged
            if metrics is not None:
                merged_m = dict(job.metrics_json or {})
                merged_m.update(metrics)
                job.metrics_json = merged_m
            db.commit()


JobHandler = Callable[[ProcessingJob, JobExecutionContext, Session], dict[str, Any]]


class PersistentJobScheduler:
    """Thread-pooled local job scheduler backed by SQLite WAL with recovery and cancellation."""

    def __init__(self, max_workers: int | None = None) -> None:
        self._max_workers = max_workers or get_config().max_concurrent_jobs
        self._executor = ThreadPoolExecutor(max_workers=self._max_workers, thread_name_prefix="dsai-worker")
        self._handlers: dict[str, JobHandler] = {}
        self._contexts: dict[str, JobExecutionContext] = {}
        self._lock = threading.Lock()
        self._started = False

    def register_handler(self, job_type: str, handler: JobHandler) -> None:
        self._handlers[job_type] = handler

    def recover_interrupted_jobs(self) -> int:
        """
        On application restart, recover jobs that were left RUNNING by transitioning them
        back to QUEUED while preserving their durable checkpoints_json so completed chunks are kept.
        """
        factory = get_session_factory()
        recovered = 0
        with factory() as db:
            stuck = db.query(ProcessingJob).filter(ProcessingJob.state == "RUNNING").all()
            for job in stuck:
                job.state = "QUEUED"
                ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
                job.logs_text = (job.logs_text or "") + f"[{ts}] Recovered after restart; preserving checkpoint state.\n"
                recovered += 1
            db.commit()
        return recovered

    def enqueue(
        self,
        db: Session,
        *,
        job_type: str,
        project_id: str | None = None,
        input_assets: list[str] | None = None,
        config: dict[str, Any] | None = None,
        depends_on: list[str] | None = None,
        priority: int = 50,
        resource_requirements: dict[str, Any] | None = None,
        auto_dispatch: bool = True,
    ) -> ProcessingJob:
        disk = get_config().disk_status()
        if not disk["sufficient_space"]:
            raise RuntimeError(f"Insufficient disk space ({disk['free_gb']} GB free) to enqueue job.")

        deps = depends_on or []
        initial_state = "BLOCKED" if deps else "QUEUED"
        if deps:
            # Check if all dependencies already completed
            completed_count = (
                db.query(ProcessingJob)
                .filter(ProcessingJob.id.in_(deps), ProcessingJob.state == "COMPLETED")
                .count()
            )
            if completed_count == len(deps):
                initial_state = "QUEUED"

        job = ProcessingJob(
            project_id=project_id,
            job_type=job_type,
            state=initial_state,
            priority=priority,
            input_assets_json=input_assets or [],
            config_json=config or {},
            resource_requirements_json=resource_requirements or {"cpu_threads": 1, "gpu_required": False},
            checkpoints_json={},
            metrics_json={},
            logs_text=f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] Enqueued job ({job_type}) in state {initial_state}.\n",
        )
        db.add(job)
        db.flush()
        for dep_id in deps:
            db.add(JobDependency(job_id=job.id, depends_on_job_id=dep_id))
        db.commit()
        db.refresh(job)

        if auto_dispatch and job.state == "QUEUED":
            self.dispatch(job.id)
        return job

    def dispatch(self, job_id: str) -> None:
        with self._lock:
            if job_id in self._contexts:
                return
            ctx = JobExecutionContext(job_id=job_id)
            self._contexts[job_id] = ctx
        self._executor.submit(self._run_job, job_id, ctx)

    def dispatch_ready_jobs(self) -> int:
        """Promote BLOCKED jobs whose dependencies are COMPLETED and dispatch QUEUED jobs."""
        factory = get_session_factory()
        dispatched = 0
        with factory() as db:
            blocked_jobs = db.query(ProcessingJob).filter(ProcessingJob.state == "BLOCKED").all()
            for job in blocked_jobs:
                dep_rows = db.query(JobDependency).filter(JobDependency.job_id == job.id).all()
                dep_ids = [d.depends_on_job_id for d in dep_rows]
                if not dep_ids:
                    job.state = "QUEUED"
                    continue
                dep_jobs = db.query(ProcessingJob).filter(ProcessingJob.id.in_(dep_ids)).all()
                if any(dj.state in ("FAILED", "CANCELLED") for dj in dep_jobs):
                    job.state = "FAILED"
                    job.error_details = "Upstream dependency failed or was cancelled."
                elif len(dep_jobs) == len(dep_ids) and all(dj.state == "COMPLETED" for dj in dep_jobs):
                    job.state = "QUEUED"
            db.commit()

            ready = (
                db.query(ProcessingJob)
                .filter(ProcessingJob.state == "QUEUED")
                .order_by(ProcessingJob.priority.asc(), ProcessingJob.created_at.asc())
                .all()
            )
            for job in ready:
                if job.job_type in self._handlers:
                    self.dispatch(job.id)
                    dispatched += 1
        return dispatched

    def cancel(self, db: Session, job_id: str) -> ProcessingJob | None:
        job = db.get(ProcessingJob, job_id)
        if not job:
            return None
        with self._lock:
            ctx = self._contexts.get(job_id)
        if ctx:
            ctx.cancel_event.set()
            ctx.terminate_processes()
        if job.state in ("QUEUED", "BLOCKED", "PAUSED", "RUNNING", "REVIEW_REQUIRED"):
            job.state = "CANCELLED"
            job.completed_at = datetime.now(timezone.utc)
            ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
            job.logs_text = (job.logs_text or "") + f"[{ts}] Job cancelled.\n"
            db.commit()
            db.refresh(job)
        return job

    def pause(self, db: Session, job_id: str) -> ProcessingJob | None:
        job = db.get(ProcessingJob, job_id)
        if not job:
            return None
        if job.state in ("QUEUED", "BLOCKED"):
            job.state = "PAUSED"
            db.commit()
            db.refresh(job)
        return job

    def resume(self, db: Session, job_id: str) -> ProcessingJob | None:
        job = db.get(ProcessingJob, job_id)
        if not job:
            return None
        if job.state in ("PAUSED", "FAILED", "CANCELLED"):
            job.state = "QUEUED"
            job.error_details = ""
            db.commit()
            db.refresh(job)
            self.dispatch(job.id)
        return job

    def run_synchronously(self, job_id: str) -> ProcessingJob:
        """Execute a job directly on the calling thread (useful for deterministic workflows/tests)."""
        ctx = JobExecutionContext(job_id=job_id)
        with self._lock:
            self._contexts[job_id] = ctx
        self._run_job(job_id, ctx)
        factory = get_session_factory()
        with factory() as db:
            job = db.get(ProcessingJob, job_id)
            assert job is not None
            return job

    def _run_job(self, job_id: str, ctx: JobExecutionContext) -> None:
        factory = get_session_factory()
        start_perf = time.perf_counter()
        try:
            with factory() as db:
                job = db.get(ProcessingJob, job_id)
                if not job or job.state in ("CANCELLED", "PAUSED", "COMPLETED"):
                    return
                handler = self._handlers.get(job.job_type)
                if not handler:
                    job.state = "FAILED"
                    job.error_details = f"No registered handler for job_type '{job.job_type}'."
                    db.commit()
                    return

                job.state = "RUNNING"
                job.started_at = job.started_at or datetime.now(timezone.utc)
                db.commit()
                db.refresh(job)

            with factory() as db:
                job = db.get(ProcessingJob, job_id)
                assert job is not None
                result = handler(job, ctx, db)

            elapsed = round(time.perf_counter() - start_perf, 4)
            output_paths = result.get("output_paths", []) if isinstance(result, dict) else []
            # Verify declared output files actually exist before marking COMPLETED
            missing_outputs = [p for p in output_paths if not Path(p).exists()]
            if missing_outputs:
                raise FileNotFoundError(f"Expected job output files missing: {missing_outputs}")

            with factory() as db:
                job = db.get(ProcessingJob, job_id)
                if not job:
                    return
                if ctx.is_cancelled() or job.state == "CANCELLED":
                    job.state = "CANCELLED"
                else:
                    job.state = result.get("final_state", "COMPLETED") if isinstance(result, dict) else "COMPLETED"
                    job.progress = 100.0 if job.state == "COMPLETED" else job.progress
                    job.output_paths_json = output_paths
                    if isinstance(result, dict) and result.get("metrics"):
                        merged_m = dict(job.metrics_json or {})
                        merged_m.update(result["metrics"])
                        job.metrics_json = merged_m
                    if isinstance(result, dict) and result.get("checkpoints"):
                        merged_c = dict(job.checkpoints_json or {})
                        merged_c.update(result["checkpoints"])
                        job.checkpoints_json = merged_c
                job.elapsed_seconds = round((job.elapsed_seconds or 0.0) + elapsed, 4)
                job.completed_at = datetime.now(timezone.utc)
                ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
                job.logs_text = (job.logs_text or "") + f"[{ts}] Job finished with state {job.state} in {elapsed:.2f}s.\n"
                db.commit()

            self.dispatch_ready_jobs()

        except JobCancelledError:
            elapsed = round(time.perf_counter() - start_perf, 4)
            with factory() as db:
                job = db.get(ProcessingJob, job_id)
                if job:
                    job.state = "CANCELLED"
                    job.elapsed_seconds = round((job.elapsed_seconds or 0.0) + elapsed, 4)
                    job.completed_at = datetime.now(timezone.utc)
                    ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
                    job.logs_text = (job.logs_text or "") + f"[{ts}] Job cleanly cancelled after {elapsed:.2f}s.\n"
                    db.commit()
        except Exception as exc:
            elapsed = round(time.perf_counter() - start_perf, 4)
            logger.exception("Job %s failed: %s", job_id, exc)
            with factory() as db:
                job = db.get(ProcessingJob, job_id)
                if job:
                    if ctx.is_cancelled() or job.state == "CANCELLED":
                        job.state = "CANCELLED"
                    else:
                        job.state = "FAILED"
                        job.error_details = str(exc)
                    job.elapsed_seconds = round((job.elapsed_seconds or 0.0) + elapsed, 4)
                    job.completed_at = datetime.now(timezone.utc)
                    ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
                    job.logs_text = (job.logs_text or "") + f"[{ts}] ERROR: {exc}\n"
                    db.commit()
            self.dispatch_ready_jobs()
        finally:
            with self._lock:
                self._contexts.pop(job_id, None)


scheduler = PersistentJobScheduler()
