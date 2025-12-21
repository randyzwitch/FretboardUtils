"""Luthier's Toolkit - Main module for the add-in.

A collection of tools for guitar and instrument building in Fusion 360.
"""

import traceback
import adsk.core
import adsk.fusion

from .tools.fretboard_generator import register_fretboard_command, unregister_fretboard_command
from .tools.fret_calculator import register_fret_calculator_command, unregister_fret_calculator_command
from .debug.plane_inspector import register_plane_inspector_command, unregister_plane_inspector_command

app = adsk.core.Application.get()
ui = app.userInterface

# Global list to keep event handlers in scope
handlers = []


def run(context):
    """Called when the add-in is started (loaded)."""
    try:
        # Get or create the Luthier's Toolkit panel
        workspace = ui.workspaces.itemById('FusionSolidEnvironment')
        all_panels = workspace.toolbarPanels

        # Try to get existing panel or create new one
        panel = all_panels.itemById('LuthiersToolkitPanel')
        if not panel:
            panel = all_panels.add('LuthiersToolkitPanel', "Luthier's Toolkit", 'SolidCreatePanel', False)

        # Register all tools
        fretboard_cmd = register_fretboard_command(handlers)
        fret_calc_cmd = register_fret_calculator_command(handlers)
        plane_inspector_cmd = register_plane_inspector_command(handlers)

        # Add fretboard command to the panel (promoted - shows as main icon)
        fretboard_control = panel.controls.itemById('luthiersToolkit_fretboardGenerator')
        if not fretboard_control:
            fretboard_control = panel.controls.addCommand(fretboard_cmd)
            fretboard_control.isPromoted = True
            fretboard_control.isPromotedByDefault = True

        # Add fret calculator command to the panel (not promoted - shows in dropdown only)
        fret_calc_control = panel.controls.itemById('luthiersToolkit_fretCalculator')
        if not fret_calc_control:
            fret_calc_control = panel.controls.addCommand(fret_calc_cmd)
            fret_calc_control.isPromoted = False

        # Add plane inspector command to the panel (not promoted - shows in dropdown only)
        plane_inspector_control = panel.controls.itemById('luthiersToolkit_planeInspector')
        if not plane_inspector_control:
            plane_inspector_control = panel.controls.addCommand(plane_inspector_cmd)
            plane_inspector_control.isPromoted = False

    except:  #pylint:disable=bare-except
        ui.messageBox(f"Failed to start Luthier's Toolkit:\n{traceback.format_exc()}")


def stop(context):
    """Called when the add-in is stopped (unloaded)."""
    try:
        # Remove the panel
        workspace = ui.workspaces.itemById('FusionSolidEnvironment')
        panel = workspace.toolbarPanels.itemById('LuthiersToolkitPanel')
        if panel:
            panel.deleteMe()

        # Unregister commands
        unregister_fretboard_command()
        unregister_fret_calculator_command()
        unregister_plane_inspector_command()

        # Clear handlers
        handlers.clear()

    except:  #pylint:disable=bare-except
        ui.messageBox(f"Failed to stop Luthier's Toolkit:\n{traceback.format_exc()}")
