# Export clip to Kenshi: the rig's action as the game's animation file, through PZA's Kenshi Motion Lab (GPLv3,
# https://github.com/PZA-Mods/PZAKenshiMotionLab), which Blendshi calls and doesn't copy. The action is saved as a .glb of the Skeleton alone;
# Motion Lab then writes it onto each chosen race's skeleton, as keyed or cleaned up for a weapon and grip, and can build a mod that adds it.
# Timeline markers named `hit` inside the action's frames are the blows' times. Motion Lab is found as a Blender extension (its add-on bundles
# the `motionlab` package), in the folder set in Blendshi's preferences, or in MOTIONLAB / PZA_MOTIONLAB.
import bpy, json, os, struct, subprocess, sys, tempfile
from . import bind

RACES = ('human_male', 'human_female', 'shek_male', 'shek_female', 'hive_worker', 'skeleton')
"""Motion Lab's race presets: each names the body and the skeleton (male_skeleton or female_skeleton) a clip is written onto."""
WEAPONS = ('none', 'katana', 'nodachi', 'sabre', 'hacker', 'cleaver', 'falling_sun', 'plank', 'chopper', 'greataxe', 'club', 'polearm', 'naginata')
"""Motion Lab's weapon presets, for its clean-up (blade clearance, the hold) and the mod's weapon kind."""
RUNNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'motionlab_runner.py')


#region Finding Motion Lab

def is_motionlab(folder): return bool(folder) and os.path.isfile(os.path.join(folder, 'motionlab', '__init__.py'))


def extension_folders():
    """The installed extensions' and add-ons' folders that bundle Motion Lab's package (PZA's Motion Lab add-on does)."""
    roots = []
    try: roots += [r.directory for r in bpy.context.preferences.extensions.repos if r.enabled]
    except AttributeError: pass
    roots += [p for p in bpy.utils.script_paths(subdir='addons') if p]
    for root in roots:
        if not root or not os.path.isdir(root): continue
        for name in sorted(os.listdir(root)):
            if is_motionlab(os.path.join(root, name)): yield os.path.join(root, name)


def find(preferred=''):
    """Motion Lab's folder (the one holding `motionlab`), or None: the preferred folder, MOTIONLAB or PZA_MOTIONLAB, then an extension's."""
    for folder in (preferred, os.environ.get('MOTIONLAB'), os.environ.get('PZA_MOTIONLAB')):
        if folder and is_motionlab(bpy.path.abspath(folder)): return bpy.path.abspath(folder)
    return next(extension_folders(), None)

#endregion


#region Saving the clip

def frames(action):
    start, end = action.frame_range
    return int(round(start)), int(round(end))


def hits(scene, action):
    """The blows' times in seconds from the action's first frame: the timeline markers named `hit` (any case, `hit 2` too) inside its frames."""
    start, end = frames(action)
    fps = scene.render.fps / scene.render.fps_base
    return sorted(round((m.frame - start) / fps, 4) for m in scene.timeline_markers
                  if m.name.strip().lower().startswith('hit') and start <= m.frame <= end)


def name_animation(glb, name):
    """Renames the .glb's one animation (the exporter calls it `Animation`) in place."""
    with open(glb, 'rb') as f: data = bytearray(f.read())
    length = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20 + length].decode('utf-8'))
    for a in doc.get('animations', []): a['name'] = name
    chunk = json.dumps(doc, separators=(',', ':')).encode('utf-8')
    chunk += b' ' * (-len(chunk) % 4)
    out = data[:12] + struct.pack('<I', len(chunk)) + b'JSON' + chunk + data[20 + length:]
    struct.pack_into('<I', out, 8, len(out))
    with open(glb, 'wb') as f: f.write(out)


def save_glb(arm, action, path, name):
    """The skeleton and the body skinned to it (Motion Lab's mod builder reads the skin) with `action` as a .glb whose clip starts at 0 s
    and is called `name`. The rig's state is put back. The scene's timeline is sampled over the action's frames: Blender 4.2 and 4.3 write
    one frame of an active action alone."""
    scene, view = bpy.context.scene, bpy.context.view_layer
    kept = (arm.animation_data.action if arm.animation_data else None, scene.frame_start, scene.frame_end, scene.frame_current,
            [o for o in bpy.context.selected_objects], view.objects.active, arm.data.pose_position)
    body = bpy.data.objects.get(bind.WOMAN_BODY if arm.name == bind.WOMAN_SKELETON else 'Body')
    taken = {arm} | ({body} if body and body.parent == arm else set())
    locked = {o: o.hide_select for o in taken}
    try:
        if bpy.context.object and bpy.context.object.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
        arm.animation_data_create(); arm.animation_data.action = action; arm.data.pose_position = 'POSE'
        scene.frame_start, scene.frame_end = frames(action)
        for o in taken: o.hide_select = False
        for o in view.objects: o.select_set(o in taken)
        view.objects.active = arm
        bpy.ops.export_scene.gltf(filepath=path, use_selection=True, export_animations=True, export_animation_mode='SCENE',
                                  export_force_sampling=True, export_frame_range=True, export_anim_slide_to_zero=True, export_skins=True,
                                  export_def_bones=False, export_yup=True, export_materials='NONE')
    finally:
        action0, scene.frame_start, scene.frame_end, frame, selected, active, pose = kept
        arm.animation_data.action = action0; arm.data.pose_position = pose
        for o in view.objects: o.select_set(o in selected)
        for o, lock in locked.items(): o.hide_select = lock
        view.objects.active = active; scene.frame_set(frame)
    name_animation(path, name)

