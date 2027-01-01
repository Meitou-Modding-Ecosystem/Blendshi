# Fit as a race: a body bound to the skeleton here (Bind worn, automatic) becomes a race's body for the game through the race fitter
# (this repo's fitter/RaceImport, docs/races.md). The body goes out as a .glb skinned to the skeleton, its joints named as a Biped's (the
# game's `Bip01 Pelvis` as `Bip001 Pelvis`, the names the fitter reads), and the fitter fits it to the game's male or female skeleton and
# writes <stem>.mesh, <stem>_d.dds, <stem>_n.dds (with a normal map) and <stem>_parts.png into the folder given. The add-on's download carries
# the fitter built for its platform (fitter/); run from a clone of this repo, Blendshi builds it from source with the .NET SDK instead. The
# fitter's own options (docs/races.md "Options") pass through as they are. Line up on the man stands a body of one's own on the man first,
# scaled to his height, in the rig's pose nearest its arms, ready to bind.
import bpy, os, re, shutil, subprocess, tempfile
import numpy
from mathutils import Matrix, Vector
from . import bind, glb

GAME, BIPED = 'Bip01', 'Bip001'
HERE = os.path.dirname(os.path.realpath(__file__))
BUILT = 'fitter'
"""The add-on's folder holding the fitter built for its platform (CI puts it there in each platform's download)."""
SOURCE = ('fitter', 'RaceImport', 'RaceImport.csproj')
ENGINE = ('engine', 'src', 'Meitou.Data', 'Meitou.Data.csproj')
"""The fitter's project and the engine it builds on, in a clone of this repo (the add-on's parent folder)."""
TEXT = 'Kenshi race'
FLAGS = ('headless', 'skintone', 'palms', 'rigid')
"""The fitter's options the panel offers as switches: the human head, the editor's skin tone, palms to the thighs, the model's own shape."""


def biped(name):
    """A game bone's name as the Biped's (`Bip01 L Hand` is `Bip001 L Hand`); any other name as it is."""
    if name == GAME or name.startswith(GAME + ' '): return BIPED + name[len(GAME):]
    return name


def exe_name(): return 'RaceImport.exe' if os.name == 'nt' else 'RaceImport'


def find_fitter(addon=None):
    """The fitter to run: ('built', its program) from the add-on's download, else ('source', its project) in a clone of this repo; None
    without either."""
    addon = addon or HERE
    built = os.path.join(addon, BUILT, exe_name())
    if os.path.isfile(built): return 'built', built
    project = os.path.join(os.path.dirname(addon), *SOURCE)
    if os.path.isfile(project): return 'source', project
    return None


def fitter_problem(found):
    """Why the fitter can't run, or None."""
    if not found:
        return ('No race fitter in this download: install the Blendshi download for your system (Windows, Linux or macOS), or run Blendshi '
                'from a clone of its repo with the .NET SDK')
    kind, path = found
    if kind == 'source':
        root = os.path.dirname(os.path.dirname(os.path.dirname(path)))
        if not os.path.isfile(os.path.join(root, *ENGINE)): return f'{root} has no engine: run git submodule update --init in it'
        if not shutil.which('dotnet'): return 'No .NET SDK found (dotnet): install the version fitter/global.json names'
    return None


def body_problem(ob, arm):
    """Why the object can't go to the fitter, or None."""
    if ob is None or ob.type != 'MESH': return 'Select the body: a mesh bound to the skeleton'
    if ob.name == 'Body': return 'That is the game\'s man: select your own body, bound to the skeleton'
    if not bind.bound(ob, arm): return f'{ob.name} is not bound to the skeleton: bind it first (Bind worn, automatic)'
    used = {p.material_index for p in ob.data.polygons}
    if len(used) > 1:
        return f'{ob.name} uses {len(used)} materials and the fitter reads the first only: bake them into one (Fix the model > Bake textures)'
    if not ob.data.uv_layers: return f'{ob.name} has no UV map'
    return None


