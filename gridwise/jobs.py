from dataclasses import dataclass


@dataclass
class Job:
    job_id: str
    name: str
    duration_hours: int    # whole-hour blocks, simplification -- see README
    power_kw: float
    deadline_hour: int      # must finish by this hour offset from now
    ready_hour: int = 0      # earliest hour it can start

    def feasible_starts(self):
        return range(self.ready_hour, self.deadline_hour - self.duration_hours + 1)
