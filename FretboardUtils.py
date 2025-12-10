"""This file acts as the main module for this script."""

import math
import traceback
import time
import adsk.core
import adsk.fusion

from .fret_calculations import calculate_fret_positions
from .constants import (
    CM_PER_INCH,
    DEFAULT_NUT_WIDTH_IN, DEFAULT_BRIDGE_SPACING_IN, DEFAULT_SCALE_LENGTH_IN,
    DEFAULT_FRETBOARD_RADIUS_IN, DEFAULT_NUM_FRETS,
    MIN_FRETS, MAX_FRETS, FRET_SPINNER_STEP,
    FRETBOARD_THICKNESS_CM, FRETBOARD_OVERHANG_IN,
    BINDING_WIDTH_IN, STRING_NUT_INSET_IN,
    UNIT_IMPERIAL, UNIT_METRIC, UNIT_NONE
)
from .unit_utils import convert_value_for_display, get_unit_label

app = adsk.core.Application.get()
ui  = app.userInterface


# ============================================================================
# Utility Functions
# ============================================================================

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


# ============================================================================
# Component Management
# ============================================================================

def get_or_create_component(rootComp, component_name: str, overwrite_existing: bool):
    """Find existing component or create new one.

    Args:
        rootComp: The root component to search/create in
        component_name: Base name for the component
        overwrite_existing: If True, reuse existing component; if False, create new with timestamp

    Returns:
        Tuple of (target_occurrence, final_component_name)
    """
    final_component_name = component_name
    target_occurrence = None

    if overwrite_existing:
        # Look for existing component with the same name
        for occ in rootComp.occurrences:
            if occ.component.name == component_name:
                target_occurrence = occ
                # Clear existing sketches and bodies in the component
                comp = occ.component
                # Remove all sketches
                while comp.sketches.count > 0:
                    comp.sketches.item(0).deleteMe()
                # Remove all bodies
                while comp.bRepBodies.count > 0:
                    comp.bRepBodies.item(0).deleteMe()
                break
    else:
        # Append unix timestamp to create unique name
        timestamp = int(time.time())
        final_component_name = f"{component_name}_{timestamp}"

    if target_occurrence is None:
        # Create a new component
        transform = adsk.core.Matrix3D.create()
        target_occurrence = rootComp.occurrences.addNewComponent(transform)
        target_occurrence.component.name = final_component_name

    return target_occurrence, final_component_name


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


# ============================================================================
# Main Fretboard Creation Function
# ============================================================================

