from gridwise.carbon_api import REGION_IDS, REGIONS, get_forecast, simulate_forecast


def test_simulate_forecast_is_deterministic_for_same_seed():
    a = simulate_forecast(hours=12, seed=5)
    b = simulate_forecast(hours=12, seed=5)
    assert [f.intensity_g_per_kwh for f in a] == [f.intensity_g_per_kwh for f in b]


def test_simulate_forecast_covers_all_regions_and_hours():
    forecast = simulate_forecast(hours=10, seed=1)
    assert len(forecast) == len(REGIONS) * 10
    region_ids_seen = {f.region_id for f in forecast}
    assert region_ids_seen == set(REGION_IDS)


def test_simulate_forecast_values_are_non_negative():
    forecast = simulate_forecast(hours=24, seed=2)
    assert all(f.intensity_g_per_kwh >= 0 for f in forecast)


def test_simulate_forecast_regions_have_different_profiles():
    forecast = simulate_forecast(hours=24, seed=0)
    by_region = {}
    for f in forecast:
        by_region.setdefault(f.region_id, []).append(f.intensity_g_per_kwh)
    means = {rid: sum(vals) / len(vals) for rid, vals in by_region.items()}
    assert max(means.values()) - min(means.values()) > 50  # genuinely different profiles, not flat


def test_get_forecast_simulated_source():
    forecast, source = get_forecast(hours=6, source="simulated", seed=3)
    assert source == "simulated"
    assert len(forecast) == len(REGIONS) * 6


def test_get_forecast_falls_back_when_live_unavailable(monkeypatch):
    import gridwise.carbon_api as mod

    def boom(*args, **kwargs):
        raise mod.CarbonDataUnavailable("no network")

    monkeypatch.setattr(mod, "fetch_live_forecast", boom)
    forecast, source = get_forecast(hours=6, source="live", seed=0)
    assert "simulated" in source
    assert len(forecast) > 0
