"""A simulated cluster: each region has a fixed number of concurrent job
slots per hour (uniform across regions, a deliberate simplification -- see
README). A ClusterUsage tracks how many slots are occupied at each
(region, hour) as jobs get assigned.
"""
from collections import defaultdict

DEFAULT_CAPACITY_PER_REGION = 3


class ClusterUsage:
    def __init__(self, capacity_per_region: int = DEFAULT_CAPACITY_PER_REGION):
        self.capacity = capacity_per_region
        self._usage = defaultdict(int)

    def has_capacity(self, region_id: int, hours: range) -> bool:
        return all(self._usage[(region_id, h)] < self.capacity for h in hours)

    def occupy(self, region_id: int, hours: range):
        for h in hours:
            self._usage[(region_id, h)] += 1

    def usage_at(self, region_id: int, hour: int) -> int:
        return self._usage[(region_id, hour)]
