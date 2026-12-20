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
| 10-point pulses without slam-close | Out-of-sync symptoms after about 2 days |
| 5-point pulses with full slam-close | One unclassified cooling event |
| 10-point pulses with BT close bump | Next trial, hardware results pending |

The 5-point trial in December originally disabled slam-close at the
same time as reducing the pulse size. The later trial restored full
slam-close and used 5-point pulses for small changes in both directions.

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
opening commands. The next trial uses the smaller bump.

## Children's room, 20 December 2026

With 5-point pulses and full slam-close, the room cooled from 20.0 °C
to 19.3 °C. The radiator reportedly warmed again after an Eco / Comfort
cycle at 15:51 CET. The same 30 → 24 → 29 opening sequence appeared
before and after the cycle. The TRV sensor rose from 22.5 °C at
15:52 to 23.0 °C at 16:11 while the reported opening held at 29%.
The room sensor had no further readings in the export. This incident
remains unclassified.

All 58 completed pairs in the 19–20 December export summed to 100%.
HA recorded closing updates 209–356 ms after opening updates. In 27
transitions the new opening and previous closing briefly summed to
less than 100%. The two values configure different operating states.
The timestamps cannot show how the firmware processed the writes or
establish that the intermediate values caused the cooling.

[Zigbee2MQTT optimistic updates](https://www.zigbee2mqtt.io/guide/configuration/devices-groups.html#optimistic)
can publish commanded values before device confirmation. For the next
incident, compare explicit read responses before and after the Eco cycle
with radiator and supply temperatures and the boiler or pump state.

## Motor voltage and commanded travel, 12–20 December 2026

The children's room export covers 12 December at 16:24 through
20 December at 16:28 CET. For each recognizable pulse, the first
motor voltage update after the intermediate opening was matched to
that movement. The direction is that of the initial move.

| Pulse | Direction | Samples | Median (mV) | Range (mV) |
| --- | --- | ---: | ---: | ---: |
| 5 points | Opening | 19 | 1,465 | 1,161–3,511 |
| 10 points | Opening | 12 | 1,192 | 1,134–1,315 |
| 5 points | Closing | 31 | 1,601 | 1,590–1,666 |
| 10 points | Closing | 30 | 1,623 | 1,589–1,657 |

Four of the 19 opening pulses of 5 points exceeded 2,000 mV. All four
started at 26% or 27%. The 10-point opening pulses showed less variation,
but the starting positions and calibration values differed between trials.
Closing steps changed from 289 to 277, 278, 273 and finally 271.
[Zigbee2MQTT](https://www.zigbee2mqtt.io/devices/TRVZB.html) reports
motor running voltage in mV. No validated stall threshold is available
for this measurement. The readings alone cannot establish motor load,
wear or synchronization loss.

### Replay of the same controller targets

We replayed the recorded VTherm opening requests with complementary
closing targets, a 2-second quiet time and a 5-second pulse delay.
Each uninterrupted segment starts at its first known target. No travel
is inferred across unavailable or unknown states. New requests can
cancel pending returns. The replay includes 48 close sequences.

| Minimum pulse | Closing strategy | Commanded travel (pp) | Opening changes |
| --- | --- | ---: | ---: |
| Off | Full slam-close | 9,819 | 247 |
| 5 points | Full slam-close | 10,799 | 345 |
| 10 points | Full slam-close | 11,779 | 345 |
| 10 points | BT bump, full slam-close every fifth close (simulation only) | 6,847 | 345 |
| **10 points** | **BT bump** | **5,701** | **345** |
| 5 points | BT bump | 4,721 | 345 |
| Off | BT bump | 3,741 | 247 |

At 10 points the BT bump reduced commanded travel by **51.6%** compared
with full slam-close. Compared with 5 points and full slam-close, the
reduction was **47.2%**. Each pair counts once, using the absolute change
in opening. All three 10-point strategies requested the same number of moves.
For example, closing from 27% costs 47 points via 37% and 173 via 100%.

These are estimates for fixed controller requests. The replay cannot
predict how a different valve response would change later requests,
actual motor starts, battery consumption or service life.

## Current status

The next hardware trial uses **10-point minimum pulses and a BT bump**
with a 5-second delay. A decrease from below 90% to 5% or less first
adds 10 points to the previous opening. There is no scheduled full
slam-close. Keep the existing calibration and record any changes.

Observe for at least two weeks unless symptoms recur. Compare reported
temperatures and motor voltage at similar openings, and check closing
and reopening. The key question is whether the smaller close bump
maintains synchronization as reliably as the previous full slam-close.


### Distinguishing write errors from mechanical drift

On 14 December at 17:15 CET, VTherm requested 28% in the children's
room. HA briefly recorded 28 / 72 and then 0 / 72 until 17:49.
A delayed report or another writer could also explain the sequence.

During the next trial, correlate the automatic correction counter and
log entries with heating symptoms. Each retry adds direct writes that
the travel simulation above excludes. A zero count only means no
corrections were attempted. The five-second checks cannot detect every
late update or verify the mechanical position.
