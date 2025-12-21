"""3D body creation utilities for fretboard generation."""

import adsk.core
import adsk.fusion


def create_binding_bodies(targetComp, fretboard_body, binding_width: float):
    """Split the fretboard body to create binding pieces.

    Creates two construction planes parallel to the angled edge faces,
    inset by the binding width, then splits the body to create three separate bodies:
    the main fretboard and two binding pieces.

    Args:
        targetComp: The target component containing the body
        fretboard_body: The fretboard body to split
        binding_width: Width of the binding on each side in cm

    Returns:
        Tuple of (main_body, left_binding, right_binding) or (fretboard_body, None, None) on error
    """
    app = adsk.core.Application.get()

    try:
        app.log('Starting create_binding_bodies')

        if binding_width <= 0:
            app.log('Binding width is zero or negative, skipping binding creation')
            return (fretboard_body, None, None)

        # Check if we're in a parametric design and if so, get a timeline group
        design = adsk.fusion.Design.cast(app.activeProduct)
        timeline_group = None

        if design and design.designType == adsk.fusion.DesignTypes.ParametricDesignType:
            # Start a timeline group to batch all operations together
            timeline = design.timeline
            if timeline:
                marker_id = timeline.markerPosition
                app.log(f'Creating timeline group at marker position {marker_id}')

        # Get the bounding box to understand the fretboard dimensions
        app.log('Getting bounding box')
        bounding_box = fretboard_body.boundingBox
        max_y = bounding_box.maxPoint.y
        min_y = bounding_box.minPoint.y
        total_width = max_y - min_y
        app.log(f'Bounding box: max_y={max_y}, min_y={min_y}, total_width={total_width}')

        # Check if binding width is reasonable
        if binding_width * 2 >= total_width:
            app.log('Binding width too large for fretboard, skipping binding creation')
            return (fretboard_body, None, None)

        # Find the two angled edge faces (the ones we want to split along)
        # These are planar faces with centroids closest to the min/max Y positions
        app.log('Finding edge faces')
        left_edge_face = None
        right_edge_face = None
        max_centroid_y = float('-inf')
        min_centroid_y = float('inf')

        # Convert faces collection to a list first to avoid iterator issues
        faces_list = [face for face in fretboard_body.faces]
        app.log(f'Found {len(faces_list)} faces to examine')

        for face in faces_list:
            # Check if face is planar (edge faces should be planar)
            if face.geometry.surfaceType == adsk.core.SurfaceTypes.PlaneSurfaceType:
                centroid_y = face.centroid.y

                # The left edge face will have the highest Y centroid
                if centroid_y > max_centroid_y:
                    # Also check that it's reasonably close to the max_y boundary
                    if abs(centroid_y - max_y) < total_width * 0.3:
                        max_centroid_y = centroid_y
                        left_edge_face = face

                # The right edge face will have the lowest Y centroid
                if centroid_y < min_centroid_y:
                    # Also check that it's reasonably close to the min_y boundary
                    if abs(centroid_y - min_y) < total_width * 0.3:
                        min_centroid_y = centroid_y
                        right_edge_face = face

        if not left_edge_face or not right_edge_face:
            app.log('Could not find edge faces for binding split')
            return (fretboard_body, None, None)

        app.log('Found edge faces, creating construction planes')

        # Create construction planes offset from the edge faces
        planes = targetComp.constructionPlanes

        # Create left binding plane (offset inward from left edge face)
        # Negative offset moves the plane toward the center
        app.log('Creating left plane')
        left_plane_input = planes.createInput()
        left_plane_input.setByOffset(left_edge_face, adsk.core.ValueInput.createByReal(-binding_width))
        left_plane = planes.add(left_plane_input)
        left_plane.name = "Left Binding Split Plane"
        app.log('Left plane created')

        # Create right binding plane (offset inward from right edge face)
        # Negative offset moves the plane toward the center
        app.log('Creating right plane')
        right_plane_input = planes.createInput()
        right_plane_input.setByOffset(right_edge_face, adsk.core.ValueInput.createByReal(-binding_width))
        right_plane = planes.add(right_plane_input)
        right_plane.name = "Right Binding Split Plane"
        app.log('Right plane created')

        # Split the body with the left plane first
        split_features = targetComp.features.splitBodyFeatures

        # First split - left binding
        app.log('Performing first split')
        split_input1 = split_features.createInput(fretboard_body, left_plane, True)
        split_feature1 = split_features.add(split_input1)
        app.log('First split completed')

        if not split_feature1 or split_feature1.bodies.count < 2:
            app.log('First split failed to create multiple bodies')
            return (fretboard_body, None, None)

        # After first split, we should have 2 bodies
        # Cache the body count first
        body_count_1 = split_feature1.bodies.count
        app.log(f'First split created {body_count_1} bodies')

        # Get bodies immediately and store references
        body1 = split_feature1.bodies.item(0)
        body2 = split_feature1.bodies.item(1)

        # Get bounding box data immediately (don't access body properties later)
        bbox1_max_y = body1.boundingBox.maxPoint.y
        bbox2_max_y = body2.boundingBox.maxPoint.y
        app.log(f'Body1 max_y: {bbox1_max_y}, Body2 max_y: {bbox2_max_y}')

        # Determine which is binding based on bounding box (do this once)
        if abs(bbox1_max_y - max_y) < abs(bbox2_max_y - max_y):
            left_binding = body1
            remaining_body = body2
            app.log('Body1 is left binding, Body2 is remaining')
        else:
            left_binding = body2
            remaining_body = body1
            app.log('Body2 is left binding, Body1 is remaining')

        left_binding.name = "Left Binding"

        # Second split - right binding
        app.log('Performing second split')
        split_input2 = split_features.createInput(remaining_body, right_plane, True)
        split_feature2 = split_features.add(split_input2)
        app.log('Second split completed')

        if not split_feature2 or split_feature2.bodies.count < 2:
            app.log('Second split failed to create multiple bodies')
            # Return what we have
            return (remaining_body, left_binding, None)

        # Cache the body count
        body_count_2 = split_feature2.bodies.count
        app.log(f'Second split created {body_count_2} bodies')

        # Get bodies immediately
        body3 = split_feature2.bodies.item(0)
        body4 = split_feature2.bodies.item(1)

        # Get bounding box data immediately
        bbox3_min_y = body3.boundingBox.minPoint.y
        bbox4_min_y = body4.boundingBox.minPoint.y
        app.log(f'Body3 min_y: {bbox3_min_y}, Body4 min_y: {bbox4_min_y}')

        # Determine which is binding (do this once)
        if abs(bbox3_min_y - min_y) < abs(bbox4_min_y - min_y):
            right_binding = body3
            main_body = body4
            app.log('Body3 is right binding, Body4 is main')
        else:
            right_binding = body4
            main_body = body3
            app.log('Body4 is right binding, Body3 is main')

        main_body.name = "Fretboard"
        right_binding.name = "Right Binding"

        # Clean up construction planes
        try:
            left_plane.deleteMe()
            right_plane.deleteMe()
        except:
            pass  # Ignore if planes are already deleted

        return (main_body, left_binding, right_binding)

    except Exception as e:
        app.log(f'Error creating binding bodies: {str(e)}')
        import traceback
        app.log(traceback.format_exc())

        # Try to clean up construction planes on error
        try:
            if 'left_plane' in locals():
                left_plane.deleteMe()
            if 'right_plane' in locals():
                right_plane.deleteMe()
        except:
            pass

        return (fretboard_body, None, None)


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
