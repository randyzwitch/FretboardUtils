"""Sketch creation utilities for fretboard generation."""

import adsk.core
import adsk.fusion

from .constants import UNIT_IMPERIAL
from .math_utils import calculate_arc_sagitta
from .parameter_utils import add_or_update_parameter


def create_fretboard_layout_sketch(sketch, params, nut_width: float, string_spacing_at_bridge: float,
                                   scale_length: float, nut_string_spacing: float,
                                   fretboard_end_distance: float, fret_positions: list,
                                   fretboard_overhang: float):
    """Create the main fretboard layout sketch with all construction lines and frets.

    Args:
        sketch: The XY plane sketch to create layout in
        params: Design user parameters
        nut_width: Width at the nut in cm
        string_spacing_at_bridge: Width at the bridge in cm
        scale_length: Scale length in cm
        nut_string_spacing: Actual string spacing at nut (after inset)
        fretboard_end_distance: Distance from nut to fretboard end
        fret_positions: List of fret positions from nut
        fretboard_overhang: Distance beyond last fret

    Returns:
        Tuple of (nut_line, fretboard_end_line, width_at_fretboard_end_parallel) for later use
    """
    app = adsk.core.Application.get()
    lines = sketch.sketchCurves.sketchLines
    constraints = sketch.geometricConstraints

    # Calculate widths
    last_fret_distance = fret_positions[-1] if fret_positions else scale_length
    width_at_last_fret = nut_string_spacing + (string_spacing_at_bridge - nut_string_spacing) * (last_fret_distance / scale_length)

    # Fretboard edges
    fretboard_half_width_at_nut = nut_width / 2
    fretboard_half_width_at_end = fretboard_half_width_at_nut + ((string_spacing_at_bridge / 2 - nut_string_spacing / 2) / scale_length) * fretboard_end_distance
    width_at_fretboard_end_parallel = 2 * fretboard_half_width_at_end

    # Create centerline
    centerline = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, 0, 0),
        adsk.core.Point3D.create(-scale_length, 0, 0)
    )
    centerline.isConstruction = True

    constraints.addHorizontal(centerline)
    constraints.addCoincident(centerline.startSketchPoint, sketch.originPoint)

    # Add scale length dimension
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

    # Bridge spacing line
    bridge_spacing_line = lines.addByTwoPoints(
        adsk.core.Point3D.create(-scale_length, -string_spacing_at_bridge / 2, 0),
        adsk.core.Point3D.create(-scale_length, string_spacing_at_bridge / 2, 0)
    )
    bridge_spacing_line.isConstruction = True

    try:
        constraints.addPerpendicular(bridge_spacing_line, centerline)
        bridge_spacing_midpoint = sketch.sketchPoints.add(
            adsk.core.Point3D.create(-scale_length, 0, 0)
        )
        bridge_spacing_midpoint.isFixed = False
        constraints.addMidPoint(bridge_spacing_midpoint, bridge_spacing_line)
        constraints.addCoincident(bridge_spacing_midpoint, centerline.endSketchPoint)

        bridge_spacing_dim = sketch.sketchDimensions.addDistanceDimension(
            bridge_spacing_line.startSketchPoint,
            bridge_spacing_line.endSketchPoint,
            adsk.fusion.DimensionOrientations.AlignedDimensionOrientation,
            adsk.core.Point3D.create(-scale_length - 0.5, 0, 0)
        )
        bridge_spacing_dim.parameter.expression = 'bridge_spacing'
    except Exception as e:
        app.log(f'Warning: Could not constrain bridge spacing line: {str(e)}')

    # String construction lines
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
        constraints.addCoincident(top_string_line.endSketchPoint, bridge_spacing_line.endSketchPoint)
        constraints.addCoincident(bottom_string_line.endSketchPoint, bridge_spacing_line.startSketchPoint)
    except Exception as e:
        app.log(f'Warning: Could not constrain string lines: {str(e)}')

    # Fretboard edges
    top_edge = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, fretboard_half_width_at_nut, 0),
        adsk.core.Point3D.create(-fretboard_end_distance, fretboard_half_width_at_end, 0)
    )

    bottom_edge = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, -fretboard_half_width_at_nut, 0),
        adsk.core.Point3D.create(-fretboard_end_distance, -fretboard_half_width_at_end, 0)
    )

    # Nut line
    nut_line = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, -nut_width / 2, 0),
        adsk.core.Point3D.create(0, nut_width / 2, 0)
    )

    # Fretboard end line
    fretboard_end_line = lines.addByTwoPoints(
        adsk.core.Point3D.create(-fretboard_end_distance, -width_at_fretboard_end_parallel / 2, 0),
        adsk.core.Point3D.create(-fretboard_end_distance, width_at_fretboard_end_parallel / 2, 0)
    )

    # Add constraints for edges
    constraints.addCoincident(top_edge.startSketchPoint, nut_line.endSketchPoint)
    constraints.addCoincident(bottom_edge.startSketchPoint, nut_line.startSketchPoint)
    constraints.addCoincident(top_edge.endSketchPoint, fretboard_end_line.endSketchPoint)
    constraints.addCoincident(bottom_edge.endSketchPoint, fretboard_end_line.startSketchPoint)

    try:
        constraints.addParallel(top_edge, top_string_line)
        constraints.addParallel(bottom_edge, bottom_string_line)
    except Exception as e:
        app.log(f'Warning: Could not add parallel constraints between edges and strings: {str(e)}')

    try:
        constraints.addSymmetry(top_edge, bottom_edge, centerline)
    except Exception as e:
        app.log(f'Warning: Could not add symmetry constraint to edges: {str(e)}')

    # Constrain nut line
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

    # Constrain fretboard end line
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

    # Create fret lines
    last_fret_midpoint = None
    for i, fret_pos in enumerate(fret_positions, start=1):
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

                dim = sketch.sketchDimensions.addDistanceDimension(
                    sketch.originPoint,
                    midpoint,
                    adsk.fusion.DimensionOrientations.AlignedDimensionOrientation,
                    adsk.core.Point3D.create(-fret_pos, width_at_fret / 2 + 0.5, 0)
                )
                dim.parameter.expression = f'fret_{i}_position'

                if i == len(fret_positions):
                    last_fret_midpoint = midpoint
            except Exception as e:
                app.log(f'Warning: Could not create parametric dimension for fret {i}: {str(e)}')

    # Add overhang dimension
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

    return nut_line, fretboard_end_line, width_at_fretboard_end_parallel


