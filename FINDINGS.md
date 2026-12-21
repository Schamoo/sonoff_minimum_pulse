# Sonoff TRVZB findings

**Next trial** — Test a **5% minimum pulse** with the Better Thermostat (BT)
close bump and automatic correction for 14 days. Keep the VTherm threshold at 0%.

**Setup** — TRVZB firmware 1.4.9, Zigbee2MQTT, VTherm SmartPI with Valve Curve
Linearization, cast-iron radiators. Times are CET. Changes in opening are in
percentage points (pp). Home Assistant (HA) records settings, not physical travel.

## Field results

| Configuration | Observed result |
| --- | --- |
| Direct control without a helper | Symptoms reported before trials, cause unknown |
| Only Slam-close | Symptoms after 3–4 days, write failure not excluded |
| 10-point pulses with slam-close | No reported loss of sync during the two-week test |
| 5-point pulses without slam-close | Symptoms reported after 3–4 days. Weak heating on 14 Dec, no confirmed failure to close. |
| 10-point pulses without slam-close | Out-of-sync symptoms after about 2 days |
| 5-point pulses with full slam-close | Suspected sticking during opening in the children's room on 20 Dec |
| 0% minimum pulse, BT bump and automatic correction | Weak heating on 21 Dec. Warming began before recalibration. Position loss unconfirmed. |
| **5-point pulses with BT bump and automatic correction** | **Next trial**, no hardware result yet |
| 10-point pulses with BT bump and automatic correction | Follow-up if symptoms recur |

These were sequential trials. The first 5 pp trial changed both pulse size
and closing strategy. The two-week result cannot isolate either effect.

### Early field observations

- **Paired writes.** Both values were sent. Movement sometimes appeared to
  follow only the opening update and sometimes only the closing update.
  HA could not identify which write triggered the motor. [Zigbee2MQTT][z2m]
  describes separate limits for the open and closed states. Whether the
  internal heating state explained the apparent change remains unknown.
- **Heating response.** SmartPI often requested 1–3 pp adjustments near
  setpoint. A change from 24% to 27% could noticeably affect heating.
  The same reported opening also produced different heating at different times.
- **Recalibration.** The [early field notes][early-notes] report symptoms
  after apparent automatic recalibration. The timing and cause of the
  recalibration were not independently verified.

## Valve control strategies

| Strategy | Rule | 27 → 26% | 27 → 0% | 8 → 0% |
| --- | --- | --- | --- | --- |
| Direct | Send target | 26 | 0 | 0 |
| [VTherm filter][filter] | Hold small changes at [3 pp][guide] | Hold 27 | 0 | 0 |
| [Full slam][slam] | Open fully before closing | 26 | 100 → 0 | 100 → 0 |
| [Quirks default][quirks] | From 1–9%, open to 10% before closing | 26 | 0 | 10 → 0 |
| [0% + BT bump][bump] | On decreases from <90% to ≤5%, open 10 pp further | 26 | 37 → 0 | 18 → 0 |
| **[5% + BT bump][engine]** | Also overshoot small changes by 5 pp | **21 → 26** | **37 → 0** | **18 → 0** |
| [10% + BT bump][engine] | Also overshoot small changes by 10 pp | 16 → 26 | 37 → 0 | 18 → 0 |

Each column lists successive commands from a settled opening. At 0%,
26 → 27 goes directly to 27 and 27 → 5 goes via 37. The 10% setting
sends 26 → 37 → 27. VTherm's upstream threshold is independent.

## Recorded events · November–December 2026

### Bathroom

On 14 Nov at 09:35:58, HA recorded a direct close from 16/84 to 0/100.
By 10:48, the room had warmed from 21.7 to 24.8 °C and the TRV sensor
from 22.7 to 28.0 °C while HA still showed 0/100. Both readings had
already fallen when closing steps changed from 271 to 268 at 12:31:57.
The first proxy reading appeared at 12:46 and the first recorded full
slam at 01:47 on 15 Nov. This incident predates both.

On 19–25 Nov, the bathroom cooled by 1.3–2.1 °C in the 90 minutes after
the morning setback to 18 °C. On 26 Nov it warmed by 0.4 °C instead,
despite a completed full slam at 07:26.

