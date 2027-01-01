# Blendshi: make Kenshi armour in Blender. The Kenshi tab in the 3D view's sidebar (N) builds the rig from your Kenshi install (the game's man,
# his skeleton and animations), binds armour pieces to the skeleton (bind.py), exports them as the game's meshes and textures (convert.py),
# puts a character's worn items from the game on the rig to animate around (look.py), checks them through a clip (check.py), writes clips for the
# game (clip_export.py), hands a body bound here to Kenshi Races' race import (race.py) and lays tattoos on a mesh's texture (tattoo.py).
import bpy, os, re, tempfile, shutil
from bpy.props import BoolProperty, EnumProperty, StringProperty
from . import bake, bind, check, clip_export, clip_import, convert, export, game, helpers, look, race, rig, tattoo, woman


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
    motionlab: StringProperty(name='Motion Lab folder', subtype='DIR_PATH',
        description='PZA\'s Kenshi Motion Lab, for Export clip to Kenshi: the folder holding its motionlab package (a clone of the repo). Left '
                    'empty, Blendshi looks in MOTIONLAB, PZA_MOTIONLAB and the installed Motion Lab add-on')
    extra_clips: StringProperty(name='Extra clip files', default='',
        description='Kenshi animation files (.skeleton) whose clips come with each rig built, split by ; (a mod\'s, such as Kenshi Animations\' '
                    'kenshiraces_anims_male.skeleton). They stay on this computer: only the .blend gets the clips')

    def draw(self, context):
        self.layout.prop(self, 'kenshi')
        found = game.find(self.kenshi)
        self.layout.label(text=f'Reading: {found}' if found else 'No Kenshi install found: set its folder', icon='CHECKMARK' if found else 'ERROR')
        self.layout.prop(self, 'extra_clips')
        self.layout.prop(self, 'motionlab')
        lab = clip_export.find(self.motionlab)
        self.layout.label(text=f'Motion Lab: {lab}' if lab else 'No Motion Lab found: Export clip to Kenshi needs it',
                          icon='CHECKMARK' if lab else 'INFO')
        found = race.find_fitter()
        problem = race.fitter_problem(found)
        self.layout.label(text=problem or f'Race fitter: {found[1]}', icon='INFO' if problem else 'CHECKMARK')


class BLENDSHI_OT_build_rig(bpy.types.Operator):
    bl_idname = 'blendshi.build_rig'; bl_label = 'Build the rig'; bl_options = {'REGISTER', 'UNDO'}
    bl_description = ('Adds the game\'s man and woman, their skeletons, T-poses, A-poses and the game\'s animations to this file, read from your '
                      'Kenshi install, and the clips of the Extra clip files in the preferences. Use a new, empty file (delete the cube)')
    body: StringProperty(name='Body .glb', subtype='FILE_PATH', default='',
        description='Optional: a .glb of the man with the game\'s skeleton (the Meshy kit\'s) to use instead of the game\'s own body')

    def execute(self, context):
        kenshi = kenshi_folder(context)
        if not kenshi:
            self.report({'ERROR'}, 'No Kenshi install found: set its folder in Blendshi\'s preferences (Edit > Preferences > Add-ons)'); return {'CANCELLED'}
        try: man = rig.build(kenshi, bpy.path.abspath(self.body) if self.body else None)
        except (RuntimeError, ValueError, OSError) as e: self.report({'ERROR'}, str(e)); return {'CANCELLED'}
        p = prefs(context)
        if p and p.extra_clips: clip_import.load_extra(p.extra_clips, kenshi, man, log=lambda line: self.report({'INFO'}, line))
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


class BLENDSHI_OT_to_kenshi(bpy.types.Operator):
    bl_idname = 'blendshi.to_kenshi'; bl_label = 'Export to Kenshi'
    bl_description = ('Writes the bound pieces as one worn item for the game: <name>_male.mesh and <name>_female.mesh on the game\'s skeletons, '
                      'and <name>_d.dds and <name>_n.dds, their textures side by side')
    directory: StringProperty(subtype='DIR_PATH')
    filter_folder: BoolProperty(default=True, options={'HIDDEN'})
    item: StringProperty(name='Item name', default='my_armour', description='The files\' name: <name>_male.mesh and so on. Letters, digits and _')
    size: EnumProperty(name='Texture size', default='2048', items=[(s, s, f'Each model\'s textures at most {s} pixels a side') for s in ('512', '1024', '2048', '4096')])
    selected: BoolProperty(name='Selected pieces only', default=True,
        description='On: the selected bound pieces make the item. Off: every bound piece in the file')
    glow: EnumProperty(name='Glowing glass', default='NONE', items=[('NONE', 'None', 'No glow'),
        ('LENSES', 'Green lenses', 'Deep green patches of the colour map glow (give the item\'s material type 4, EMISSIVE)'),
        ('VIALS', 'Yellow-green vials', 'Bright yellow-green patches glow (give the item\'s material type 4, EMISSIVE)')])
    glow_alpha: bpy.props.IntProperty(name='Glow', default=170, min=128, max=254,
        description='The glass\'s alpha in the normal map: lower glows more. Lenses 170, vials 190')

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self); return {'RUNNING_MODAL'}

    def execute(self, context):
        kenshi = kenshi_folder(context)
        if not kenshi: self.report({'ERROR'}, 'No Kenshi install found: set its folder in Blendshi\'s preferences'); return {'CANCELLED'}
        only = set(context.selected_objects) if self.selected else None
        chosen = [o for o in export.pieces() if only is None or o in only]
        if not chosen: self.report({'ERROR'}, 'No bound pieces' + (' selected' if self.selected else '') + ': bind them first'); return {'CANCELLED'}
        if not re.fullmatch(r'\w+', self.item): self.report({'ERROR'}, 'Item name: letters, digits and _ only'); return {'CANCELLED'}
        work = tempfile.mkdtemp(prefix='blendshi-')
        try:
            export.export(work, set(chosen))
            pieces = [(os.path.join(work, o.name + '.json'), os.path.join(work, o.name + '.glb')) for o in chosen]
            convert.convert(self.item, bpy.path.abspath(self.directory), int(self.size), pieces, kenshi, log=lambda line: self.report({'INFO'}, line),
                            glow=None if self.glow == 'NONE' else self.glow.lower(), glow_alpha=self.glow_alpha)
        except ValueError as e: self.report({'ERROR'}, str(e)); return {'CANCELLED'}
        finally: shutil.rmtree(work, ignore_errors=True)
        return {'FINISHED'}


