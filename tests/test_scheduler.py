from gridwise.carbon_api import REGION_IDS, simulate_forecast
from gridwise.jobs import Job
from gridwise.scheduler import schedule_carbon_aware, schedule_naive


def test_single_job_picks_the_lowest_carbon_feasible_slot():
    forecast = simulate_forecast(hours=24, seed=0)
    job = Job("j1", "Job 1", duration_hours=1, power_kw=10, deadline_hour=24, ready_hour=0)
    result = schedule_carbon_aware([job], forecast)
    assert len(result.assignments) == 1
    a = result.assignments[0]

    # Brute-check: no other feasible (region, hour) should be cheaper.
    from gridwise.scheduler import _intensity_lookup, _candidate_carbon
    lookup, max_hour = _intensity_lookup(forecast)
    best = min(
        _candidate_carbon(lookup, max_hour, rid, h, 1, 10)
        for rid in REGION_IDS for h in range(0, 24)
    )
    assert abs(a.carbon_kg - best) < 1e-6


def test_greedy_total_is_never_worse_than_naive_total():
    forecast = simulate_forecast(hours=24, seed=1)
    jobs = [Job(f"j{i}", f"Job {i}", duration_hours=(i % 3) + 1, power_kw=5 + i,
                deadline_hour=24, ready_hour=0) for i in range(10)]
    naive = schedule_naive(jobs, forecast)
    greedy = schedule_carbon_aware(jobs, forecast)
    assert greedy.total_carbon_kg <= naive.total_carbon_kg


def test_capacity_is_respected_in_every_assigned_hour():
    forecast = simulate_forecast(hours=6, seed=2)
    jobs = [Job(f"j{i}", f"Job {i}", duration_hours=1, power_kw=1, deadline_hour=1, ready_hour=0) for i in range(20)]
    result = schedule_carbon_aware(jobs, forecast, capacity_per_region=3)
    usage = {}
    for a in result.assignments:
        for h in range(a.start_hour, a.end_hour):
            usage[(a.region_id, h)] = usage.get((a.region_id, h), 0) + 1
    assert all(v <= 3 for v in usage.values())
    # 5 regions x 3 capacity x 1 hour = 15 slots for 20 jobs -> 5 must be unscheduled
    assert len(result.unscheduled) == 5


def test_infeasible_job_is_marked_unscheduled_not_crashing():
    forecast = simulate_forecast(hours=24, seed=0)
    job = Job("impossible", "Impossible", duration_hours=5, power_kw=10, deadline_hour=3, ready_hour=0)
    result = schedule_carbon_aware([job], forecast)
    assert result.assignments == []
    assert result.unscheduled == ["impossible"]


def test_total_carbon_equals_sum_of_assignment_carbon():
    forecast = simulate_forecast(hours=12, seed=4)
    jobs = [Job(f"j{i}", f"Job {i}", duration_hours=2, power_kw=10, deadline_hour=10, ready_hour=0) for i in range(3)]
    result = schedule_carbon_aware(jobs, forecast)
    assert abs(result.total_carbon_kg - sum(a.carbon_kg for a in result.assignments)) < 1e-9
