from fastapi.testclient import TestClient
from gridwise.server import create_app


def make_client():
    return TestClient(create_app(precompute=False))


def test_meta_lists_regions():
    client = make_client()
    r = client.get("/api/meta")
    assert r.status_code == 200
    assert len(r.json()["regions"]) == 5


def test_run_endpoint_returns_both_schedules():
    client = make_client()
    r = client.post("/api/run", json={"n_jobs": 8, "hours": 24, "source": "simulated", "seed": 0})
    assert r.status_code == 200
    body = r.json()
    assert body["weather_source"] == "simulated"
    assert len(body["jobs"]) == 8
    assert body["greedy"]["total_carbon_kg"] <= body["naive"]["total_carbon_kg"]
    assert body["co2_saved_kg"] >= 0


def test_run_endpoint_is_deterministic_for_same_seed():
    client = make_client()
    a = client.post("/api/run", json={"n_jobs": 6, "hours": 12, "source": "simulated", "seed": 5}).json()
    b = client.post("/api/run", json={"n_jobs": 6, "hours": 12, "source": "simulated", "seed": 5}).json()
    assert a["greedy"]["total_carbon_kg"] == b["greedy"]["total_carbon_kg"]


def test_sweep_endpoint():
    client = make_client()
    r = client.get("/api/sweep")
    assert r.status_code == 200
    body = r.json()
    assert "optimality_gap" in body and "savings" in body
