"""3D body creation utilities for fretboard generation."""

import adsk.core
import adsk.fusion


def create_fretboard_body(targetComp, nut_sketch, end_sketch, fretboard_thickness: float):
    """Create the 3D fretboard body by lofting between closed profiles and adding thickness.

    This creates a loft from closed profiles at the nut and fretboard end positions,
    then extrudes downward from the bottom face to achieve the target thickness.

    Args:
        targetComp: The target component to create the body in
        nut_sketch: The sketch containing the nut arc
        end_sketch: The sketch containing the fretboard end arc
        fretboard_thickness: Target thickness of the fretboard in cm

    Returns:
        The created body feature, or None on error
    """
    app = adsk.core.Application.get()

    try:
        # Get profiles from the sketches (closed profiles created by arc + construction line)
        if nut_sketch.profiles.count > 0:
            nut_profile = nut_sketch.profiles.item(0)
        else:
            app.log('Error: No profiles found in nut sketch')
            return None

        if end_sketch.profiles.count > 0:
            end_profile = end_sketch.profiles.item(0)
        else:
            app.log('Error: No profiles found in end sketch')
            return None

        # Create loft feature between the two profiles
        lofts = targetComp.features.loftFeatures
        loft_input = lofts.createInput(adsk.fusion.FeatureOperations.NewBodyFeatureOperation)

        # Add the profiles
        loft_sections = loft_input.loftSections
        loft_sections.add(nut_profile)
        loft_sections.add(end_profile)

        # Create the loft
        loft_feature = lofts.add(loft_input)

        if not loft_feature or not loft_feature.bodies or loft_feature.bodies.count == 0:
            app.log('Error: Loft feature did not create a body')
            return None

        loft_body = loft_feature.bodies.item(0)

        # Find the minimum Z coordinate (bottom of the body)
        bounding_box = loft_body.boundingBox
        min_z = bounding_box.minPoint.z
        max_z = bounding_box.maxPoint.z
        current_thickness = max_z - min_z

        # Calculate how much we need to extrude downward
        # We want the maximum height (max_z) to stay the same, and min_z to move down
        extrude_distance = fretboard_thickness - current_thickness

        if extrude_distance <= 0:
            return loft_body

        # Instead of extruding the curved bottom face, we need to:
        # 1. Create a plane at Z = min_z - extrude_distance (the target bottom)
        # 2. Extrude the bottom profile UP to the curved surface

        # Find the straight edges at the bottom of each profile (these form the flat bottom)
        # We'll look for the nut and end sketches and get their bottom straight lines

        # Create a construction plane at the new bottom location
        planes = targetComp.constructionPlanes
        plane_input = planes.createInput()

        # Create a plane offset from XY plane at the new bottom position
        xy_plane = targetComp.xYConstructionPlane
        bottom_z = min_z - extrude_distance
        plane_input.setByOffset(xy_plane, adsk.core.ValueInput.createByReal(bottom_z))
        bottom_plane = planes.add(plane_input)
        bottom_plane.name = "Fretboard Bottom Plane"

        # Create a sketch on this plane for the bottom profile
        sketches = targetComp.sketches
        bottom_sketch = sketches.add(bottom_plane)
        bottom_sketch.name = "Fretboard Bottom"

        # Project the bottom edges of the loft body onto this sketch
        # The bottom edges are the straight lines from the profiles
        entities_to_project = adsk.core.ObjectCollection.create()

        # Find edges at or near min_z (the straight bottom edges)
        for edge in loft_body.edges:
            # Get the edge's bounding box to check if it's at the bottom
            edge_box = edge.boundingBox
            if abs(edge_box.minPoint.z - min_z) < 0.001:  # Within 0.001 cm tolerance
                entities_to_project.add(edge)

        if entities_to_project.count > 0:
            bottom_sketch.project(entities_to_project)

            # Now extrude this bottom profile upward to join with the loft body
            if bottom_sketch.profiles.count > 0:
                bottom_profile = bottom_sketch.profiles.item(0)

                extrudes = targetComp.features.extrudeFeatures
                extrude_input = extrudes.createInput(
                    bottom_profile,
                    adsk.fusion.FeatureOperations.JoinFeatureOperation
                )

                # Extrude upward to fill the gap
                distance = adsk.core.ValueInput.createByReal(extrude_distance)
                extrude_input.setDistanceExtent(False, distance)

                extrudes.add(extrude_input)

        return loft_body

    except Exception as e:
        app.log(f'Error creating fretboard body: {str(e)}')
        import traceback
        app.log(traceback.format_exc())
        return None
