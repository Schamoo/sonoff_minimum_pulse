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
| Small increase | 25 / 75 → 32 / 68 → wait 5 s → 27 / 73 |
| Small decrease | 25 / 75 → 19 / 81 → wait 5 s → 24 / 76 |
| Change of at least 5 points, except full closure | 25 / 75 → 30 / 70 |
| Full slam-close | 24 / 76 → 100 / 0 → wait 5 s → 0 / 100 |

When both changes are below the threshold, each changed value moves
past its target in the requested direction, limited to 0–100%.

Full slam-close takes priority for a new target of 0 / 100 from a
partially open valve. A newer target cancels the pending close.
Restoring a closed target at startup or after source recovery skips
the full opening.

## Options

| Option | Default | Range |
| --- | ---: | ---: |
| Change threshold and pulse size | 5 percentage points | 0–100 |
| Full slam-close | On | On / Off |
| Wait before returning to target | 5 s | 0–300 s |
| Quiet time after the last change | 2 s | 0–60 s |

**Upgrading for the 5-point trial:** Open **Options**, set the threshold
to **5**, enable **Full slam-close** and check the delay is **5 seconds**.
Saved settings take precedence over defaults. Entries without a saved
slam-close setting now use full slam-close by default.

With full slam-close off, closing from below the threshold still uses
a small opening pulse equal to the threshold. Set the threshold to zero
and disable full slam-close to send all targets directly.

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

Hardware testing of 5-point pulses with full slam-close is pending.