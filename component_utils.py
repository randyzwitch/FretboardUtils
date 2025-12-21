"""Component management utilities for Fusion 360."""

import time


def get_or_create_component(rootComp, component_name: str, overwrite_existing: bool):
    """Find existing component or create new one.

    Args:
        rootComp: The root component to search/create in
        component_name: Base name for the component
        overwrite_existing: If True, reuse existing component; if False, create new with timestamp

    Returns:
        Tuple of (target_occurrence, final_component_name)
    """
    import adsk.core

    final_component_name = component_name
    target_occurrence = None

    if overwrite_existing:
        # Look for existing component with the same name
        for occ in rootComp.occurrences:
            if occ.component.name == component_name:
                target_occurrence = occ
                # Clear existing content in the component
                # Delete in the correct order: features first (they reference planes),
                # then construction planes, then sketches, then bodies
                comp = occ.component

                # Remove all features (these may reference construction planes)
                features = comp.features
                while features.count > 0:
                    try:
                        features.item(features.count - 1).deleteMe()
                    except:
                        break

                # Remove all construction planes
                while comp.constructionPlanes.count > 0:
                    try:
                        comp.constructionPlanes.item(comp.constructionPlanes.count - 1).deleteMe()
                    except:
                        break

                # Remove all sketches
                while comp.sketches.count > 0:
                    try:
                        comp.sketches.item(comp.sketches.count - 1).deleteMe()
                    except:
                        break

                # Remove all bodies
                while comp.bRepBodies.count > 0:
                    try:
                        comp.bRepBodies.item(comp.bRepBodies.count - 1).deleteMe()
                    except:
                        break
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
