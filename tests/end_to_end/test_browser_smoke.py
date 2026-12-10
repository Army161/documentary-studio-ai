"""Headless Chrome Playwright smoke test & sanitized screenshot capture against the real FastAPI + React build."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
SCREENSHOT_DIR = REPO_ROOT / "HANDOFF" / "screenshots"
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)


def run_browser_smoke() -> dict[str, object]:
    port = 8749
    base_url = f"http://127.0.0.1:{port}"
    smoke_db = REPO_ROOT / "data" / "smoke_test.db"
    smoke_db.unlink(missing_ok=True)

    env = {
        **os.environ,
        "DSAI_PORT": str(port),
        "DSAI_DB_PATH": str(smoke_db),
    }

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    console_errors: list[str] = []
    page_errors: list[str] = []
    visited_views: list[str] = []
    screenshots: list[str] = []

    try:
        # Wait for backend readiness
        ready = False
        for _ in range(40):
            try:
                r = httpx.get(f"{base_url}/api/v1/system/health", timeout=1.0)
                if r.status_code == 200:
                    ready = True
                    break
            except Exception:
                pass
            time.sleep(0.25)
        if not ready:
            raise RuntimeError("FastAPI backend failed to start for browser smoke test.")

        with sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path="/usr/bin/google-chrome",
                headless=True,
                args=["--no-sandbox", "--disable-gpu"],
            )
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            page.goto(base_url, wait_until="networkidle", timeout=20000)
            page.wait_for_selector("text=Production Overview", timeout=15000)
            visited_views.append("overview")
            shot1 = SCREENSHOT_DIR / "01_overview_empty_state.png"
            page.screenshot(path=str(shot1))
            screenshots.append(str(shot1))

            # Navigate to Projects and create a real project through the live UI
            page.click('button[data-nav="projects"]')
            page.wait_for_selector("text=Create Documentary Project", timeout=8000)
            page.fill('input[placeholder*="FDIC"]', "Smoke Test Documentary")
            page.fill('input[placeholder*="History of American banking"]', "Deposit Insurance History")
            page.click('button:has-text("Create Project")')
            page.wait_for_selector("main >> text=Smoke Test Documentary", timeout=8000)
            visited_views.append("projects")

            # Visit Model Manager and verify honest BLOCKED UI badges for GPU/Ollama models (Case T010 UI check)
            page.click('button[data-nav="models"]')
            page.wait_for_selector("text=Local AI Model Manager", timeout=8000)
            page.wait_for_selector("text=BLOCKED", timeout=8000)
            visited_views.append("models")
            shot2 = SCREENSHOT_DIR / "02_model_manager_honest_blocked.png"
            page.screenshot(path=str(shot2))
            screenshots.append(str(shot2))

            # Visit Graphics Studio (live ECharts rendering)
            page.click('button[data-nav="graphics"]')
            page.wait_for_selector("text=Graphics & Financial Charts Studio", timeout=8000)
            time.sleep(0.5)
            visited_views.append("graphics")
            shot3 = SCREENSHOT_DIR / "03_graphics_studio_echarts.png"
            page.screenshot(path=str(shot3))
            screenshots.append(str(shot3))

            # Visit System Health & Production Economics
            page.click('button[data-nav="health"]')
            page.wait_for_selector("text=System Health & Production Economics", timeout=8000)
            time.sleep(0.5)
            visited_views.append("health")
            shot4 = SCREENSHOT_DIR / "04_system_health_economics.png"
            page.screenshot(path=str(shot4))
            screenshots.append(str(shot4))

            # Verify every remaining navigation view renders cleanly with zero crash
            for nav_id in [
                "discover", "library", "rights", "restoration", "audio",
                "transcription", "scenes", "research", "scripts", "narration",
                "timeline", "branding", "automation", "queue", "exports", "settings",
            ]:
                page.click(f'button[data-nav="{nav_id}"]')
                time.sleep(0.15)
                visited_views.append(nav_id)

            browser.close()

        assert len(page_errors) == 0, f"Uncaught page errors: {page_errors}"
        assert len(console_errors) == 0, f"Console errors: {console_errors}"
        assert len(visited_views) == 21, f"Expected all 21 nav destinations visited, got {len(visited_views)}"

        return {
            "status": "PASSED",
            "visited_views_count": len(visited_views),
            "console_errors": console_errors,
            "page_errors": page_errors,
            "screenshots": screenshots,
        }
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        smoke_db.unlink(missing_ok=True)


if __name__ == "__main__":
    result = run_browser_smoke()
    print("BROWSER_SMOKE_RESULT:", result)