def create_fret_width_sketch(sketch, params, nut_string_spacing: float, string_spacing_at_bridge: float,
                             scale_length: float, fret_positions: list, fret_tang_width: float,
                             projected_fret_lines):
    """Create a sketch with closed rectangular profiles for fret tang slots.

    Creates closed rectangular profiles for each fret, symmetrical around each projected fret line.
    Each rectangle represents the fret tang slot.

    Args:
        sketch: The XY plane sketch to create fret tang slot profiles in
        params: Design user parameters
        nut_string_spacing: Actual string spacing at nut (after inset)
        string_spacing_at_bridge: Width at the bridge in cm
        scale_length: Scale length in cm
        fret_positions: List of fret positions from nut
        fret_tang_width: Width of fret tang slots (total width of rectangle) in cm
        projected_fret_lines: Collection of projected fret construction lines

    Returns:
        List of created fret tang slot profiles
    """
    lines = sketch.sketchCurves.sketchLines
    constraints = sketch.geometricConstraints
    half_fret_tang_width = fret_tang_width / 2
    fret_tang_profiles = []

    # Create a closed rectangular profile for each projected fret line
    for i in range(projected_fret_lines.count):
        projected_line = projected_fret_lines.item(i)

        # Get the X position and Y extents of this fret line
        fret_x = projected_line.startSketchPoint.geometry.x
        start_y = projected_line.startSketchPoint.geometry.y
        end_y = projected_line.endSketchPoint.geometry.y

        # Calculate X positions for left and right edges (offset from fret center)
        # Left edge is closer to nut (less negative X), right edge is farther (more negative X)
        left_x = fret_x + half_fret_tang_width
        right_x = fret_x - half_fret_tang_width

        # Create the four lines of the closed rectangle
        # Left vertical line (closer to nut)
        left_line = lines.addByTwoPoints(
            adsk.core.Point3D.create(left_x, start_y, 0),
            adsk.core.Point3D.create(left_x, end_y, 0)
        )
        left_line.isConstruction = False

        # Top horizontal line
        top_line = lines.addByTwoPoints(
            adsk.core.Point3D.create(left_x, end_y, 0),
            adsk.core.Point3D.create(right_x, end_y, 0)
        )
        top_line.isConstruction = False

        # Right vertical line (farther from nut)
        right_line = lines.addByTwoPoints(
            adsk.core.Point3D.create(right_x, end_y, 0),
            adsk.core.Point3D.create(right_x, start_y, 0)
        )
        right_line.isConstruction = False

        # Bottom horizontal line
        bottom_line = lines.addByTwoPoints(
            adsk.core.Point3D.create(right_x, start_y, 0),
            adsk.core.Point3D.create(left_x, start_y, 0)
        )
        bottom_line.isConstruction = False

        # Add coincident constraints to close the profile
        try:
            constraints.addCoincident(top_line.startSketchPoint, left_line.endSketchPoint)
            constraints.addCoincident(top_line.endSketchPoint, right_line.startSketchPoint)
            constraints.addCoincident(bottom_line.startSketchPoint, right_line.endSketchPoint)
            constraints.addCoincident(bottom_line.endSketchPoint, left_line.startSketchPoint)
        except Exception as e:
            # If constraints fail, the rectangle is still created at the right position
            pass

        fret_tang_profiles.append((left_line, top_line, right_line, bottom_line))

    return fret_tang_profiles


