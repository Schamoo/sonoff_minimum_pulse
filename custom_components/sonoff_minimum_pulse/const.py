"""Integration constants."""

DOMAIN = "sonoff_minimum_pulse"
DEVICE_ID = "device_id"
OPENING_ENTITY = "opening_entity"
CLOSING_ENTITY = "closing_entity"
MINIMUM_CHANGE_THRESHOLD = "minimum_change_threshold"
MOVEMENT_PULSE_DELAY = "movement_pulse_delay"
CLOSE_PULSE_ENABLED = "close_pulse_enabled"
COALESCE_DELAY = "coalesce_delay"
DEFAULTS = {
    MINIMUM_CHANGE_THRESHOLD: 10,
    MOVEMENT_PULSE_DELAY: 5,
    CLOSE_PULSE_ENABLED: True,
    COALESCE_DELAY: 2,
}