From 19 Nov to 26 Nov 09:17, HA showed 0/100 at 15 s after all 24 bathroom
and 57 living-room close requests. The bathroom proxy also matched in all
24 cases. No persistent 100/0 command was visible in these records.

### Living room

#### November warm-up at a 20 °C target

Temperatures at the first reported opening after the afternoon setpoint
change and 30 minutes later. Time to target starts at the setpoint change.

| Date | Initial opening | Room (°C) | TRV sensor (°C) | Time to 20 °C |
| --- | ---: | ---: | ---: | --- |
| 12 Nov | 24% | 19.8 → 20.6 | 24.5 → 28.4 | 17 min |
| 13 Nov | 26% | 19.3 → 20.5 | 23.3 → 28.8 | 19 min |
| 14 Nov | 27% | 19.1 → 19.1 | 25.7 → 26.4 | Peak 19.7 °C in 5 h 03 min |
| 16 Nov | 28% | 19.2 → 19.3 | 24.0 → 25.9 | 4 h 45 min |
| 17 Nov | 26% | 19.5 → 19.8 | 23.8 → 27.0 | 38 min |

On 13 Nov the valve closed after 21 min. On 16 Nov it stayed at 25–28%
until the room reached 20 °C. Differences in SmartPI behaviour and
unmeasured heat supply limit conclusions about mechanical drift.

#### Monday comparison

All four afternoons had a 20 °C target. Temperatures are the latest readings
at 14:01 and 15:00. Mean opening is time-weighted VTherm demand from 14:00 to 15:00.

| Monday | Opening at noon | Mean opening | Room (°C) | TRV sensor (°C) |
| --- | --- | ---: | ---: | ---: |
| 30 Nov | 26 → 100 → 0% | 28.3% | 18.8 → 20.1 | 23.7 → 30.2 |
| 7 Dec | 26 → 100 → 0% | 30.1% | 18.7 → 19.7 | 24.2 → 29.4 |
| 14 Dec | 24 → 0% | 26.6% | 19.4 → 19.1 | 24.1 → 25.2 |
| 21 Dec | Already at 0% | 26.5% | 19.5 → 19.2 | 25.1 → 25.7 |

Both warmer recoveries followed a full slam and higher demand. The room also
started colder. No independent record confirms when the anti-calcification
cycle ran. These observations cannot isolate its effect or the effect of a slam.

#### Individual events

| Date | Observation |
| --- | --- |
| 14 Dec, 17:14 | After 28 → 0 → 28% in 3 s, the TRV sensor rose from 27.1 to 29.1 °C by 17:34. It was already warming before the change. |
| 15 Dec, 04:23 and 06:56 | After direct closes from 24%, the TRV sensor rose 23.4 → 24.6 °C and 22.9 → 24.3 °C within 15 min. Residual heat could explain both rises. |
| 16 Dec, 08:28–09:30 | HA recorded 100 / 100 for about 62 min. VTherm demand was mostly unavailable. The intended pair and physical position remain unknown. |
| 16 Dec | 13 closes via 100% in the extended export (`history (5).csv`), including two after 19:50. |
| 17 Dec – 19 Dec, 09:49 | 18 direct closes from 24% (14), 25% (2) or 27% (twice). **0/18** qualified for the default Quirks slam. |
| 19 Dec, 10:50–23:00 | One more direct close from 24%, then two closes via 100%. |
| 19 Dec | At an 18 °C target, opening fell from 24% at 07:50 to 0% at 07:59. Room temperature rose from 18.1 to 18.3 °C, reaching 18.9 °C at 08:14. |
| 19 Dec, 10:13 | After the next cycle, 20.6 °C at a 20 °C target. |
| 21 Dec, 15:51 | At a reported 27%, the TRV sensor rose from 25.7 °C at 14:53 to 27.1 °C just before manual recalibration, then 28.1 °C at 16:16. Room temperature rose from 19.2 to 19.5 °C by 16:22. |

Residual heat and unknown supply temperature limit interpretation.
Quirks set to a fixed 37% would cover all 18 starts. This was not tested.

#### Recorded opening changes, 7–11 December

