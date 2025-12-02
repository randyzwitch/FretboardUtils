"""This file acts as the main module for this script."""

import traceback
import adsk.core
import adsk.fusion
# import adsk.cam

# Initialize the global variables for the Application and UserInterface objects.
app = adsk.core.Application.get()
ui  = app.userInterface


def calculate_fret_positions(scale_length: float, number_of_frets: int) -> list:
    """Calculate fret positions from the nut using the 12th root of 2 formula.

    Args:
        scale_length: Scale length in cm
        number_of_frets: Number of frets to calculate

    Returns:
        List of distances from nut to each fret in cm
    """
    fret_positions = []

    for fret in range(1, number_of_frets + 1):
        # Distance from nut to fret using 12-tone equal temperament
        distance = scale_length - (scale_length / (2 ** (fret / 12.0)))
        fret_positions.append(distance)

    return fret_positions


def create_fretboard(nut_width: float, string_spacing_at_bridge: float,
                    number_of_frets: int, scale_length: float,
                    fretboard_radius: float):
    """Create a guitar fretboard in Fusion 360.

    Args:
        nut_width: Width at the nut in cm (internal units)
        string_spacing_at_bridge: Width at the bridge in cm (internal units)
        number_of_frets: Number of frets
        scale_length: Scale length in cm (internal units)
        fretboard_radius: Radius of the fretboard in cm (internal units)
    """
    design = adsk.fusion.Design.cast(app.activeProduct)
    rootComp = design.rootComponent

    # Create a new sketch on the XZ plane (so extrusion goes in +Z direction)
    sketches = rootComp.sketches
    xzPlane = rootComp.xZConstructionPlane
    sketch = sketches.add(xzPlane)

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
            if unit == '':
                # No unit (for count values)
                value_to_store = value_cm
                unit_str = ''
            elif unit == 'in':
                # Value stays in cm, but display as inches
                value_to_store = value_cm
                unit_str = 'in'
            else:
                # Display as cm
                value_to_store = value_cm
                unit_str = 'cm'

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
                new_param = params.add(name, valueInput, unit_str if unit_str else '', comment)
                return new_param
        except Exception as e:
            # Log the error for debugging
            app.log(f'Error adding parameter {name}: {str(e)}')
            # If add fails, try to get existing and update
            try:
                existing_param = params.itemByName(name)
                if existing_param:
                    if unit == '':
                        value_to_store = value_cm
                        unit_str = ''
                    elif unit == 'in':
                        value_to_store = value_cm
                        unit_str = 'in'
                    else:
                        value_to_store = value_cm
                        unit_str = 'cm'

                    existing_param.expression = str(value_to_store)
                    if unit_str:
                        existing_param.unit = unit_str
                    return existing_param
            except Exception as e2:
                app.log(f'Error updating parameter {name}: {str(e2)}')
            return None

    # Add main fretboard parameters (values in cm, converted to inches for display)
    try:
        add_or_update_param('nut_width', nut_width, 'in', 'Nut width')
        add_or_update_param('bridge_spacing', string_spacing_at_bridge, 'in', 'Bridge spacing')
        add_or_update_param('scale_length', scale_length, 'in', 'Scale length')
        add_or_update_param('fretboard_radius', fretboard_radius, 'in', 'Fretboard radius')
        add_or_update_param('number_of_frets', number_of_frets, '', 'Number of frets')

        # Add a parameter for each fret position (distance from nut, displayed in inches)
        for i, fret_pos in enumerate(fret_positions, start=1):
            param_name = f'fret_{i}_position'
            add_or_update_param(param_name, fret_pos, 'in', f'Fret {i} distance from nut')

        app.log(f'Successfully created {number_of_frets + 5} parameters')
    except Exception as e:
        app.log(f'Error creating parameters: {str(e)}\n{traceback.format_exc()}')

    # Calculate width at the last fret (interpolate between nut and bridge)
    last_fret_distance = fret_positions[-1] if fret_positions else scale_length
    width_at_last_fret = nut_width + (string_spacing_at_bridge - nut_width) * (last_fret_distance / scale_length)

    # Draw the fretboard outline (tapered) - this creates the main profile
    # In XZ plane: X is along the neck, Z is width (left/right)
    lines = sketch.sketchCurves.sketchLines

    # Add centerline along X axis (construction line)
    # Centerline extends the full scale length from nut (0) to bridge saddle (-scale_length)
    # This goes beyond the last fret, representing the actual scale length
    centerline = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, 0, 0),
        adsk.core.Point3D.create(-scale_length, 0, 0)
    )
    centerline.isConstruction = True

    # Create a closed rectangle for the fretboard outline
    # Top side of fretboard (positive Z)
    lines.addByTwoPoints(
        adsk.core.Point3D.create(0, 0, nut_width / 2),
        adsk.core.Point3D.create(-last_fret_distance, 0, width_at_last_fret / 2)
    )

    # Bottom side of fretboard (negative Z)
    lines.addByTwoPoints(
        adsk.core.Point3D.create(0, 0, -nut_width / 2),
        adsk.core.Point3D.create(-last_fret_distance, 0, -width_at_last_fret / 2)
    )

    # Nut end (at origin)
    lines.addByTwoPoints(
        adsk.core.Point3D.create(0, 0, -nut_width / 2),
        adsk.core.Point3D.create(0, 0, nut_width / 2)
    )

    # Bridge end (at negative X)
    lines.addByTwoPoints(
        adsk.core.Point3D.create(-last_fret_distance, 0, -width_at_last_fret / 2),
        adsk.core.Point3D.create(-last_fret_distance, 0, width_at_last_fret / 2)
    )

    # Extrude the fretboard with a small thickness FIRST
    fretboard_thickness = 0.6  # cm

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
    # Extrude in positive Y direction (upward from XZ plane)
    extrudes = rootComp.features.extrudeFeatures
    extInput = extrudes.createInput(largest_profile, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)

    distance = adsk.core.ValueInput.createByReal(fretboard_thickness)
    extInput.setDistanceExtent(False, distance)

    extrudes.add(extInput)

    # Now add fret lines to the sketch (after extrusion, so they appear as reference lines)
    # Fret lines are perpendicular to the centerline, across the width (Z direction)
    # Fret positions are negative X (body to the left)
    # Use the named parameters to make the fret positions parametric
    for i, fret_pos in enumerate(fret_positions, start=1):
        width_at_fret = nut_width + (string_spacing_at_bridge - nut_width) * (fret_pos / scale_length)

        # Get the parameter we created earlier
        fret_param = params.itemByName(f'fret_{i}_position')

        # Create the fret line
        fret_line = lines.addByTwoPoints(
            adsk.core.Point3D.create(-fret_pos, 0, -width_at_fret / 2),
            adsk.core.Point3D.create(-fret_pos, 0, width_at_fret / 2)
        )
        fret_line.isConstruction = True

        # Add a dimension constraint to tie the fret line position to the parameter
        # This makes the fret position parametric - changing the parameter will update the geometry
        if fret_param:
            try:
                # Get one of the endpoints of the fret line to dimension from
                start_point = fret_line.startSketchPoint
                # Get the origin point (nut position)
                origin = sketch.originPoint

                # Add a linear dimension from origin to the fret line along X axis
                # The dimension value will be driven by the fret parameter
                dim = sketch.sketchDimensions.addDistanceDimension(
                    origin,
                    start_point,
                    adsk.fusion.DimensionOrientations.AlignedDimensionOrientation,
                    adsk.core.Point3D.create(-fret_pos, 0, width_at_fret / 2 + 0.5)
                )
                # Drive this dimension with the parameter
                dim.parameter.expression = f'fret_{i}_position'
            except Exception as e:
                # Log but don't fail if dimension creation fails
                app.log(f'Warning: Could not create parametric dimension for fret {i}: {str(e)}')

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

            app.log(f'Created nut arc: Y from {nut_width/2} to {-nut_width/2}, Z=0, peak at Z=0.5, radius={fretboard_radius}')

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

            app.log(f'Bridge sketch points - Start: ({bridgeSketchStart.x}, {bridgeSketchStart.y}), Mid: ({bridgeSketchMid.x}, {bridgeSketchMid.y}), End: ({bridgeSketchEnd.x}, {bridgeSketchEnd.y})')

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

            app.log(f'Created bridge arc: Y from {width_at_last_fret/2} to {-width_at_last_fret/2}, Z=0, peak at Z=0.5, radius={fretboard_radius}')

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

            app.log(f'Added {loftSections.count} sections to loft')

            # Create the loft feature - it will automatically join with the fretboard
            loftFeature = lofts.add(loftInput)
            app.log('Created loft feature and joined with fretboard')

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

            # Add unit toggle at the top (default to imperial)
            unit_toggle = inputs.addBoolValueInput('use_imperial', 'Use Imperial Units', True, '', True)

            # Create input fields with default values (imperial by default)
            # Default values: 25.5" scale, 1.75" nut, 2.125" bridge spacing, 12" radius
            # Note: Values need to be in cm (Fusion's internal units), but displayed in inches
            nut_width_input = inputs.addValueInput('nut_width', 'Nut Width',
                               'cm', adsk.core.ValueInput.createByReal(1.75 * 2.54))
            nut_width_input.unitType = 'in'

            bridge_spacing_input = inputs.addValueInput('bridge_spacing', 'Bridge Spacing',
                               'cm', adsk.core.ValueInput.createByReal(2.125 * 2.54))
            bridge_spacing_input.unitType = 'in'

            inputs.addIntegerSpinnerCommandInput('num_frets', 'Number of Frets',
                                                1, 30, 1, 22)

            scale_length_input = inputs.addValueInput('scale_length', 'Scale Length',
                               'cm', adsk.core.ValueInput.createByReal(25.5 * 2.54))
            scale_length_input.unitType = 'in'

            fretboard_radius_input = inputs.addValueInput('fretboard_radius', 'Fretboard Radius',
                               'cm', adsk.core.ValueInput.createByReal(12.0 * 2.54))
            fretboard_radius_input.unitType = 'in'

            # Connect to the input changed event to handle unit switching
            onInputChanged = FretboardCommandInputChangedHandler()
            cmd.inputChanged.add(onInputChanged)
            handlers.append(onInputChanged)

            # Connect to the execute event
            onExecute = FretboardCommandExecuteHandler()
            cmd.execute.add(onExecute)
            # Keep the handler referenced so it doesn't get garbage collected
            handlers.append(onExecute)

        except:  #pylint:disable=bare-except
            app.log(f'Failed:\n{traceback.format_exc()}')


