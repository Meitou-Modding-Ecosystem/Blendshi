# Fit as a race: a body bound to the skeleton here (Bind worn, automatic) becomes a race's body for the game through Kenshi Races' race import
# (KenshiRaces tools/RaceImport, its docs/race-import.md). The body goes out as a .glb skinned to the skeleton, its joints named as a Biped's
# (the game's `Bip01 Pelvis` as `Bip001 Pelvis`, the names the import reads), and the import fits it to the game's male or female skeleton and
# writes <stem>.mesh, <stem>_d.dds, <stem>_n.dds (with a normal map) and <stem>_parts.png into the folder given. It needs a Kenshi Races clone
# with its submodules and the .NET SDK; the import's own options (docs/race-import.md "Run it") pass through as they are.
import bpy, os, re, shutil, subprocess, tempfile
from . import bind, glb

GAME, BIPED = 'Bip01', 'Bip001'
PROJECT = ('tools', 'RaceImport', 'RaceImport.csproj')
SUBMODULES = (('engine', 'src', 'Meitou.Data', 'Meitou.Data.csproj'), ('build', 'gutenstructure'))
TEXT = 'Kenshi race'
FLAGS = ('headless', 'skintone', 'palms', 'rigid')
"""The import's options the panel offers as switches: the human head, the editor's skin tone, palms to the thighs, the model's own shape."""


def biped(name):
    """A game bone's name as the Biped's (`Bip01 L Hand` is `Bip001 L Hand`); any other name as it is."""
    if name == GAME or name.startswith(GAME + ' '): return BIPED + name[len(GAME):]
    return name


def clone_problem(folder):
    """Why the folder is no Kenshi Races clone the import can build in, or None."""
    if not folder or not os.path.isfile(os.path.join(folder, *PROJECT)):
        return 'No Kenshi Races clone: set its folder in Blendshi\'s preferences (git clone https://github.com/Meitou-Modding-Ecosystem/KenshiRaces)'
    if not all(os.path.exists(os.path.join(folder, *p)) for p in SUBMODULES):
        return f'{folder} has no submodules: run git submodule update --init --recursive in it'
    return None


def find_clone(preferred=''):
    """The Kenshi Races clone to use: the preferred folder, else KENSHI_RACES_PATH; None without one."""
    for folder in (preferred, os.environ.get('KENSHI_RACES_PATH', '')):
        if folder and os.path.isfile(os.path.join(folder, *PROJECT)): return folder
    return None


def body_problem(ob, arm):
    """Why the object can't go to the import, or None."""
    if ob is None or ob.type != 'MESH': return 'Select the body: a mesh bound to the skeleton'
    if ob.name == 'Body': return 'That is the game\'s man: select your own body, bound to the skeleton'
    if not bind.bound(ob, arm): return f'{ob.name} is not bound to the skeleton: bind it first (Bind worn, automatic)'
    used = {p.material_index for p in ob.data.polygons}
    if len(used) > 1:
        return f'{ob.name} uses {len(used)} materials and the import reads the first only: bake them into one (Fix the model > Bake textures)'
    if not ob.data.uv_layers: return f'{ob.name} has no UV map'
    return None


def export_body(ob, arm, path):
    """Writes the body and the skeleton as a .glb in the game's bind pose, its joints renamed as a Biped's. Returns the joint names written;
    raises ValueError when the file holds no base colour image (the import's colour comes from it)."""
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
        raise ValueError(f'{ob.name}\'s material has no base colour image, which the import takes its colours from: give it one '
                         '(an Image Texture into the Principled BSDF\'s Base Color, or Fix the model > Bake textures)')
    glb.write(path, js, bin_)
    return [js['nodes'][j]['name'] for j in js['skins'][skinned[0]['skin']]['joints']]


def options(rig='male', slim=1.0, flags=(), more=''):
    """The import's optional arguments: the rig, the slimming strength when not full, the switches, then the rest as typed, split at spaces
    outside quotes (attach="C:\\My parts\\horns.glb" is one) and the quotes dropped."""
    out = [rig] + ([f'{slim:g}'] if slim != 1 else []) + [f for f in FLAGS if f in flags]
    return out + [t.replace('"', '') for t in re.findall(r'(?:[^\s"]+|"[^"]*")+', more)]


def command(clone, body, kenshi, folder, stem, args):
    """The import's command line: `dotnet run` on the clone's RaceImport project."""
    dotnet = shutil.which('dotnet')
    if not dotnet: raise ValueError('No .NET SDK found (dotnet): install the version Kenshi Races\' global.json names')
    return [dotnet, 'run', '--project', os.path.join(clone, *PROJECT), '-c', 'Release', '--', body, kenshi, folder, stem, *args]