The [4.14-day export][dec-trace] contained 497 numeric and 20 unavailable
or unknown readings of the living-room opening number. The same trace
contained both movement patterns. Classification excluded reopening after a slam.

| Sequence | Count | Total change (pp) | Mean per sequence (pp) |
| --- | ---: | ---: | ---: |
| Full slam | 35 | 6,105 | 174.4 |
| 10 pp pulse | 152 | 3,268 | 21.5 |

One full slam averaged the recorded travel of about eight pulses. The raw
counts included 43 changes from 100% to 0%, 10 repeats, 54 nonzero changes
below 5 pp, none from 5 to under 10 pp and no direct closes from 1–4%.

An [earlier summary][direction-trial] of a file also named `history.csv`
reported 450 numeric readings, 67 changes from 100% to 0%, 62 changes
below 5 pp and 64 below 10 pp. It also found no direct closes from 1–4%.
The original date range and room were unspecified, so these counts are
kept separate.

### Children's room

| Date and time | Observation |
| --- | --- |
| 14 Dec, 17:15 | At a 28% target, opening / closing changed from 28 / 72 to 0 / 72 within **0.94 s**. The mismatch lasted about 34 min. |
| 16 Dec | Some complementary pairs differed from VTherm demand by 2 pp from the outset. Proxy history was unavailable to verify mapping. |
| 20 Dec, 12:08–12:25 | Heating paused during reported ventilation. After reopening, the TRV sensor rose from 25.1 to 26.8 °C and the room reached 20.0 °C. |
| 13:58 and 14:01 | 28 → 22 → 27, then 27 → 33 → 28. The 27 → 33 leg registered 3,272 mV. |
| 14:21–15:51 | TRV sensor fell from 26.3 to 22.5 °C. Room temperature reached 19.3 °C. |
| 15:51 | Eco → Comfort. The same 30 → 24 → 29 sequence occurred before and after the intervention. |
| 15:52–16:11 | At 29%, the TRV sensor rose from 22.5 to 23.0 °C. No subsequent room reading in the export. |

**Suspected sticking during opening.** The radiator cooled after the
27 → 33% opening step at 14:01 and warmed again after Eco → Comfort.
The voltage reading alone cannot confirm a mechanical blockage.

All 58 completed pairs on 19–20 December summed to
100%. Closing updates followed opening by 209–356 ms. In 27 transitions
the temporary sum was below 100%. HA timestamps cannot establish the
firmware's response or the cause of cooling.

### Command frequency and late deviations

Children's room, 12–20 December, `history (4).csv`. Consecutive numeric
readings yielded 204 target changes and 317 HA opening changes including
pulse positions. Of 99 one-point requests, six followed within 30 seconds.

| Interval between changes | Usable intervals | Median | Over 30 minutes |
| --- | ---: | ---: | ---: |
| VTherm target | 190 | 7 min 53 s | 45 |
| VTherm target while above zero | 149 | 7 min 6 s | 28 |
| HA opening number | 304 | 1 min 42 s | 47 |

**No late deviation in either room** from 12 Dec 16:24 to 20 Dec 16:28.
The children's room had 205 matching periods and the living room had
393 (`history (5).csv`). Both values had
to match VTherm demand and its complement within ±1 pp for at least 5 s.
Observation ended at the next target or missing data. Initial and recovered
states count. Intervals spanning missing readings were excluded.

The 14 December mismatch began before the 5 s check. This sample provides
no evidence for an additional 30 or 60 s polling loop.

## Motor voltage

### Pulse measurements, 12 Dec 16:24 – 20 Dec 16:28

First voltage update within 8 s of the intermediate command and before
the return. Direction refers to the first leg. The return had to occur
within 10 s. This excludes 20 late or missing readings in the living room
and one in the children's room (previously 31 closing samples at 5 pp,
median 1,601 mV).

