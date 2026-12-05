"""Turning text typed by a user into numbers.

Both interfaces (the text menu in cli.py and the windows in gui/) need to
read probabilities such as "0.25", ".5" or "1/3". Keeping that code here,
in one place, means the two interfaces cannot disagree about what counts
as a valid number.
"""

from fractions import Fraction

from markovlab.exceptions import InvalidParameterError


def parse_number(text):
    """Return ``text`` as a float. Accepts '0.25', '.25', '1/4', '1'.

    fractions.Fraction understands both decimals and fractions exactly;
    the result is converted to an ordinary float at the end.
    """
    cleaned = str(text).strip()
    if cleaned == "":
        raise InvalidParameterError("An empty field is not a number.")
    try:
        return float(Fraction(cleaned))
    except (ValueError, ZeroDivisionError):
        raise InvalidParameterError("'" + cleaned + "' is not a number.")
    except OverflowError:
        # e.g. '1e400': a valid number, but too large for a float.
        raise InvalidParameterError("'" + cleaned + "' is too large.")


def parse_number_list(text, count):
    """Read exactly ``count`` numbers separated by spaces or commas."""
    parts = str(text).replace(",", " ").split()
    if len(parts) != count:
        raise InvalidParameterError(
            "Expected " + str(count) + " numbers, got " + str(len(parts)) + ".")
    return [parse_number(part) for part in parts]


def parse_whole_number(text, field_name, allow_blank=False):
    """Read a whole number such as '20'. Blank gives None if allowed."""
    cleaned = str(text).strip()
    if cleaned == "" and allow_blank:
        return None
    try:
        return int(cleaned)
    except ValueError:
        raise InvalidParameterError(
            field_name + " must be a whole number, not '" + cleaned + "'.")
