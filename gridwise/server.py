import random
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .carbon_api import REGIONS, get_forecast
from .evaluate import sweep
from .jobs import Job
from .scheduler import schedule_carbon_aware, schedule_naive

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"


class RunIn(BaseModel):
    n_jobs: int = 12
    hours: int = 24
    source: str = "simulated"
    seed: int = 0


def _generate_jobs(n_jobs: int, hours: int, seed: int) -> list:
    rng = random.Random(seed)
    jobs = []
    for j in range(n_jobs):
        duration = rng.randint(1, 4)
        jobs.append(Job(
            job_id=f"job-{j+1}", name=f"Job {j + 1}", duration_hours=duration,
            power_kw=round(rng.uniform(2, 50), 1),
            deadline_hour=rng.randint(duration + 2, hours), ready_hour=0,
        ))
    return jobs


def _result_to_dict(result, jobs_by_id) -> dict:
    return {
        "total_carbon_kg": result.total_carbon_kg,
        "unscheduled": result.unscheduled,
        "assignments": [{
            "job_id": a.job_id, "job_name": jobs_by_id[a.job_id].name, "region_id": a.region_id,
            "start_hour": a.start_hour, "end_hour": a.end_hour, "carbon_kg": a.carbon_kg,
            "duration_hours": jobs_by_id[a.job_id].duration_hours, "power_kw": jobs_by_id[a.job_id].power_kw,
        } for a in result.assignments],
    }


def create_app(precompute: bool = True) -> FastAPI:
    app = FastAPI(title="Gridwise")
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    state = {}
    if precompute:
        state["sweep"] = sweep()

    @app.get("/api/meta")
    def meta():
        return {"name": "Gridwise", "regions": [{"region_id": rid, "name": name} for rid, name in REGIONS]}

    @app.post("/api/run")
    def run(body: RunIn):
        forecast, actual_source = get_forecast(hours=body.hours, source=body.source, seed=body.seed)
        jobs = _generate_jobs(body.n_jobs, body.hours, body.seed)
        jobs_by_id = {j.job_id: j for j in jobs}

        naive = schedule_naive(jobs, forecast)
        greedy = schedule_carbon_aware(jobs, forecast)
        saved_kg = round(naive.total_carbon_kg - greedy.total_carbon_kg, 4)
        saved_pct = round(100 * saved_kg / naive.total_carbon_kg, 2) if naive.total_carbon_kg else 0.0

        return {
            "weather_source": actual_source, "hours": body.hours,
            "forecast": [{"region_id": f.region_id, "region_name": f.region_name, "hour_offset": f.hour_offset,
                          "intensity_g_per_kwh": f.intensity_g_per_kwh} for f in forecast],
            "jobs": [{"job_id": j.job_id, "name": j.name, "duration_hours": j.duration_hours,
                      "power_kw": j.power_kw, "deadline_hour": j.deadline_hour} for j in jobs],
            "naive": _result_to_dict(naive, jobs_by_id),
            "greedy": _result_to_dict(greedy, jobs_by_id),
            "co2_saved_kg": saved_kg, "co2_saved_pct": saved_pct,
        }

    @app.get("/api/sweep")
    def get_sweep():
        if "sweep" not in state:
            state["sweep"] = sweep()
        return state["sweep"]

    if WEB_DIR.exists():
        app.mount("/web", StaticFiles(directory=str(WEB_DIR)), name="web")

        @app.get("/")
        def index():
            return RedirectResponse(url="/web/index.html")

    return app


app = create_app()