| Room | Pulse | Direction | Samples | Median (mV) | Range (mV) | >2,000 mV |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Children's | 5 pp | Opening | 19 | 1,465 | 1,161–3,511 | 4 |
| Children's | 10 pp | Opening | 12 | 1,191.5 | 1,134–1,315 | 0 |
| Children's | 5 pp | Closing | 30 | 1,601.5 | 1,590–1,666 | 0 |
| Children's | 10 pp | Closing | 30 | 1,623 | 1,589–1,657 | 0 |
| Living | 5 pp | Opening | 50 | 1,148 | 1,082–1,497 | 0 |
| Living | 10 pp | Opening | 26 | 1,114.5 | 1,062–3,363 | 1 |
| Living | 5 pp | Closing | 69 | 1,551 | 1,530–1,577 | 0 |
| Living | 10 pp | Closing | 45 | 1,569 | 1,541–1,672 | 0 |

All five readings above 2,000 mV started at 26–27%. The living-room
peak occurred on 17 Dec at 09:29 during 26 → 37 → 27. Closing steps
changed from 289 → 277 → 278 → 273 → 271 in the children's room and
272 → 267 → 271 → 269 → 266 in the living room.

### Direct one-point moves, 10–13 December

**Living room** (`history (5).csv`). All 53 direct changes matched VTherm
demand and had a complementary closing update and one voltage report
within 8 s before the next change.

| Direction | Samples | Median (mV) | Range (mV) | >2,000 mV |
| --- | ---: | ---: | ---: | ---: |
| Opening | 19 | 1,760 | 1,163–3,588 | 6 |
| Closing | 34 | 1,844 | 1,550–2,492 | 7 |

Readings exceeded 2,000 mV on 5/15 moves from 24 → 25, 4/6 from
27 → 26 and 3/3 from 31 → 30. The remaining case was 32 → 33.

**Children's room** (`history (1).csv` and `history (4).csv`). Nine direct decreases.
Each matched demand and had a complementary closing update. Voltage
arrived 1.65–2.44 s later, before the next change. Gaps and pulses excluded.

| Direct opening change | Samples | Running voltage (mV) |
| --- | ---: | --- |
| 30 → 29 | 2 | 1,665 / 1,711 |
| 29 → 28 | 3 | 1,679 / 1,692 / 1,631 |
| 28 → 27 | 2 | 1,697 / 1,699 |
| 27 → 26 | 2 | 2,453 / 2,059 |
| Increase by one point | 0 | No matching reading |

Median **1,697 mV** (1,631–2,453 mV). On 12 Dec at 21:24, the two steps
28 → 27 → 26 occurred 3.33 s apart. On 13 Dec at 13:08, calibration steps
changed about two minutes after 27 → 26.

[Running voltage][z2m] provides no validated stall threshold. These data
cannot establish current draw, motor load or a reliable minimum step.

## Simulation · identical VTherm requests

Children's room, 12–20 December. Replay used complementary targets, 2 s
quiet time, 5 s pulse delay and 48 close sequences. New requests could
cancel returns. Each segment started at its first valid target. Travel
sums absolute opening changes, excluding gaps and correction writes.

| Minimum pulse | Closing strategy | Commanded travel (pp) | Opening changes |
| --- | --- | ---: | ---: |
| Off | Direct, no bump | 2,837 | 200 |
| Off | Full slam-close | 9,819 | 247 |
| 5 points | Full slam-close | 10,799 | 345 |
| 10 points | Full slam-close | 11,779 | 345 |
| 10 points | BT bump, full slam-close every fifth close (simulation only) | 6,847 | 345 |
| 10 points | BT bump | 5,701 | 345 |
| **5 points** | **BT bump** | **4,721** | **345** |
| Off | BT bump | 3,741 | 247 |

- **5% with BT bump** — 26.2% more commanded travel than 0% and 17.2% less
  than 10%. Both 5% and 10% produced 345 opening changes.
- **10% with BT bump** — 51.6% less travel than 10% with full slam and
  47.2% less than 5% with full slam. Closing from 27% costs 47 pp via 37%
  or 173 pp via 100%.

Fixed requests cannot predict controller feedback, motor starts, energy use or wear.

### Pulses on direction changes only

In an earlier `activity.csv`, 166 of 266 pulses followed a direction
change, 99 continued in the same direction and one had no prior direction.
The rule in `e4d8493` could have skipped those 99 pulses (37.2%).
The [original trial report][direction-trial] recorded no improvement.
The rule was removed in `c3a0988` before the 5 pp trial, so the later
3–4 day recurrence cannot be attributed to that rule.

