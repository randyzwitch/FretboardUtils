"""Debug utility to inspect sketch constraints."""

import adsk.core
import adsk.fusion

app = adsk.core.Application.get()
ui = app.userInterface


def log_sketch_constraints(sketch, label=""):
    """Log all constraints in a sketch to the text commands window.

    Args:
        sketch: The Sketch object to inspect
        label: Optional label to identify this constraint snapshot
    """
    app.log(f"\n{'='*60}")
    app.log(f"SKETCH CONSTRAINTS {label}")
    app.log(f"{'='*60}")

    app.log(f"\nSketch: {sketch.name}")
    app.log(f"Sketch is on: {sketch.referencePlane.name if hasattr(sketch.referencePlane, 'name') else 'Construction Plane'}")

    # Log geometric constraints
    geom_count = sketch.geometricConstraints.count
    app.log(f"\n--- GEOMETRIC CONSTRAINTS ({geom_count}) ---")

    for i in range(geom_count):
        constraint = sketch.geometricConstraints.item(i)

        # Get constraint type
        constraint_type = constraint.objectType.split('::')[-1]

        app.log(f"\n[{i}] {constraint_type}")

        # Try to get geometry information
        try:
            if hasattr(constraint, 'line'):
                app.log(f"    Line: {constraint.line}")
            if hasattr(constraint, 'point'):
                app.log(f"    Point: {constraint.point}")
            if hasattr(constraint, 'entity'):
                entity = constraint.entity
                entity_type = entity.objectType.split('::')[-1]
                app.log(f"    Entity: {entity_type}")
            if hasattr(constraint, 'entityOne'):
                entity_one = constraint.entityOne
                entity_one_type = entity_one.objectType.split('::')[-1]
                app.log(f"    Entity One: {entity_one_type}")
            if hasattr(constraint, 'entityTwo'):
                entity_two = constraint.entityTwo
                entity_two_type = entity_two.objectType.split('::')[-1]
                app.log(f"    Entity Two: {entity_two_type}")
        except:
            app.log(f"    (Could not retrieve geometry details)")

    # Log dimensional constraints
    dim_count = sketch.sketchDimensions.count
    app.log(f"\n--- DIMENSIONAL CONSTRAINTS ({dim_count}) ---")

    for i in range(dim_count):
        dimension = sketch.sketchDimensions.item(i)

        dim_type = dimension.objectType.split('::')[-1]

        try:
            param = dimension.parameter
            app.log(f"\n[{i}] {dim_type}")
            app.log(f"    Expression: {param.expression}")
            app.log(f"    Value: {param.value} {param.unit}")
        except:
            app.log(f"\n[{i}] {dim_type} (Could not retrieve parameter)")

    app.log(f"\n{'='*60}\n")


def compare_sketches(sketch1, sketch2, label1="Before", label2="After"):
    """Compare constraints between two sketches or the same sketch at different times.

    Args:
        sketch1: First sketch to compare
        sketch2: Second sketch to compare
        label1: Label for first sketch
        label2: Label for second sketch
    """
    app.log(f"\n{'='*60}")
    app.log(f"CONSTRAINT COMPARISON: {label1} vs {label2}")
    app.log(f"{'='*60}")

    geom1 = sketch1.geometricConstraints.count
    geom2 = sketch2.geometricConstraints.count

    dim1 = sketch1.sketchDimensions.count
    dim2 = sketch2.sketchDimensions.count

    app.log(f"\nGeometric Constraints: {geom1} -> {geom2} (Δ {geom2 - geom1})")
    app.log(f"Dimensional Constraints: {dim1} -> {dim2} (Δ {dim2 - dim1})")

    if geom2 > geom1:
        app.log(f"\nNEW GEOMETRIC CONSTRAINTS:")
        for i in range(geom1, geom2):
            constraint = sketch2.geometricConstraints.item(i)
            constraint_type = constraint.objectType.split('::')[-1]
            app.log(f"  [{i}] {constraint_type}")

    if dim2 > dim1:
        app.log(f"\nNEW DIMENSIONAL CONSTRAINTS:")
        for i in range(dim1, dim2):
            dimension = sketch2.sketchDimensions.item(i)
            dim_type = dimension.objectType.split('::')[-1]
            try:
                param = dimension.parameter
                app.log(f"  [{i}] {dim_type}: {param.expression} = {param.value}")
            except:
                app.log(f"  [{i}] {dim_type}")

    app.log(f"\n{'='*60}\n")


def inspect_active_sketch():
    """Inspect the currently active sketch and log its constraints.

    Run this command after manually constraining a sketch to see what was applied.
    """
    design = adsk.fusion.Design.cast(app.activeProduct)
    if not design:
        ui.messageBox('No active design. Please open a design first.')
        return

    rootComp = design.rootComponent

    # Find all sketches and log their constraint counts
    app.log(f"\n{'='*60}")
    app.log("ALL SKETCHES IN DESIGN")
    app.log(f"{'='*60}\n")

    for i in range(rootComp.sketches.count):
        sketch = rootComp.sketches.item(i)
        geom_count = sketch.geometricConstraints.count
        dim_count = sketch.sketchDimensions.count
        app.log(f"[{i}] {sketch.name}: {geom_count} geometric, {dim_count} dimensional")

    app.log("\n")

    # If user has something selected, try to find the sketch
    if ui.activeSelections.count > 0:
        for i in range(ui.activeSelections.count):
            selection = ui.activeSelections.item(i)
            entity = selection.entity

            # Check if it's a sketch entity
            if hasattr(entity, 'parentSketch') and entity.parentSketch:
                sketch = entity.parentSketch
                log_sketch_constraints(sketch, f"- Selected Entity's Sketch ({sketch.name})")
                return

    # Otherwise, ask user to specify which sketch
    ui.messageBox(
        'Please select a sketch entity (arc, line, etc.) to inspect its parent sketch.\n\n'
        'Or check the Text Commands window for a list of all sketches.',
        'Inspect Sketch Constraints'
    )


def run(context):
    """Entry point for the script."""
    try:
        inspect_active_sketch()
    except:
        import traceback
        ui.messageBox(f'Failed:\n{traceback.format_exc()}')