def create_fretboard(nut_width: float, string_spacing_at_bridge: float,
                    number_of_frets: int, scale_length: float,
                    fretboard_radius_nut: float, fretboard_radius_end: float, fretboard_overhang: float,
                    string_nut_inset: float, binding_width: float,
                    component_name: str = "Fretboard", overwrite_existing: bool = True):
    """Create a guitar fretboard in Fusion 360.

    Args:
        nut_width: Width at the nut in cm (internal units)
        string_spacing_at_bridge: Width at the bridge in cm (internal units)
        number_of_frets: Number of frets
        scale_length: Scale length in cm (internal units)
        fretboard_radius_nut: Radius of the fretboard at the nut in cm (internal units)
        fretboard_radius_end: Radius of the fretboard at the end in cm (internal units)
        fretboard_overhang: Distance beyond last fret in cm (internal units)
        string_nut_inset: Distance strings are inset from nut edges in cm (internal units)
        binding_width: Width of binding on each side (distance edges extend beyond strings) in cm (internal units)
        component_name: Base name for the component (default: "Fretboard")
        overwrite_existing: If True, overwrite existing component with same name; if False, append timestamp
    """
    design = adsk.fusion.Design.cast(app.activeProduct)
    rootComp = design.rootComponent

    # Get or create the component
    target_occurrence, final_component_name = get_or_create_component(rootComp, component_name, overwrite_existing)
    targetComp = target_occurrence.component

    sketches = targetComp.sketches
    xyPlane = targetComp.xYConstructionPlane
    sketch = sketches.add(xyPlane)
    sketch.name = "Fretboard Layout"

    # Create a second sketch on the YZ plane
    yzPlane = targetComp.yZConstructionPlane
    sketch_yz = sketches.add(yzPlane)
    sketch_yz.name = "Nut Radius Arc"

    fret_positions = calculate_fret_positions(scale_length, number_of_frets)

    # Create user parameters
    create_user_parameters(design, nut_width, string_spacing_at_bridge, scale_length,
                          fretboard_radius_nut, fretboard_radius_end, number_of_frets,
                          binding_width, string_nut_inset, fretboard_overhang, fret_positions)

    # Store nut_line reference for later projection (will be created below)
    nut_line_ref = None
    params = design.userParameters

    # Actual string positions at the nut (strings are inset from nut edges)
    nut_string_spacing = nut_width - (2 * string_nut_inset)

    last_fret_distance = fret_positions[-1] if fret_positions else scale_length
    fretboard_end_distance = last_fret_distance + fretboard_overhang

    # Calculate width at fret positions based on actual string positions
    # Strings run from ±nut_string_spacing/2 at nut to ±string_spacing_at_bridge/2 at bridge
    width_at_last_fret = nut_string_spacing + (string_spacing_at_bridge - nut_string_spacing) * (last_fret_distance / scale_length)

    lines = sketch.sketchCurves.sketchLines

    centerline = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, 0, 0),
        adsk.core.Point3D.create(-scale_length, 0, 0)
    )
    centerline.isConstruction = True

    constraints = sketch.geometricConstraints
    constraints.addHorizontal(centerline)
    constraints.addCoincident(centerline.startSketchPoint, sketch.originPoint)

    # Add distance constraint to centerline using scale_length parameter
    try:
        centerline_dim = sketch.sketchDimensions.addDistanceDimension(
            centerline.startSketchPoint,
            centerline.endSketchPoint,
            adsk.fusion.DimensionOrientations.AlignedDimensionOrientation,
            adsk.core.Point3D.create(-scale_length / 2, -0.5, 0)
        )
        centerline_dim.parameter.expression = 'scale_length'
    except Exception as e:
        app.log(f'Warning: Could not add scale length dimension to centerline: {str(e)}')

    # Add perpendicular construction line at end of centerline with bridge spacing width
    bridge_spacing_line = lines.addByTwoPoints(
        adsk.core.Point3D.create(-scale_length, -string_spacing_at_bridge / 2, 0),
        adsk.core.Point3D.create(-scale_length, string_spacing_at_bridge / 2, 0)
    )
    bridge_spacing_line.isConstruction = True

    try:
        # Constrain bridge spacing line perpendicular to centerline
        constraints.addPerpendicular(bridge_spacing_line, centerline)

        # Create a midpoint at the end of centerline and constrain bridge spacing line to it
        bridge_spacing_midpoint = sketch.sketchPoints.add(
            adsk.core.Point3D.create(-scale_length, 0, 0)
        )
        bridge_spacing_midpoint.isFixed = False
        constraints.addMidPoint(bridge_spacing_midpoint, bridge_spacing_line)
        constraints.addCoincident(bridge_spacing_midpoint, centerline.endSketchPoint)

        # Add dimension for bridge spacing line
        bridge_spacing_dim = sketch.sketchDimensions.addDistanceDimension(
            bridge_spacing_line.startSketchPoint,
            bridge_spacing_line.endSketchPoint,
            adsk.fusion.DimensionOrientations.AlignedDimensionOrientation,
            adsk.core.Point3D.create(-scale_length - 0.5, 0, 0)
        )
        bridge_spacing_dim.parameter.expression = 'bridge_spacing'
    except Exception as e:
        app.log(f'Warning: Could not constrain bridge spacing line: {str(e)}')

    # Draw construction lines representing the outer strings
    # These show the actual string positions from nut to bridge
    top_string_line = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, nut_string_spacing / 2, 0),
        adsk.core.Point3D.create(-scale_length, string_spacing_at_bridge / 2, 0)
    )
    top_string_line.isConstruction = True

    bottom_string_line = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, -nut_string_spacing / 2, 0),
        adsk.core.Point3D.create(-scale_length, -string_spacing_at_bridge / 2, 0)
    )
    bottom_string_line.isConstruction = True

    try:
        # Constrain string lines to the nut and bridge spacing line endpoints
        constraints.addCoincident(top_string_line.endSketchPoint, bridge_spacing_line.endSketchPoint)
        constraints.addCoincident(bottom_string_line.endSketchPoint, bridge_spacing_line.startSketchPoint)

        # Make the string lines start at the nut position (will be connected to edges later)
        # These will be reference lines to ensure edges are colinear with strings
    except Exception as e:
        app.log(f'Warning: Could not constrain string lines: {str(e)}')

    # Calculate the string spacing at the fretboard end (extrapolating the string angle)
    string_half_width_at_end = (nut_string_spacing / 2) + ((string_spacing_at_bridge / 2 - nut_string_spacing / 2) / scale_length) * fretboard_end_distance

    # Fretboard edges are at the nut width (which is the total width including string inset)
    # The binding width is stored for future use but doesn't affect edge position
    fretboard_half_width_at_nut = nut_width / 2
    # Calculate fretboard end width by extrapolating from nut width to match the edge angle
    # The edges need to align with nut edges and be parallel to strings
    fretboard_half_width_at_end = fretboard_half_width_at_nut + ((string_spacing_at_bridge / 2 - nut_string_spacing / 2) / scale_length) * fretboard_end_distance
    width_at_fretboard_end_parallel = 2 * fretboard_half_width_at_end

    # Edges run from nut edges, parallel to strings
    top_edge = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, fretboard_half_width_at_nut, 0),
        adsk.core.Point3D.create(-fretboard_end_distance, fretboard_half_width_at_end, 0)
    )

    bottom_edge = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, -fretboard_half_width_at_nut, 0),
        adsk.core.Point3D.create(-fretboard_end_distance, -fretboard_half_width_at_end, 0)
    )

    nut_line = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, -nut_width / 2, 0),
        adsk.core.Point3D.create(0, nut_width / 2, 0)
    )
    nut_line_ref = nut_line

    fretboard_end_line = lines.addByTwoPoints(
        adsk.core.Point3D.create(-fretboard_end_distance, -width_at_fretboard_end_parallel / 2, 0),
        adsk.core.Point3D.create(-fretboard_end_distance, width_at_fretboard_end_parallel / 2, 0)
    )

    constraints.addCoincident(top_edge.startSketchPoint, nut_line.endSketchPoint)
    constraints.addCoincident(bottom_edge.startSketchPoint, nut_line.startSketchPoint)

    constraints.addCoincident(top_edge.endSketchPoint, fretboard_end_line.endSketchPoint)
    constraints.addCoincident(bottom_edge.endSketchPoint, fretboard_end_line.startSketchPoint)

    try:
        # Make edges parallel to string lines (not colinear - edges are 1/8" wider on each side)
        constraints.addParallel(top_edge, top_string_line)
        constraints.addParallel(bottom_edge, bottom_string_line)
    except Exception as e:
        app.log(f'Warning: Could not add parallel constraints between edges and strings: {str(e)}')

    try:
        constraints.addSymmetry(top_edge, bottom_edge, centerline)
    except Exception as e:
        app.log(f'Warning: Could not add symmetry constraint to edges: {str(e)}')

    try:
        constraints.addPerpendicular(nut_line, centerline)
        constraints.addMidPoint(sketch.originPoint, nut_line)

        nut_width_dim = sketch.sketchDimensions.addDistanceDimension(
            nut_line.startSketchPoint,
            nut_line.endSketchPoint,
            adsk.fusion.DimensionOrientations.AlignedDimensionOrientation,
            adsk.core.Point3D.create(0.5, 0, 0)
        )
        nut_width_dim.parameter.expression = 'nut_width'
    except Exception as e:
        app.log(f'Warning: Could not constrain nut line: {str(e)}')

    try:
        constraints.addPerpendicular(fretboard_end_line, centerline)

        fretboard_end_midpoint = sketch.sketchPoints.add(
            adsk.core.Point3D.create(-fretboard_end_distance, 0, 0)
        )
        fretboard_end_midpoint.isFixed = False

        constraints.addMidPoint(fretboard_end_midpoint, fretboard_end_line)

        fretboard_end_width_param = add_or_update_parameter(params, 'fretboard_end_width', width_at_fretboard_end_parallel, UNIT_IMPERIAL, 'Width at fretboard end')

        fretboard_end_width_dim = sketch.sketchDimensions.addDistanceDimension(
            fretboard_end_line.startSketchPoint,
            fretboard_end_line.endSketchPoint,
            adsk.fusion.DimensionOrientations.AlignedDimensionOrientation,
            adsk.core.Point3D.create(-fretboard_end_distance - 0.5, 0, 0)
        )
        fretboard_end_width_dim.parameter.expression = 'fretboard_end_width'
    except Exception as e:
        app.log(f'Warning: Could not constrain fretboard end line: {str(e)}')

    last_fret_midpoint = None  # Track the last fret's midpoint for overhang dimension
    for i, fret_pos in enumerate(fret_positions, start=1):
        # Calculate width at fret based on string positions (not nut width)
        width_at_fret = nut_string_spacing + (string_spacing_at_bridge - nut_string_spacing) * (fret_pos / scale_length)

        fret_param = params.itemByName(f'fret_{i}_position')

        fret_line = lines.addByTwoPoints(
            adsk.core.Point3D.create(-fret_pos, -width_at_fret / 2, 0),
            adsk.core.Point3D.create(-fret_pos, width_at_fret / 2, 0)
        )
        fret_line.isConstruction = True

        try:
            constraints.addPerpendicular(fret_line, centerline)

            constraints.addCoincident(fret_line.startSketchPoint, bottom_edge)
            constraints.addCoincident(fret_line.endSketchPoint, top_edge)
        except Exception as e:
            app.log(f'Warning: Could not add geometric constraints for fret {i}: {str(e)}')

        if fret_param:
            try:
                midpoint = sketch.sketchPoints.add(
                    adsk.core.Point3D.create(-fret_pos, 0, 0)
                )
                midpoint.isFixed = False

                constraints.addMidPoint(midpoint, fret_line)

                origin = sketch.originPoint

                dim = sketch.sketchDimensions.addDistanceDimension(
                    origin,
                    midpoint,
                    adsk.fusion.DimensionOrientations.AlignedDimensionOrientation,
                    adsk.core.Point3D.create(-fret_pos, width_at_fret / 2 + 0.5, 0)
                )
                dim.parameter.expression = f'fret_{i}_position'

                if i == len(fret_positions):
                    last_fret_midpoint = midpoint
            except Exception as e:
                app.log(f'Warning: Could not create parametric dimension for fret {i}: {str(e)}')

    if last_fret_midpoint and fretboard_end_midpoint:
        try:
            overhang_param = add_or_update_parameter(params, 'fretboard_overhang', fretboard_overhang, UNIT_IMPERIAL, 'Fretboard overhang beyond last fret')

            overhang_dim = sketch.sketchDimensions.addDistanceDimension(
                last_fret_midpoint,
                fretboard_end_midpoint,
                adsk.fusion.DimensionOrientations.AlignedDimensionOrientation,
                adsk.core.Point3D.create(-fretboard_end_distance + fretboard_overhang / 2, -0.5, 0)
            )
            overhang_dim.parameter.expression = 'fretboard_overhang'
        except Exception as e:
            app.log(f'Warning: Could not create overhang dimension: {str(e)}')

    # Project the nut line into the YZ plane sketch
    if nut_line_ref:
        try:
            # Create a collection to hold the entities to project
            entities_to_project = adsk.core.ObjectCollection.create()
            entities_to_project.add(nut_line_ref)

            # Project the nut line into the YZ sketch
            projected_entities = sketch_yz.project(entities_to_project)

            # Create a 3-point arc in the YZ sketch
            # The arc will use the nut width endpoints and a control point based on fretboard radius
            arcs = sketch_yz.sketchCurves.sketchArcs

            # Calculate the depth offset for the arc control point using circular geometry
            depth_offset = calculate_arc_sagitta(nut_width, fretboard_radius_nut)

            # Convert global 3D coordinates to sketch space (YZ plane coordinates)
            # For YZ plane: global (X, Y, Z) maps to sketch local coordinates
            # Start point: global (0, -nut_width/2, 0)
            start_point_3d = adsk.core.Point3D.create(0, -nut_width / 2, 0)
            start_point = sketch_yz.modelToSketchSpace(start_point_3d)

            # End point: global (0, nut_width/2, 0)
            end_point_3d = adsk.core.Point3D.create(0, nut_width / 2, 0)
            end_point = sketch_yz.modelToSketchSpace(end_point_3d)

            # Control point: We want global (0, 0, -depth_offset) but modelToSketchSpace flips the sign
            # Global Z=-depth_offset maps to sketch X=+depth_offset, so use positive to get negative sketch X
            control_point_3d = adsk.core.Point3D.create(0, 0, depth_offset)
            control_point = sketch_yz.modelToSketchSpace(control_point_3d)

            # Create the 3-point arc using sketch space coordinates
            radius_arc = arcs.addByThreePoints(start_point, control_point, end_point)

            # Add radius dimension constraint tied to fretboard_radius parameter
            try:
                # Position the dimension at a visible location
                dim_position = adsk.core.Point3D.create(0, 0, depth_offset / 2)
                dim_position_sketch = sketch_yz.modelToSketchSpace(dim_position)

                radius_dim = sketch_yz.sketchDimensions.addRadialDimension(
                    radius_arc,
                    dim_position_sketch
                )
                radius_dim.parameter.expression = 'fretboard_radius_nut'
            except Exception as e:
                app.log(f'Warning: Could not add radius dimension to arc: {str(e)}')

            # Add coincident constraints between arc endpoints and projected line endpoints
            yz_constraints = sketch_yz.geometricConstraints
            if projected_entities and projected_entities.count > 0:
                projected_line = projected_entities.item(0)

                try:
                    # First coincident: arc start to line end
                    yz_constraints.addCoincident(radius_arc.startSketchPoint, projected_line.endSketchPoint)

                    # Second coincident: arc end to line start
                    yz_constraints.addCoincident(radius_arc.endSketchPoint, projected_line.startSketchPoint)
                except Exception as e:
                    app.log(f'Warning: Could not add coincident constraints to arc: {str(e)}')

        except Exception as e:
            app.log(f'Warning: Could not project nut line or create arc in YZ sketch: {str(e)}')

    # Create a third sketch for the fretboard end radius arc
    try:
        # Create a construction plane at the fretboard end position
        planes = targetComp.constructionPlanes
        planeInput = planes.createInput()

        # Create an offset plane from the YZ plane at the fretboard end distance
        planeInput.setByOffset(yzPlane, adsk.core.ValueInput.createByReal(-fretboard_end_distance))
        fretboard_end_plane = planes.add(planeInput)
        fretboard_end_plane.name = "Fretboard End Plane"

        # Create sketch on the new construction plane
        fretboard_end_sketch = sketches.add(fretboard_end_plane)
        fretboard_end_sketch.name = "Fretboard End Radius Arc"

        # Project the fretboard_end_line into this sketch
        if fretboard_end_line:
            entities_to_project_end = adsk.core.ObjectCollection.create()
            entities_to_project_end.add(fretboard_end_line)

            projected_end_entities = fretboard_end_sketch.project(entities_to_project_end)

            # Create a 3-point arc in the fretboard end sketch
            end_arcs = fretboard_end_sketch.sketchCurves.sketchArcs

            # Calculate the depth offset for the arc control point
            depth_offset_end = calculate_arc_sagitta(width_at_fretboard_end_parallel, fretboard_radius_end)

            # Convert global 3D coordinates to sketch space
            # Start point: global (-fretboard_end_distance, -width_at_fretboard_end_parallel/2, 0)
            start_point_end_3d = adsk.core.Point3D.create(-fretboard_end_distance, -width_at_fretboard_end_parallel / 2, 0)
            start_point_end = fretboard_end_sketch.modelToSketchSpace(start_point_end_3d)

            # End point: global (-fretboard_end_distance, width_at_fretboard_end_parallel/2, 0)
            end_point_end_3d = adsk.core.Point3D.create(-fretboard_end_distance, width_at_fretboard_end_parallel / 2, 0)
            end_point_end = fretboard_end_sketch.modelToSketchSpace(end_point_end_3d)

            # Control point: global (-fretboard_end_distance, 0, +depth_offset_end)
            control_point_end_3d = adsk.core.Point3D.create(-fretboard_end_distance, 0, depth_offset_end)
            control_point_end = fretboard_end_sketch.modelToSketchSpace(control_point_end_3d)

            # Create the 3-point arc
            end_radius_arc = end_arcs.addByThreePoints(start_point_end, control_point_end, end_point_end)

            # Add radius dimension constraint
            try:
                dim_position_end = adsk.core.Point3D.create(-fretboard_end_distance, 0, depth_offset_end / 2)
                dim_position_end_sketch = fretboard_end_sketch.modelToSketchSpace(dim_position_end)

                end_radius_dim = fretboard_end_sketch.sketchDimensions.addRadialDimension(
                    end_radius_arc,
                    dim_position_end_sketch
                )
                end_radius_dim.parameter.expression = 'fretboard_radius_end'
            except Exception as e:
                app.log(f'Warning: Could not add radius dimension to fretboard end arc: {str(e)}')

            # Add coincident constraints
            end_constraints = fretboard_end_sketch.geometricConstraints
            if projected_end_entities and projected_end_entities.count > 0:
                projected_end_line = projected_end_entities.item(0)

                try:
                    # First coincident: arc start to line end
                    end_constraints.addCoincident(end_radius_arc.startSketchPoint, projected_end_line.endSketchPoint)

                    # Second coincident: arc end to line start
                    end_constraints.addCoincident(end_radius_arc.endSketchPoint, projected_end_line.startSketchPoint)
                except Exception as e:
                    app.log(f'Warning: Could not add coincident constraints to fretboard end arc: {str(e)}')

    except Exception as e:
        app.log(f'Warning: Could not create fretboard end radius arc: {str(e)}')

