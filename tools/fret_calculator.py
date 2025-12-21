"""Fret Calculator tool for Luthier's Toolkit."""

import traceback
import adsk.core
import adsk.fusion

from ..utils.math_utils import calculate_fret_positions
from ..utils.parameter_utils import create_user_parameters
from ..utils.constants import (
    CM_PER_INCH,
    DEFAULT_NUT_WIDTH_IN, DEFAULT_BRIDGE_SPACING_IN, DEFAULT_SCALE_LENGTH_IN,
    DEFAULT_FRETBOARD_RADIUS_IN, DEFAULT_NUM_FRETS,
    MIN_FRETS, MAX_FRETS, FRET_SPINNER_STEP,
    FRETBOARD_OVERHANG_IN, BINDING_WIDTH_IN, STRING_NUT_INSET_IN,
    UNIT_IMPERIAL, UNIT_METRIC
)
from ..utils.unit_utils import convert_value_for_display, get_unit_label

app = adsk.core.Application.get()
ui = app.userInterface


class FretCalculatorCommandDestroyHandler(adsk.core.CommandEventHandler):
    """Handler for when the command is destroyed (dialog closed)."""

    def __init__(self):
        super().__init__()

    def notify(self, eventArgs):
        try:
            # Command is being destroyed, nothing special to clean up for add-ins
            pass
        except:  #pylint:disable=bare-except
            app.log(f'Failed:\n{traceback.format_exc()}')


class FretCalculatorCommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    """Handler for when the command is created."""

    def __init__(self):
        super().__init__()
        self.handlers = []

    def notify(self, eventArgs):
        try:
            cmd = eventArgs.command

            # Add handler for when the command is destroyed
            onDestroy = FretCalculatorCommandDestroyHandler()
            cmd.destroy.add(onDestroy)
            self.handlers.append(onDestroy)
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

            binding_width_input = advanced_inputs.addValueInput('binding_width', 'Binding Width',
                               'cm', adsk.core.ValueInput.createByReal(BINDING_WIDTH_IN * CM_PER_INCH))
            binding_width_input.unitType = unit_type
            binding_width_input.tooltip = 'Width of binding on each side (distance fretboard edges extend beyond strings)'

            onExecute = FretCalculatorCommandExecuteHandler()
            cmd.execute.add(onExecute)
            self.handlers.append(onExecute)

        except:  #pylint:disable=bare-except
            app.log(f'Failed:\n{traceback.format_exc()}')


class FretCalculatorCommandExecuteHandler(adsk.core.CommandEventHandler):
    """Handler for when the command is executed."""

    def __init__(self):
        super().__init__()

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
            binding_width_cm = adsk.core.ValueCommandInput.cast(inputs.itemById('binding_width')).value

            if nut_width_cm <= 0 or bridge_spacing_cm <= 0 or num_frets <= 0 or scale_length_cm <= 0:
                ui.messageBox('Error: All values must be positive.')
                return

            if fretboard_overhang_cm < 0:
                ui.messageBox('Error: Fretboard overhang must be non-negative.')
                return

            if string_nut_inset_cm < 0 or binding_width_cm < 0:
                ui.messageBox('Error: String nut inset and binding width must be non-negative.')
                return

            # Calculate fret positions
            fret_positions = calculate_fret_positions(scale_length_cm, num_frets)

            # Create user parameters
            create_user_parameters(design, nut_width_cm, bridge_spacing_cm, scale_length_cm,
                                  fretboard_radius_nut_cm, fretboard_radius_end_cm, num_frets,
                                  binding_width_cm, string_nut_inset_cm, fretboard_overhang_cm, fret_positions)

            unit_label = get_unit_label(use_imperial)
            scale_length_display = convert_value_for_display(scale_length_cm, use_imperial)

            ui.messageBox(f'Fret parameters created successfully!\n\n' +
                         f'Scale length: {scale_length_display:.3f} {unit_label}\n' +
                         f'Number of frets: {num_frets}\n\n' +
                         f'User parameters have been added to your design.\n' +
                         f'Check the "Modify > Change Parameters" menu to view them.')

        except:  #pylint:disable=bare-except
            app.log(f'Failed:\n{traceback.format_exc()}')


def register_fret_calculator_command(handlers):
    """Register the fret calculator command.

    Args:
        handlers: List to store event handlers to prevent garbage collection

    Returns:
        The command definition that was registered
    """
    # Register the command definition
    cmdDef = ui.commandDefinitions.itemById('luthiersToolkit_fretCalculator')
    if not cmdDef:
        import os
        icon_folder = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'Resources', 'FretCalculator')
        cmdDef = ui.commandDefinitions.addButtonDefinition(
            'luthiersToolkit_fretCalculator',
            'Fret Calculator',
            'Calculate and create fret position parameters without generating geometry',
            icon_folder
        )

    # Connect the command created event
    onCommandCreated = FretCalculatorCommandCreatedHandler()
    cmdDef.commandCreated.add(onCommandCreated)
    handlers.append(onCommandCreated)

    return cmdDef


def unregister_fret_calculator_command():
    """Unregister the fret calculator command."""
    cmdDef = ui.commandDefinitions.itemById('luthiersToolkit_fretCalculator')
    if cmdDef:
        cmdDef.deleteMe()