#endregion


def run(job, python=None):
    """Runs motionlab_runner.py on the job. Returns (result, lines); raises RuntimeError with Motion Lab's reason when it fails."""
    work = tempfile.mkdtemp(prefix='blendshi-clip-')
    job_path = os.path.join(work, 'job.json')
    with open(job_path, 'w', encoding='utf-8') as f: json.dump(job, f)
    env = dict(os.environ, PYTHONUNBUFFERED='1', PYTHONNOUSERSITE='1')
    p = subprocess.run([python or sys.executable, RUNNER, job_path], capture_output=True, text=True, env=env)
    lines = [l for l in p.stdout.splitlines() if l.strip()]
    if p.returncode != 0:
        why = [l for l in p.stderr.splitlines() if l.strip()]
        raise RuntimeError(why[-1] if why else f'Motion Lab failed (exit {p.returncode})')
    result = next((json.loads(l[7:]) for l in reversed(lines) if l.startswith('RESULT ')), None)
    return result, [l for l in lines if not l.startswith('RESULT ')]


def export(action, out, name, motionlab, kenshi, races=('human_male',), mode='keyed', weapon='none', grip='none', director='off',
           loop=False, travel='keep', package=None, python=None):
    """Writes `action`, on the skeleton shown (the man's or the woman's), as each race's animation file into `out` (see motionlab_runner.py);
    returns (result, lines)."""
    arm = bind.shown_rig()[0]
    if not arm: raise ValueError('Build the rig first')
    if not motionlab: raise ValueError('Motion Lab not found: install its Blender add-on, or set its folder in Blendshi\'s preferences')
    if not races: raise ValueError('Pick at least one race')
    scene = bpy.context.scene
    out = os.path.abspath(out); os.makedirs(out, exist_ok=True)
    glb = os.path.join(out, name + '.glb')
    save_glb(arm, action, glb, name)
    job = {'motionlab': motionlab, 'kenshi': kenshi, 'glb': glb, 'out': out, 'name': name, 'mode': mode, 'races': list(races),
           'fps': round(scene.render.fps / scene.render.fps_base), 'hits': hits(scene, action), 'travel': travel, 'loop': loop,
           'weapon': None if weapon == 'none' else weapon, 'grip': None if grip == 'none' else grip, 'director': director,
           'package': package}
    return run(job, python)


def _addon_prefs(context):
    addon = context.preferences.addons.get(__package__)
    return addon.preferences if addon else None


def _actions(self, context):
    """The actions of the body shown: the woman's end in ` female` (woman.py); the poses are left out."""
    her = bind.woman_shows()
    return [(a.name, a.name, f'frames {frames(a)[0]} to {frames(a)[1]}') for a in bpy.data.actions
            if not a.name.startswith(('T-pose', 'A-pose')) and a.name.endswith(' female') == her] or [('', 'No actions', '')]