def create_binding_profiles(sketch, nut_width: float, binding_width: float,
                           fretboard_end_distance: float, width_at_fretboard_end: float):
    """Create closed rectangular profiles for binding on the fretboard layout sketch.

    Creates two rectangular profiles representing the binding areas on each edge of the fretboard.

    Args:
        sketch: The XY plane sketch containing the fretboard layout
        nut_width: Width at the nut in cm
        binding_width: Width of binding on each side in cm
        fretboard_end_distance: Distance from nut to fretboard end in cm
        width_at_fretboard_end: Width at the fretboard end in cm

    Returns:
        Tuple of (left_binding_curves, right_binding_curves) where each is a list of 4 sketch lines
    """
    app = adsk.core.Application.get()
    lines = sketch.sketchCurves.sketchLines

    # Calculate the inner and outer Y coordinates for binding at nut
    left_outer_nut = nut_width / 2
    left_inner_nut = left_outer_nut - binding_width
    right_outer_nut = -nut_width / 2
    right_inner_nut = right_outer_nut + binding_width

    # Calculate the inner and outer Y coordinates for binding at fretboard end
    left_outer_end = width_at_fretboard_end / 2
    left_inner_end = left_outer_end - binding_width
    right_outer_end = -width_at_fretboard_end / 2
    right_inner_end = right_outer_end + binding_width

    # Create left binding profile (closed rectangle)
    # Top edge (outer)
    left_top = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, left_outer_nut, 0),
        adsk.core.Point3D.create(-fretboard_end_distance, left_outer_end, 0)
    )

    # End edge
    left_end = lines.addByTwoPoints(
        adsk.core.Point3D.create(-fretboard_end_distance, left_outer_end, 0),
        adsk.core.Point3D.create(-fretboard_end_distance, left_inner_end, 0)
    )

    # Bottom edge (inner)
    left_bottom = lines.addByTwoPoints(
        adsk.core.Point3D.create(-fretboard_end_distance, left_inner_end, 0),
        adsk.core.Point3D.create(0, left_inner_nut, 0)
    )

    # Nut edge
    left_nut = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, left_inner_nut, 0),
        adsk.core.Point3D.create(0, left_outer_nut, 0)
    )

    # Create right binding profile (closed rectangle)
    # Top edge (inner)
    right_top = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, right_inner_nut, 0),
        adsk.core.Point3D.create(-fretboard_end_distance, right_inner_end, 0)
    )

    # End edge
    right_end = lines.addByTwoPoints(
        adsk.core.Point3D.create(-fretboard_end_distance, right_inner_end, 0),
        adsk.core.Point3D.create(-fretboard_end_distance, right_outer_end, 0)
    )

    # Bottom edge (outer)
    right_bottom = lines.addByTwoPoints(
        adsk.core.Point3D.create(-fretboard_end_distance, right_outer_end, 0),
        adsk.core.Point3D.create(0, right_outer_nut, 0)
    )

    # Nut edge
    right_nut = lines.addByTwoPoints(
        adsk.core.Point3D.create(0, right_outer_nut, 0),
        adsk.core.Point3D.create(0, right_inner_nut, 0)
    )

    # Return both the outer edge lines and inner edge lines
    # Outer edges: left_top, right_bottom
    # Inner edges (for planes): left_bottom, right_top
    return (left_top, right_bottom, left_bottom, right_top)


