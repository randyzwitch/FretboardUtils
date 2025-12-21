"""Plane Inspector tool - Select a construction plane to see its specifications."""

import traceback
import adsk.core
import adsk.fusion

app = adsk.core.Application.get()
ui = app.userInterface


class PlaneInspectorCommandExecuteHandler(adsk.core.CommandEventHandler):
    """Handler for when the command is executed."""

    def __init__(self):
        super().__init__()

    def notify(self, eventArgs):
        try:
            cmd = eventArgs.command
            inputs = cmd.commandInputs

            # Get the selected plane
            selection_input = inputs.itemById('plane_selection')
            if selection_input.selectionCount == 0:
                ui.messageBox('No plane selected.')
                return

            selected_entity = selection_input.selection(0).entity

            # Try to get construction plane
            construction_plane = None
            if hasattr(selected_entity, 'objectType'):
                if selected_entity.objectType == adsk.fusion.ConstructionPlane.classType():
                    construction_plane = adsk.fusion.ConstructionPlane.cast(selected_entity)
                elif selected_entity.objectType == adsk.fusion.BRepFace.classType():
                    ui.messageBox('You selected a face, not a construction plane. Please select a construction plane.')
                    return

            if not construction_plane:
                ui.messageBox('Selected entity is not a construction plane.')
                return

            # Get plane geometry
            plane_geometry = construction_plane.geometry

            # Build detailed info string
            info = f'Construction Plane: {construction_plane.name}\n\n'
            info += '=== Plane Geometry ===\n'
            info += f'Origin: ({plane_geometry.origin.x:.6f}, {plane_geometry.origin.y:.6f}, {plane_geometry.origin.z:.6f}) cm\n'
            info += f'Normal: ({plane_geometry.normal.x:.6f}, {plane_geometry.normal.y:.6f}, {plane_geometry.normal.z:.6f})\n'
            info += f'U Direction: ({plane_geometry.uDirection.x:.6f}, {plane_geometry.uDirection.y:.6f}, {plane_geometry.uDirection.z:.6f})\n'
            info += f'V Direction: ({plane_geometry.vDirection.x:.6f}, {plane_geometry.vDirection.y:.6f}, {plane_geometry.vDirection.z:.6f})\n\n'

            # Get creation definition if available
            info += '=== Creation Method ===\n'
            definition = construction_plane.definition

            if definition:
                def_type = definition.objectType
                info += f'Type: {def_type}\n'

                # Try to get specific definition details based on type
                if 'PlaneByOffsetDefinition' in def_type:
                    offset_def = adsk.fusion.ConstructionPlaneByOffsetDefinition.cast(definition)
                    if offset_def:
                        info += f'Offset Distance: {offset_def.offset.value:.6f} cm\n'
                        info += f'Base Plane: {offset_def.planarEntity.name if hasattr(offset_def.planarEntity, "name") else "N/A"}\n'

                elif 'PlaneByAngleDefinition' in def_type or 'PlaneAtAngleDefinition' in def_type:
                    angle_def = adsk.fusion.ConstructionPlaneAtAngleDefinition.cast(definition)
                    if angle_def:
                        info += f'Angle: {angle_def.angle.value * 180 / 3.14159:.2f} degrees\n'
                        info += f'Angle (radians): {angle_def.angle.value:.6f}\n'

                        # Get the linear entity (line or edge)
                        if hasattr(angle_def, 'linearEntity') and angle_def.linearEntity:
                            linear_entity = angle_def.linearEntity
                            if hasattr(linear_entity, 'name'):
                                info += f'Linear Entity: {linear_entity.name}\n'
                            info += f'Linear Entity Type: {linear_entity.objectType}\n'

                        # Get the planar entity (base plane)
                        if hasattr(angle_def, 'planarEntity') and angle_def.planarEntity:
                            planar_entity = angle_def.planarEntity
                            if hasattr(planar_entity, 'name'):
                                info += f'Base Plane: {planar_entity.name}\n'
                            info += f'Base Plane Type: {planar_entity.objectType}\n'

                elif 'PlaneByTwoEdgesDefinition' in def_type:
                    info += 'Created by two edges\n'

                elif 'PlaneByThreePointsDefinition' in def_type:
                    three_pt_def = adsk.fusion.ConstructionPlaneByThreePointsDefinition.cast(definition)
                    if three_pt_def:
                        info += 'Created by three points:\n'
                        pt1 = three_pt_def.pointEntityOne
                        pt2 = three_pt_def.pointEntityTwo
                        pt3 = three_pt_def.pointEntityThree

                        # Try to get point names/locations
                        if hasattr(pt1, 'name'):
                            info += f'  Point 1: {pt1.name}\n'
                        if hasattr(pt2, 'name'):
                            info += f'  Point 2: {pt2.name}\n'
                        if hasattr(pt3, 'name'):
                            info += f'  Point 3: {pt3.name}\n'

                elif 'PlaneTangentAtPointDefinition' in def_type:
                    info += 'Created tangent at point\n'

                elif 'PlaneMidplaneDefinition' in def_type:
                    info += 'Created as midplane\n'

                else:
                    info += f'Definition type: {def_type}\n'
            else:
                info += 'Definition not available (built-in plane)\n'

            # Log to console and show in message box
            app.log('\n' + '='*60)
            app.log(info)
            app.log('='*60 + '\n')

            ui.messageBox(info, 'Plane Inspector')

        except:  #pylint:disable=bare-except
            app.log(f'Failed:\n{traceback.format_exc()}')


class PlaneInspectorCommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    """Handler for when the command is created."""

    def __init__(self):
        super().__init__()
        self.handlers = []

    def notify(self, eventArgs):
        try:
            cmd = eventArgs.command
            inputs = cmd.commandInputs

            # Add selection input for construction planes
            selection_input = inputs.addSelectionInput('plane_selection', 'Select Plane',
                                                       'Select a construction plane to inspect')
            selection_input.addSelectionFilter('ConstructionPlanes')
            selection_input.setSelectionLimits(1, 1)

            # Add execute handler
            onExecute = PlaneInspectorCommandExecuteHandler()
            cmd.execute.add(onExecute)
            self.handlers.append(onExecute)

        except:  #pylint:disable=bare-except
            app.log(f'Failed:\n{traceback.format_exc()}')


def register_plane_inspector_command(handlers):
    """Register the plane inspector command.

    Args:
        handlers: List to store event handlers to prevent garbage collection

    Returns:
        The command definition that was registered
    """
    # Register the command definition
    cmdDef = ui.commandDefinitions.itemById('luthiersToolkit_planeInspector')
    if not cmdDef:
        cmdDef = ui.commandDefinitions.addButtonDefinition(
            'luthiersToolkit_planeInspector',
            'Plane Inspector',
            'Select a construction plane to see its specifications'
        )

    # Connect the command created event
    onCommandCreated = PlaneInspectorCommandCreatedHandler()
    cmdDef.commandCreated.add(onCommandCreated)
    handlers.append(onCommandCreated)

    return cmdDef


def unregister_plane_inspector_command():
    """Unregister the plane inspector command."""
    cmdDef = ui.commandDefinitions.itemById('luthiersToolkit_planeInspector')
    if cmdDef:
        cmdDef.deleteMe()
