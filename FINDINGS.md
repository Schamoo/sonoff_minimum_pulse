# Sonoff TRVZB findings

## Field observations

In this setup the controller often requests changes of 2–3 percentage
points. Filtering them out would discard routine adjustments. The
[integration](README.md#how-it-works) keeps the targets and adds a pulse.

| Configuration | Observed synchronization |
| --- | --- |
| Slam-close | Lost after 3–4 days |
| 5-point pulses without slam-close | Lost after 3–4 days |
| 10-point pulses with slam-close | Stable for about two weeks |
| 10-point pulses without slam-close (current defaults) | Test ongoing |

Restricting pulses to direction changes still led to loss of synchronization
after 3–4 days in the slam-close and 5-point trials. The two-week result
leaves the contribution of slam-close unresolved. The current integration
has no separate slam-close option.

## Recorded opening changes

The 7–11 December 2026 export covers 4.14 days. The analysis used
`number.thermostat_wohnzimmer_valve_opening_degree` for opening values,
even though the export also included `climate.schlafzimmer_vt`.

| Sequence type | Count | Total change (pp) | Mean per sequence (pp) |
| --- | ---: | ---: | ---: |
| Slam-close | 35 | 6,105 | 174.4 |
| 10-point pulse | 152 | 3,268 | 21.5 |

Pulses occurred 4.3 times as often and accounted for **46.5% less cumulative
opening change** in this export. The unit is percentage points (pp).
Home Assistant records requested or reported positions. These figures
cannot establish motor travel, battery consumption or wear.

- `history.csv` contained 497 numeric and 20 unknown or unavailable opening
  readings over 4.14 days. Consecutive numeric readings showed 43 transitions
  from 100% to 0%, 10 repeats, 54 nonzero changes below 5 points and none
  from 5 to under 10 points. No opening between 0% and 5% exclusive fell to 0%.
- An older `activity.csv` showed 266 pulses. Of these, 166 followed a
  direction change, 99 continued in the same direction and one lacked a
  previous direction.

## Recovery in engine tests

Returning to 20 / 80 during a 31 / 69 pulse restored both simulated values.
After a failed write, resending the same target triggered a new attempt.
The engine also responds to source recovery. It has no periodic retry.

## Background and next checks

[VTherm discussion #1704](https://github.com/jmcollin78/versatile_thermostat/discussions/1704)
explores calibration loss near closure and a full 0 → 100 → 0 cycle.
The cause in this setup remains unknown.
[Better Thermostat #3012](https://github.com/KartoffelToby/better_thermostat/issues/3012)
and [PR #3029](https://github.com/KartoffelToby/better_thermostat/pull/3029)
describe a different approach, a 10-point bump for closes ending at 5% or
less. This valve has yet to be tested with that approach.

For the ongoing trial, track whether the valve closes, stays closed,
reopens normally and loses synchronization again.
