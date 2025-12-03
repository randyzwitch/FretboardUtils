"""This file acts as the main module for this script."""

import traceback
import adsk.core
import adsk.fusion

from .fret_calculations import calculate_fret_positions
from .constants import (
    CM_PER_INCH,
    DEFAULT_NUT_WIDTH_IN, DEFAULT_BRIDGE_SPACING_IN, DEFAULT_SCALE_LENGTH_IN,
    DEFAULT_FRETBOARD_RADIUS_IN, DEFAULT_NUM_FRETS,
    MIN_FRETS, MAX_FRETS, FRET_SPINNER_STEP,
    FRETBOARD_THICKNESS_CM, FRETBOARD_OVERHANG_IN,
    UNIT_IMPERIAL, UNIT_METRIC, UNIT_NONE
)
from .unit_utils import convert_value_for_display, get_unit_label

# Initialize the global variables for the Application and UserInterface objects.
app = adsk.core.Application.get()
ui  = app.userInterface


def create_fretboard(nut_width: float, string_spacing_at_bridge: float,
                    number_of_frets: int, scale_length: float,
                    fretboard_radius: float, fretboard_overhang: float):
    """Create a guitar fretboard in Fusion 360.

    Args:
        nut_width: Width at the nut in cm (internal units)
        string_spacing_at_bridge: Width at the bridge in cm (internal units)
        number_of_frets: Number of frets
        scale_length: Scale length in cm (internal units)
        fretboard_radius: Radius of the fretboard in cm (internal units)
        fretboard_overhang: Distance beyond last fret in cm (internal units)
    """
    design = adsk.fusion.Design.cast(app.activeProduct)
    rootComp = design.rootComponent

    # Create a new sketch on the XY plane (so extrusion goes in +Z direction)
    sketches = rootComp.sketches
    xyPlane = rootComp.xYConstructionPlane
    sketch = sketches.add(xyPlane)

    # Calculate fret positions
    fret_positions = calculate_fret_positions(scale_length, number_of_frets)

    # Create user parameters for each fret position
    # Parameters are stored in cm but displayed in inches
    params = design.userParameters

    # Helper function to add or update a parameter
    def add_or_update_param(name, value_cm, unit, comment):
        try:
            # ValueInput.createByReal() always expects values in Fusion's internal units (cm)
            # The unit parameter is only for display purposes
            # So we always pass value_cm directly, regardless of the display unit
            if unit == UNIT_NONE:
                # No unit (for count values)
                value_to_store = value_cm
                unit_str = UNIT_NONE
            elif unit == UNIT_IMPERIAL:
                # Value stays in cm, but display as inches
                value_to_store = value_cm
                unit_str = UNIT_IMPERIAL
            else:
                # Display as cm
                value_to_store = value_cm
                unit_str = UNIT_METRIC

            existing_param = params.itemByName(name)
            if existing_param:
                # Set the value in cm (internal units)
                existing_param.expression = str(value_to_store)
                # Set the unit for display
                if unit_str:
                    existing_param.unit = unit_str
                return existing_param
            else:
                # Create ValueInput with value in cm (internal units)
                valueInput = adsk.core.ValueInput.createByReal(value_to_store)
                # Add parameter with the unit specified for display
                new_param = params.add(name, valueInput, unit_str if unit_str else UNIT_NONE, comment)
                return new_param
        except Exception as e:
            # Log the error for debugging
            app.log(f'Error adding parameter {name}: {str(e)}')
            # If add fails, try to get existing and update
            try:
                existing_param = params.itemByName(name)
                if existing_param:
                    if unit == UNIT_NONE:
                        value_to_store = value_cm
                        unit_str = UNIT_NONE
                    elif unit == UNIT_IMPERIAL:
                        value_to_store = value_cm
                        unit_str = UNIT_IMPERIAL
                    else:
                        value_to_store = value_cm
                        unit_str = UNIT_METRIC

                    existing_param.expression = str(value_to_store)
                    if unit_str:
                        existing_param.unit = unit_str
                    return existing_param
            except Exception as e2:
                app.log(f'Error updating parameter {name}: {str(e2)}')
            return None

    # Add main fretboard parameters (values in cm, converted to inches for display)
    try:
        add_or_update_param('nut_width', nut_width, UNIT_IMPERIAL, 'Nut width')
        add_or_update_param('bridge_spacing', string_spacing_at_bridge, UNIT_IMPERIAL, 'Bridge spacing')
        add_or_update_param('scale_length', scale_length, UNIT_IMPERIAL, 'Scale length')
        add_or_update_param('fretboard_radius', fretboard_radius, UNIT_IMPERIAL, 'Fretboard radius')
        add_or_update_param('number_of_frets', number_of_frets, UNIT_NONE, 'Number of frets')

        # Add a parameter for each fret position (distance from nut, displayed in inches)
        for i, fret_pos in enumerate(fret_positions, start=1):
            param_name = f'fret_{i}_position'
            add_or_update_param(param_name, fret_pos, UNIT_IMPERIAL, f'Fret {i} distance from nut')
    except Exception as e:
        app.log(f'Error creating parameters: {str(e)}\n{traceback.format_exc()}')

    # Calculate width at the last fret (interpolate between nut and bridge)
    last_fret_distance = fret_positions[-1] if fret_positions else scale_length
    # Add overhang distance beyond the last fret for the fretboard end
    fretboard_end_distance = last_fret_distance + fretboard_overhang
    width_at_last_fret = nut_width + (string_spacing_at_bridge - nut_width) * (last_fret_distance / scale_length)
    width_at_fretboard_end = nut_width + (string_spacing_at_bridge - nut_width) * (fretboard_end_distance / scale_length)

    # Draw the fretboard outline (tapered) - this creates the main profile
    # In XY plane: X is along the neck, Y is width (left/right)
    lines = sketch.sketchCurves.sketchLines

    # Add centerline along X axis (construction line)
    # Centerline extends the full scale length from nut (0) to bridge saddle (-scale_length)
    # This goes beyond the last fret, representing the actual scale length
    centerline = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, 0, 0),
        adsk.core.Point3D.create(-scale_length, 0, 0)
    )
    centerline.isConstruction = True

    # Constrain the centerline to be horizontal and fixed at the origin
    constraints = sketch.geometricConstraints
    constraints.addHorizontal(centerline)
    # Fix the start point (nut end) at the origin
    constraints.addCoincident(centerline.startSketchPoint, sketch.originPoint)

    # Create a closed rectangle for the fretboard outline
    # Store references to the edges for later constraint use
    # Top side of fretboard (positive Y)
    top_edge = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, nut_width / 2, 0),
        adsk.core.Point3D.create(-fretboard_end_distance, width_at_fretboard_end / 2, 0)
    )

    # Bottom side of fretboard (negative Y)
    bottom_edge = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, -nut_width / 2, 0),
        adsk.core.Point3D.create(-fretboard_end_distance, -width_at_fretboard_end / 2, 0)
    )

    # Nut end (at origin)
    nut_line = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, -nut_width / 2, 0),
        adsk.core.Point3D.create(0, nut_width / 2, 0)
    )

    # Fretboard end (at negative X, beyond the last fret)
    fretboard_end_line = lines.addByTwoPoints(
        adsk.core.Point3D.create(-fretboard_end_distance, -width_at_fretboard_end / 2, 0),
        adsk.core.Point3D.create(-fretboard_end_distance, width_at_fretboard_end / 2, 0)
    )

    # Add coincident constraints to connect the edges properly
    # Connect the nut line endpoints to the fretboard edges
    constraints.addCoincident(top_edge.startSketchPoint, nut_line.endSketchPoint)
    constraints.addCoincident(bottom_edge.startSketchPoint, nut_line.startSketchPoint)

    # Connect the fretboard end line endpoints to the fretboard edges
    constraints.addCoincident(top_edge.endSketchPoint, fretboard_end_line.endSketchPoint)
    constraints.addCoincident(bottom_edge.endSketchPoint, fretboard_end_line.startSketchPoint)

    # Make the top and bottom edges symmetric around the centerline
    try:
        constraints.addSymmetry(top_edge, bottom_edge, centerline)
    except Exception as e:
        app.log(f'Warning: Could not add symmetry constraint to edges: {str(e)}')

    # Constrain the nut line to be perpendicular to centerline and pass through the origin
    try:
        # Make nut line perpendicular to centerline
        constraints.addPerpendicular(nut_line, centerline)
        # Make the nut line's midpoint coincident with the origin
        constraints.addMidPoint(sketch.originPoint, nut_line)

        # Add a dimension constraint for the nut width to prevent it from being resized
        nut_width_dim = sketch.sketchDimensions.addDistanceDimension(
            nut_line.startSketchPoint,
            nut_line.endSketchPoint,
            adsk.fusion.DimensionOrientations.AlignedDimensionOrientation,
            adsk.core.Point3D.create(0.5, 0, 0)
        )
        # Drive this dimension with the nut_width parameter (displays in inches)
        nut_width_dim.parameter.expression = 'nut_width'
    except Exception as e:
        app.log(f'Warning: Could not constrain nut line: {str(e)}')

    # Constrain the fretboard end line
    try:
        # Make fretboard end line perpendicular to centerline
        constraints.addPerpendicular(fretboard_end_line, centerline)

        # Create a construction point at the midpoint of the fretboard end line
        fretboard_end_midpoint = sketch.sketchPoints.add(
            adsk.core.Point3D.create(-fretboard_end_distance, 0, 0)
        )
        fretboard_end_midpoint.isFixed = False

        # Constrain the midpoint to be at the midpoint of the fretboard end line
        constraints.addMidPoint(fretboard_end_midpoint, fretboard_end_line)

        # Add a dimension constraint for the fretboard end width
        # Create a parameter for the calculated width at the fretboard end
        fretboard_end_width_param = add_or_update_param('fretboard_end_width', width_at_fretboard_end, UNIT_IMPERIAL, 'Width at fretboard end')

        # Add dimension for the fretboard end line width
        fretboard_end_width_dim = sketch.sketchDimensions.addDistanceDimension(
            fretboard_end_line.startSketchPoint,
            fretboard_end_line.endSketchPoint,
            adsk.fusion.DimensionOrientations.AlignedDimensionOrientation,
            adsk.core.Point3D.create(-fretboard_end_distance - 0.5, 0, 0)
        )
        # Drive this dimension with the fretboard_end_width parameter (displays in inches)
        fretboard_end_width_dim.parameter.expression = 'fretboard_end_width'
    except Exception as e:
        app.log(f'Warning: Could not constrain fretboard end line: {str(e)}')

    # Extrude the fretboard with a small thickness FIRST
    # Find the largest profile (the outer boundary, not the fret slots)
    largest_profile = None
    largest_area = 0
    for profile in sketch.profiles:
        area = profile.areaProperties().area
        if area > largest_area:
            largest_area = area
            largest_profile = profile

    if largest_profile is None:
        ui.messageBox('Error: Could not find fretboard profile.')
        return

    # Create extrude feature using the largest profile
    # Extrude in positive Z direction (upward from XY plane)
    extrudes = rootComp.features.extrudeFeatures
    extInput = extrudes.createInput(largest_profile, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)

    distance = adsk.core.ValueInput.createByReal(FRETBOARD_THICKNESS_CM)
    extInput.setDistanceExtent(False, distance)

    extrudes.add(extInput)

    # Now add fret lines to the sketch (after extrusion, so they appear as reference lines)
    # Fret lines are perpendicular to the centerline, across the width (Y direction)
    # Fret positions are negative X (body to the left)
    # Use the named parameters to make the fret positions parametric
    last_fret_midpoint = None  # Track the last fret's midpoint for overhang dimension
    for i, fret_pos in enumerate(fret_positions, start=1):
        width_at_fret = nut_width + (string_spacing_at_bridge - nut_width) * (fret_pos / scale_length)

        # Get the parameter we created earlier
        fret_param = params.itemByName(f'fret_{i}_position')

        # Create the fret line
        fret_line = lines.addByTwoPoints(
            adsk.core.Point3D.create(-fret_pos, -width_at_fret / 2, 0),
            adsk.core.Point3D.create(-fret_pos, width_at_fret / 2, 0)
        )
        fret_line.isConstruction = True

        # Add geometric constraints for proper fret line behavior
        try:
            # Make fret line perpendicular to centerline
            constraints.addPerpendicular(fret_line, centerline)

            # Make endpoints coincident with fretboard edges
            # Start point (negative Y) should be on bottom edge
            constraints.addCoincident(fret_line.startSketchPoint, bottom_edge)
            # End point (positive Y) should be on top edge
            constraints.addCoincident(fret_line.endSketchPoint, top_edge)
        except Exception as e:
            app.log(f'Warning: Could not add geometric constraints for fret {i}: {str(e)}')

        # Add a dimension constraint to tie the fret line position to the parameter
        # This makes the fret position parametric - changing the parameter will update the geometry
        if fret_param:
            try:
                # Create a construction point at the midpoint of the fret line
                midpoint = sketch.sketchPoints.add(
                    adsk.core.Point3D.create(-fret_pos, 0, 0)
                )
                midpoint.isFixed = False

                # Constrain the midpoint to be at the midpoint of the fret line
                # This constraint, combined with the fret line being perpendicular to centerline,
                # ensures the midpoint will be on the centerline
                constraints.addMidPoint(midpoint, fret_line)

                # Get the origin point (nut position)
                origin = sketch.originPoint

                # Add a linear dimension from origin to the fret line midpoint
                # The dimension value will be driven by the fret parameter
                dim = sketch.sketchDimensions.addDistanceDimension(
                    origin,
                    midpoint,
                    adsk.fusion.DimensionOrientations.AlignedDimensionOrientation,
                    adsk.core.Point3D.create(-fret_pos, width_at_fret / 2 + 0.5, 0)
                )
                # Drive this dimension with the parameter
                dim.parameter.expression = f'fret_{i}_position'

                # Track the last fret's midpoint
                if i == len(fret_positions):
                    last_fret_midpoint = midpoint
            except Exception as e:
                # Log but don't fail if dimension creation fails
                app.log(f'Warning: Could not create parametric dimension for fret {i}: {str(e)}')

    # Add dimension constraint for fretboard overhang (distance from last fret to fretboard end)
    if last_fret_midpoint and fretboard_end_midpoint:
        try:
            # Add parameter for fretboard overhang
            overhang_param = add_or_update_param('fretboard_overhang', fretboard_overhang, UNIT_IMPERIAL, 'Fretboard overhang beyond last fret')

            # Add dimension from last fret to fretboard end
            overhang_dim = sketch.sketchDimensions.addDistanceDimension(
                last_fret_midpoint,
                fretboard_end_midpoint,
                adsk.fusion.DimensionOrientations.AlignedDimensionOrientation,
                adsk.core.Point3D.create(-fretboard_end_distance + fretboard_overhang / 2, -0.5, 0)
            )
            # Drive this dimension with the overhang parameter (displays in inches)
            overhang_dim.parameter.expression = 'fretboard_overhang'
        except Exception as e:
            app.log(f'Warning: Could not create overhang dimension: {str(e)}')

    # Apply fretboard radius if specified
    if fretboard_radius > 0:
        try:
            # Create arcs at both ends (nut and bridge) and loft between them
            # Create construction planes at the nut (origin) and bridge end
            planes = rootComp.constructionPlanes

            # Plane at nut (X=0)
            planeInput1 = planes.createInput()
            planeInput1.setByOffset(rootComp.yZConstructionPlane, adsk.core.ValueInput.createByReal(0))
            nutPlane = planes.add(planeInput1)

            # Plane at bridge (X=-last_fret_distance)
            planeInput2 = planes.createInput()
            planeInput2.setByOffset(rootComp.yZConstructionPlane, adsk.core.ValueInput.createByReal(-last_fret_distance))
            bridgePlane = planes.add(planeInput2)

            # Create sketch on nut plane with arc
            # On a YZ plane, we need to use 2D sketch coordinates
            # The sketch's origin is at the plane, so we use only Y and Z offsets
            nutSketch = sketches.add(nutPlane)

            # Create sketch points on the plane using modelToSketchSpace
            # World coordinates for points on YZ plane at X=0
            # Arc spans Y direction (width), bows up in Z direction
            worldStart = adsk.core.Point3D.create(0, nut_width / 2, 0)
            worldEnd = adsk.core.Point3D.create(0, -nut_width / 2, 0)
            worldMid = adsk.core.Point3D.create(0, 0, 0.1)

            # Convert to sketch space
            sketchStart = nutSketch.modelToSketchSpace(worldStart)
            sketchEnd = nutSketch.modelToSketchSpace(worldEnd)
            sketchMid = nutSketch.modelToSketchSpace(worldMid)

            # Create arc using sketch space points
            nutArcs = nutSketch.sketchCurves.sketchArcs
            nutArc = nutArcs.addByThreePoints(sketchStart, sketchMid, sketchEnd)

            # Apply the radius dimension constraint
            if nutArc:
                nutSketch.sketchDimensions.addRadialDimension(nutArc, adsk.core.Point3D.create(0, 0, 0.2), False).parameter.expression = str(fretboard_radius)

            # Close the sketch profile by connecting the arc endpoints with a line
            # This creates a closed profile so the loft will be a solid
            nutLines = nutSketch.sketchCurves.sketchLines
            nutLines.addByTwoPoints(sketchEnd, sketchStart)

            # Create sketch on bridge plane with arc
            # The bridge plane is already offset to X=-last_fret_distance
            # So we use the same approach as nut, with points at that X location
            bridgeSketch = sketches.add(bridgePlane)

            # World coordinates for points on the bridge plane (at X=-last_fret_distance)
            # Same as nut: span Y direction (width), bow up in Z direction
            bridgeWorldStart = adsk.core.Point3D.create(-last_fret_distance, width_at_last_fret / 2, 0)
            bridgeWorldEnd = adsk.core.Point3D.create(-last_fret_distance, -width_at_last_fret / 2, 0)
            bridgeWorldMid = adsk.core.Point3D.create(-last_fret_distance, 0, 0.1)

            # Convert to sketch space
            bridgeSketchStart = bridgeSketch.modelToSketchSpace(bridgeWorldStart)
            bridgeSketchEnd = bridgeSketch.modelToSketchSpace(bridgeWorldEnd)
            bridgeSketchMid = bridgeSketch.modelToSketchSpace(bridgeWorldMid)

            # Create arc using sketch space points
            bridgeArcs = bridgeSketch.sketchCurves.sketchArcs
            bridgeArc = bridgeArcs.addByThreePoints(bridgeSketchStart, bridgeSketchMid, bridgeSketchEnd)

            # Apply the radius dimension constraint
            if bridgeArc:
                bridgeSketch.sketchDimensions.addRadialDimension(bridgeArc, adsk.core.Point3D.create(-last_fret_distance, 0, 0.2), False).parameter.expression = str(fretboard_radius)

            # Close the sketch profile by connecting the arc endpoints with a line
            # This creates a closed profile so the loft will be a solid
            bridgeLines = bridgeSketch.sketchCurves.sketchLines
            bridgeLines.addByTwoPoints(bridgeSketchEnd, bridgeSketchStart)

            # Create loft between the two closed profiles
            # Use JoinFeatureOperation to automatically join with the fretboard body
            lofts = rootComp.features.loftFeatures
            loftInput = lofts.createInput(adsk.fusion.FeatureOperations.JoinFeatureOperation)

            # Add the closed profiles as loft sections
            # Find the profiles in each sketch (should be one closed profile per sketch)
            loftSections = loftInput.loftSections
            if nutSketch.profiles.count > 0:
                loftSections.add(nutSketch.profiles.item(0))
            if bridgeSketch.profiles.count > 0:
                loftSections.add(bridgeSketch.profiles.item(0))

            # Create the loft feature - it will automatically join with the fretboard
            loftFeature = lofts.add(loftInput)

            # Hide the arc sketches to clean up the view
            # (Construction planes don't have a settable isVisible property)
            nutSketch.isVisible = False
            bridgeSketch.isVisible = False

        except Exception as e:
            app.log(f'Warning: Could not apply fretboard radius: {str(e)}\n{traceback.format_exc()}')


class FretboardCommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    """Handler for when the command is created."""

    def __init__(self):
        super().__init__()

    def notify(self, args):
        try:
            cmd = args.command
            inputs = cmd.commandInputs

            # Detect document units
            design = adsk.fusion.Design.cast(app.activeProduct)
            units_mgr = design.unitsManager
            default_length_units = units_mgr.defaultLengthUnits

            # Determine if using imperial (inches) or metric (cm/mm)
            use_imperial = default_length_units in ['in', 'ft']
            unit_type = UNIT_IMPERIAL if use_imperial else UNIT_METRIC

            # Add informational text showing detected units
            unit_info = inputs.addTextBoxCommandInput('unit_info', '',
                f'Using document units: {default_length_units}', 1, True)
            unit_info.isFullWidth = True

            # Create input fields with default values matching document units
            # Note: Values are stored in cm (Fusion's internal units), but displayed in document units
            nut_width_input = inputs.addValueInput('nut_width', 'Nut Width',
                               'cm', adsk.core.ValueInput.createByReal(DEFAULT_NUT_WIDTH_IN * CM_PER_INCH))
            nut_width_input.unitType = unit_type

            bridge_spacing_input = inputs.addValueInput('bridge_spacing', 'Bridge Spacing',
                               'cm', adsk.core.ValueInput.createByReal(DEFAULT_BRIDGE_SPACING_IN * CM_PER_INCH))
            bridge_spacing_input.unitType = unit_type

            num_frets_input = inputs.addIntegerSpinnerCommandInput('num_frets', 'Number of Frets',
                                                MIN_FRETS, MAX_FRETS, FRET_SPINNER_STEP, DEFAULT_NUM_FRETS)
            num_frets_input.isVisible = True

            scale_length_input = inputs.addValueInput('scale_length', 'Scale Length',
                               'cm', adsk.core.ValueInput.createByReal(DEFAULT_SCALE_LENGTH_IN * CM_PER_INCH))
            scale_length_input.unitType = unit_type

            fretboard_radius_input = inputs.addValueInput('fretboard_radius', 'Fretboard Radius',
                               'cm', adsk.core.ValueInput.createByReal(DEFAULT_FRETBOARD_RADIUS_IN * CM_PER_INCH))
            fretboard_radius_input.unitType = unit_type

            fretboard_overhang_input = inputs.addValueInput('fretboard_overhang', 'Fretboard Overhang',
                               'cm', adsk.core.ValueInput.createByReal(FRETBOARD_OVERHANG_IN * CM_PER_INCH))
            fretboard_overhang_input.unitType = unit_type
            fretboard_overhang_input.tooltip = 'Distance beyond last fret to end of fretboard'

            # Connect to the execute event
            onExecute = FretboardCommandExecuteHandler()
            cmd.execute.add(onExecute)
            # Keep the handler referenced so it doesn't get garbage collected
            handlers.append(onExecute)

        except:  #pylint:disable=bare-except
            app.log(f'Failed:\n{traceback.format_exc()}')


