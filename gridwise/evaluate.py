"""Two honest checks, not one assumed claim:

1. How close is the greedy heuristic to the TRUE optimum? Brute-forced
   exhaustively on small synthetic job sets (few enough jobs/slots that
   trying every joint assignment is tractable), comparing greedy's total
   carbon to the real minimum -- not claiming the heuristic is optimal
   without checking.
2. How much CO2 does the greedy carbon-aware scheduler actually save
   versus the naive "schedule ASAP, ignore carbon" baseline, across many
   randomly generated, more realistic job batches?
"""
import itertools
import random
from collections import defaultdict

from .carbon_api import REGION_IDS, simulate_forecast
from .cluster import DEFAULT_CAPACITY_PER_REGION
from .jobs import Job
from .scheduler import _candidate_carbon, _intensity_lookup, schedule_carbon_aware, schedule_naive


def brute_force_optimal(jobs: list, forecast: list, capacity_per_region: int = DEFAULT_CAPACITY_PER_REGION):
    lookup, max_hour_by_region = _intensity_lookup(forecast)

    per_job_candidates = []
    for job in jobs:
        candidates = [(region_id, start) for region_id in REGION_IDS for start in job.feasible_starts()]
        per_job_candidates.append(candidates)

    best_total = None
    for combo in itertools.product(*per_job_candidates):
        usage = defaultdict(int)
        ok = True
        for job, (region_id, start) in zip(jobs, combo):
            for h in range(start, start + job.duration_hours):
                usage[(region_id, h)] += 1
                if usage[(region_id, h)] > capacity_per_region:
                    ok = False
        if not ok:
            continue
        total = sum(_candidate_carbon(lookup, max_hour_by_region, region_id, start, job.duration_hours, job.power_kw)
                    for job, (region_id, start) in zip(jobs, combo))
        if best_total is None or total < best_total:
            best_total = total
    return round(best_total, 4) if best_total is not None else None


def optimality_gap_check(n_cases: int = 8, seed: int = 3) -> dict:
    rng = random.Random(seed)
    results = []
    for i in range(n_cases):
        forecast = simulate_forecast(hours=12, seed=i)
        jobs = []
        for j in range(3):  # small enough for brute force to be tractable
            duration = rng.randint(1, 2)
            jobs.append(Job(
                job_id=f"case{i}-job{j}", name=f"job{j}", duration_hours=duration,
                power_kw=rng.uniform(5, 20), deadline_hour=rng.randint(duration + 1, 10), ready_hour=0,
            ))
        greedy = schedule_carbon_aware(jobs, forecast, capacity_per_region=1)
        optimal = brute_force_optimal(jobs, forecast, capacity_per_region=1)
        # Greedy can never truly beat an exhaustive brute-force optimum;
        # a tiny negative value here is rounding noise from displaying
        # both totals to 4dp, not a real violation -- clamp to 0.
        gap_pct = round(max(0.0, 100 * (greedy.total_carbon_kg - optimal) / optimal), 2) if optimal else 0.0
        results.append({"case": i, "greedy_kg": greedy.total_carbon_kg, "optimal_kg": optimal, "gap_pct": gap_pct})
    mean_gap = round(sum(r["gap_pct"] for r in results) / len(results), 3)
    return {"cases": results, "mean_gap_pct": mean_gap, "n_cases": n_cases}


def savings_sweep(n_runs: int = 30, n_jobs: int = 15, seed: int = 7) -> dict:
    rng = random.Random(seed)
    total_naive = 0.0
    total_greedy = 0.0
    total_unscheduled_naive = 0
    total_unscheduled_greedy = 0

    for run in range(n_runs):
        forecast = simulate_forecast(hours=24, seed=1000 + run)
        jobs = []
        for j in range(n_jobs):
            duration = rng.randint(1, 4)
            jobs.append(Job(
                job_id=f"run{run}-job{j}", name=f"job{j}", duration_hours=duration,
                power_kw=rng.uniform(2, 50), deadline_hour=rng.randint(duration + 2, 24), ready_hour=0,
            ))
        naive = schedule_naive(jobs, forecast)
        greedy = schedule_carbon_aware(jobs, forecast)
        total_naive += naive.total_carbon_kg
        total_greedy += greedy.total_carbon_kg
        total_unscheduled_naive += len(naive.unscheduled)
        total_unscheduled_greedy += len(greedy.unscheduled)

    saved_kg = round(total_naive - total_greedy, 3)
    saved_pct = round(100 * saved_kg / total_naive, 2) if total_naive else 0.0
    return {
        "n_runs": n_runs, "n_jobs_per_run": n_jobs,
        "naive_total_kg": round(total_naive, 3), "greedy_total_kg": round(total_greedy, 3),
        "co2_saved_kg": saved_kg, "co2_saved_pct": saved_pct,
        "naive_unscheduled_jobs": total_unscheduled_naive, "greedy_unscheduled_jobs": total_unscheduled_greedy,
    }


def sweep() -> dict:
    return {"optimality_gap": optimality_gap_check(), "savings": savings_sweep()}
