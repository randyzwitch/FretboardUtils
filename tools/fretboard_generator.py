"""Fretboard Generator tool for Luthier's Toolkit."""

import os
import traceback
import time
import adsk.core
import adsk.fusion

from ..utils.math_utils import calculate_fret_positions
from ..utils.constants import (
    CM_PER_INCH,
    DEFAULT_NUT_WIDTH_IN, DEFAULT_BRIDGE_SPACING_IN, DEFAULT_SCALE_LENGTH_IN,
    DEFAULT_FRETBOARD_RADIUS_IN, DEFAULT_NUM_FRETS, DEFAULT_FRETBOARD_THICKNESS_IN,
    DEFAULT_FRET_TANG_WIDTH_IN,
    MIN_FRETS, MAX_FRETS, FRET_SPINNER_STEP,
    FRETBOARD_OVERHANG_IN, BINDING_WIDTH_IN, STRING_NUT_INSET_IN,
    UNIT_IMPERIAL, UNIT_METRIC, BINDING_COLOR
)
from ..utils.unit_utils import convert_value_for_display, get_unit_label
from ..utils.component_utils import get_or_create_component
from ..utils.parameter_utils import create_user_parameters
from ..utils.sketch_utils import (
    create_fretboard_layout_sketch, create_radius_arc_with_constraints, create_binding_profiles,
    create_fret_width_sketch
)
from ..utils.body_utils import (
    create_fretboard_body, create_binding_bodies_with_planes, set_body_appearance
)

app = adsk.core.Application.get()
ui = app.userInterface


