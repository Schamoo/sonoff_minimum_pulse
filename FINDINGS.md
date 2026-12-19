# Sonoff TRVZB Findings

## Setup and observations

- Sonoff TRVZB, firmware 1.4.9
- Versatile Thermostat (VTherm)
- SmartPI with Valve Curve Linearization
- Cast-iron radiators

The valve repeatedly lost synchronization during proportional control.
The same reported opening sometimes produced noticeably different
heating output.

Synchronization issues were also observed following automatic
recalibration, although the timing alone does not establish a cause.

Opening and closing values were sent as a pair. At times, the valve
appeared to respond only to opening commands, and at other times
only to closing commands.

Home Assistant records requested or reported positions, not actual
mechanical valve positions.

## Minimum movement hypothesis

When maintaining room temperature, SmartPI typically requests
adjustments of just **1–3 percentage points**. Even a change from
24% to 27% can noticeably affect heating output in my setup.

Repeated small movement commands may contribute to synchronization
loss. Adding a larger intermediate movement could help the valve
follow these adjustments without suppressing the controller's
requested targets.

The underlying mechanism remains unconfirmed.

## Test results

| Configuration | Observed result |
| --- | --- |
| Only Slam-close | Out-of-sync after 3–4 days |
| 10-point pulses with slam-close | No out-of-sync during the two-week test |
| 5-point pulses without slam-close | Out-of-sync after 3–4 days |
| 10-point pulses without slam-close | Out-of-sync symptoms reported again on 19 December |
| 5-point pulses with full slam-close | Next trial, hardware result pending |

The 5-point trial in December originally disabled slam-close at the
same time as reducing the pulse size. The next trial keeps full
slam-close and uses 5-point pulses for small changes in both directions.

### Living room history, 16–19 December 2026

The opening history contains 11 sequences through 100% to 0% on
16 December. From 17 December to the end of the export on 19 December,
all 18 recorded closes went directly to 0% from 24% (14 times),
25% (twice) or 27% (twice). None qualified for the previous small
closing pulse, which required a starting opening below 10%.

On 19 December, with a constant 18 °C setpoint, the valve reported
24% at 07:50 and 0% at 07:59 (CET). Room temperature rose from
18.1 °C to 18.3 °C during that interval and reached 18.9 °C at 08:14.
After the next heating cycle it reached 20.6 °C at 10:13 against a
20 °C setpoint. These overshoots match the reported symptoms.
Radiator heat retention and unknown water temperatures limit what
can be inferred about mechanical synchronization from room temperature.

## Recorded valve travel comparison

A Home Assistant CSV covering 7–11 December 2026 (4.14 days)
was analyzed using the living room valve opening entity:

`number.thermostat_wohnzimmer_valve_opening_degree`

Accumulated position change was calculated by summing absolute
differences between consecutive recorded positions.

| Metric | Slam-close | 10-point pulses |
| --- | ---: | ---: |
| Identified sequences | 35 | 152 |
| Sequences per day | 8.5 | 36.7 |
| Total position changes | 6,105 pp | 3,268 pp |
| Average per sequence | 174.4 pp | 21.5 pp |
| Position changes per day | 1,476 pp | 790 pp |

Example sequences:

```text
Slam-close:      26 -> 100 -> 0   = 174 pp
10-point pulse:  26 ->  37 -> 27  =  21 pp
```

Key findings:

- Pulses occurred **4.3 times as frequently** as slam-closes.
- Pulses accounted for **46.5% less recorded position change**.
- One slam-close accounted for approximately as much recorded
  position change as **eight pulses**.

The classification is heuristic and excludes subsequent reopening
from the slam-close category.

Both movement patterns occurred within the same recording.
This is not a controlled comparison of separate configurations.

Recorded position changes are a proxy for commanded valve travel,
not a measurement of actual motor movement, battery consumption,
or mechanical wear.

## Does direction matter?

An earlier `activity.csv` contained 266 recognizable pulse sequences:

| Movement direction | Count | Share |
| --- | ---: | ---: |
| Direction changed | 166 | 62.4% |
| Same direction | 99 | 37.2% |
| Unknown | 1 | 0.4% |

Restricting pulses to direction changes could have eliminated
approximately 37% of these sequences.

However, direction-dependent mitigation did not prevent
synchronization loss. Out-of-sync still occurred after 3–4 days
in both the slam-close and 5-point trials.

The current implementation therefore does not restrict pulses
to direction changes.

## Related approaches

- [Sonoff slam-close](https://github.com/caiusseverus/sonoff_trv_slam_close):
  Opens the valve wider before closing from a small opening.
  The tested version opened to 100% first.

- [VTherm discussion #1704](https://github.com/jmcollin78/versatile_thermostat/discussions/1704):
  Discusses nonlinear valve behavior, possible calibration loss,
  and experimental full-range movement sequences.

- [Better Thermostat #3012](https://github.com/KartoffelToby/better_thermostat/issues/3012):
  Reports additional movement from applying a bump on every decrease.

- [Better Thermostat PR #3029](https://github.com/KartoffelToby/better_thermostat/pull/3029):
  Limits the 10-point bump to closes ending at 5% or less,
  starting below 90%. Tested with unit tests, not hardware.
  This approach has not been tested on my valve.

Unlike targeted close bumps, the
[current integration](README.md#how-it-works) addresses small
adjustments in both directions throughout the valve's operating range.

For a close from 24%, the Better Thermostat sequence would be
`24 → 34 → 0` (44 points of commanded travel) compared with
`24 → 100 → 0` (176 points) for full slam-close. Both use two
opening commands. The smaller bump remains a possible follow-up test.

## Current status

The next trial uses **5-point pulses with full slam-close**.
The aim is to observe at least two weeks of operation, matching the
earlier 10-point trial, unless symptoms return sooner. Track closing
and reopening, heating output at comparable openings, and any
recalibrations. The minimum effective pulse size and the cause of
synchronization loss remain unknown.