class FretboardCommandDestroyHandler(adsk.core.CommandEventHandler):
    """Handler for when the command is destroyed (dialog closed)."""

    def __init__(self):
        super().__init__()

    def notify(self, args):
        try:
            # Clean up handlers when command is destroyed
            adsk.terminate()
        except:  #pylint:disable=bare-except
            app.log(f'Failed:\n{traceback.format_exc()}')


class FretboardCommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    """Handler for when the command is created."""

    def __init__(self):
        super().__init__()

    def notify(self, args):
        try:
            cmd = args.command

            # Add handler for when the command is destroyed
            onDestroy = FretboardCommandDestroyHandler()
            cmd.destroy.add(onDestroy)
            handlers.append(onDestroy)
            inputs = cmd.commandInputs

            design = adsk.fusion.Design.cast(app.activeProduct)
            units_mgr = design.unitsManager
            default_length_units = units_mgr.defaultLengthUnits

            use_imperial = default_length_units in ['in', 'ft']
            unit_type = UNIT_IMPERIAL if use_imperial else UNIT_METRIC

            unit_info = inputs.addTextBoxCommandInput('unit_info', '',
                f'Using document units: {default_length_units}', 1, True)
            unit_info.isFullWidth = True

            # Basic Fretboard Parameters Group
            fretboard_group = inputs.addGroupCommandInput('fretboard_group', 'Fretboard Parameters')
            fretboard_group.isExpanded = True
            fretboard_group.isEnabledCheckBoxDisplayed = False
            fretboard_inputs = fretboard_group.children

            nut_width_input = fretboard_inputs.addValueInput('nut_width', 'Nut Width',
                               'cm', adsk.core.ValueInput.createByReal(DEFAULT_NUT_WIDTH_IN * CM_PER_INCH))
            nut_width_input.unitType = unit_type

            bridge_spacing_input = fretboard_inputs.addValueInput('bridge_spacing', 'Bridge Spacing',
                               'cm', adsk.core.ValueInput.createByReal(DEFAULT_BRIDGE_SPACING_IN * CM_PER_INCH))
            bridge_spacing_input.unitType = unit_type

            num_frets_input = fretboard_inputs.addIntegerSpinnerCommandInput('num_frets', 'Number of Frets',
                                                MIN_FRETS, MAX_FRETS, FRET_SPINNER_STEP, DEFAULT_NUM_FRETS)
            num_frets_input.isVisible = True

            scale_length_input = fretboard_inputs.addValueInput('scale_length', 'Scale Length',
                               'cm', adsk.core.ValueInput.createByReal(DEFAULT_SCALE_LENGTH_IN * CM_PER_INCH))
            scale_length_input.unitType = unit_type

            fretboard_radius_nut_input = fretboard_inputs.addValueInput('fretboard_radius_nut', 'Fretboard Radius (Nut)',
                               'cm', adsk.core.ValueInput.createByReal(DEFAULT_FRETBOARD_RADIUS_IN * CM_PER_INCH))
            fretboard_radius_nut_input.unitType = unit_type

            fretboard_radius_end_input = fretboard_inputs.addValueInput('fretboard_radius_end', 'Fretboard Radius (End)',
                               'cm', adsk.core.ValueInput.createByReal(DEFAULT_FRETBOARD_RADIUS_IN * CM_PER_INCH))
            fretboard_radius_end_input.unitType = unit_type

            # Advanced Parameters Group
            advanced_group = inputs.addGroupCommandInput('advanced_group', 'Advanced Parameters')
            advanced_group.isExpanded = False
            advanced_group.isEnabledCheckBoxDisplayed = False
            advanced_inputs = advanced_group.children

            fretboard_overhang_input = advanced_inputs.addValueInput('fretboard_overhang', 'Fretboard Overhang',
                               'cm', adsk.core.ValueInput.createByReal(FRETBOARD_OVERHANG_IN * CM_PER_INCH))
            fretboard_overhang_input.unitType = unit_type
            fretboard_overhang_input.tooltip = 'Distance beyond last fret to end of fretboard'

            string_nut_inset_input = advanced_inputs.addValueInput('string_nut_inset', 'String Nut Inset',
                               'cm', adsk.core.ValueInput.createByReal(STRING_NUT_INSET_IN * CM_PER_INCH))
            string_nut_inset_input.unitType = unit_type
            string_nut_inset_input.tooltip = 'Distance strings are inset from nut edges'

            binding_width_input = advanced_inputs.addValueInput('binding_width', 'Binding Width',
                               'cm', adsk.core.ValueInput.createByReal(BINDING_WIDTH_IN * CM_PER_INCH))
            binding_width_input.unitType = unit_type
            binding_width_input.tooltip = 'Width of binding on each side (distance fretboard edges extend beyond strings)'

            # Component Settings Group
            component_group = inputs.addGroupCommandInput('component_group', 'Component Settings')
            component_group.isExpanded = True
            component_group.isEnabledCheckBoxDisplayed = False
            component_inputs = component_group.children

            # Component name input
            component_name_input = component_inputs.addStringValueInput('component_name', 'Component Name', 'Fretboard')
            component_name_input.tooltip = 'Name for the fretboard component'

            # Overwrite existing component checkbox
            overwrite_input = component_inputs.addBoolValueInput('overwrite_existing', 'Overwrite Existing Component', True, '', True)
            overwrite_input.tooltip = 'If checked, overwrites existing component with same name. If unchecked, appends timestamp to create new version.'

            onExecute = FretboardCommandExecuteHandler()
            cmd.execute.add(onExecute)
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

            design = adsk.fusion.Design.cast(app.activeProduct)
            units_mgr = design.unitsManager
            default_length_units = units_mgr.defaultLengthUnits
            use_imperial = default_length_units in ['in', 'ft']

            nut_width_cm = inputs.itemById('nut_width').value
            bridge_spacing_cm = inputs.itemById('bridge_spacing').value
            num_frets = inputs.itemById('num_frets').value
            scale_length_cm = inputs.itemById('scale_length').value
            fretboard_radius_nut_cm = inputs.itemById('fretboard_radius_nut').value
            fretboard_radius_end_cm = inputs.itemById('fretboard_radius_end').value
            fretboard_overhang_cm = inputs.itemById('fretboard_overhang').value
            string_nut_inset_cm = inputs.itemById('string_nut_inset').value
            binding_width_cm = inputs.itemById('binding_width').value
            component_name = inputs.itemById('component_name').value
            overwrite_existing = inputs.itemById('overwrite_existing').value

            if nut_width_cm <= 0 or bridge_spacing_cm <= 0 or num_frets <= 0 or scale_length_cm <= 0:
                ui.messageBox('Error: All values must be positive.')
                return

            if fretboard_overhang_cm < 0:
                ui.messageBox('Error: Fretboard overhang must be non-negative.')
                return

            if string_nut_inset_cm < 0 or binding_width_cm < 0:
                ui.messageBox('Error: String nut inset and binding width must be non-negative.')
                return

            if not component_name or component_name.strip() == '':
                ui.messageBox('Error: Component name cannot be empty.')
                return

            create_fretboard(nut_width_cm, bridge_spacing_cm, num_frets,
                           scale_length_cm, fretboard_radius_nut_cm, fretboard_radius_end_cm, fretboard_overhang_cm,
                           string_nut_inset_cm, binding_width_cm,
                           component_name.strip(), overwrite_existing)

            unit_label = get_unit_label(use_imperial)
            nut_width_display = convert_value_for_display(nut_width_cm, use_imperial)
            bridge_spacing_display = convert_value_for_display(bridge_spacing_cm, use_imperial)
            scale_length_display = convert_value_for_display(scale_length_cm, use_imperial)
            fretboard_radius_nut_display = convert_value_for_display(fretboard_radius_nut_cm, use_imperial)
            fretboard_radius_end_display = convert_value_for_display(fretboard_radius_end_cm, use_imperial)

            # Determine the actual component name that was created
            actual_component_name = component_name.strip()
            if not overwrite_existing:
                timestamp = int(time.time())
                actual_component_name = f"{component_name.strip()}_{timestamp}"

            ui.messageBox(f'Fretboard generated successfully!\n\n' +
                         f'Component: {actual_component_name}\n' +
                         f'Parameters:\n' +
                         f'Nut width: {nut_width_display:.3f} {unit_label}\n' +
                         f'Bridge spacing: {bridge_spacing_display:.3f} {unit_label}\n' +
                         f'Number of frets: {num_frets}\n' +
                         f'Scale length: {scale_length_display:.3f} {unit_label}\n' +
                         f'Fretboard radius (nut): {fretboard_radius_nut_display:.3f} {unit_label}\n' +
                         f'Fretboard radius (end): {fretboard_radius_end_display:.3f} {unit_label}')

        except:  #pylint:disable=bare-except
            app.log(f'Failed:\n{traceback.format_exc()}')


handlers = []


def show_fretboard_dialog():
    """Display a custom dialog to get fretboard parameters from the user."""
    try:
        cmdDef = ui.commandDefinitions.itemById('fretboardGenerator')
        if not cmdDef:
            cmdDef = ui.commandDefinitions.addButtonDefinition(
                'fretboardGenerator',
                'Fretboard Generator',
                'Generate a guitar fretboard with custom parameters'
            )

        onCommandCreated = FretboardCommandCreatedHandler()
        cmdDef.commandCreated.add(onCommandCreated)
        handlers.append(onCommandCreated)

        cmdDef.execute()

        # Keep the script alive while the command dialog is open
        adsk.autoTerminate(False)

    except:  #pylint:disable=bare-except
        app.log(f'Failed:\n{traceback.format_exc()}')


def run(_context: str):
    """This function is called by Fusion when the script is run."""

    try:
        show_fretboard_dialog()
    except:  #pylint:disable=bare-except
        app.log(f'Failed:\n{traceback.format_exc()}')