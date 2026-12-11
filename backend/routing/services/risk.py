from dataclasses import dataclass

LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = 0, 1, 2, 3, 4
LEVEL_NAMES = ["Low", "Moderate", "High", "Severe", "No Travel"]

# Boundary rule used everywhere: the lower number of a range belongs to the
# higher risk level (e.g. rain of exactly 0.25 in/hr is High).
# The upper limit of Severe is inclusive (rain of exactly 1.00 is Severe;
# only values ABOVE 1.00 are No Travel). Same idea for snow at 3.0.


def classify_wind(mph: float) -> int:
    if mph < 25:
        return LOW
    if mph < 35:
        return MODERATE
    if mph < 45:
        return HIGH
    if mph < 55:
        return SEVERE
    return NO_TRAVEL


def classify_rain(in_per_hr: float) -> int:
    if in_per_hr < 0.10:
        return LOW
    if in_per_hr < 0.25:
        return MODERATE
    if in_per_hr < 0.50:
        return HIGH
    if in_per_hr <= 1.00:
        return SEVERE
    return NO_TRAVEL


def classify_snow(in_per_hr: float) -> int:
    if in_per_hr < 0.5:
        return LOW
    if in_per_hr < 1.0:
        return MODERATE
    if in_per_hr < 2.0:
        return HIGH
    if in_per_hr <= 3.0:
        return SEVERE
    return NO_TRAVEL


@dataclass
class RiskResult:
    level: int
    wind_level: int
    rain_level: int
    snow_level: int
    load_rule: str  # empty text if no load rule changed the result

    @property
    def label(self) -> str:
        return LEVEL_NAMES[self.level]


def assess_checkpoint(wind_mph: float, rain_in_hr: float, snow_in_hr: float, load_lb: float) -> RiskResult:
    wind_level = classify_wind(wind_mph)
    rain_level = classify_rain(rain_in_hr)
    snow_level = classify_snow(snow_in_hr)

    level = max(wind_level, rain_level, snow_level)
    load_rule = ""

    # Load rules (heavier trucks catch more wind, so the rules get stricter)
    if wind_mph >= 55:
        level = NO_TRAVEL
        load_rule = "Wind 55+ mph: no travel for any load"
    elif 45 <= wind_mph < 55 and load_lb > 30000:
        level = NO_TRAVEL
        load_rule = "Wind 45-54 mph with load over 30,000 lb: no travel"
    elif 35 <= wind_mph < 45 and load_lb > 40000:
        if level < SEVERE:
            level = SEVERE
        load_rule = "Wind 35-44 mph with load over 40,000 lb: at least Severe"

    return RiskResult(level, wind_level, rain_level, snow_level, load_rule)
