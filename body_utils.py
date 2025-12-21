"""3D body creation utilities for fretboard generation."""

import adsk.core
import adsk.fusion


def set_body_appearance(body, color):
    """Set a body's appearance to the specified color.

    Args:
        body: The body to set the appearance on
        color: The color name (e.g., 'Green', 'Red', 'Blue')

    Returns:
        True if successful, False otherwise
    """
    app = adsk.core.Application.get()

    try:
        design = adsk.fusion.Design.cast(app.activeProduct)

        # First check if we already created a Binding_[color] appearance in this design
        binding_appearance_name = f'Binding_{color}'
        try:
            existing_binding = design.appearances.itemByName(binding_appearance_name)
            if existing_binding:
                body.appearance = existing_binding
                return True
        except:
            pass

        # List of possible appearance names to try from libraries
        appearance_names = [
            f'Paint - Enamel Glossy ({color})',
            f'Paint - Enamel ({color})',
            f'Plastic - Glossy ({color})',
            f'Plastic ({color})',
            color
        ]

        # Try to find the appearance in the material libraries
        for lib in app.materialLibraries:
            for appearance_name in appearance_names:
                try:
                    color_appearance = lib.appearances.itemByName(appearance_name)
                    if color_appearance:
                        design_appearance = design.appearances.addByCopy(color_appearance, binding_appearance_name)
                        body.appearance = design_appearance
                        return True
                except:
                    continue

        # If not found in libraries, try to find in existing design appearances
        for appearance_name in appearance_names:
            try:
                existing_appearance = design.appearances.itemByName(appearance_name)
                if existing_appearance:
                    body.appearance = existing_appearance
                    return True
            except:
                continue

        # Last resort: create a basic colored appearance
        if design.appearances.count > 0:
            template_appearance = design.appearances.item(0)
            new_appearance = design.appearances.addByCopy(template_appearance, binding_appearance_name)
        else:
            new_appearance = design.appearances.add(binding_appearance_name)

        # Set the color properties
        if new_appearance.appearanceProperties:
            color_prop = new_appearance.appearanceProperties.itemById('Color')
            if color_prop:
                color_value = adsk.core.Color.create(0, 255, 0, 255)  # Default to green
                if color.lower() == 'red':
                    color_value = adsk.core.Color.create(255, 0, 0, 255)
                elif color.lower() == 'blue':
                    color_value = adsk.core.Color.create(0, 0, 255, 255)
                elif color.lower() == 'yellow':
                    color_value = adsk.core.Color.create(255, 255, 0, 255)

                color_prop.value = color_value

        body.appearance = new_appearance
        return True

    except Exception as e:
        app.log(f'Error setting body appearance: {str(e)}')
        import traceback
        app.log(traceback.format_exc())
        return False


def create_binding_bodies_with_planes(targetComp, fretboard_body, left_edge_line, right_edge_line):
    """Create binding bodies by splitting the fretboard with construction planes.

    Creates two construction planes perpendicular to the binding edge lines,
    then uses them to split the fretboard into 3 pieces.

    Args:
        targetComp: The target component
        fretboard_body: The fretboard body to split
        left_edge_line: The outer left edge line from the layout sketch
        right_edge_line: The outer right edge line from the layout sketch

    Returns:
        Tuple of (left_binding_body, right_binding_body, center_fretboard_body) or (None, None, None) on error
    """
    app = adsk.core.Application.get()

    try:
        # Create construction planes at 90 degrees from the sketch plane along the binding edge lines
        planes = targetComp.constructionPlanes

        # Get the sketch plane (XY plane) that contains the edge lines
        sketch_plane = left_edge_line.parentSketch.referencePlane

        # Create left binding plane - 90 degrees from sketch plane along the left edge line
        left_plane_input = planes.createInput()
        angle_value = adsk.core.ValueInput.createByReal(1.5707963267948966)  # π/2 radians = 90 degrees
        left_plane_input.setByAngle(left_edge_line, angle_value, sketch_plane)
        left_plane = planes.add(left_plane_input)
        left_plane.name = "Left Binding Plane"
        left_plane.isLightBulbOn = False

        # Create right binding plane - 90 degrees from sketch plane along the right edge line
        right_plane_input = planes.createInput()
        right_plane_input.setByAngle(right_edge_line, angle_value, sketch_plane)
        right_plane = planes.add(right_plane_input)
        right_plane.name = "Right Binding Plane"
        right_plane.isLightBulbOn = False

        # Split the fretboard with the left plane first
        split_features = targetComp.features.splitBodyFeatures

        split_input1 = split_features.createInput(fretboard_body, left_plane, True)
        split_feature1 = split_features.add(split_input1)

        left_body = None
        remaining_body = None

        if split_feature1 and split_feature1.bodies.count >= 2:
            # Find which body is the left binding (should be in positive Y)
            for i in range(split_feature1.bodies.count):
                body = split_feature1.bodies.item(i)
                bbox = body.boundingBox
                # Left binding should be mostly in positive Y
                if bbox.minPoint.y > 0:
                    left_body = body
                    left_body.name = "Left Binding"
                else:
                    remaining_body = body

        right_body = None
        center_body = None

        if remaining_body and right_plane:
            # Split the remaining body with the right plane
            split_input2 = split_features.createInput(remaining_body, right_plane, True)
            split_feature2 = split_features.add(split_input2)

            if split_feature2 and split_feature2.bodies.count >= 2:
                # Find which body is the right binding (should be in negative Y)
                # and which is the center fretboard (should be near Y=0)
                for i in range(split_feature2.bodies.count):
                    body = split_feature2.bodies.item(i)
                    bbox = body.boundingBox
                    # Right binding should be mostly in negative Y
                    if bbox.maxPoint.y < 0:
                        right_body = body
                        right_body.name = "Right Binding"
                    else:
                        # This is the center fretboard body
                        center_body = body

        return (left_body, right_body, center_body)

    except Exception as e:
        app.log(f'Error creating binding bodies with planes: {str(e)}')
        import traceback
        app.log(traceback.format_exc())
        return (None, None, None)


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
