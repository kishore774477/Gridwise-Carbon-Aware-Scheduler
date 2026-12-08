from gridwise.cluster import ClusterUsage
from gridwise.jobs import Job


def test_feasible_starts_respects_duration_and_deadline():
    job = Job("j1", "Job 1", duration_hours=2, power_kw=10, deadline_hour=5, ready_hour=0)
    assert list(job.feasible_starts()) == [0, 1, 2, 3]


def test_feasible_starts_respects_ready_hour():
    job = Job("j1", "Job 1", duration_hours=1, power_kw=10, deadline_hour=5, ready_hour=2)
    assert list(job.feasible_starts()) == [2, 3, 4]


def test_feasible_starts_empty_when_infeasible():
    job = Job("j1", "Job 1", duration_hours=3, power_kw=10, deadline_hour=2, ready_hour=0)
    assert list(job.feasible_starts()) == []


def test_cluster_has_capacity_initially():
    cluster = ClusterUsage(capacity_per_region=2)
    assert cluster.has_capacity(1, range(0, 3)) is True


def test_cluster_occupy_reduces_capacity():
    cluster = ClusterUsage(capacity_per_region=1)
    cluster.occupy(1, range(0, 2))
    assert cluster.has_capacity(1, range(0, 2)) is False
    assert cluster.has_capacity(1, range(2, 4)) is True


def test_cluster_capacity_is_per_region():
    cluster = ClusterUsage(capacity_per_region=1)
    cluster.occupy(1, range(0, 1))
    assert cluster.has_capacity(2, range(0, 1)) is True