def export_body(ob, arm, path):
    """Writes the body and the skeleton as a .glb in the game's bind pose, its joints renamed as a Biped's. Returns the joint names written;
    raises ValueError when the file holds no base colour image (the fitter's colour comes from it)."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    shown = {o: (o.hide_get(), o.select_get()) for o in bpy.context.view_layer.objects}
    active = bpy.context.view_layer.objects.active
    try:
        for o in bpy.context.view_layer.objects: o.select_set(False)
        for o in (ob, arm): o.hide_set(False); o.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_skins=True, export_animations=False,
                                  export_morph=False, export_apply=False, export_rest_position_armature=True, export_def_bones=False)
    finally:
        for o, (hidden, selected) in shown.items(): o.hide_set(hidden); o.select_set(selected)
        bpy.context.view_layer.objects.active = active
    js, bin_ = glb._read(path)
    for node in js.get('nodes', []):
        if 'name' in node: node['name'] = biped(node['name'])
    skinned = [n for n in js['nodes'] if 'mesh' in n and 'skin' in n]
    if not skinned: raise ValueError(f'{ob.name} went out with no skin: bind it to the skeleton first')
    prim = js['meshes'][skinned[0]['mesh']]['primitives'][0]
    material = js.get('materials', [])[prim['material']] if 'material' in prim else {}
    if 'baseColorTexture' not in material.get('pbrMetallicRoughness', {}):
        raise ValueError(f'{ob.name}\'s material has no base colour image, which the fitter takes its colours from: give it one '
                         '(an Image Texture into the Principled BSDF\'s Base Color, or Fix the model > Bake textures)')
    glb.write(path, js, bin_)
    return [js['nodes'][j]['name'] for j in js['skins'][skinned[0]['skin']]['joints']]


def options(rig='male', slim=1.0, flags=(), more=''):
    """The fitter's optional arguments: the rig, the slimming strength when not full, the switches, then the rest as typed, split at spaces
    outside quotes (attach="C:\\My parts\\horns.glb" is one) and the quotes dropped."""
    out = [rig] + ([f'{slim:g}'] if slim != 1 else []) + [f for f in FLAGS if f in flags]
    return out + [t.replace('"', '') for t in re.findall(r'(?:[^\s"]+|"[^"]*")+', more)]


def command(found, body, kenshi, folder, stem, args):
    """The fitter's command line: its program, or `dotnet run` on its project in a clone."""
    problem = fitter_problem(found)
    if problem: raise ValueError(problem)
    kind, path = found
    tail = [body, kenshi, folder, stem, *args]
    if kind == 'built':
        if os.name != 'nt' and not os.access(path, os.X_OK): os.chmod(path, os.stat(path).st_mode | 0o755)   # zips drop the mode
        return [path, *tail]
    return [shutil.which('dotnet'), 'run', '--project', path, '-c', 'Release', '--', *tail]


def prepare(ob, arm, found, kenshi, folder, stem, args):
    """Checks everything, writes the body's .glb into a new temporary folder and returns (the command line, that folder)."""
    problem = body_problem(ob, arm) or fitter_problem(found)
    if problem: raise ValueError(problem)
    if not kenshi: raise ValueError('No Kenshi install found: set its folder in Blendshi\'s preferences')
    if not re.fullmatch(r'\w+', stem): raise ValueError('Stem: letters, digits and _ only (e.g. mymod_hermitcrab)')
    if not folder: raise ValueError('Pick the folder the race\'s files go into (your mod\'s items/races)')
    os.makedirs(folder, exist_ok=True)
    work = tempfile.mkdtemp(prefix='blendshi-race-')
    body = os.path.join(work, stem + '.glb')
    try:
        export_body(ob, arm, body)
        return command(found, body, kenshi, folder, stem, args), work
    except BaseException:
        shutil.rmtree(work, ignore_errors=True); raise


def mod_folder(folder):
    """The mod's folder name when the files go to <Mod>/items/races, else a stand-in."""
    parts = os.path.normpath(os.path.abspath(folder)).split(os.sep)
    return parts[-3] if len(parts) >= 3 and [p.lower() for p in parts[-2:]] == ['items', 'races'] else 'MyMod'


def race_name(stem):
    """The race's name for its records, one lowercase word as Kenshi Races asks: the stem past its mod's prefix (`mymod_crabqueen` is
    `crabqueen`)."""
    return re.sub(r'[^a-z0-9]', '', stem.split('_', 1)[-1].lower()) or 'myrace'


