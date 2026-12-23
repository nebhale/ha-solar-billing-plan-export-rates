#!/usr/bin/env python3
"""Generate compact Solar Billing Plan export-rate data from PG&E CSV files."""

import argparse
from collections import defaultdict
import csv
from datetime import UTC, datetime, timedelta
from decimal import Decimal
import gzip
import hashlib
import json
from pathlib import Path
from typing import Any

SCALE = 100000
DATA_VERSION = "PGE-SBP-Export-Rates-2026-11"
FLOATING_START = datetime(2025, 1, 1, 8, tzinfo=UTC)
FLOATING_UPDATE = datetime(2027, 1, 1, 8, tzinfo=UTC)
# SHA-256 of the 2025-26 NBT00 hourly pairs in PGE-SBP-Export-Rates-2026-07.
FLOATING_HISTORY_SHA256 = (
    "88958a000448ed36b36422f606c69f476f19204d65b6d6961877c711670f90e6"
)
CSV_FILES = {
    "NBT23": "PG&E NBT EEC Values 2023 Vintage.csv",
    "NBT24": "PG&E NBT EEC Values 2024 Vintage.csv",
    "NBT25": "PG&E NBT EEC Values 2025 Vintage.csv",
    "NBT26": "PG&E NBT EEC Values 2026 Vintage.csv",
    "NBT27": "PG&E NBT EEC Values 2027 Vintage.csv",
    "NBT00": "PG&E NBT EEC Values Floating Vintage.csv",
}


def parse_datetime(date_value: str, time_value: str) -> datetime:
    """Parse a PG&E UTC date/time pair."""
    return datetime.strptime(f"{date_value} {time_value}", "%m/%d/%Y %H:%M:%S").replace(
        tzinfo=UTC
    )


def component_from_rin(rin: str) -> int:
    """Return the component index for a PG&E RIN."""
    if "USCA-PGXX" in rin:
        return 0
    if "USCA-XXPG" in rin:
        return 1
    raise ValueError(f"Unknown rate component in RIN {rin}")


def scaled_value(value: str) -> int:
    """Return a scaled integer rate value."""
    decimal_value = Decimal(value)
    if not decimal_value.is_finite():
        raise ValueError(f"Non-finite rate: {value}")
    if int(decimal_value.as_tuple().exponent) < -5:
        raise ValueError(f"Value has more than five decimal places: {value}")
    return int(decimal_value * SCALE)


def read_vintage(path: Path, expected_vintage: str) -> dict[str, Any]:
    """Read and validate one vintage CSV."""
    by_start: dict[datetime, list[int | None]] = defaultdict(lambda: [None, None])

    with path.open(newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            if row["RateName"] != expected_vintage:
                raise ValueError(
                    f"Expected {expected_vintage}, got {row['RateName']} in {path}"
                )
            start = parse_datetime(row["DateStart"], row["TimeStart"])
            end = parse_datetime(row["DateEnd"], row["TimeEnd"])
            if end - start != timedelta(minutes=59, seconds=59):
                raise ValueError(f"Unexpected interval {start} - {end} in {path}")
            by_start[start][component_from_rin(row["RIN"])] = scaled_value(row["Value"])

    ordered_starts = sorted(by_start)
    if not ordered_starts:
        raise ValueError(f"No rows found in {path}")

    hourly: list[list[int]] = []
    expected_start = ordered_starts[0]
    for start in ordered_starts:
        if start != expected_start:
            raise ValueError(f"Gap in {path}: expected {expected_start}, got {start}")
        delivery, generation = by_start[start]
        if delivery is None or generation is None:
            raise ValueError(f"Missing component for {start} in {path}")
        hourly.append([delivery, generation])
        expected_start += timedelta(hours=1)

    return {
        "start_utc": ordered_starts[0].isoformat(),
        "end_utc": (ordered_starts[-1] + timedelta(minutes=59, seconds=59)).isoformat(),
        "hourly": hourly,
    }


def merge_floating_history(
    nbt25: dict[str, Any], floating: dict[str, Any]
) -> dict[str, Any]:
    """Restore the 2025-26 hours omitted from PG&E's new floating CSV."""
    if datetime.fromisoformat(nbt25["start_utc"]) != FLOATING_START:
        raise ValueError("Expected NBT25 to start at midnight PST on January 1, 2025")
    if datetime.fromisoformat(floating["start_utc"]) != FLOATING_UPDATE:
        raise ValueError("Expected NBT00 to start at midnight PST on January 1, 2027")

    # NBT25 contains an exact copy of the previous NBT00 history. Verify it
    # before reuse so a revised CSV cannot silently change historical rates.
    hours = (FLOATING_UPDATE - FLOATING_START) // timedelta(hours=1)
    history = nbt25["hourly"][:hours]
    raw = json.dumps(history, separators=(",", ":")).encode()
    if hashlib.sha256(raw).hexdigest() != FLOATING_HISTORY_SHA256:
        raise ValueError("NBT25 no longer matches the archived NBT00 rates for 2025-26")

    return {
        "start_utc": FLOATING_START.isoformat(),
        "end_utc": floating["end_utc"],
        "hourly": history + floating["hourly"],
    }


def build_data(source: Path) -> dict[str, Any]:
    """Build compact rate data."""
    vintages = {
        vintage: read_vintage(source / filename, vintage)
        for vintage, filename in CSV_FILES.items()
    }
    vintages["NBT00"] = merge_floating_history(vintages["NBT25"], vintages["NBT00"])
    return {
        "data_version": DATA_VERSION,
        "scale": SCALE,
        "vintages": vintages,
    }


def write_data(data: dict[str, Any], destination: Path) -> None:
    """Write deterministic gzipped JSON."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data, separators=(",", ":"), sort_keys=True).encode()
    with (
        destination.open("wb") as output,
        gzip.GzipFile(
            filename="", mode="wb", fileobj=output, compresslevel=9, mtime=0
        ) as gzip_file,
    ):
        gzip_file.write(raw)


def main() -> None:
    """Run the data generator."""
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument(
        "--destination",
        type=Path,
        default=Path(
            "custom_components/solar_billing_plan_export_rates/data/rates.json.gz"
        ),
    )
    args = parser.parse_args()

    write_data(build_data(args.source), args.destination)

    with gzip.open(args.destination, "rb") as file:
        size = len(file.read())
    compressed_size = args.destination.stat().st_size
    print(
        f"Wrote {args.destination} ({compressed_size} compressed bytes, "
        f"{size} uncompressed bytes)"
    )


if __name__ == "__main__":
    main()
