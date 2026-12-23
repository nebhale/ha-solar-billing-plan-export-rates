"""Tests for generating the bundled hourly rates."""

import pytest

from custom_components.solar_billing_plan_export_rates.rates import load_rate_data
from scripts.generate_rates import merge_floating_history, scaled_value


def test_invalid_rate() -> None:
    """Reject rates that cannot be stored as a five-place decimal."""
    with pytest.raises(ValueError, match="Non-finite"):
        scaled_value("NaN")
    with pytest.raises(ValueError, match="more than five"):
        scaled_value("0.000001")


def test_merge_floating_history() -> None:
    """Keep every historical hour and replace the old forecast at midnight PST."""
    vintages = load_rate_data().vintages
    floating = {
        "start_utc": "2027-01-01T08:00:00+00:00",
        "end_utc": "2027-01-01T08:59:59+00:00",
        "hourly": [[11157, 7603]],
    }
    merged = merge_floating_history(vintages["NBT25"], floating)
    assert merged["start_utc"] == "2025-01-01T08:00:00+00:00"
    assert merged["end_utc"] == floating["end_utc"]
    assert merged["hourly"] == vintages["NBT00"]["hourly"][:17521]


def test_reject_changed_history() -> None:
    """Refuse a changed historical source or a gap before the new rates."""
    nbt25 = {"start_utc": "2025-01-01T08:00:00+00:00", "hourly": [[0, 0]] * 17520}
    with pytest.raises(ValueError, match="no longer matches"):
        merge_floating_history(nbt25, {"start_utc": "2027-01-01T08:00:00+00:00"})
    with pytest.raises(ValueError, match="Expected NBT00"):
        merge_floating_history(nbt25, {"start_utc": "2027-01-01T09:00:00+00:00"})