class BLENDSHI_OT_export_clip(bpy.types.Operator):
    bl_idname = 'blendshi.export_clip'; bl_label = 'Export clip to Kenshi'
    bl_description = ('Writes an action of the rig as the game\'s animation file for each race, through PZA\'s Kenshi Motion Lab: as keyed, or '
                      'cleaned up for a weapon and grip. Timeline markers named hit are the blows. Optionally a mod that adds it')
    directory: bpy.props.StringProperty(subtype='DIR_PATH')
    filter_folder: bpy.props.BoolProperty(default=True, options={'HIDDEN'})
    action: bpy.props.EnumProperty(name='Action', items=_actions, description='The action to export (default: the one the Skeleton plays)')
    clip: bpy.props.StringProperty(name='Clip name', default='my_attack', description='The animation\'s name in the game. Letters, digits and _')
    mode: bpy.props.EnumProperty(name='Mode', default='KEYED', items=[
        ('KEYED', 'As keyed', 'Exactly as animated, written by Motion Lab\'s Kenshi writer'),
        ('AUTO', 'Cleaned up', 'Motion Lab\'s clean-up for the weapon and grip: knees and elbows kept on their hinges, the blade clear of the '
                 'body and cloth, balance, and a Kenshi-likeness report. The game names it pza_<clip>')])
    races: bpy.props.EnumProperty(name='Races', options={'ENUM_FLAG'}, default={'human_male'},
        items=[(r, r.replace('_', ' ').capitalize(), f'Write it onto the {r.replace("_", " ")} skeleton') for r in RACES])
    weapon: bpy.props.EnumProperty(name='Weapon', default='none', items=[(w, w.replace('_', ' ').capitalize(), '') for w in WEAPONS])
    grip: bpy.props.EnumProperty(name='Grip', default='none', items=[('none', 'As animated', ''), ('1h', 'One hand', ''), ('2h', 'Two hands', '')])
    director: bpy.props.EnumProperty(name='Strike', default='off', description='Cleaned up only: Motion Lab\'s Strike Director', items=[
        ('off', 'Off', ''), ('clearance', 'Blade clearance', ''), ('thrust', 'Thrust', ''), ('slash', 'Slash', '')])
    loop: bpy.props.BoolProperty(name='Loops', description='Cleaned up only: close the clip into a loop')
    travel: bpy.props.EnumProperty(name='Root motion', default='keep', description='As keyed only', items=[
        ('keep', 'Keep', 'The body moves as animated; a clip that travels is marked as one that relocates the character'),
        ('remove', 'Play in place', 'Take the travel out')])
    package: bpy.props.BoolProperty(name='Make a mod', description='Also build a mod that adds the clip (Motion Lab\'s package: a .mod, '
                                    'meitou.json and the animation files) into <folder>/mod')
    mod_name: bpy.props.StringProperty(name='Mod name', default='', description='Left empty: the clip name')
    heavy: bpy.props.BoolProperty(name='Heavy attack')

    @classmethod
    def poll(cls, context): return bind.skeleton() is not None

    def invoke(self, context, event):
        arm = bind.shown_rig()[0]
        if arm.animation_data and arm.animation_data.action and not arm.animation_data.action.name.startswith(('T-pose', 'A-pose')):
            self.action = arm.animation_data.action.name
        if bind.woman_shows() and self.races == {'human_male'}: self.races = {'human_female'}
        context.window_manager.fileselect_add(self); return {'RUNNING_MODAL'}

    def draw(self, context):
        c = self.layout.column()
        c.prop(self, 'action'); c.prop(self, 'clip'); c.prop(self, 'mode')
        c.label(text='Races:'); c.prop(self, 'races')
        c.prop(self, 'weapon'); c.prop(self, 'grip')
        if self.mode == 'AUTO': c.prop(self, 'director'); c.prop(self, 'loop')
        else: c.prop(self, 'travel')
        c.prop(self, 'package')
        if self.package: c.prop(self, 'mod_name'); c.prop(self, 'heavy')
        action = bpy.data.actions.get(self.action)
        if action: c.label(text=f'Blows (hit markers): {len(hits(context.scene, action))}')

    def execute(self, context):
        import re
        from . import game
        p = _addon_prefs(context)
        action = bpy.data.actions.get(self.action)
        if not action: self.report({'ERROR'}, 'Pick an action'); return {'CANCELLED'}
        if not re.fullmatch(r'\w+', self.clip): self.report({'ERROR'}, 'Clip name: letters, digits and _ only'); return {'CANCELLED'}
        kenshi = game.find(p.kenshi if p else '')
        if not kenshi: self.report({'ERROR'}, 'No Kenshi install found: set its folder in Blendshi\'s preferences'); return {'CANCELLED'}
        pack = {'mod_name': self.mod_name or self.clip, 'weapon_kind': 'katana' if self.weapon == 'none' else self.weapon,
                'heavy': self.heavy} if self.package else None
        try:
            result, lines = export(action, bpy.path.abspath(self.directory), self.clip, find(p.motionlab if p else ''), kenshi,
                                   races=sorted(self.races), mode=self.mode.lower(), weapon=self.weapon, grip=self.grip,
                                   director=self.director, loop=self.loop, travel=self.travel, package=pack)
        except (ValueError, RuntimeError, OSError) as e: self.report({'ERROR'}, str(e)); return {'CANCELLED'}
        for line in lines: self.report({'INFO'}, line)
        self.report({'INFO'}, f'{self.clip}: {len(result["races"])} animation file(s), {len(result["hits_s"])} blow(s)')
        return {'FINISHED'}


CLASSES = (BLENDSHI_OT_export_clip,)
