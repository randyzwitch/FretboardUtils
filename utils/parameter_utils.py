"""Parameter management utilities for Fusion 360."""

import adsk.core
import adsk.fusion

from .constants import CM_PER_INCH, UNIT_IMPERIAL, UNIT_NONE


def add_or_update_parameter(params, name: str, value_cm: float, unit: str, comment: str):
    """Add or update a user parameter.

    Args:
        params: The design's userParameters collection
        name: Parameter name
        value_cm: Value in cm (internal units)
        unit: Unit type (UNIT_IMPERIAL, UNIT_METRIC, or UNIT_NONE)
        comment: Parameter description

    Returns:
        The created/updated parameter, or None on error
    """
    app = adsk.core.Application.get()

    try:
        existing_param = params.itemByName(name)
        if existing_param:
            # Update the expression - need to include unit to ensure proper interpretation
            # The value comes in as cm, but we need to express it in the parameter's unit
            if unit == UNIT_IMPERIAL:
                # Convert cm to inches for the expression
                value_in_inches = value_cm / CM_PER_INCH
                existing_param.expression = f'{value_in_inches} in'
            elif unit == UNIT_NONE:
                # No unit, just use the value
                existing_param.expression = str(value_cm)
            else:
                # Metric - value is already in cm
                existing_param.expression = f'{value_cm} cm'
            return existing_param
        else:
            # Create new parameter - value is already in cm (internal units)
            valueInput = adsk.core.ValueInput.createByReal(value_cm)
            new_param = params.add(name, valueInput, unit if unit else '', comment)
            return new_param
    except Exception as e:
        app.log(f'Error adding/updating parameter {name}: {str(e)}')
        return None


def create_user_parameters(design, nut_width: float, string_spacing_at_bridge: float,
                          scale_length: float, fretboard_radius_nut: float,
                          fretboard_radius_end: float, number_of_frets: int,
                          binding_width: float, string_nut_inset: float,
                          fretboard_overhang: float, fret_positions: list):
    """Create or update all user parameters for the fretboard.

    Args:
        design: The active design
        nut_width: Width at the nut in cm
        string_spacing_at_bridge: Width at the bridge in cm
        scale_length: Scale length in cm
        fretboard_radius_nut: Radius at nut in cm
        fretboard_radius_end: Radius at end in cm
        number_of_frets: Number of frets
        binding_width: Binding width in cm
        string_nut_inset: String nut inset in cm
        fretboard_overhang: Overhang distance in cm
        fret_positions: List of fret positions
    """
    import traceback

    app = adsk.core.Application.get()
    params = design.userParameters

    try:
        add_or_update_parameter(params, 'nut_width', nut_width, UNIT_IMPERIAL, 'Nut width')
        add_or_update_parameter(params, 'bridge_spacing', string_spacing_at_bridge, UNIT_IMPERIAL, 'Bridge spacing')
        add_or_update_parameter(params, 'scale_length', scale_length, UNIT_IMPERIAL, 'Scale length')
        add_or_update_parameter(params, 'fretboard_radius_nut', fretboard_radius_nut, UNIT_IMPERIAL, 'Fretboard radius at nut')
        add_or_update_parameter(params, 'fretboard_radius_end', fretboard_radius_end, UNIT_IMPERIAL, 'Fretboard radius at end')
        add_or_update_parameter(params, 'number_of_frets', number_of_frets, UNIT_NONE, 'Number of frets')
        add_or_update_parameter(params, 'binding_width', binding_width, UNIT_IMPERIAL, 'Binding width')
        add_or_update_parameter(params, 'string_nut_inset', string_nut_inset, UNIT_IMPERIAL, 'String nut inset')

        for i, fret_pos in enumerate(fret_positions, start=1):
            param_name = f'fret_{i}_position'
            add_or_update_parameter(params, param_name, fret_pos, UNIT_IMPERIAL, f'Fret {i} distance from nut')

        add_or_update_parameter(params, 'fretboard_overhang', fretboard_overhang, UNIT_IMPERIAL, 'Fretboard overhang beyond last fret')
    except Exception as e:
        app.log(f'Error creating parameters: {str(e)}\n{traceback.format_exc()}')