class BLENDSHI_OT_load_fit(bpy.types.Operator):
    bl_idname = 'blendshi.load_fit'; bl_label = 'Load fitted piece'; bl_options = {'REGISTER', 'UNDO'}
    bl_description = ('Adds a piece fitted from a spec (scripts/fit.py\'s .json) as a mesh skinned to the skeleton with its weights, in the '
                      'model\'s material, to paint its weights by hand. Pick the .json; its model is the .glb named in Model')
    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default='*.json', options={'HIDDEN'})
    model: StringProperty(name='Model .glb', subtype='FILE_PATH', description='The model the piece was fitted from (its material)')

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self); return {'RUNNING_MODAL'}

    def execute(self, context):
        if not bind.skeleton(): self.report({'ERROR'}, 'Build the rig first'); return {'CANCELLED'}
        if not self.model: self.report({'ERROR'}, 'Pick the model .glb in Model'); return {'CANCELLED'}
        ob = rig.add_piece(bind.skeleton(), bpy.path.abspath(self.filepath), bpy.path.abspath(self.model))
        self.report({'INFO'}, f'Added {ob.name}'); return {'FINISHED'}


class BLENDSHI_PT_fix(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'; bl_region_type = 'UI'; bl_category = 'Kenshi'; bl_label = 'Fix the model'; bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context): return context.mode == 'OBJECT'

    def draw(self, context):
        c = self.layout.column()
        c.label(text='On the selected model, before binding:')
        for op in ('mirror_skirt', 'raise_sleeves', 'paint_metal', 'split_arms'): c.operator(f'blendshi.{op}')
        c.separator(); c.operator('blendshi.load_fit')
        c.separator(); c.operator('blendshi.bake_textures'); c.operator('blendshi.bake_from_high')


class BLENDSHI_PT_rig(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'; bl_region_type = 'UI'; bl_category = 'Kenshi'; bl_label = 'Rig and export'

    def draw(self, context):
        c = self.layout.column()
        if not bind.skeleton():
            kenshi = kenshi_folder(context)
            c.label(text=f'Kenshi: {kenshi}' if kenshi else 'Kenshi not found: set it in preferences', icon='NONE' if kenshi else 'ERROR')
            c.operator('blendshi.build_rig')
            return
        shows = bind.woman_shows()
        c.operator('blendshi.switch_body', text='Show the man' if shows else 'Show the woman', icon='ARROW_LEFTRIGHT')
        if shows:
            c.label(text='The pieces show on her as exported. Bind, edit and export on the man', icon='INFO')
            c.operator('blendshi.import_look', text='Import from Kenshi')
            c.operator('blendshi.check_armour', text='Check the armour')
            c.operator('blendshi.import_clips', text='Import clips from a .skeleton')
            c.operator('blendshi.export_clip', text='Export clip to Kenshi')
            return
        c.separator()
        c.operator('blendshi.to_kenshi', text='Export to Kenshi')
        c.operator('blendshi.export', text='Export pieces (.json and .glb)')
        c.separator()
        c.operator('blendshi.import_look', text='Import from Kenshi')
        c.operator('blendshi.check_armour', text='Check the armour')
        c.operator('blendshi.import_clips', text='Import clips from a .skeleton')
        c.operator('blendshi.export_clip', text='Export clip to Kenshi')
        c.separator()
        c.operator('blendshi.line_up', text='Line up on the man')
        c.operator('blendshi.fit_race', text='Fit as a race')


CLASSES = (BlendshiPreferences, BLENDSHI_OT_build_rig, BLENDSHI_OT_export, BLENDSHI_OT_to_kenshi, BLENDSHI_OT_load_fit, *helpers.CLASSES, *bake.CLASSES,
           *look.CLASSES, *check.CLASSES, *clip_export.CLASSES, *race.CLASSES, *tattoo.CLASSES, *woman.CLASSES, *clip_import.CLASSES, BLENDSHI_PT_rig)
LATE = (BLENDSHI_PT_fix, tattoo.BLENDSHI_PT_tattoo)


def register():
    for c in CLASSES: bpy.utils.register_class(c)
    bind.register(); tattoo.register()
    for c in LATE: bpy.utils.register_class(c)                 # below the binds in the tab


def unregister():
    for c in reversed(LATE): bpy.utils.unregister_class(c)
    tattoo.unregister(); bind.unregister()
    for c in reversed(CLASSES): bpy.utils.unregister_class(c)
