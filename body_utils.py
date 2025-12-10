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

        # Find the bottom face of the loft body and extrude it downward
        # The bottom face is the one with the minimum Z value
        bottom_face = None
        min_face_z = float('inf')

        for face in loft_body.faces:
            # Get the centroid of the face to check its Z position
            centroid = face.centroid
            if centroid.z < min_face_z:
                min_face_z = centroid.z
                bottom_face = face

        if bottom_face:
            # Create an extrude input using the bottom face
            extrudes = targetComp.features.extrudeFeatures

            # Create a collection with the bottom face
            face_collection = adsk.core.ObjectCollection.create()
            face_collection.add(bottom_face)

            extrude_input = extrudes.createInput(
                face_collection,
                adsk.fusion.FeatureOperations.JoinFeatureOperation
            )

            # Extrude downward - use one direction extent
            distance = adsk.core.ValueInput.createByReal(extrude_distance)
            distance_extent = adsk.fusion.DistanceExtentDefinition.create(distance)
            extrude_input.setOneSideExtent(
                distance_extent,
                adsk.fusion.ExtentDirections.PositiveExtentDirection
            )

            extrudes.add(extrude_input)

        return loft_body

    except Exception as e:
        app.log(f'Error creating fretboard body: {str(e)}')
        import traceback
        app.log(traceback.format_exc())
        return None
