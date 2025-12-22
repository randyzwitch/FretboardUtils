"""Constants and default values for fretboard generation."""

# Unit conversion
CM_PER_INCH = 2.54

# Default fretboard parameters (in inches, will be converted to cm)
DEFAULT_NUT_WIDTH_IN = 1.75
DEFAULT_BRIDGE_SPACING_IN = 2.125
DEFAULT_SCALE_LENGTH_IN = 25.5
DEFAULT_FRETBOARD_RADIUS_IN = 12.0
DEFAULT_NUM_FRETS = 22

# Fret range constraints
MIN_FRETS = 1
MAX_FRETS = 24
FRET_SPINNER_STEP = 1

# Fretboard geometry
DEFAULT_FRETBOARD_THICKNESS_IN = 0.25  # Default thickness of 1/4 inch
DEFAULT_FRET_TANG_WIDTH_IN = 0.023  # Default fret tang width in inches
FRET_SLOT_WIDTH_CM = 0.06  # 0.6mm = 0.06cm (approximately 0.023 inches)
FRETBOARD_OVERHANG_IN = 0.25  # Distance beyond last fret in inches
BINDING_WIDTH_IN = 0.09  # Width of binding on each side in inches
STRING_NUT_INSET_IN = 0.125  # Distance strings are inset from nut edges

# Unit display labels
UNIT_IMPERIAL = 'in'
UNIT_METRIC = 'cm'
UNIT_NONE = ''

# Appearance settings
BINDING_COLOR = 'Green'
