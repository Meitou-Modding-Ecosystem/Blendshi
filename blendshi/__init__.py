# Blendshi: make Kenshi armour in Blender. The Kenshi tab in the 3D view's sidebar (N) builds the rig from your Kenshi install (the game's man,
# his skeleton and animations), binds armour pieces to the skeleton (bind.py) and exports them for the conversion to the game's meshes.
import bpy
from bpy.props import StringProperty
from . import bind, export, game, rig


def prefs(context=None):
    addon = (context or bpy.context).preferences.addons.get(__package__)
    return addon.preferences if addon else None


def kenshi_folder(context=None):
    p = prefs(context)
    return game.find(p.kenshi if p else '')


class BlendshiPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__
    kenshi: StringProperty(name='Kenshi folder', subtype='DIR_PATH',
        description='Your Kenshi install (the folder with kenshi_x64.exe). Left empty, Blendshi looks in KENSHI_PATH, Steam\'s libraries and the '
                    'usual GOG folders')

    def draw(self, context):
        self.layout.prop(self, 'kenshi')
        found = game.find(self.kenshi)
        self.layout.label(text=f'Reading: {found}' if found else 'No Kenshi install found: set its folder', icon='CHECKMARK' if found else 'ERROR')


class BLENDSHI_OT_build_rig(bpy.types.Operator):
    bl_idname = 'blendshi.build_rig'; bl_label = 'Build the rig'; bl_options = {'REGISTER', 'UNDO'}
    bl_description = ('Adds the game\'s man, his skeleton, the T-pose, the A-pose and the game\'s animations to this file, read from your Kenshi '
                      'install. Use a new, empty file (delete the cube)')
    body: StringProperty(name='Body .glb', subtype='FILE_PATH', default='',
        description='Optional: a .glb of the man with the game\'s skeleton (the Meshy kit\'s) to use instead of the game\'s own body')

    def execute(self, context):
        kenshi = kenshi_folder(context)
        if not kenshi:
            self.report({'ERROR'}, 'No Kenshi install found: set its folder in Blendshi\'s preferences (Edit > Preferences > Add-ons)'); return {'CANCELLED'}
        try: rig.build(kenshi, bpy.path.abspath(self.body) if self.body else None)
        except (RuntimeError, ValueError, OSError) as e: self.report({'ERROR'}, str(e)); return {'CANCELLED'}
        self.report({'INFO'}, f'Built the rig from {kenshi}'); return {'FINISHED'}


class BLENDSHI_OT_export(bpy.types.Operator):
    bl_idname = 'blendshi.export'; bl_label = 'Export pieces'
    bl_description = ('Writes each bound piece as <piece>.json (its triangles and weights in the game\'s bind pose) and <piece>.glb (its '
                      'material and textures) into a folder')
    directory: StringProperty(subtype='DIR_PATH')
    selected: bpy.props.BoolProperty(name='Selected pieces only', default=False)
    filter_folder: bpy.props.BoolProperty(default=True, options={'HIDDEN'})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self); return {'RUNNING_MODAL'}

    def execute(self, context):
        if not export.pieces(): self.report({'ERROR'}, 'No bound pieces: bind them first'); return {'CANCELLED'}
        only = set(context.selected_objects) if self.selected else None
        for line in export.export(bpy.path.abspath(self.directory), only): self.report({'INFO'}, line)
        return {'FINISHED'}


class BLENDSHI_PT_rig(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'; bl_region_type = 'UI'; bl_category = 'Kenshi'; bl_label = 'Rig and export'

    def draw(self, context):
        c = self.layout.column()
        if not bind.skeleton():
            kenshi = kenshi_folder(context)
            c.label(text=f'Kenshi: {kenshi}' if kenshi else 'Kenshi not found: set it in preferences', icon='NONE' if kenshi else 'ERROR')
            c.operator('blendshi.build_rig')
            return
        c.operator('blendshi.export', text='Export pieces')


CLASSES = (BlendshiPreferences, BLENDSHI_OT_build_rig, BLENDSHI_OT_export, BLENDSHI_PT_rig)


def register():
    for c in CLASSES: bpy.utils.register_class(c)
    bind.register()


def unregister():
    bind.unregister()
    for c in reversed(CLASSES): bpy.utils.unregister_class(c)
