# Sonoff Minimum Pulse

Home Assistant integration that makes small opening and closing changes more reliable on a physical Sonoff TRV. It adds target numbers for controllers such as VTherm and mirrors the TRV's physical numbers for monitoring and manual control.

## What it does

Think of the pulse as a small extra push to help the valve move. The integration compares the new opening and closing targets with the previous targets.

Each pair below is **opening / closing**, in percent.

```text
Small change (default threshold: 5 points)
Requested:       25 / 75  ->  29 / 71
With a pulse:    25 / 75  ->  34 / 66  -> wait 5 seconds -> 29 / 71

Larger change (either target changes by 5 points or more)
Requested:       25 / 75  --------------------------->  45 / 55
                 sent directly; no pulse

Closing from a small opening (previous opening below 5%)
                 4 / 96  ->  9 / 91  -> wait 5 seconds -> 0 / 100
                 previous   small pulse                    close fully
```

Small movement pulses are sent for every change below the configured threshold. If either target changes by 5 points or more, the integration sends the requested targets directly. Closing from an opening above 0% but below the configured threshold adds a small pulse before closing to 0%.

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

- **Minimum change threshold and pulse size:** 5 percentage points by default; range 0–100%, in 1% steps.
- **Movement pulse delay:** 5 seconds by default; range 0–300 seconds, in 1-second steps.
- **Command-coalescing delay:** 2 seconds by default; range 0–60 seconds, in 1-second steps.

For example, with the default 5-point threshold, a change from 25% to 29% briefly targets 34%, waits 5 seconds, then returns to 29%. A change from 25% to 30% is sent directly because it meets or exceeds the threshold.

The coalescing delay (2 seconds by default) lets rapid controller updates settle before a command is sent. Requested targets are saved across restarts; temporary pulse positions are not exposed as target state.

## Entities and history

- **Pulse opening degree** and **Pulse closing degree** are the target entities for VTherm. They show the requested values, not the temporary pulse positions.
- **Physical opening degree** and **Physical closing degree** mirror the TRV's actual numbers. Their history shows the physical movement, and manual changes through them are sent directly to the TRV.
