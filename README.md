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

The goal is to keep the valve in sync, preserve fine control and minimize
unnecessary valve movements and total travel.

In a simulation using the same heating cycles, the 5% pulse with the Better
Thermostat (BT) close bump required more adjustments but less total travel
than Sonoff's standard on/off control.

| Room | Strategy | Opening changes/day | Travel/day (percentage points) |
| --- | --- | ---: | ---: |
| Living room | Sonoff on/off | 19.2 | 1,917 |
| Living room | 5% pulse + BT bump | 105.8 | 1,095 (−43%) |
| Bathroom | Sonoff on/off | 8.0 | 800 |
| Bathroom | 5% pulse + BT bump | 73.2 | 692 (−14%) |

One full open-and-close cycle adds 200 percentage points of commanded travel.

See [FINDINGS.md](FINDINGS.md) for observations, test results,
and comparisons with other approaches. I used AI to analyze real data
recorded by my Home Assistant installation and to write the report.
The report distinguishes recorded observations from simulations.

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
| Small increase | 27 / 73 → 33 / 67 → wait 5 s → 28 / 72 |
| Small decrease | 27 / 73 → 21 / 79 → wait 5 s → 26 / 74 |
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
| Change threshold and pulse size | 5 percentage points | 0–100 |
| Wait before returning to target | 5 s | 0–300 s |
| Quiet time after the last change | 2 s | 0–60 s |

The **BT bump** follows [Better Thermostat #3029](https://github.com/KartoffelToby/better_thermostat/pull/3029).
When decreasing from below 90% to 5% or less, the valve briefly opens
10 points above the previous opening, then moves to the requested target.
From 90% or more, it closes directly to the low target. Setting the threshold
to **0%** disables ordinary pulses. The BT bump and automatic correction
remain active.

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

## Credits and influences

- [jmcollin78 and the Versatile Thermostat contributors](https://github.com/jmcollin78/versatile_thermostat)
  provide the controller used in these trials. The
  [radiator flow discussion](https://github.com/jmcollin78/versatile_thermostat/discussions/1704)
  motivated preserving small valve adjustments.
- [caiusseverus, Sonoff TRV Slam-Close Helper](https://github.com/caiusseverus/sonoff_trv_slam_close)
  provided the original proxy design and full slam-close logic adapted
  in earlier versions.
- [KartoffelToby and the Better Thermostat contributors](https://github.com/KartoffelToby/better_thermostat)
  inspired the close bump and feedback checks. See
  [wtom's TRVZB workaround](https://github.com/KartoffelToby/better_thermostat/pull/1861)
  and [cl445's change to limit bumps to low targets](https://github.com/KartoffelToby/better_thermostat/pull/3029).
- [bontiv, VTherm Quirks](https://github.com/bontiv/vtherm_quirks)
  inspired the comparison of delayed closing reports and bounded
  corrections in [our findings](FINDINGS.md).

Use only one integration to write the physical valve numbers. Running a
second helper on the same pair can overwrite the requested position.