### Daily comparison with Sonoff control

[Sonoff][sonoff-pid] describes full on/off control and an optional Adaptive
Mode (PID) introduced in [firmware 1.4.4][sonoff-log]. PID adjusts the opening
gradually and can continue regulating at the setpoint. A [1.4.9 forum report][sonoff-fix]
describes a fix for unintended on/off behaviour in Adaptive Mode. The cited
sources give no motor adjustment interval or minimum step. [Zigbee2MQTT][z2m]
lists manual opening control as unavailable in Adaptive Mode.

**Recorded VTherm demand.** One cycle counts a return from positive demand
to zero. Overlapping exports were counted once. Cycle counts ignore requests
shorter than 2 s and bridge gaps under 60 s. Missing data excluded 15–16 Dec.

| Room | Period (2026) | Days | Cycles | Cycles/day (range) | Hours/day above 0% |
| --- | --- | ---: | ---: | ---: | ---: |
| Living room | 13 Nov–20 Dec | 36 | 345 | 9.6 (4–24) | 14.4 |
| Bathroom | 13 Nov–5 Dec | 23 | 92 | 4.0 (1–12) | 3.8 |

**Daily simulation.** The on/off baseline assumes one 0 → 100 → 0% cycle
per recorded demand cycle (200 pp). Other rows replay the same room's
requests with the 2 s delay and 5 s pulse timing above.

| Strategy | Living room changes/day | Travel (pp/day) | Bathroom changes/day | Travel (pp/day) |
| --- | ---: | ---: | ---: | ---: |
| Sonoff on/off at equal cycle count | 19.2 | 1,917 | 8.0 | 800 |
| Direct VTherm | 58.7 | 550 | 40.0 | 321 |
| BT bump only | 66.6 | 701 | 43.9 | 398 |
| **5 pp + BT bump** | **105.8** | **1,095** | **73.2** | **692** |
| 10 pp + BT bump | 106.7 | 1,508 | 74.3 | 1,006 |

Compared with full on/off at equal cycle count, 5 pp + BT reduced commanded
travel by 43% in the living room and 14% in the bathroom. At 10 pp, travel
fell by 21% in the living room but rose by 26% in the bathroom.

**Hypothetical PID frequency.** Adding one adjustment every 30, 15, 10 or
5 minutes of positive demand to two changes per cycle gives 48, 77, 106 or
192 changes/day in the living room and 16, 23, 31 or 54 in the bathroom.
Actual PID cycles, motor starts, travel and wear remain unknown.

## Interpretation and sources

| Evidence | Scope |
| --- | --- |
| [VTherm 12.1.1][vt] | Sends opening then closing, normally nonblocking. [Repair][repair] checks the configured opening, which may be a proxy. The 3 pp filter holds nonzero changes from −3 to +2 pp and maps targets below 3% to zero. |
| [Quirks v0.3.0][quirks] | Derives closing from opening. Rechecks later closing deviations after 10 s, up to three repairs per hour. This check alone misses opening-only errors. |
| [Our engine][engine] | After a restart, reconnection or interrupted write, closing skips only the BT bump. Both HA values are checked 5 s after writing, with up to two retries for errors over 1 pp. |
| [Original helper][slam] | Cancelling at 100 / 0 could skip restoration of the previous pair. Two hot bathroom incidents required resync, with no paired trace to confirm this path. [Flow at 0 / 100][flow] was also reported without the helper. |
| [BT 2.0.1][bt] | Allows 1 pp requests. The usual 30 s write interval and 5 pp readback tolerance serve different purposes. [Write-order changes][order] addressed [ZHA timeouts][zha]. Applicability to Zigbee2MQTT is unknown. |
| [BT field reports][reports] | Incomplete closure also occurred with [opening-only control][opening]. The [early success report][early] predates the [travel analysis][travel] and [low-target bump][bump]. |

**Hypothesis** — A [longer final approach][seat] or mechanical play could
affect closure. The bump extends the final leg from 27 to 37 pp in
27 → 37 → 0. No measurement here distinguishes mechanical drift from a
missed command or a change in supply temperature.

### Recovery in software tests

