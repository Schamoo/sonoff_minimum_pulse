# Sonoff Minimum Pulse

An experimental Home Assistant integration that adds a brief movement pulse
to small valve adjustments on the Sonoff TRVZB.

## Why I built this

My Sonoff TRVZB repeatedly lost synchronization under proportional
valve control with [Versatile Thermostat](https://github.com/jmcollin78/versatile_thermostat),
using SmartPI with Valve Curve Linearization.

In my setup with cast-iron radiators, even a 3-point regulation
threshold can lead to temperature overshoot by suppressing small
but meaningful valve adjustments.

Instead of filtering out these adjustments, this integration adds
a temporary movement pulse while preserving the requested target.

The goal is to improve valve synchronization without sacrificing
fine proportional control.

See [FINDINGS.md](FINDINGS.md) for observations, test results,
and comparisons with other approaches.

## Setup

1. In HACS, add `https://github.com/Schamoo/sonoff_minimum_pulse` under
   **Custom repositories** as an **Integration** and install
   **Sonoff Minimum Pulse**.

   For manual installation, extract the
   [ZIP](https://github.com/Schamoo/sonoff_minimum_pulse/archive/refs/heads/main.zip)
   and copy `custom_components/sonoff_minimum_pulse` into
   `config/custom_components/`.

2. Restart Home Assistant. Under **Settings → Devices & services**, add
   **Sonoff Minimum Pulse** and select the TRV.

3. Set the controller's valve targets to **Pulse opening degree** and
   **Pulse closing degree**.

If the valve is missing, check that it has exactly one enabled number
for each role (`valve_opening_degree` and `valve_closing_degree`), both
covering 0–100%, and that another entry hasn't claimed the pair.

## How it works

The integration waits for updates to settle, then compares both targets
with the last applied pair. Examples show opening / closing in percent.

| Request | Command sequence with default settings |
| --- | --- |
| Small increase | 25 / 75 → 37 / 63 → wait 5 s → 27 / 73 |
| Change of at least 10 points on either side | 25 / 75 → 35 / 65 |
| Minimum pulse before closing | 4 / 96 → 14 / 86 → wait 5 s → 0 / 100 |

For small changes, each changed value moves past its target in the
requested direction, limited to 0–100%. When closing to 0% from a
positive opening below the threshold, the pulse briefly increases
the opening before closing the valve.

## Options

| Option | Default | Range |
| --- | ---: | ---: |
| Change threshold and pulse size | 10 percentage points | 0–100 |
| Wait before returning to target | 5 s | 0–300 s |
| Quiet time after the last change | 2 s | 0–60 s |

A threshold of zero disables pulses. Existing entries keep their
configured threshold when upgrading. Check **Options** if you
previously used 5 points.

Targets survive restarts. Switching valves in an existing entry
also carries those targets to the new valve.

## Entities

| Entity | Purpose |
| --- | --- |
| Pulse opening degree | Controller opening target |
| Pulse closing degree | Controller closing target |
| Physical opening degree | TRV monitoring and manual control |
| Physical closing degree | TRV monitoring and manual control |

Pulse entities expose the requested targets without temporary pulse
positions. Physical entities mirror the TRV's number entities,
including intermediate pulse values, and allow direct manual control.

These values do not independently measure mechanical valve movement.

## Status

Long-term testing without slam-close is ongoing.