def prepare(ob, arm, clone, kenshi, folder, stem, args):
    """Checks everything, writes the body's .glb into a new temporary folder and returns (the command line, that folder)."""
    problem = body_problem(ob, arm) or clone_problem(clone)
    if problem: raise ValueError(problem)
    if not kenshi: raise ValueError('No Kenshi install found: set its folder in Blendshi\'s preferences')
    if not re.fullmatch(r'\w+', stem): raise ValueError('Stem: letters, digits and _ only (e.g. mymod_hermitcrab)')
    if not folder: raise ValueError('Pick the folder the race\'s files go into (your mod\'s items/races)')
    os.makedirs(folder, exist_ok=True)
    work = tempfile.mkdtemp(prefix='blendshi-race-')
    body = os.path.join(work, stem + '.glb')
    try:
        export_body(ob, arm, body)
        return command(clone, body, kenshi, folder, stem, args), work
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
    """The text block that tells what was run, what the import said and, when it fitted the body, the race's records."""
    lines = ['Fit as a race: ' + subprocess.list2cmdline(cmd), '', *output.rstrip().splitlines(), '']
    written = [f for f in (stem + '.mesh', stem + '_d.dds', stem + '_n.dds', stem + '_parts.png')
               if code == 0 and os.path.isfile(os.path.join(folder, f))]
    if code == 0: lines += [f'Wrote into {folder}: ' + ', '.join(written), '', snippet(folder, stem, args)]
    else: lines += [f'The import stopped (exit code {code}): nothing new was written']
    text = bpy.data.texts.get(TEXT) or bpy.data.texts.new(TEXT)
    text.from_string('\n'.join(lines) + '\n')
    return written


def fit(ob, arm, clone, kenshi, folder, stem, args, run=subprocess.run):
    """Fits the body at once (the panel's button runs the same steps without holding Blender): returns (exit code, the import's output,
    the files written)."""
    cmd, work = prepare(ob, arm, clone, kenshi, folder, stem, args)
    try: done = run(cmd, cwd=clone, capture_output=True, text=True, encoding='utf-8', errors='replace')
    finally: shutil.rmtree(work, ignore_errors=True)
    output = (done.stdout or '') + (done.stderr or '')
    return done.returncode, output, report(cmd, done.returncode, output, folder, stem, args)


def kenshi_races(context):
    """The Kenshi Races clone from Blendshi's preferences, else KENSHI_RACES_PATH."""
    addon = context.preferences.addons.get(__package__)
    return find_clone(addon.preferences.kenshi_races if addon else '')


class BLENDSHI_OT_fit_race(bpy.types.Operator):
    bl_idname = 'blendshi.fit_race'; bl_label = 'Fit as a race'
    bl_description = ('Hands the selected body, bound to the skeleton, to Kenshi Races\' race import, which fits it to the game\'s male or female '
                      'skeleton and writes <stem>.mesh, its textures and part map into a folder (your mod\'s items/races). Needs a Kenshi Races '
                      'clone and the .NET SDK')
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
        description='Any other race import options, as in Kenshi Races\' docs/race-import.md, e.g. neck=0.7 bust=female armfill')

    _timer = _proc = _log = None

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self); return {'RUNNING_MODAL'}

    def args(self):
        return options(self.rig, self.slim, [f for f in FLAGS if getattr(self, f)], self.more)

    def execute(self, context):
        from . import game
        clone = kenshi_races(context)
        addon = context.preferences.addons.get(__package__)
        kenshi = game.find(addon.preferences.kenshi if addon else '')
        self._folder, self._args = bpy.path.abspath(self.directory), self.args()
        try: self._cmd, self._work = prepare(context.object, bind.skeleton(), clone, kenshi, self._folder, self.stem, self._args)
        except (ValueError, OSError, RuntimeError) as e: self.report({'ERROR'}, str(e)); return {'CANCELLED'}
        self._log = open(os.path.join(self._work, 'import.log'), 'w', encoding='utf-8')
        try: self._proc = subprocess.Popen(self._cmd, cwd=clone, stdout=self._log, stderr=subprocess.STDOUT,
                                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except OSError as e: self.done(); self.report({'ERROR'}, f'The race import did not start: {e}'); return {'CANCELLED'}
        if bpy.app.background: self._proc.wait(); return self.finish(context)
        self._timer = context.window_manager.event_timer_add(0.5, window=context.window)
        context.window_manager.modal_handler_add(self)
        context.workspace.status_text_set('Fitting the body as a race (Esc stops it). Its first run builds the import, a minute or two')
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if event.type == 'ESC':
            self._proc.terminate(); self._proc.wait(); self.done(context)
            self.report({'WARNING'}, 'Stopped the race import'); return {'CANCELLED'}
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
            self.report({'ERROR'}, f'The race import failed: {last} (all of it is in the text "{TEXT}")'); return {'CANCELLED'}
        self.report({'INFO'}, f'Fitted {self.stem}: {", ".join(written)} in {self._folder}; its records for your mod are in the text "{TEXT}"')
        return {'FINISHED'}


CLASSES = (BLENDSHI_OT_fit_race,)
