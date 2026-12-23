# Solar Billing Plan Export Rates for Home Assistant

Solar Billing Plan Export Rates is a custom Home Assistant integration for
exposing PG&E Solar Billing Plan export credit rates as sensors.

The integration vendors compact hourly export-rate data generated from PG&E's
published Solar Billing Plan export-rate CSV files. It can calculate PG&E
bundled values or Marin Clean Energy values with MCE's Solar Bonus and optional
eligible export bonus credits.

## Installation

Requires Home Assistant 2026.12.0 or later.

### HACS

1. Add this repository to HACS as a custom repository.
2. Select `Integration` as the repository type.
3. Install `Solar Billing Plan Export Rates`.
4. Restart Home Assistant.
5. Add the integration from **Settings > Devices & services**.

### Manual

Copy `custom_components/solar_billing_plan_export_rates` into your Home
Assistant `custom_components` directory and restart Home Assistant.

## Configuration

The default setup uses `NBT26` and `PG&E Bundled`. You can also select Marin
Clean Energy as your generation provider.

- For a nine-year lock-in, select the year of your completed interconnection
  application (`NBT23` through `NBT27`). The lock-in starts when you receive
  permission to operate. The integration reports `configured_vintage` and
  does not track your individual expiration date.
- Select `NBT00` for floating rates, including after your lock-in expires.
  Under [PG&E's tariff, sheet 10](https://www.pge.com/tariffs/assets/pdf/tariffbook/ELEC_SCHEDS_NBT.pdf#page=10),
  applications after December 31, 2027 use floating rates. The `NBT28` CSV
  therefore has no separate lock-in option.

For `NBT00`, the sensor's `rate_status` is `actual` for 2025 through 2027
and `illustrative` from January 1, 2028, Pacific time. PG&E's archive README
still lists only 2025 and 2026. The tariff uses the same avoided costs for
2027 floating rates and 2027 applications, and both CSVs match
[PG&E's 2027 price sheet](https://www.pge.com/assets/pge/docs/vanities/PGE-EEC-Price-Sheets.zip)
for every hour of 2027.

For eligible residential customers on `NBT27`, [MCE's Energy Export Bonus](https://mcecleanenergy.org/solar-billing-plan/)
is $0.004/kWh for standard service or $0.018/kWh for low-income customers.

The integration exposes component sensors and an all-in export-rate sensor.
Annual cash-out, net surplus compensation settlement, and storage credits are
outside this integration's scope.

## Development

This repository follows the HACS custom integration layout:

```text
custom_components/solar_billing_plan_export_rates/
  __init__.py
  config_flow.py
  const.py
  manifest.json
  sensor.py
```

Extract [PG&E's November 2026 export rates](https://www.pge.com/assets/pge/docs/vanities/PGE-Solar-Billing-Plan-Export-Rates.zip)
and run the generator on the directory containing the CSV files.

```bash
python scripts/generate_rates.py /path/to/PGE-Solar-Billing-Plan-Export-Rates
```

The floating CSV starts at 08:00 UTC on January 1, 2027. The generator
recovers the preceding 17,520 hours from `NBT25` and checks them against
the SHA-256 digest of the 2025–26 `NBT00` values in the July 2026 bundle.
This lets you rebuild the table without an earlier copy of the ZIP.

Update `pytest-homeassistant` to upgrade the test environment. The plugin
pins compatible versions of Home Assistant and pytest in `uv.lock` and
enables custom integrations automatically.

Run validation:

```bash
uv sync --group lint --group test --no-install-project
uv run --no-sync pytest tests
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync pylint custom_components tests
uv run --no-sync mypy
```
