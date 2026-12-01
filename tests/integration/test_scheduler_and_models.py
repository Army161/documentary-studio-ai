"""Integration tests for M19, M20, M23, M24 including Cases T005, T006, and T010."""
from __future__ import annotations

import time
from pathlib import Path

from backend.core.config import atomic_write_text, get_config
from backend.database.models import ProcessingJob
from backend.database.session import get_session_factory
from backend.workers.scheduler import scheduler


def test_case_t005_cancel_running_processing_job(api_client) -> None:
    """Case T005: Cancel a running processing job -> safe cancellation and consistent CANCELLED state."""
    client, headers = api_client
    enq = client.post(
        "/api/v1/jobs",
        json={
            "job_type": "resumable_batch",
            "config": {"total_chunks": 20, "chunk_delay_seconds": 0.25},
            "auto_dispatch": True,
        },
        headers=headers,
    )
    assert enq.status_code == 201
    job_id = enq.json()["id"]

    # Wait briefly until worker picks it up
    time.sleep(0.15)
    cancel_resp = client.post(f"/api/v1/jobs/{job_id}/cancel", headers=headers)
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["state"] == "CANCELLED"

    # Wait to confirm state stays cleanly CANCELLED
    time.sleep(0.35)
    final = client.get(f"/api/v1/jobs/{job_id}", headers=headers).json()
    assert final["state"] == "CANCELLED"


def test_case_t006_crash_recovery_preserves_completed_chunks(isolated_env) -> None:
    """Case T006: Restart during resumable processing workflow -> recovery without losing completed chunks."""
    factory = get_session_factory()
    with factory() as db:
        job = scheduler.enqueue(
            db,
            job_type="resumable_batch",
            config={"total_chunks": 4, "chunk_delay_seconds": 0.0},
            auto_dispatch=False,
        )
        # Simulate that chunks 0 and 1 finished before an abrupt process restart while state was RUNNING
        out_dir = get_config().subdir("render_cache") / "batch_jobs" / job.id[:12]
        out_dir.mkdir(parents=True, exist_ok=True)
        atomic_write_text(out_dir / "part_000.txt", "persisted-chunk-0")
        atomic_write_text(out_dir / "part_001.txt", "persisted-chunk-1")
        job.state = "RUNNING"
        job.checkpoints_json = {"completed_chunks": [0, 1]}
        db.commit()
        job_id = job.id

    # Simulate startup recovery
    recovered = scheduler.recover_interrupted_jobs()
    assert recovered == 1

    with factory() as db:
        recovered_job = db.get(ProcessingJob, job_id)
        assert recovered_job is not None
        assert recovered_job.state == "QUEUED"
        assert recovered_job.checkpoints_json["completed_chunks"] == [0, 1]

    # Resume execution and verify completed chunks 0 & 1 were reused (not overwritten)
    finished = scheduler.run_synchronously(job_id)
    assert finished.state == "COMPLETED"
    assert finished.metrics_json["reused_chunks"] == 2
    assert (out_dir / "part_000.txt").read_text() == "persisted-chunk-0"
    assert (out_dir / "part_002.txt").exists()
    assert (out_dir / "part_003.txt").exists()


def test_case_t010_disable_model_honest_blocked_state(api_client, test_fixtures) -> None:
    """Case T010: Disable an unavailable/available model -> honest DISABLED_UNAVAILABLE / BLOCKED API & UI state."""
    client, headers = api_client
    models_before = client.get("/api/v1/models", headers=headers).json()["models"]
    # Verify GPU-only models honestly report BLOCKED on CPU-only host
    realesrgan = next(m for m in models_before if m["model_key"] == "realesrgan-x4plus")
    assert realesrgan["status"] == "BLOCKED"
    assert realesrgan["blocked_reason"]

    # Explicitly disable faster-whisper-tiny.en and verify transcription is honestly blocked
    toggled = client.post("/api/v1/models/faster-whisper-tiny.en/toggle?enabled=false", headers=headers)
    assert toggled.status_code == 200
    assert toggled.json()["status"] == "DISABLED_UNAVAILABLE"

    proj = client.post("/api/v1/projects", json={"name": "T010 Model Gate"}, headers=headers).json()
    imp = client.post(
        "/api/v1/media/import-path",
        json={"source_path": str(test_fixtures["spoken_wav"]), "project_id": proj["id"], "classification": "USER_OWNED"},
        headers=headers,
    ).json()
    tr = client.post("/api/v1/transcription/run", json={"asset_id": imp["asset"]["id"]}, headers=headers)
    assert tr.status_code == 409
    assert tr.json()["detail"]["code"] == "MODEL_DISABLED_OR_BLOCKED"

    # Re-enable cleanly
    re_en = client.post("/api/v1/models/faster-whisper-tiny.en/toggle?enabled=true", headers=headers)
    assert re_en.status_code == 200


def test_workflow_review_gates_block_commercial_render(api_client) -> None:
    """Verify M19 Automation Builder blocks pipeline at unresolved review gates."""
    client, headers = api_client
    proj = client.post("/api/v1/projects", json={"name": "Workflow Gate Test"}, headers=headers).json()
    wf = client.post("/api/v1/workflows", json={"name": "Gated Pipeline", "project_id": proj["id"]}, headers=headers).json()

    run_res = client.post(f"/api/v1/workflows/{wf['id']}/run", headers=headers).json()
    assert run_res["status"] == "REVIEW_REQUIRED"
    assert any(r["status"] == "REVIEW_REQUIRED" for r in run_res["results"])

    dup = client.post(f"/api/v1/workflows/{wf['id']}/duplicate", headers=headers)
    assert dup.status_code == 201
    assert "(Copy)" in dup.json()["name"]
