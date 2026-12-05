"""Ready-made example models, so the program can be tried immediately."""

from markovlab.markov_model import MarkovModel

WEATHER_STATES = ["Sunny", "Cloudy", "Rainy"]

# Row = today's weather, column = tomorrow's weather. Every row sums to 1.
WEATHER_MATRIX = [
    [0.7, 0.2, 0.1],   # from Sunny
    [0.3, 0.4, 0.3],   # from Cloudy
    [0.2, 0.4, 0.4],   # from Rainy
]


def build_weather_model(name="Weather"):
    """Return a new, unsaved three-state weather model.

    From Sunny, the exact distributions are
        pi_1 = (0.70, 0.20, 0.10)
        pi_2 = (0.57, 0.26, 0.17)
    and pi_n approaches (6/13, 4/13, 3/13) ~ (0.4615, 0.3077, 0.2308).
    """
    return MarkovModel(name, WEATHER_STATES, WEATHER_MATRIX,
                       description="Toy weather chain: today -> tomorrow.")