In the [10 pp engine tests][old-tests], requesting 20/80 again during
a 31/69 pulse restored both simulated values. The [5 pp test][engine-tests]
uses 26/74 for the intermediate pair. Resubmitting the same target after
a failed write triggered another attempt. These tests verify command
handling only. Physical valve position was not measured.

## Hardware test plan

- **Test 5% for 14 days** in the living room. Keep the BT bump, 5 s delay,
  automatic correction and 0% VTherm threshold fixed. No scheduled Monday slam.
  Keep 5% if heating remains stable across repeated closes and reopens.
- **If symptoms recur**, record both proxy and device pairs, temperatures,
  pump state, voltage, calibration steps and retries before resync.
  Check [device readings][z2m] because [optimistic updates][optimistic] can mask missed writes.
- **Compare 10% for 14 days** only on the affected valve if symptoms persist
  with matching values and normal heat supply.

For reproducibility, save logs from 2 h before to 30 min after intervention.
Read `{"valve_opening_degree":"","valve_closing_degree":""}` via
`zigbee2mqtt/FRIENDLY_NAME/get` before and after Eco/Comfort.

[early-notes]: https://github.com/Schamoo/sonoff_minimum_pulse/blob/dd7026e/FINDINGS.md#setup-and-observations
[dec-trace]: https://github.com/Schamoo/sonoff_minimum_pulse/blob/e64c279/FINDINGS.md#recorded-opening-changes
[direction-trial]: https://github.com/Schamoo/sonoff_minimum_pulse/blob/2c1da6c/FINDINGS.md#data-observations
[old-tests]: https://github.com/Schamoo/sonoff_minimum_pulse/blob/e64c279/tests/test_engine.py
[engine-tests]: tests/test_engine.py
[sonoff-pid]: https://sonoff.tech/blogs/news/trvzb-upgrade-smart-temperature-control-for-more-stable-room-temperature?page=2
[sonoff-log]: https://forum.ewelink.cc/t/trvzb-firmware-changelog/74377
[sonoff-fix]: https://forum.ewelink.cc/t/trvzb-firmware-changelog/74377?page=7
[guide]: https://www.versatile-thermostat.org/en/devices/sonoff-trvzb/
[filter]: https://github.com/jmcollin78/versatile_thermostat/blob/12.1.1/custom_components/versatile_thermostat/valve_command.py#L53-L95
[vt]: https://github.com/jmcollin78/versatile_thermostat/blob/12.1.1/custom_components/versatile_thermostat/underlyings.py#L1945-L1989
[repair]: https://github.com/jmcollin78/versatile_thermostat/blob/12.1.1/custom_components/versatile_thermostat/underlyings.py#L1610-L1646
[quirks]: https://github.com/bontiv/vtherm_quirks/blob/v0.3.0/custom_components/vtherm_quirks/quirks/sonoff_trvzb.py#L302-L479
[engine]: custom_components/sonoff_minimum_pulse/engine.py
[slam]: https://github.com/caiusseverus/sonoff_trv_slam_close/blob/2823502/custom_components/sonoff_trv_slam_close/engine.py#L115-L188
[flow]: https://github.com/caiusseverus/sonoff_trv_slam_close/issues/1
[reports]: https://github.com/KartoffelToby/better_thermostat/issues/1837#issuecomment-3897651878
[opening]: https://github.com/KartoffelToby/better_thermostat/issues/1358#issuecomment-3860092713
[early]: https://github.com/KartoffelToby/better_thermostat/issues/1358#issuecomment-3860136081
[travel]: https://github.com/KartoffelToby/better_thermostat/issues/3012
[bump]: https://github.com/KartoffelToby/better_thermostat/pull/3029
[bt]: https://github.com/KartoffelToby/better_thermostat/blob/2.0.1/custom_components/better_thermostat/utils/controlling.py
[order]: https://github.com/KartoffelToby/better_thermostat/pull/3113
[zha]: https://github.com/KartoffelToby/better_thermostat/issues/3101
[seat]: https://github.com/jmcollin78/versatile_thermostat/discussions/1704
[optimistic]: https://www.zigbee2mqtt.io/guide/configuration/devices-groups.html#optimistic
[z2m]: https://www.zigbee2mqtt.io/devices/TRVZB.html
