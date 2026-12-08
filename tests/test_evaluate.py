from gridwise.evaluate import brute_force_optimal, optimality_gap_check, savings_sweep
from gridwise.carbon_api import simulate_forecast
from gridwise.jobs import Job
from gridwise.scheduler import schedule_carbon_aware


def test_brute_force_optimal_never_exceeds_greedy():
    forecast = simulate_forecast(hours=8, seed=0)
    jobs = [Job("j1", "Job 1", duration_hours=1, power_kw=10, deadline_hour=6, ready_hour=0),
            Job("j2", "Job 2", duration_hours=2, power_kw=5, deadline_hour=8, ready_hour=0)]
    greedy = schedule_carbon_aware(jobs, forecast, capacity_per_region=1)
    optimal = brute_force_optimal(jobs, forecast, capacity_per_region=1)
    assert optimal <= greedy.total_carbon_kg + 1e-6


def test_optimality_gap_check_is_small_on_average():
    result = optimality_gap_check(n_cases=5, seed=1)
    assert result["mean_gap_pct"] < 15
    assert all(c["gap_pct"] >= 0 for c in result["cases"])


def test_optimality_gap_is_deterministic_for_same_seed():
    a = optimality_gap_check(n_cases=4, seed=9)
    b = optimality_gap_check(n_cases=4, seed=9)
    assert a == b


def test_savings_sweep_reports_positive_savings():
    result = savings_sweep(n_runs=5, n_jobs=8, seed=1)
    assert result["co2_saved_kg"] > 0
    assert result["co2_saved_pct"] > 0
    assert result["greedy_total_kg"] <= result["naive_total_kg"]


def test_savings_sweep_is_deterministic_for_same_seed():
    a = savings_sweep(n_runs=5, n_jobs=8, seed=2)
    b = savings_sweep(n_runs=5, n_jobs=8, seed=2)
    assert a == b
