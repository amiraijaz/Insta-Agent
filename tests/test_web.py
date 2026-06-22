"""Smoke tests for the web layer.

These never trigger a real crew run (which would make live, billable API
calls): the one valid POST monkeypatches the background runner with a fake that
fills the job synchronously.
"""

import instagram.web.app as webapp
from fastapi.testclient import TestClient

client = TestClient(webapp.app)


def test_index_serves_page():
    res = client.get("/")
    assert res.status_code == 200
    assert "Instagram Crew" in res.text


def test_generate_requires_non_empty_inputs():
    # Validation runs before any background work, so no crew is started.
    res = client.post(
        "/api/generate",
        json={"instagram_description": "", "topic_of_the_week": "x"},
    )
    assert res.status_code == 422


def test_unknown_job_returns_404():
    assert client.get("/api/jobs/does-not-exist").status_code == 404


def test_job_lifecycle_with_fake_runner(monkeypatch):
    def fake_runner(job_id, inputs):
        with webapp._jobs_lock:
            job = webapp._jobs[job_id]
            for stage in job["stages"]:
                stage["output"] = "ok"
                stage["state"] = "done"
            job["completed"] = len(job["stages"])
            job["status"] = "done"

    monkeypatch.setattr(webapp, "_run_crew", fake_runner)

    res = client.post(
        "/api/generate",
        json={"instagram_description": "a brand", "topic_of_the_week": "a topic"},
    )
    assert res.status_code == 200
    job_id = res.json()["job_id"]

    status = client.get(f"/api/jobs/{job_id}")
    assert status.status_code == 200
    body = status.json()
    assert body["status"] == "done"
    assert body["completed"] == len(webapp.STAGES)
