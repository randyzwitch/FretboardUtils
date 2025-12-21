"""Mathematical utility functions for fretboard calculations.

This module contains pure mathematical functions with no dependencies on Fusion 360 APIs.
"""

import math


def calculate_arc_sagitta(chord_width: float, radius: float) -> float:
    """Calculate the sagitta (height) of a circular arc.

    For a circular arc with a given chord width and radius, this calculates
    the perpendicular distance from the chord midpoint to the arc.

    Args:
        chord_width: The width of the chord
        radius: The radius of the circle

    Returns:
        The sagitta (depth offset) of the arc
    """
    half_chord = chord_width / 2
    return radius - math.sqrt(radius**2 - half_chord**2)


def calculate_fret_positions(scale_length: float, number_of_frets: int) -> list:
    """Calculate fret positions from the nut using the 12th root of 2 formula.

    This uses 12-tone equal temperament, where each fret represents one semitone.
    The formula: distance_from_nut = scale_length - (scale_length / 2^(fret/12))

    Args:
        scale_length: Scale length in cm
        number_of_frets: Number of frets to calculate

    Returns:
        List of distances from nut to each fret in cm

    Examples:
        >>> positions = calculate_fret_positions(64.77, 2)  # 25.5" scale
        >>> round(positions[0], 3)  # Fret 1
        3.637
        >>> round(positions[1], 3)  # Fret 2
        7.064
    """
    fret_positions = []

    for fret in range(1, number_of_frets + 1):
        # Distance from nut to fret using 12-tone equal temperament
        distance = scale_length - (scale_length / (2 ** (fret / 12.0)))
        fret_positions.append(distance)

    return fret_positions
