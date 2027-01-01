"""Names of the integration's settings."""

DOMAIN = "away_mode"

# Each light and blind is a sub-entry. Nothing moves until it has one.
SUBENTRY_LIGHT = "light"
SUBENTRY_BLIND = "blind"

CONF_SEED = "seed"
# Picked all at once in the setup screen.
CONF_LIGHTS = "lights"
CONF_SWITCH_LIGHTS = "switch_lights"
CONF_BLINDS = "blinds"
CONF_DARK_LIGHTS = "dark_lights"

# The house: all optional.
CONF_PRIVACY = "privacy_switches"  # off while away, so indoor cameras record
CONF_OFF = "off_while_away"  # boiler, heating, its schedule
CONF_PEOPLE = "person_sensors"
CONF_NOTIFY = "notify"
CONF_DARK_SENSOR = "dark_sensor"
CONF_FORECAST = "dark_forecast"