class FretboardCommandExecuteHandler(adsk.core.CommandEventHandler):
    """Handler for when the command is executed."""

    def __init__(self):
        super().__init__()

    def notify(self, args):
        try:
            cmd = args.command
            inputs = cmd.commandInputs

            # Detect document units for display
            design = adsk.fusion.Design.cast(app.activeProduct)
            units_mgr = design.unitsManager
            default_length_units = units_mgr.defaultLengthUnits
            use_imperial = default_length_units in ['in', 'ft']

            # Get the input values - these are ALWAYS in cm internally regardless of display
            # The .value property returns values in Fusion's internal units (cm)
            nut_width_cm = inputs.itemById('nut_width').value
            bridge_spacing_cm = inputs.itemById('bridge_spacing').value
            num_frets = inputs.itemById('num_frets').value
            scale_length_cm = inputs.itemById('scale_length').value
            fretboard_radius_cm = inputs.itemById('fretboard_radius').value
            fretboard_overhang_cm = inputs.itemById('fretboard_overhang').value

            # Validate inputs
            if nut_width_cm <= 0 or bridge_spacing_cm <= 0 or num_frets <= 0 or scale_length_cm <= 0:
                ui.messageBox('Error: All values must be positive.')
                return

            # Validate that overhang is non-negative
            if fretboard_overhang_cm < 0:
                ui.messageBox('Error: Fretboard overhang must be non-negative.')
                return

            # Create the fretboard (values are already in cm)
            create_fretboard(nut_width_cm, bridge_spacing_cm, num_frets,
                           scale_length_cm, fretboard_radius_cm, fretboard_overhang_cm)

            # Convert for display in success message
            unit_label = get_unit_label(use_imperial)
            nut_width_display = convert_value_for_display(nut_width_cm, use_imperial)
            bridge_spacing_display = convert_value_for_display(bridge_spacing_cm, use_imperial)
            scale_length_display = convert_value_for_display(scale_length_cm, use_imperial)
            fretboard_radius_display = convert_value_for_display(fretboard_radius_cm, use_imperial)

            ui.messageBox(f'Fretboard generated successfully!\n\n' +
                         f'Parameters:\n' +
                         f'Nut width: {nut_width_display:.3f} {unit_label}\n' +
                         f'Bridge spacing: {bridge_spacing_display:.3f} {unit_label}\n' +
                         f'Number of frets: {num_frets}\n' +
                         f'Scale length: {scale_length_display:.3f} {unit_label}\n' +
                         f'Fretboard radius: {fretboard_radius_display:.3f} {unit_label}')

        except:  #pylint:disable=bare-except
            app.log(f'Failed:\n{traceback.format_exc()}')


# Global list to keep handlers referenced
handlers = []


def show_fretboard_dialog():
    """Display a custom dialog to get fretboard parameters from the user."""
    try:
        # Create a command definition
        cmdDef = ui.commandDefinitions.itemById('fretboardGenerator')
        if not cmdDef:
            cmdDef = ui.commandDefinitions.addButtonDefinition(
                'fretboardGenerator',
                'Fretboard Generator',
                'Generate a guitar fretboard with custom parameters'
            )

        # Connect to the command created event
        onCommandCreated = FretboardCommandCreatedHandler()
        cmdDef.commandCreated.add(onCommandCreated)
        handlers.append(onCommandCreated)

        # Execute the command
        cmdDef.execute()

        # Prevent this module from being terminated when the script returns
        adsk.autoTerminate(False)

    except:  #pylint:disable=bare-except
        app.log(f'Failed:\n{traceback.format_exc()}')


def run(_context: str):
    """This function is called by Fusion when the script is run."""

    try:
        # Show the custom dialog with individual input fields
        show_fretboard_dialog()
    except:  #pylint:disable=bare-except
        # Write the error message to the TEXT COMMANDS window.
        app.log(f'Failed:\n{traceback.format_exc()}')