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
| Small increase | 27 / 73 → 38 / 62 → wait 5 s → 28 / 72 |
| Small decrease | 27 / 73 → 16 / 84 → wait 5 s → 26 / 74 |
| Large change away from closed | 0 / 100 → 27 / 73 |
| BT bump before closing | 27 / 73 → 37 / 63 → wait 5 s → 0 / 100 |

When both changes are below the threshold, each changed value moves
past its target in the requested direction, limited to 0–100%.
A close bump takes priority over an ordinary movement pulse.
New targets cancel pending returns. Stored closes at startup and
source recovery go directly to the target.

## Options

| Option | Default | Range |
| --- | ---: | ---: |
| Change threshold and pulse size | 10 percentage points | 0–100 |
| Wait before returning to target | 5 s | 0–300 s |
| Quiet time after the last change | 2 s | 0–60 s |

The **BT bump** follows [Better Thermostat #3029](https://github.com/KartoffelToby/better_thermostat/pull/3029).
When decreasing from below 90% to 5% or less, the valve briefly opens
10 points above the previous opening, then moves to the requested target.
From 90% or more, it closes directly to the low target. A zero threshold
disables ordinary movement pulses and leaves the BT bump active.

**Upgrading:** All entries now use the BT bump automatically. Previous
slam-close and closing mode settings are ignored. Saved pulse thresholds
and delays are preserved. For the 10-point trial, set the threshold to
**10** and the delay to **5 seconds** in **Options**.

Targets survive restarts. Switching valves in an existing entry
also carries those targets to the new valve.

## Automatic correction

Five seconds after the final write, the integration checks both physical
number states in Home Assistant. If either differs from its target by more
than one percentage point, it writes both targets directly, without a pulse
or close bump. It checks again after five seconds, with at most two retries
per command. A new target cancels the pending check. If a number is
unavailable, reconciliation waits for source recovery.

Each attempt logs the valve name, expected pair and reported pair. A
persistent mismatch after the second retry logs an error. When testing
manually, use the proxy numbers. A change to a physical number during
the verification window can be overwritten.

The check uses cached Home Assistant states and sends no extra read
requests. Optimistic device updates can hide a missed command. A match
cannot confirm the mechanical valve position.

## Entities

| Entity | Purpose |
| --- | --- |
| Pulse opening degree | Controller opening target |
| Pulse closing degree | Controller closing target |
| Automatic correction attempts | Diagnostic count of direct retries, including failed attempts |

Pulse entities expose the requested targets without temporary pulse
positions. The TRV's existing number entities show reported positions.
The diagnostic counter survives restarts and resets when the entry
is switched to a different valve.

## Status

Hardware testing of 10-point pulses with the BT bump is pending.