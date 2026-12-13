# Sonoff TRVZB Findings

This document summarizes the current understanding and test state. It is a
working hypothesis, not proof that a particular valve behavior has a single
confirmed cause.

## What the logs show

- Home Assistant opening/closing values are target values or reported number
  states. They are not a direct measurement of actual motor travel.
- A Zigbee write does not prove that the valve motor physically moved.
- Sometimes only the opening value appears to trigger movement; at other times
  only the closing value does. It is not known why this happens.
- The two values can therefore produce a different physical response even when
  they are sent as a pair. The exact Zigbee or valve behavior behind this is
  still unknown.
- The logs show commands and reported states, but cannot reliably prove how far
  the motor moved.
- The existing data contains many small changes throughout the day. These are
  more relevant to noise and wear than rare full-close cycles.

## Previous 10% pulses

The previous 10% pulse size worked well in practice and was considered
reliable enough to move the valve.

The 10% value was also larger than necessary for many small corrections.
For the next test, the minimum-change threshold and pulse size were therefore
reduced to 5%.

This does not prove that 5% is sufficient. It is a smaller test variant based
on the successful 10% behavior.

## Data observations

The older `activity.csv` contained 266 recognizable pulse sequences:

- 166 after a direction change
- 99 in the same direction
- 1 without a previous direction

A direction-change-only rule was tested but did not improve the result. It was
discarded because the test showed no benefit, and the 5% pulse for every small
change is simpler and more predictable.

The newer `history.csv` contained 450 numeric opening states over roughly
four days:

- 67 transitions from 100% to 0%
- No transition from below 5% to 0%
- 62 state changes smaller than 5%
- 64 state changes smaller than 10%

The 5% variant reduces the extra movement for normal small changes. In the
67 observed `100 -> 0` transitions, a close bump below 5% would not have run.

These counts describe commands or reported states, not measured motor travel.

## Original Sonoff slam-close hypothesis

The original Sonoff slam-close idea is:

```text
small opening -> open fully -> wait -> close fully
```

The original
[sonoff_trv_slam_close](https://github.com/caiusseverus/sonoff_trv_slam_close)
uses:

- 100% as the pre-opening value
- a 5-second delay
- a configurable threshold

The hypothesis is that a sufficiently large positive movement helps the valve
retain its calibration when closing. This has not been conclusively proven.

The full `100 -> 0` slam-close is no longer used in the current test, and the
separate slam-close option has been removed.

## Versatile Thermostat

Versatile Thermostat (VTherm) supplies the desired opening and closing values.
It does not measure actual valve motor travel.

The
[VTherm discussion #1704](https://github.com/jmcollin78/versatile_thermostat/discussions/1704)
describes:

- a strongly nonlinear Sonoff TRVZB flow curve
- a very small effective opening range
- calibration loss when closing from small openings
- an experimental full cycle of `0 -> 100 -> 0`

The VTherm "minimum regulation threshold" is different from our
`minimum_change_threshold`. VTherm uses its threshold to decide how small a
control change may be. This integration uses its threshold to decide whether
to write a physical movement pulse.

The discussion describes the full cycle as experimental and notes that it may
not need to open to 100%.

## Better Thermostat solution

[Better Thermostat issue #3012](https://github.com/KartoffelToby/better_thermostat/issues/3012)
reported that the TRVZB close bump ran on every closing movement, including
large closes such as `61 -> 45`. The resulting extra motor travel was
estimated at 36% and 46% of valve travel on two TRVs.

[PR #3029](https://github.com/KartoffelToby/better_thermostat/pull/3029),
included in Better Thermostat 2.0.1, changed the behavior:

- Run the bump only when the closing target is at most 5% opening.
- Use a 10-point opening bump.
- Skip the bump when the previous opening is already at least 90%.
- Write the requested target after a 5-second delay.
- If the delayed target write fails, clear the recorded valve position so the
  next control cycle can retry.

Examples:

```text
40 -> 50 -> 5
89 -> 99 -> 0
90 -> 0       direct
61 -> 45      direct
40 -> 6       direct
```

This is a smaller, targeted alternative to full slam-close. It is not a
minimum-change rule: Better Thermostat still writes ordinary valve changes
directly; the bump only applies to closes ending at 5% or less.

The PR was tested with unit tests, not hardware.

## Current solution

The current integration uses:

- A 5% minimum-change threshold and 5% pulse size.
- A pulse for every change smaller than 5%.
- A direct write for changes of 5% or more.
- A small closing bump when the requested pair is `0 / 100` and the previous
  opening is greater than 0% but smaller than 5%.
- A 5% opening bump before closing.

Example:

```text
4 / 96 -> 9 / 91 -> wait 5 seconds -> 0 / 100
```

At a previous opening of 5% or more, the integration writes `0 / 100`
directly.

## Comparison

```text
Original full slam-close:  x -> 100 -> 0
Better Thermostat:         x -> x+10 -> target (only target <= 5%)
Current solution:          x -> x+5 -> 0 (only previous opening < 5%)
```

The current solution is the smallest test variant. It keeps a positive
movement before closing while reducing the extra motor travel.

## Test goal

After one week, check:

- Does the valve close reliably?
- Does it remain at 0%?
- Does it respond normally afterward?
- Is heating-up noticeably quieter?
- Are fewer small valve movements audible?

If 5% is not enough, test the Better-Thermostat-style 10-point bump next.
Full `100 -> 0` slam-close should remain the last alternative.
