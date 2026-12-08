"""Carbon intensity forecast data: a real, keyless call to the UK National
Energy System Operator's Carbon Intensity API (confirmed live against
api.carbonintensity.org.uk), with a deterministic offline simulator as a
fallback, so the demo and tests never depend on network access.

The real API returns 18 "regions": 14 real GB distribution-network
regions plus 4 aggregates (England, Scotland, Wales, GB national). Only
the 14 real regions make sense as schedulable datacenter locations; this
project uses 5 of them for a focused dashboard -- see README.
"""
import json
import random
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

API_BASE = "https://api.carbonintensity.org.uk"

# A representative, deliberately contrasting subset of the 14 real DNO
# regions (ids 1-14 in the API), spanning very-low to very-high carbon
# intensity profiles.
REGIONS = [
    (1, "North Scotland"),
    (5, "Yorkshire"),
    (7, "South Wales"),
    (11, "South West England"),
    (13, "London"),
]
REGION_IDS = [r[0] for r in REGIONS]
REGION_NAMES = dict(REGIONS)


@dataclass
class HourlyForecast:
    region_id: int
    region_name: str
    hour_offset: int  # hours from "now"
    intensity_g_per_kwh: float


class CarbonDataUnavailable(Exception):
    pass


def fetch_live_forecast(hours: int = 48, timeout: float = 6.0) -> list:
    """A real call to api.carbonintensity.org.uk. Raises
    CarbonDataUnavailable (never a raw network exception) on failure."""
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    from_str = now.strftime("%Y-%m-%dT%H:%MZ")
    window = "fw48h" if hours > 24 else "fw24h"
    url = f"{API_BASE}/regional/intensity/{from_str}/{window}"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read())
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise CarbonDataUnavailable(f"Carbon Intensity API request failed: {e}") from e

    periods = body.get("data", [])
    # Group the half-hourly periods into hourly buckets (average the two
    # half-hour forecasts) and clip to the requested horizon.
    by_region_hour = {}
    for period in periods:
        period_start = datetime.fromisoformat(period["from"].replace("Z", "+00:00"))
        hour_offset = int((period_start - now).total_seconds() // 3600)
        if hour_offset < 0 or hour_offset >= hours:
            continue
        for region in period["regions"]:
            rid = region["regionid"]
            if rid not in REGION_IDS:
                continue
            key = (rid, hour_offset)
            by_region_hour.setdefault(key, []).append(region["intensity"]["forecast"])

    out = []
    for (rid, hour_offset), values in by_region_hour.items():
        out.append(HourlyForecast(
            region_id=rid, region_name=REGION_NAMES[rid], hour_offset=hour_offset,
            intensity_g_per_kwh=sum(values) / len(values),
        ))
    if not out:
        raise CarbonDataUnavailable("Carbon Intensity API returned no usable regional data.")
    return sorted(out, key=lambda f: (f.region_id, f.hour_offset))


# Illustrative per-region diurnal profiles for the offline simulator:
# (baseline gCO2/kWh, daytime-solar dip, evening-peak bump), tuned to
# roughly echo each real region's typical generation mix (North Scotland
# wind-heavy and very low, South Wales gas-heavy and much higher) -- not
# fitted to real historical data, see README.
_SIM_PROFILE = {
    1: (20, 5, 10),
    5: (90, 20, 40),
    7: (260, 30, 70),
    11: (230, 40, 60),
    13: (160, 25, 50),
}


def simulate_forecast(hours: int = 48, seed: int = 0) -> list:
    rng = random.Random(seed)
    out = []
    for rid, name in REGIONS:
        base, solar_dip, evening_bump = _SIM_PROFILE[rid]
        for h in range(hours):
            hour_of_day = h % 24
            solar = solar_dip if 9 <= hour_of_day <= 16 else 0
            evening = evening_bump if 17 <= hour_of_day <= 20 else 0
            noise = rng.uniform(-8, 8)
            value = max(0.0, base - solar + evening + noise)
            out.append(HourlyForecast(region_id=rid, region_name=name, hour_offset=h, intensity_g_per_kwh=round(value, 1)))
    return out


def get_forecast(hours: int = 48, source: str = "simulated", seed: int = 0) -> tuple:
    """Returns (forecast_list, actual_source_used)."""
    if source == "live":
        try:
            return fetch_live_forecast(hours=hours), "live"
        except CarbonDataUnavailable:
            return simulate_forecast(hours=hours, seed=seed), "simulated (live fetch failed)"
    return simulate_forecast(hours=hours, seed=seed), "simulated"
