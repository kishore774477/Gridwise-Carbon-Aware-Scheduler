"""The carbon-aware scheduler: a greedy heuristic, not a provably optimal
ILP solver (see README) -- jobs are processed earliest-deadline-first, and
each job is placed at whichever feasible (region, start hour) minimizes
its own total carbon cost, subject to the cluster's capacity. A naive
baseline (schedule ASAP in a fixed preferred region, ignoring carbon) is
used throughout to measure CO2 saved, not just assumed.
"""
from dataclasses import dataclass, field

from .carbon_api import REGION_IDS
from .cluster import ClusterUsage, DEFAULT_CAPACITY_PER_REGION
from .jobs import Job


@dataclass
class Assignment:
    job_id: str
    region_id: int
    start_hour: int
    end_hour: int
    carbon_kg: float


@dataclass
class ScheduleResult:
    assignments: list
    unscheduled: list
    total_carbon_kg: float


def _intensity_lookup(forecast: list) -> dict:
    lookup = {}
    max_hour_by_region = {}
    for f in forecast:
        lookup[(f.region_id, f.hour_offset)] = f.intensity_g_per_kwh
        max_hour_by_region[f.region_id] = max(max_hour_by_region.get(f.region_id, 0), f.hour_offset)
    return lookup, max_hour_by_region


def _intensity_at(lookup: dict, max_hour_by_region: dict, region_id: int, hour: int) -> float:
    if (region_id, hour) in lookup:
        return lookup[(region_id, hour)]
    # Beyond the forecast horizon: fall back to the last known hour for
    # that region rather than failing -- a reasonable degradation, not a
    # claim of forecast accuracy past the horizon.
    last_hour = max_hour_by_region.get(region_id, 0)
    return lookup.get((region_id, last_hour), 0.0)


def _candidate_carbon(lookup, max_hour_by_region, region_id: int, start_hour: int, duration: int, power_kw: float) -> float:
    grams = sum(_intensity_at(lookup, max_hour_by_region, region_id, h) * power_kw for h in range(start_hour, start_hour + duration))
    return grams / 1000.0


def schedule_carbon_aware(jobs: list, forecast: list, capacity_per_region: int = DEFAULT_CAPACITY_PER_REGION) -> ScheduleResult:
    lookup, max_hour_by_region = _intensity_lookup(forecast)
    cluster = ClusterUsage(capacity_per_region)
    assignments = []
    unscheduled = []

    for job in sorted(jobs, key=lambda j: (j.deadline_hour, j.duration_hours)):
        best = None  # (carbon_kg, region_id, start_hour)
        for region_id in REGION_IDS:
            for start in job.feasible_starts():
                hours = range(start, start + job.duration_hours)
                if not cluster.has_capacity(region_id, hours):
                    continue
                carbon = _candidate_carbon(lookup, max_hour_by_region, region_id, start, job.duration_hours, job.power_kw)
                if best is None or carbon < best[0]:
                    best = (carbon, region_id, start)
        if best is None:
            unscheduled.append(job.job_id)
            continue
        carbon, region_id, start = best
        cluster.occupy(region_id, range(start, start + job.duration_hours))
        assignments.append(Assignment(job_id=job.job_id, region_id=region_id, start_hour=start,
                                       end_hour=start + job.duration_hours, carbon_kg=round(carbon, 4)))

    return ScheduleResult(assignments=assignments, unscheduled=unscheduled,
                           total_carbon_kg=round(sum(a.carbon_kg for a in assignments), 4))


def schedule_naive(jobs: list, forecast: list, capacity_per_region: int = DEFAULT_CAPACITY_PER_REGION) -> ScheduleResult:
    """Schedules each job as soon as possible, in a fixed region
    preference order, with no regard to carbon intensity -- the
    'business as usual' baseline Gridwise is measured against."""
    lookup, max_hour_by_region = _intensity_lookup(forecast)
    cluster = ClusterUsage(capacity_per_region)
    assignments = []
    unscheduled = []

    for job in sorted(jobs, key=lambda j: (j.deadline_hour, j.duration_hours)):
        placed = False
        for start in job.feasible_starts():
            for region_id in REGION_IDS:
                hours = range(start, start + job.duration_hours)
                if cluster.has_capacity(region_id, hours):
                    carbon = _candidate_carbon(lookup, max_hour_by_region, region_id, start, job.duration_hours, job.power_kw)
                    cluster.occupy(region_id, hours)
                    assignments.append(Assignment(job_id=job.job_id, region_id=region_id, start_hour=start,
                                                   end_hour=start + job.duration_hours, carbon_kg=round(carbon, 4)))
                    placed = True
                    break
            if placed:
                break
        if not placed:
            unscheduled.append(job.job_id)

    return ScheduleResult(assignments=assignments, unscheduled=unscheduled,
                           total_carbon_kg=round(sum(a.carbon_kg for a in assignments), 4))