def snippet(folder, stem, args):
    """The race's records in a code mod's data phase, as Kenshi Races' docs/depending-on-kenshi-races.md shows them, for the files written."""
    female = 'female' in args
    head, tone = 'headless' in args or 'ears' in args or 'earless' in args or 'nohair' in args or 'hairback' in args, \
        'skintone' in args or any(a.startswith('relief=') for a in args)
    normal = os.path.isfile(os.path.join(folder, stem + '_n.dds'))
    body = (f'new RaceBody("{mod_folder(folder)}", "{stem}", NormalMap: {str(normal).lower()}'
            + (', HumanHead: true' if head else '') + (', SkinTone: true' if tone else '') + ')')
    mod, name = mod_folder(folder), race_name(stem)
    return '\n'.join((
        '// In your mod\'s data phase (Kenshi Races docs/depending-on-kenshi-races.md, "Add a subrace or a race"):',
        f'static readonly Subrace MyRace = new("{name}", "30-{mod}.mod",',
        f'    Male: {"null" if female else body}, Female: {body if female else "null"},',
        f'    Characters: [new RaceCharacter("{name}", "31-{mod}.mod", Female: {str(female).lower()})]);',
        '',
        'public void EditData(ModDataContext c) => RaceRecords.Add(c, MyRace);'))


def report(cmd, code, output, folder, stem, args):
    """The text block that tells what was run, what the fitter said and, when it fitted the body, the race's records."""
    lines = ['Fit as a race: ' + subprocess.list2cmdline(cmd), '', *output.rstrip().splitlines(), '']
    written = [f for f in (stem + '.mesh', stem + '_d.dds', stem + '_n.dds', stem + '_parts.png')
               if code == 0 and os.path.isfile(os.path.join(folder, f))]
    if code == 0: lines += [f'Wrote into {folder}: ' + ', '.join(written), '', snippet(folder, stem, args)]
    else: lines += [f'The fitter stopped (exit code {code}): nothing new was written']
    text = bpy.data.texts.get(TEXT) or bpy.data.texts.new(TEXT)
    text.from_string('\n'.join(lines) + '\n')
    return written


def fit(ob, arm, found, kenshi, folder, stem, args, run=subprocess.run):
    """Fits the body at once (the panel's button runs the same steps without holding Blender): returns (exit code, the fitter's output,
    the files written)."""
    cmd, work = prepare(ob, arm, found, kenshi, folder, stem, args)
    try: done = run(cmd, cwd=work, capture_output=True, text=True, encoding='utf-8', errors='replace')
    finally: shutil.rmtree(work, ignore_errors=True)
    output = (done.stdout or '') + (done.stderr or '')
    return done.returncode, output, report(cmd, done.returncode, output, folder, stem, args)


#region Lining a body up on the man

POSES = ('T-pose', 'A-pose')
"""The rig's poses a body is lined up in: the one whose spread across, against the height, is nearest the body's."""
CHEST = (0.55, 0.75)
"""The share of the height whose points centre a body over the man, seen from above: its chest, which a tail, wings or a snout held out front
or back don't move."""


def points(ob, context):
    """The object's vertices where they show, in world space, with its Mask modifiers off, as an array."""
    was = [(m, m.show_viewport) for m in ob.modifiers if m.type == 'MASK']
    for m, _ in was: m.show_viewport = False
    try:
        context.view_layer.update()
        ev = ob.evaluated_get(context.evaluated_depsgraph_get()); me = ev.to_mesh()
        co = numpy.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co)
        W = numpy.array(ev.matrix_world); ev.to_mesh_clear()
    finally:
        for m, on in was: m.show_viewport = on
    return co.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]


def stance(P):
    """(height, spread across, foot point): the foot point is the middle of the chest seen from above, at the soles' height."""
    lo, hi = P.min(0), P.max(0); h = hi[2] - lo[2]
    band = P[(P[:, 2] >= lo[2] + CHEST[0] * h) & (P[:, 2] <= lo[2] + CHEST[1] * h)]
    mid = (band.min(0) + band.max(0)) / 2 if len(band) else (lo + hi) / 2
    return h, hi[0] - lo[0], numpy.array((mid[0], mid[1], lo[2]))