def create_radius_arc_with_constraints(sketch, line_to_project, chord_width: float,
                                      radius: float, x_position: float,
                                      radius_param_name: str):
    """Create a 3-point radius arc with constraints in a YZ plane sketch.

    Args:
        sketch: The sketch to create the arc in
        line_to_project: The line to project into the sketch
        chord_width: Width of the chord (nut width or fretboard end width)
        radius: Radius of the arc
        x_position: Global X position of the arc (0 for nut, -distance for end)
        radius_param_name: Name of the radius parameter to link dimension to

    Returns:
        The created arc, or None on error
    """
    app = adsk.core.Application.get()

    try:
        # Project the line into the sketch
        entities_to_project = adsk.core.ObjectCollection.create()
        entities_to_project.add(line_to_project)
        projected_entities = sketch.project(entities_to_project)

        # Create the arc
        arcs = sketch.sketchCurves.sketchArcs

        # Calculate the depth offset for the arc control point
        depth_offset = calculate_arc_sagitta(chord_width, radius)

        # Convert global 3D coordinates to sketch space
        # Start point (bottom of line)
        start_point_3d = adsk.core.Point3D.create(x_position, -chord_width / 2, 0)
        start_point = sketch.modelToSketchSpace(start_point_3d)

        # End point (top of line)
        end_point_3d = adsk.core.Point3D.create(x_position, chord_width / 2, 0)
        end_point = sketch.modelToSketchSpace(end_point_3d)

        # Control point (center, offset in Z)
        # Use positive depth_offset to get negative sketch X (bowing in correct direction)
        control_point_3d = adsk.core.Point3D.create(x_position, 0, depth_offset)
        control_point = sketch.modelToSketchSpace(control_point_3d)

        # Create the 3-point arc
        radius_arc = arcs.addByThreePoints(start_point, control_point, end_point)

        # Add radius dimension constraint
        try:
            dim_position = adsk.core.Point3D.create(x_position, 0, depth_offset / 2)
            dim_position_sketch = sketch.modelToSketchSpace(dim_position)

            radius_dim = sketch.sketchDimensions.addRadialDimension(
                radius_arc,
                dim_position_sketch
            )
            radius_dim.parameter.expression = radius_param_name
        except Exception as e:
            app.log(f'Warning: Could not add radius dimension to arc: {str(e)}')

        # Add coincident constraints
        constraints = sketch.geometricConstraints
        if projected_entities and projected_entities.count > 0:
            projected_line = projected_entities.item(0)

            try:
                # Constrain arc endpoints to projected line endpoints
                # Order matters for correct arc direction
                constraints.addCoincident(radius_arc.startSketchPoint, projected_line.endSketchPoint)
                constraints.addCoincident(radius_arc.endSketchPoint, projected_line.startSketchPoint)
            except Exception as e:
                app.log(f'Warning: Could not add coincident constraints to arc: {str(e)}')

        return radius_arc

    except Exception as e:
        app.log(f'Warning: Could not create radius arc: {str(e)}')
        return None
