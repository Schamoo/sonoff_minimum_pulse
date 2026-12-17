# Sonoff Minimum Pulse

An experimental Home Assistant integration that adds a brief movement pulse
to small valve adjustments on the Sonoff TRVZB.

## Why I built this

My TRVZB kept losing synchronization under proportional control.
[Versatile Thermostat](https://github.com/jmcollin78/versatile_thermostat)
(VTherm) often adjusts the valve by just **2–3 percentage points**. I wanted
to keep those fine adjustments and test whether a larger movement would
help the valve stay in sync.

Raising VTherm’s [regulation threshold](https://github.com/jmcollin78/versatile_thermostat/blob/main/documentation/en/troubleshooting.md)
can filter out a change from 25% to 27% before it reaches the valve.
This integration can only act on commands VTherm sends.

Here, the **10-point threshold** determines when to add a pulse. For that
same request, the integration briefly commands 37% and then returns to
27%. Throughout the pulse, VTherm sees its requested 27%.

## Setup

1. In HACS, add `https://github.com/Schamoo/sonoff_minimum_pulse` under
   **Custom repositories** as an **Integration** and install **Sonoff Minimum Pulse**.
   For manual installation, extract the [ZIP](https://github.com/Schamoo/sonoff_minimum_pulse/archive/refs/heads/main.zip)
   and copy `custom_components/sonoff_minimum_pulse` into `config/custom_components/`.
2. Restart Home Assistant. Under **Settings → Devices & services**, add
   **Sonoff Minimum Pulse** and select the TRV.
3. Set the controller's valve targets to **Pulse opening degree** and
   **Pulse closing degree**. Leave the physical numbers to this integration.

If the valve is missing, check that it has exactly one enabled number for
each role (`valve_opening_degree` and `valve_closing_degree`), both covering
0–100%, and that another entry hasn't claimed the pair.

## How it works

The integration waits for updates to settle, then compares both targets
with the last applied pair. Examples show opening / closing in percent.

| Request | Command sequence with default settings |
| --- | --- |
| Small increase | 25 / 75 → 37 / 63 → wait 5 s → 27 / 73 |
| Change of at least 10 points on either side | 25 / 75 → 35 / 65 |
| Minimum pulse before closing | 4 / 96 → 14 / 86 → wait 5 s → 0 / 100 |

For small changes, each changed value moves past its target in the requested
direction, limited to 0–100%. When closing to 0% from an opening below the
threshold, the pulse briefly increases the opening before closing the valve.

| Option | Default | Range |
| --- | ---: | ---: |
| Change threshold and pulse size | 10 percentage points | 0–100 |
| Wait before returning to target | 5 s | 0–300 s |
| Quiet time after the last change | 2 s | 0–60 s |

A threshold of zero in **Sonoff Minimum Pulse** disables pulses. Existing
entries keep their configured threshold when you upgrade. Check **Options**
if you previously used 5 points. Targets survive restarts. Switching
valves in an existing entry also carries those targets to the new valve.

Long-term testing without slam-close is ongoing. See [field observations
and test results](FINDINGS.md).
