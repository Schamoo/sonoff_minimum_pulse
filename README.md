# Sonoff Minimum Pulse

Home Assistant integration that makes small opening and closing changes more reliable on a physical Sonoff TRV. It adds target numbers for controllers such as VTherm and mirrors the TRV's physical numbers for monitoring and manual control.

## What it does

Think of the pulse as a small extra push to help the valve move. The integration compares the new opening and closing targets with the previous targets.

Each pair below is **opening / closing**, in percent.

```text
Small change (default threshold: 10 points)
First direction: 25 / 75  ->  40 / 60  -> wait 5 seconds -> 30 / 70

Same direction:  30 / 70  --------------------------->  35 / 65
                 sent directly; no movement pulse

Small reversal:  35 / 65  ->  20 / 80  -> wait 5 seconds -> 30 / 70

Larger change (either target changes by 10 points or more)
Requested:       25 / 75  --------------------------->  45 / 55
                 sent directly; no pulse

Closing fully (slam-close enabled)
                 100 / 0  -> wait 5 seconds -> 0 / 100
                 open fully                  close fully
```

Small movement pulses are sent for the first movement direction and whenever the requested movement reverses direction. Further small changes in the same direction go directly to the target. If either target changes by 10 points or more, the integration sends the requested targets directly. When opening changes from above 0% to 0%, slam-close instead opens the valve fully before closing it.

## Installation

### HACS

1. In Home Assistant, open **HACS → Integrations**.
2. Open the **⋮** menu and choose **Custom repositories**.
3. Add [`Schamoo/sonoff_minimum_pulse`](https://github.com/Schamoo/sonoff_minimum_pulse) and select **Integration** as the category.
4. Find **Sonoff Minimum Pulse**, install it, and restart Home Assistant.

### Manual

1. Download the [repository ZIP](https://github.com/Schamoo/sonoff_minimum_pulse/archive/refs/heads/main.zip) and extract it.
2. Copy `custom_components/sonoff_minimum_pulse` from the extracted files into your Home Assistant `config/custom_components/` directory. Create `custom_components` if it does not exist.
3. Restart Home Assistant.

## Configuration

Add **Sonoff Minimum Pulse** in Home Assistant and select the physical Sonoff TRV. Configure VTherm to use **Pulse opening degree** and **Pulse closing degree** as its targets. The integration discovers and connects these targets to the TRV's physical opening and closing numbers.

All settings are configurable in the integration's **Options** form:

- **Minimum change threshold and pulse size:** 10 percentage points by default; range 0–100%, in 1% steps.
- **Movement pulse delay:** 5 seconds by default; range 0–300 seconds, in 1-second steps.
- **Command-coalescing delay:** 2 seconds by default; range 0–60 seconds, in 1-second steps.
- **Slam-close pulse:** enabled by default; can be switched off.

For example, with the default 10-point threshold, the first small change from 25% to 30% briefly targets 40%, waits 5 seconds, then returns to 30%. A following same-direction change from 30% to 35% is sent directly. If the next small change reverses direction, from 35% to 30%, the integration briefly targets 20%, waits 5 seconds, then returns to 30%. A change from 25% to 45% is sent directly because it meets or exceeds the threshold.

The coalescing delay (2 seconds by default) lets rapid controller updates settle before a command is sent. Requested targets are saved across restarts; temporary pulse positions are not exposed as target state.

## Entities and history

- **Pulse opening degree** and **Pulse closing degree** are the target entities for VTherm. They show the requested values, not the temporary pulse positions.
- **Physical opening degree** and **Physical closing degree** mirror the TRV's actual numbers. Their history shows the physical movement, and manual changes through them are sent directly to the TRV.

## Credit

The slam-close behavior and its implementation are copied and adapted from [sonoff_trv_slam_close](https://github.com/caiusseverus/sonoff_trv_slam_close). All credit for the slam-close work goes to its author, [caiusseverus](https://github.com/caiusseverus).