def posed_man(arm, body, pose, context):
    """The man's stance in a pose of the rig: his Skeleton given the pose's action, at its first frame."""
    act = bpy.data.actions[pose]; arm.animation_data_create(); arm.animation_data.action = act
    context.scene.frame_set(int(act.frame_range[0]))
    return stance(points(body, context))


def line_up_problem(ob, arm):
    """Why the object can't be lined up on the man, or None."""
    if ob is None or ob.type != 'MESH': return 'Select your body: a mesh'
    if ob.name in bind.BODIES or ob.get('kenshi look'): return 'That is the game\'s: select a body of your own'
    if bind.bound(ob, arm): return f'{ob.name} is bound already: line it up before binding'
    if bind.woman_shows(): return 'Show the man first: bodies are lined up and bound on him'
    return None


def moved_object(ob):
    """What moves to line the body up: its topmost parent (its own rig, taking the body with it), or the body itself when that is the
    game's rig."""
    top = ob
    while top.parent: top = top.parent
    return ob if top.name in (bind.SKELETON, bind.WOMAN_SKELETON) + bind.BODIES else top


def line_up(ob, arm, context, pose='AUTO', scale=True):
    """Stands the body on the man: scaled to his height (with `scale`), its soles on his and its chest over his, the man put in `pose` or,
    with AUTO, in the rig's pose nearest the body's arms. Returns (pose, scale, distance moved in metres)."""
    problem = line_up_problem(ob, arm)
    if problem: raise ValueError(problem)
    body = bpy.data.objects.get('Body')
    poses = [p for p in (POSES if pose == 'AUTO' else (pose,)) if p in bpy.data.actions]
    if not body or not poses: raise ValueError('The rig has no Body or no T-pose and A-pose: build the rig again')
    if context.object and context.object.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    h, spread, foot = stance(points(ob, context))
    if h <= 0: raise ValueError(f'{ob.name} is flat: it has no height to line up')
    men = {p: posed_man(arm, body, p, context) for p in poses}
    pick = min(men, key=lambda p: abs(spread / h - men[p][1] / men[p][0]))
    man_h, _, man_foot = posed_man(arm, body, pick, context)
    s = man_h / h if scale else 1.0
    top = moved_object(ob)
    top.matrix_world = Matrix.Translation(Vector(man_foot)) @ Matrix.Scale(s, 4) @ Matrix.Translation(-Vector(foot)) @ top.matrix_world
    context.view_layer.update()
    return pick, s, float(numpy.linalg.norm(man_foot - foot))


class BLENDSHI_OT_line_up(bpy.types.Operator):
    bl_idname = 'blendshi.line_up'; bl_label = 'Line up on the man'; bl_options = {'REGISTER', 'UNDO'}
    bl_description = ('Stands the selected body on the man to bind it: scaled to his height, its soles on his and its chest over his, and the '
                      'man put in the T-pose or the A-pose, whichever is nearer the body\'s arms. Its own rig, if it has one, moves with it')
    pose: bpy.props.EnumProperty(name='Pose', default='AUTO', items=[('AUTO', 'Nearest', 'The T-pose or the A-pose, whichever is nearer the '
        'body\'s arms'), ('T-pose', 'T-pose', 'Arms straight out'), ('A-pose', 'A-pose', 'Arms halfway down')])
    scale: bpy.props.BoolProperty(name='Scale to his height', default=True, description='Scale the body to the man\'s height; off, it keeps its size')

    @classmethod
    def poll(cls, context): return bind.skeleton() is not None and not bind.woman_shows()

    def execute(self, context):
        try: pose, s, moved = line_up(context.active_object, bind.skeleton(), context, self.pose, self.scale)
        except ValueError as e: self.report({'ERROR'}, str(e)); return {'CANCELLED'}
        self.report({'INFO'}, f'Lined up on the man in the {pose}: scaled by {s:.3g}, moved {moved:.2f} m. Bind it next (Worn: automatic)')
        return {'FINISHED'}

#endregion


