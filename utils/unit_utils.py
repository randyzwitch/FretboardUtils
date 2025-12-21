"""Unit conversion utilities for imperial/metric conversions."""

from .constants import CM_PER_INCH, UNIT_IMPERIAL, UNIT_METRIC


def inches_to_cm(inches: float) -> float:
    """Convert inches to centimeters.

    Args:
        inches: Value in inches

    Returns:
        Value in centimeters
    """
    return inches * CM_PER_INCH


def cm_to_inches(cm: float) -> float:
    """Convert centimeters to inches.

    Args:
        cm: Value in centimeters

    Returns:
        Value in inches
    """
    return cm / CM_PER_INCH


def convert_value_for_display(value_cm: float, use_imperial: bool) -> float:
    """Convert a value from cm to the appropriate display unit.

    Args:
        value_cm: Value in centimeters (Fusion's internal unit)
        use_imperial: True for inches, False for centimeters

    Returns:
        Value in the requested unit
    """
    if use_imperial:
        return cm_to_inches(value_cm)
    return value_cm


def get_unit_label(use_imperial: bool) -> str:
    """Get the appropriate unit label string.

    Args:
        use_imperial: True for imperial units, False for metric

    Returns:
        Unit label string ('in' or 'cm')
    """
    return UNIT_IMPERIAL if use_imperial else UNIT_METRIC