def create_fretboard(nut_width: float, string_spacing_at_bridge: float,
                    number_of_frets: int, scale_length: float,
                    fretboard_radius_nut: float, fretboard_radius_end: float, fretboard_overhang: float,
                    string_nut_inset: float, binding_width: float, fretboard_thickness: float,
                    fret_tang_width: float,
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
        fretboard_thickness: Thickness of the fretboard in cm (internal units)
        fret_tang_width: Width of fret tang slots in cm (internal units)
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

    # Calculate string spacing and distances
    params = design.userParameters
    nut_string_spacing = nut_width - (2 * string_nut_inset)
    last_fret_distance = fret_positions[-1] if fret_positions else scale_length
    fretboard_end_distance = last_fret_distance + fretboard_overhang

    # Create the fretboard layout sketch with all construction lines and frets
    nut_line_ref, fretboard_end_line, width_at_fretboard_end_parallel = create_fretboard_layout_sketch(
        sketch, params, nut_width, string_spacing_at_bridge,
        scale_length, nut_string_spacing, fretboard_end_distance,
        fret_positions, fretboard_overhang
    )

    # Create binding profiles if binding width is specified
    left_inner_edge = None
    right_inner_edge = None
    if binding_width > 0:
        _, _, left_inner_edge, right_inner_edge = create_binding_profiles(
            sketch, nut_width, binding_width, fretboard_end_distance, width_at_fretboard_end_parallel
        )

    # Create the nut radius arc
    nut_arc = None
    if nut_line_ref:
        nut_arc = create_radius_arc_with_constraints(sketch_yz, nut_line_ref, nut_width,
                                                     fretboard_radius_nut, 0.0, 'fretboard_radius_nut')

    # Create a third sketch for the fretboard end radius arc
    end_arc = None
    fretboard_end_sketch = None
    try:
        # Create a construction plane at the fretboard end position
        planes = targetComp.constructionPlanes
        planeInput = planes.createInput()

        # Create an offset plane from the YZ plane at the fretboard end distance
        planeInput.setByOffset(yzPlane, adsk.core.ValueInput.createByReal(-fretboard_end_distance))
        fretboard_end_plane = planes.add(planeInput)
        fretboard_end_plane.name = "Fretboard End Plane"
        fretboard_end_plane.isLightBulbOn = False

        # Create sketch on the new construction plane
        fretboard_end_sketch = sketches.add(fretboard_end_plane)
        fretboard_end_sketch.name = "Fretboard End Radius Arc"

        # Create the fretboard end radius arc
        if fretboard_end_line:
            end_arc = create_radius_arc_with_constraints(fretboard_end_sketch, fretboard_end_line,
                                                         width_at_fretboard_end_parallel, fretboard_radius_end,
                                                         -fretboard_end_distance, 'fretboard_radius_end')

    except Exception as e:
        app.log(f'Warning: Could not create fretboard end radius arc: {str(e)}')

    # Create the 3D fretboard body by lofting between the sketches
    if nut_arc and end_arc and fretboard_end_sketch:
        fretboard_body = create_fretboard_body(targetComp, sketch_yz, fretboard_end_sketch, fretboard_thickness)
        if fretboard_body:
            fretboard_body.name = final_component_name

            # Create fret tang width sketch and project the fret construction lines
            fret_tang_width_sketch = None
            if fret_tang_width > 0:
                fret_tang_width_sketch = sketches.add(xyPlane)
                fret_tang_width_sketch.name = "Fret Tang Widths"

                # Find and project all fret construction lines (excluding bridge end line)
                fret_lines = []
                for line in sketch.sketchCurves.sketchLines:
                    # Find fret construction lines (perpendicular to centerline, construction lines)
                    if line.isConstruction:
                        start_x = line.startSketchPoint.geometry.x
                        start_y = line.startSketchPoint.geometry.y
                        end_x = line.endSketchPoint.geometry.x
                        end_y = line.endSketchPoint.geometry.y

                        # Check if this is a vertical line (fret line) by checking if X coords are same
                        # Exclude the bridge end line (which is at -scale_length distance)
                        if abs(start_x - end_x) < 0.0001 and abs(start_y + end_y) < 0.0001:
                            # This is a fret line (vertical and centered on Y axis)
                            # Skip the bridge end line by checking if it's at the scale length position
                            if abs(start_x + scale_length) > 0.0001:  # Not at -scale_length
                                fret_lines.append(line)

                # Project the fret lines into the new sketch
                if fret_lines:
                    entities_to_project = adsk.core.ObjectCollection.create()
                    for fret_line in fret_lines:
                        entities_to_project.add(fret_line)
                    projected_fret_lines = fret_tang_width_sketch.project(entities_to_project)

                    # Create fret tang width profiles using the projected lines
                    create_fret_width_sketch(
                        fret_tang_width_sketch, params, nut_string_spacing, string_spacing_at_bridge,
                        scale_length, fret_positions, fret_tang_width, projected_fret_lines
                    )
                else:
                    app.log('Warning: Could not find fret construction lines to project')

            # Create binding bodies if we have the edge lines
            if left_inner_edge and right_inner_edge and binding_width > 0:
                left_binding, right_binding, center_fretboard = create_binding_bodies_with_planes(
                    targetComp, fretboard_body, left_inner_edge, right_inner_edge
                )
                if left_binding and right_binding and center_fretboard:
                    left_binding.name = "Left Binding"
                    right_binding.name = "Right Binding"
                    center_fretboard.name = final_component_name

                    # Set binding bodies to the specified color
                    set_body_appearance(left_binding, BINDING_COLOR)
                    set_body_appearance(right_binding, BINDING_COLOR)
                else:
                    app.log('Warning: Could not create binding bodies')

            # Hide all sketches after the fretboard is created
            sketch.isLightBulbOn = False
            sketch_yz.isLightBulbOn = False
            if fret_tang_width_sketch:
                fret_tang_width_sketch.isLightBulbOn = False
            if fretboard_end_sketch:
                fretboard_end_sketch.isLightBulbOn = False
        else:
            app.log('Warning: Could not create fretboard body')

    else:
        app.log('Warning: Could not create body - missing sketch or arc references')


class FretboardCommandDestroyHandler(adsk.core.CommandEventHandler):
    """Handler for when the command is destroyed (dialog closed)."""

    def notify(self, eventArgs):
        try:
            # Command is being destroyed, nothing special to clean up for add-ins
            pass
        except:  #pylint:disable=bare-except
            app.log(f'Failed:\n{traceback.format_exc()}')


class FretboardCommandInputChangedHandler(adsk.core.InputChangedEventHandler):
    """Handler for when command inputs are changed."""

    def notify(self, eventArgs):
        try:
            cmd = eventArgs.firingEvent.sender
            inputs = cmd.commandInputs
            changed_input = eventArgs.input

            # Show/hide binding width based on include_binding checkbox
            if changed_input.id == 'include_binding':
                include_binding = adsk.core.BoolValueCommandInput.cast(changed_input)
                binding_width_input = adsk.core.ValueCommandInput.cast(inputs.itemById('binding_width'))
                if binding_width_input:
                    binding_width_input.isVisible = include_binding.value

        except:  #pylint:disable=bare-except
            app.log(f'Failed:\n{traceback.format_exc()}')


class FretboardCommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    """Handler for when the command is created."""

    def __init__(self):
        super().__init__()
        self.handlers = []

    def notify(self, eventArgs):
        try:
            cmd = eventArgs.command

            # Add handler for when the command is destroyed
            onDestroy = FretboardCommandDestroyHandler()
            cmd.destroy.add(onDestroy)
            self.handlers.append(onDestroy)

            # Add handler for when inputs are changed
            onInputChanged = FretboardCommandInputChangedHandler()
            cmd.inputChanged.add(onInputChanged)
            self.handlers.append(onInputChanged)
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

            fretboard_radius_nut_input = fretboard_inputs.addValueInput(
                'fretboard_radius_nut', 'Fretboard Radius (Nut)',
                'cm', adsk.core.ValueInput.createByReal(DEFAULT_FRETBOARD_RADIUS_IN * CM_PER_INCH)
            )
            fretboard_radius_nut_input.unitType = unit_type

            fretboard_radius_end_input = fretboard_inputs.addValueInput(
                'fretboard_radius_end', 'Fretboard Radius (End)',
                'cm', adsk.core.ValueInput.createByReal(DEFAULT_FRETBOARD_RADIUS_IN * CM_PER_INCH)
            )
            fretboard_radius_end_input.unitType = unit_type

            # Binding checkbox
            include_binding_input = fretboard_inputs.addBoolValueInput(
                'include_binding', 'Include Binding', True, '', BINDING_WIDTH_IN > 0
            )
            include_binding_input.tooltip = 'Create separate binding bodies on the edges'

            binding_width_input = fretboard_inputs.addValueInput('binding_width', 'Binding Width',
                               'cm', adsk.core.ValueInput.createByReal(BINDING_WIDTH_IN * CM_PER_INCH))
            binding_width_input.unitType = unit_type
            binding_width_input.tooltip = (
                'Width of binding on each side (distance fretboard edges extend beyond strings)'
            )
            binding_width_input.isVisible = include_binding_input.value

            # Optional Parameters Group
            advanced_group = inputs.addGroupCommandInput('advanced_group', 'Optional Parameters')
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

            fretboard_thickness_input = advanced_inputs.addValueInput('fretboard_thickness', 'Fretboard Thickness',
                               'cm', adsk.core.ValueInput.createByReal(DEFAULT_FRETBOARD_THICKNESS_IN * CM_PER_INCH))
            fretboard_thickness_input.unitType = unit_type
            fretboard_thickness_input.tooltip = 'Thickness of the fretboard body'

            fret_tang_width_input = advanced_inputs.addValueInput('fret_tang_width', 'Fret Tang Width',
                               'cm', adsk.core.ValueInput.createByReal(DEFAULT_FRET_TANG_WIDTH_IN * CM_PER_INCH))
            fret_tang_width_input.unitType = unit_type
            fret_tang_width_input.tooltip = 'Width of fret tang slots (distance between the two lines around each fret)'

            # Component Settings Group
            component_group = inputs.addGroupCommandInput('component_group', 'Component Settings')
            component_group.isExpanded = True
            component_group.isEnabledCheckBoxDisplayed = False
            component_inputs = component_group.children

            # Component name input
            component_name_input = component_inputs.addStringValueInput('component_name', 'Component Name', 'Fretboard')
            component_name_input.tooltip = 'Name for the fretboard component'

            # Overwrite existing component checkbox
            overwrite_input = component_inputs.addBoolValueInput(
                'overwrite_existing', 'Overwrite Existing Component', True, '', True
            )
            overwrite_input.tooltip = (
                'If checked, overwrites existing component with same name. '
                'If unchecked, appends timestamp to create new version.'
            )

            onExecute = FretboardCommandExecuteHandler()
            cmd.execute.add(onExecute)
            self.handlers.append(onExecute)

        except:  #pylint:disable=bare-except
            app.log(f'Failed:\n{traceback.format_exc()}')


class FretboardCommandExecuteHandler(adsk.core.CommandEventHandler):
    """Handler for when the command is executed."""

    def notify(self, eventArgs):
        try:
            cmd = eventArgs.command
            inputs = cmd.commandInputs

            design = adsk.fusion.Design.cast(app.activeProduct)
            units_mgr = design.unitsManager
            default_length_units = units_mgr.defaultLengthUnits
            use_imperial = default_length_units in ['in', 'ft']

            nut_width_cm = adsk.core.ValueCommandInput.cast(inputs.itemById('nut_width')).value
            bridge_spacing_cm = adsk.core.ValueCommandInput.cast(inputs.itemById('bridge_spacing')).value
            num_frets = adsk.core.IntegerSpinnerCommandInput.cast(inputs.itemById('num_frets')).value
            scale_length_cm = adsk.core.ValueCommandInput.cast(inputs.itemById('scale_length')).value
            fretboard_radius_nut_cm = adsk.core.ValueCommandInput.cast(inputs.itemById('fretboard_radius_nut')).value
            fretboard_radius_end_cm = adsk.core.ValueCommandInput.cast(inputs.itemById('fretboard_radius_end')).value
            fretboard_overhang_cm = adsk.core.ValueCommandInput.cast(inputs.itemById('fretboard_overhang')).value
            string_nut_inset_cm = adsk.core.ValueCommandInput.cast(inputs.itemById('string_nut_inset')).value
            include_binding = adsk.core.BoolValueCommandInput.cast(inputs.itemById('include_binding')).value
            binding_width_cm = adsk.core.ValueCommandInput.cast(inputs.itemById('binding_width')).value
            fretboard_thickness_cm = adsk.core.ValueCommandInput.cast(inputs.itemById('fretboard_thickness')).value
            fret_tang_width_cm = adsk.core.ValueCommandInput.cast(inputs.itemById('fret_tang_width')).value
            component_name = adsk.core.StringValueCommandInput.cast(inputs.itemById('component_name')).value
            overwrite_existing = adsk.core.BoolValueCommandInput.cast(inputs.itemById('overwrite_existing')).value

            if nut_width_cm <= 0 or bridge_spacing_cm <= 0 or num_frets <= 0 or scale_length_cm <= 0:
                ui.messageBox('Error: All values must be positive.')
                return

            if fretboard_thickness_cm <= 0:
                ui.messageBox('Error: Fretboard thickness must be positive.')
                return

            if fret_tang_width_cm <= 0:
                ui.messageBox('Error: Fret tang width must be positive.')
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

            # If binding is not enabled, set binding width to 0
            final_binding_width = binding_width_cm if include_binding else 0

            create_fretboard(nut_width_cm, bridge_spacing_cm, num_frets,
                           scale_length_cm, fretboard_radius_nut_cm, fretboard_radius_end_cm, fretboard_overhang_cm,
                           string_nut_inset_cm, final_binding_width, fretboard_thickness_cm, fret_tang_width_cm,
                           component_name.strip(), overwrite_existing)

            unit_label = get_unit_label(use_imperial)
            nut_width_display = convert_value_for_display(nut_width_cm, use_imperial)
            bridge_spacing_display = convert_value_for_display(bridge_spacing_cm, use_imperial)
            scale_length_display = convert_value_for_display(scale_length_cm, use_imperial)
            fretboard_radius_nut_display = convert_value_for_display(fretboard_radius_nut_cm, use_imperial)
            fretboard_radius_end_display = convert_value_for_display(fretboard_radius_end_cm, use_imperial)
            fretboard_thickness_display = convert_value_for_display(fretboard_thickness_cm, use_imperial)

            # Determine the actual component name that was created
            actual_component_name = component_name.strip()
            if not overwrite_existing:
                timestamp = int(time.time())
                actual_component_name = f"{component_name.strip()}_{timestamp}"

            ui.messageBox('Fretboard generated successfully!\n\n' +
                         f'Component: {actual_component_name}\n' +
                         'Parameters:\n' +
                         f'Nut width: {nut_width_display:.3f} {unit_label}\n' +
                         f'Bridge spacing: {bridge_spacing_display:.3f} {unit_label}\n' +
                         f'Number of frets: {num_frets}\n' +
                         f'Scale length: {scale_length_display:.3f} {unit_label}\n' +
                         f'Fretboard radius (nut): {fretboard_radius_nut_display:.3f} {unit_label}\n' +
                         f'Fretboard radius (end): {fretboard_radius_end_display:.3f} {unit_label}\n' +
                         f'Fretboard thickness: {fretboard_thickness_display:.3f} {unit_label}')

        except:  #pylint:disable=bare-except
            app.log(f'Failed:\n{traceback.format_exc()}')


def register_fretboard_command(handlers):
    """Register the fretboard generator command.

    Args:
        handlers: List to store event handlers to prevent garbage collection

    Returns:
        The command definition that was registered
    """
    # Register the command definition
    cmdDef = ui.commandDefinitions.itemById('luthiersToolkit_fretboardGenerator')
    if not cmdDef:
        icon_folder = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'Resources', 'FretboardGenerator')
        cmdDef = ui.commandDefinitions.addButtonDefinition(
            'luthiersToolkit_fretboardGenerator',
            'Fretboard Generator',
            'Generate a guitar fretboard with custom parameters',
            icon_folder
        )

    # Connect the command created event
    onCommandCreated = FretboardCommandCreatedHandler()
    cmdDef.commandCreated.add(onCommandCreated)
    handlers.append(onCommandCreated)

    return cmdDef


def unregister_fretboard_command():
    """Unregister the fretboard generator command."""
    cmdDef = ui.commandDefinitions.itemById('luthiersToolkit_fretboardGenerator')
    if cmdDef:
        cmdDef.deleteMe()