class BLENDSHI_OT_fit_race(bpy.types.Operator):
    bl_idname = 'blendshi.fit_race'; bl_label = 'Fit as a race'
    bl_description = ('Fits the selected body, bound to the skeleton, to the game\'s male or female skeleton and writes <stem>.mesh, its '
                      'textures and part map into a folder (your mod\'s items/races)')
    directory: bpy.props.StringProperty(subtype='DIR_PATH')
    filter_folder: bpy.props.BoolProperty(default=True, options={'HIDDEN'})
    stem: bpy.props.StringProperty(name='Stem', default='mymod_race',
        description='The files\' name, unique across mods: <your mod folder in lower case>_<race>. Letters, digits and _')
    rig: bpy.props.EnumProperty(name='Rig', default='male', items=[('male', 'Male', 'Fitted to male_skeleton: male animations and voice'),
        ('female', 'Female', 'Fitted to female_skeleton: female animations and voice, the editor\'s bust sliders')])
    slim: bpy.props.FloatProperty(name='Slimming', default=1.0, min=0.0, max=1.0,
        description='How far a body bulkier than the human is slimmed to fit under the game\'s clothes: 1 full, 0 none')
    headless: bpy.props.BoolProperty(name='Human head', description='Replace the body\'s head with the human head, its faces and hair')
    skintone: bpy.props.BoolProperty(name='Skin tone', description='The editor\'s skin tone tints the body (with the human head)')
    palms: bpy.props.BoolProperty(name='Palms to the thighs', description='Turn the hands palm to thigh; not for claws or pincers')
    rigid: bpy.props.BoolProperty(name='Rigid', description='Keep the body\'s own shape and weights: for mechanical bodies')
    more: bpy.props.StringProperty(name='More options', default='',
        description='Any other fitter options, as in Blendshi\'s docs/races.md, e.g. neck=0.7 bust=female armfill')

    _timer = _proc = _log = None

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self); return {'RUNNING_MODAL'}

    def args(self):
        return options(self.rig, self.slim, [f for f in FLAGS if getattr(self, f)], self.more)

    def execute(self, context):
        from . import game
        found = find_fitter()
        addon = context.preferences.addons.get(__package__)
        kenshi = game.find(addon.preferences.kenshi if addon else '')
        self._folder, self._args = bpy.path.abspath(self.directory), self.args()
        try: self._cmd, self._work = prepare(context.object, bind.skeleton(), found, kenshi, self._folder, self.stem, self._args)
        except (ValueError, OSError, RuntimeError) as e: self.report({'ERROR'}, str(e)); return {'CANCELLED'}
        self._log = open(os.path.join(self._work, 'import.log'), 'w', encoding='utf-8')
        try: self._proc = subprocess.Popen(self._cmd, cwd=self._work, stdout=self._log, stderr=subprocess.STDOUT,
                                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except OSError as e: self.done(); self.report({'ERROR'}, f'The race fitter did not start: {e}'); return {'CANCELLED'}
        if bpy.app.background: self._proc.wait(); return self.finish(context)
        self._timer = context.window_manager.event_timer_add(0.5, window=context.window)
        context.window_manager.modal_handler_add(self)
        context.workspace.status_text_set('Fitting the body as a race (Esc stops it)')
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if event.type == 'ESC':
            self._proc.terminate(); self._proc.wait(); self.done(context)
            self.report({'WARNING'}, 'Stopped the race fitter'); return {'CANCELLED'}
        if event.type != 'TIMER' or self._proc.poll() is None: return {'PASS_THROUGH'}
        return self.finish(context)

    def done(self, context=None):
        if self._timer and context: context.window_manager.event_timer_remove(self._timer); self._timer = None
        if context and not bpy.app.background: context.workspace.status_text_set(None)
        if self._log: self._log.close(); self._log = None
        shutil.rmtree(self._work, ignore_errors=True)

    def finish(self, context):
        self._log.close(); self._log = None
        output = open(os.path.join(self._work, 'import.log'), encoding='utf-8', errors='replace').read()
        code = self._proc.returncode
        self.done(context)
        written = report(self._cmd, code, output, self._folder, self.stem, self._args)
        if code != 0:
            last = next((l for l in reversed(output.splitlines()) if l.strip()), '')
            self.report({'ERROR'}, f'The race fitter failed: {last} (all of it is in the text "{TEXT}")'); return {'CANCELLED'}
        self.report({'INFO'}, f'Fitted {self.stem}: {", ".join(written)} in {self._folder}; its records for your mod are in the text "{TEXT}"')
        return {'FINISHED'}


CLASSES = (BLENDSHI_OT_line_up, BLENDSHI_OT_fit_race)
