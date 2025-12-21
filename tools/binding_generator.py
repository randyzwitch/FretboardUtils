"""Binding Generator Tool - Splits a fretboard to create binding pieces."""

import adsk.core
import adsk.fusion

from ..constants import BINDING_WIDTH_IN, CM_PER_INCH, UNIT_IMPERIAL
from ..unit_utils import get_unit_label
from ..body_utils import create_binding_bodies

app = adsk.core.Application.get()
ui = app.userInterface


class BindingCommandExecuteHandler(adsk.core.CommandEventHandler):
    """Handler for when the binding generator command is executed."""

    def __init__(self):
        super().__init__()

    def notify(self, args):
        try:
            command = args.firingEvent.sender
            inputs = command.commandInputs

            # Get input values
            binding_width_cm = adsk.core.ValueCommandInput.cast(inputs.itemById('binding_width')).value

            if binding_width_cm <= 0:
                ui.messageBox('Error: Binding width must be positive.')
                return

            # Get the active selection
            selection = adsk.core.SelectionCommandInput.cast(inputs.itemById('body_selection'))
            if selection.selectionCount == 0:
                ui.messageBox('Error: No body selected.')
                return

            selected_entity = selection.selection(0).entity

            # Get the body - could be a BRepBody directly or a component occurrence
            fretboard_body = None
            target_comp = None

            if isinstance(selected_entity, adsk.fusion.BRepBody):
                fretboard_body = selected_entity
                # Get the component that owns this body
                # Walk up the parent chain to find the component
                if fretboard_body.assemblyContext:
                    target_comp = fretboard_body.assemblyContext.component
                else:
                    # Body is in root component
                    design = adsk.fusion.Design.cast(app.activeProduct)
                    target_comp = design.rootComponent
            elif isinstance(selected_entity, adsk.fusion.Occurrence):
                target_comp = selected_entity.component
                # Get the first body from the component
                if target_comp.bRepBodies.count > 0:
                    fretboard_body = target_comp.bRepBodies.item(0)

            if not fretboard_body or not target_comp:
                ui.messageBox('Error: Could not find a valid body to split.')
                return

            # Create the binding bodies
            main_body, left_binding, right_binding = create_binding_bodies(
                target_comp, fretboard_body, binding_width_cm
            )

            if main_body and left_binding and right_binding:
                # Name the bodies appropriately
                original_name = fretboard_body.name
                main_body.name = original_name if original_name else "Fretboard"
                left_binding.name = f"{main_body.name} - Left Binding"
                right_binding.name = f"{main_body.name} - Right Binding"

                ui.messageBox('Binding created successfully!', 'Success')
            else:
                ui.messageBox('Failed to create binding. Check the log for details.', 'Error')

        except:  #pylint:disable=bare-except
            import traceback
            ui.messageBox(f'Failed:\n{traceback.format_exc()}')


class BindingCommandDestroyHandler(adsk.core.CommandEventHandler):
    """Handler for when the command is destroyed (dialog closed)."""

    def __init__(self):
        super().__init__()

    def notify(self, args):
        # Nothing to clean up
        pass


class BindingCommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    """Handler for when the binding generator command is created."""

    def __init__(self, handlers):
        super().__init__()
        self.handlers = handlers

    def notify(self, args):
        try:
            cmd = args.command
            cmd.isRepeatable = False

            # Add event handlers
            onExecute = BindingCommandExecuteHandler()
            cmd.execute.add(onExecute)
            self.handlers.append(onExecute)

            onDestroy = BindingCommandDestroyHandler()
            cmd.destroy.add(onDestroy)
            self.handlers.append(onDestroy)

            # Get the command inputs
            inputs = cmd.commandInputs

            # Get user's unit preference
            design = adsk.fusion.Design.cast(app.activeProduct)
            use_imperial = design.unitsManager.defaultLengthUnits == 'in'
            unit_type = UNIT_IMPERIAL if use_imperial else 'cm'

            # Body selection input
            body_selection = inputs.addSelectionInput('body_selection', 'Fretboard Body',
                                                     'Select the fretboard body to split')
            body_selection.addSelectionFilter('SolidBodies')
            body_selection.addSelectionFilter('Occurrences')
            body_selection.setSelectionLimits(1, 1)
            body_selection.tooltip = 'Select the fretboard body to create binding from'

            # Binding width input
            binding_width_input = inputs.addValueInput('binding_width', 'Binding Width',
                                                      'cm', adsk.core.ValueInput.createByReal(BINDING_WIDTH_IN * CM_PER_INCH))
            binding_width_input.unitType = unit_type
            binding_width_input.tooltip = 'Width of binding on each side'

        except:  #pylint:disable=bare-except
            import traceback
            ui.messageBox(f'Failed:\n{traceback.format_exc()}')


def register_binding_command(handlers):
    """Register the binding generator command.

    Args:
        handlers: List to store event handlers (keeps them in scope)

    Returns:
        The command definition
    """
    cmdDef = ui.commandDefinitions.addButtonDefinition(
        'luthiersToolkit_bindingGenerator',
        'Create Binding',
        'Split a fretboard body to create binding pieces',
        './Resources'
    )

    onCommandCreated = BindingCommandCreatedHandler(handlers)
    cmdDef.commandCreated.add(onCommandCreated)
    handlers.append(onCommandCreated)

    return cmdDef


def unregister_binding_command():
    """Unregister the binding generator command."""
    cmdDef = ui.commandDefinitions.itemById('luthiersToolkit_bindingGenerator')
    if cmdDef:
        cmdDef.deleteMe()