class FretboardCommandInputChangedHandler(adsk.core.InputChangedEventHandler):
    """Handler for when an input value changes."""

    def __init__(self):
        super().__init__()

    def notify(self, args):
        try:
            cmd = args.command
            inputs = cmd.commandInputs
            changed_input = args.input

            # Check if the unit toggle was changed
            if changed_input.id == 'use_imperial':
                use_imperial = inputs.itemById('use_imperial').value

                # Get current values
                nut_width_input = inputs.itemById('nut_width')
                bridge_spacing_input = inputs.itemById('bridge_spacing')
                scale_length_input = inputs.itemById('scale_length')
                fretboard_radius_input = inputs.itemById('fretboard_radius')

                if use_imperial:
                    # Convert cm to inches
                    nut_width_input.value = nut_width_input.value / 2.54
                    nut_width_input.unitType = 'in'
                    bridge_spacing_input.value = bridge_spacing_input.value / 2.54
                    bridge_spacing_input.unitType = 'in'
                    scale_length_input.value = scale_length_input.value / 2.54
                    scale_length_input.unitType = 'in'
                    fretboard_radius_input.value = fretboard_radius_input.value / 2.54
                    fretboard_radius_input.unitType = 'in'
                else:
                    # Convert inches to cm
                    nut_width_input.value = nut_width_input.value * 2.54
                    nut_width_input.unitType = 'cm'
                    bridge_spacing_input.value = bridge_spacing_input.value * 2.54
                    bridge_spacing_input.unitType = 'cm'
                    scale_length_input.value = scale_length_input.value * 2.54
                    scale_length_input.unitType = 'cm'
                    fretboard_radius_input.value = fretboard_radius_input.value * 2.54
                    fretboard_radius_input.unitType = 'cm'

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

            # Check if using imperial units (for display only)
            use_imperial = inputs.itemById('use_imperial').value

            # Get the input values - these are ALWAYS in cm internally regardless of display
            # The .value property returns values in Fusion's internal units (cm)
            nut_width_cm = inputs.itemById('nut_width').value
            bridge_spacing_cm = inputs.itemById('bridge_spacing').value
            num_frets = inputs.itemById('num_frets').value
            scale_length_cm = inputs.itemById('scale_length').value
            fretboard_radius_cm = inputs.itemById('fretboard_radius').value

            # Validate inputs
            if nut_width_cm <= 0 or bridge_spacing_cm <= 0 or num_frets <= 0 or scale_length_cm <= 0:
                ui.messageBox('Error: All values must be positive.')
                return

            # Create the fretboard (values are already in cm)
            create_fretboard(nut_width_cm, bridge_spacing_cm, num_frets,
                           scale_length_cm, fretboard_radius_cm)

            # Convert for display in success message
            if use_imperial:
                nut_width_display = nut_width_cm / 2.54
                bridge_spacing_display = bridge_spacing_cm / 2.54
                scale_length_display = scale_length_cm / 2.54
                fretboard_radius_display = fretboard_radius_cm / 2.54
                unit_label = 'in'
            else:
                nut_width_display = nut_width_cm
                bridge_spacing_display = bridge_spacing_cm
                scale_length_display = scale_length_cm
                fretboard_radius_display = fretboard_radius_cm
                unit_label = 'cm'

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
