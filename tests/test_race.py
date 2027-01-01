# Fit as a race on a made-up install (fake_kenshi.py), no game or .NET needed: a body bound to the skeleton goes out as a .glb in the game's
# bind pose with its joints named as a Biped's, the race fitter is run with the options in their order, the download's built fitter first,
# else `dotnet run` on its project in a clone, and its answer and the race's records land in a text; wrong bodies, fitters and options are
# refused. The fitter here is a stand-in that notes how it was called and writes the files the real one does. Line up on the man stands a
# loose body on him, scaled to his height, in the pose nearest its arms, its own rig moving with it.
#   blender -b --factory-startup --python-exit-code 1 --python tests/test_race.py
# With BLENDSHI_FITTER set to a built fitter (dotnet publish fitter/RaceImport) and KENSHI_PATH to a Kenshi install, it also fits the game's
# own man through the real fitter and checks he comes back where he was, on the same bones.
import bpy, json, os, shutil, struct, sys, tempfile, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fake_kenshi
import blendshi
from blendshi import bind, game, glb, race, rig
from mathutils import Matrix

FAIL = []
REAL_FITTER, REAL_KENSHI = os.environ.get('BLENDSHI_FITTER'), os.environ.get('KENSHI_PATH')


def check(ok, what):
    print(('ok   ' if ok else 'FAIL ') + what)
    if not ok: FAIL.append(what)


def png(path, w=8, h=8):
    rows = b''.join(b'\0' + bytes((200, 120, 80, 255) * w) for _ in range(h))
    def chunk(kind, data): return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows))
                + chunk(b'IEND', b''))
    return path


def skin(name, image=None):
    """A material whose base colour is the image, or plain."""
    mat = bpy.data.materials.new(name)
    if bpy.app.version < (5, 0): mat.use_nodes = True
    if image:
        nt = mat.node_tree; tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = bpy.data.images.load(image)
        nt.links.new(tex.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])
    return mat


def own_body(name, image):
    """A body of the user's own, bound to the skeleton: here the man's mesh copied, in a skin of its own."""
    body = bpy.data.objects['Body']
    ob = body.copy(); ob.data = body.data.copy(); ob.name = name; ob.hide_select = False
    bpy.context.collection.objects.link(ob)
    ob.data.materials.clear(); ob.data.materials.append(skin(name + ' skin', image))
    ob['fit'] = ob.name
    return ob


FAKE = '''import json, os, shutil, sys
args = sys.argv[1:]; i = args.index('--') if '--' in args else -1; body, kenshi, out, stem = args[i + 1:i + 5]
here = os.path.dirname(os.path.abspath(__file__))
shutil.copy(body, os.path.join(here, 'got.glb'))
json.dump({'args': args, 'cwd': os.getcwd()}, open(os.path.join(here, 'called.json'), 'w'))
if stem == 'broken': print('Race import failed: test/no skinned mesh', file=sys.stderr); sys.exit(1)
for f in (stem + '.mesh', stem + '_d.dds', stem + '_parts.png'): open(os.path.join(out, f), 'wb').write(b'x')
print('Race body ' + stem + ' (male_skeleton.skeleton): 24 vertices')
'''


def fake_program(path, mode=0o755):
    """A program at path (a shell script; a .cmd beside it on Windows) running the stand-in fitter, which notes its arguments, where it ran
    and the body it got in its folder. On Windows an .exe path also gets a file of that name, so the fitter is found there (it is not run
    there: the tests that run it are skipped on Windows)."""
    folder = os.path.dirname(path); os.makedirs(folder, exist_ok=True)
    script = os.path.join(folder, 'fake_fitter.py')
    with open(script, 'w') as f: f.write(FAKE)
    if os.name == 'nt':
        with open(path + '.cmd', 'w') as f: f.write(f'@"{sys.executable}" "{script}" %*\n')
        if path.endswith('.exe'): open(path, 'w').close()
    else:
        with open(path, 'w') as f: f.write(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n')
        os.chmod(path, mode)
    return folder


def fake_dotnet(folder):
    """A `dotnet` on PATH that runs the stand-in fitter."""
    fake_program(os.path.join(folder, 'dotnet'))
    os.environ['PATH'] = folder + os.pathsep + os.environ.get('PATH', '')


def fake_clone(folder, engine=True):
    """A folder laid out as a clone of this repo: the add-on, the fitter's project and (unless not) the engine submodule. Returns the
    add-on's folder."""
    for parts in (race.SOURCE, *((race.ENGINE,) if engine else ())):
        path = os.path.join(folder, *parts); os.makedirs(os.path.dirname(path), exist_ok=True); open(path, 'w').close()
    os.makedirs(os.path.join(folder, 'blendshi'), exist_ok=True)
    return os.path.join(folder, 'blendshi')


def called(bin_dir): return json.load(open(os.path.join(bin_dir, 'called.json')))


def joints_of(path):
    js, _ = glb._read(path)
    skinned = [n for n in js['nodes'] if 'mesh' in n and 'skin' in n]
    return js, skinned, [js['nodes'][j]['name'] for j in js['skins'][skinned[0]['skin']]['joints']] if skinned else []


def positions(path):
    """The first skinned mesh's vertex positions in the .glb (glTF's: metres, y up)."""
    import numpy
    js, bin_ = glb._read(path)
    node = next(n for n in js['nodes'] if 'mesh' in n and 'skin' in n)
    acc = js['accessors'][js['meshes'][node['mesh']]['primitives'][0]['attributes']['POSITION']]
    view = js['bufferViews'][acc['bufferView']]
    start = view.get('byteOffset', 0) + acc.get('byteOffset', 0)
    return numpy.frombuffer(bin_[start:start + acc['count'] * 12], numpy.float32).reshape(-1, 3)


def bind_pose(ob):
    """The mesh's own (bind pose) vertices in glTF's axes."""
    import numpy
    return numpy.array([(v.co.x, v.co.z, -v.co.y) for v in ob.data.vertices])


# The names, the checks that need no Blender scene.
check(race.biped('Bip01') == 'Bip001' and race.biped('Bip01 L Hand') == 'Bip001 L Hand', 'the game\'s bones are named as a Biped\'s')
check(race.biped('Bip01Nub') == 'Bip01Nub' and race.biped('mixamorig:Hips') == 'mixamorig:Hips' and race.biped('tail1') == 'tail1',
      'other names stay')
check(race.options() == ['male'], 'by default only the rig')
check(race.options('female', 0.5, {'palms', 'headless'}, 'neck=0.7  attach="C:\\My parts\\horns.glb" "attach=D:\\p q.glb"') ==
      ['female', '0.5', 'headless', 'palms', 'neck=0.7', 'attach=C:\\My parts\\horns.glb', 'attach=D:\\p q.glb'],
      f'options in order, paths with spaces kept whole: {race.options("female", 0.5, {"palms", "headless"}, "neck=0.7")}')
work = tempfile.mkdtemp(prefix='blendshi-race-test-')
check(race.find_fitter(os.path.join(work, 'nothing')) is None and 'Blendshi download for your system' in race.fitter_problem(None),
      'no fitter is refused, saying which download has one')
half = fake_clone(os.path.join(work, 'half'), engine=False)
check(race.find_fitter(half) == ('source', os.path.join(work, 'half', *race.SOURCE)), 'a clone\'s fitter project is found beside the add-on')
check('git submodule update --init' in race.fitter_problem(race.find_fitter(half)), 'a clone without its engine says how to get it')
clone = fake_clone(os.path.join(work, 'Blendshi'))
source = race.find_fitter(clone)
addon = os.path.join(work, 'addon'); os.makedirs(addon)
built_dir = fake_program(os.path.join(addon, race.BUILT, race.exe_name()), mode=0o644)   # an extension's zip keeps no modes
built = race.find_fitter(addon)
check(built == ('built', os.path.join(addon, race.BUILT, race.exe_name())) and race.fitter_problem(built) is None,
      'the download\'s built fitter is found and needs nothing else')
fake_program(os.path.join(work, 'Blendshi', 'blendshi', race.BUILT, race.exe_name()))
check(race.find_fitter(clone)[0] == 'built', 'a built fitter comes before the source')
shutil.rmtree(os.path.join(work, 'Blendshi', 'blendshi', race.BUILT))
check(race.mod_folder(os.path.join(work, 'MyMod', 'items', 'races')) == 'MyMod' and race.mod_folder(work) == 'MyMod',
      'the mod\'s folder is read from <Mod>/items/races')
check(race.race_name('mymod_Crab_Queen') == 'crabqueen' and race.race_name('naga') == 'naga', 'the race\'s name is one lowercase word')

# The body: bound, one material, an image.
root = tempfile.mkdtemp(prefix='blendshi-fake-kenshi-')
fake_kenshi.write_install(root)
bpy.ops.wm.read_factory_settings(use_empty=True)
blendshi.register()
arm = rig.build(root)
image = png(os.path.join(work, 'skin.png'))
ob = own_body('My race', image)
check(race.body_problem(ob, arm) is None, 'a body bound to the skeleton can go')
check('game\'s man' in race.body_problem(bpy.data.objects['Body'], arm), 'the game\'s man is refused')
loose = ob.copy(); loose.data = ob.data.copy(); loose.name = 'loose'; bpy.context.collection.objects.link(loose)
for m in list(loose.modifiers): loose.modifiers.remove(m)
check('not bound' in race.body_problem(loose, arm), 'a mesh not bound to the skeleton is refused')
two = ob.copy(); two.data = ob.data.copy(); two.name = 'two'; bpy.context.collection.objects.link(two)
two.data.materials.append(skin('second', image)); two.data.polygons[0].material_index = 1
check('2 materials' in race.body_problem(two, arm), 'a body of two materials is refused (the import reads the first)')
check('Select the body' in race.body_problem(None, arm), 'nothing selected is refused')

# The .glb: the bind pose whatever the rig plays, the joints renamed, the colour image, the scene as it was.
arm.animation_data.action = bpy.data.actions['walk']; bpy.context.scene.frame_set(7)
loose.select_set(True); bpy.context.view_layer.objects.active = loose; ob.hide_set(True)
glb_path = os.path.join(work, 'body.glb')
joints = race.export_body(ob, arm, glb_path)
check(not [j for j in joints if j == 'Bip01' or j.startswith('Bip01 ')], 'no joint keeps the game\'s Bip01 name')
need = {'Bip001 ' + n for n in ('Pelvis', 'Spine', 'Spine1', 'Spine2', 'Neck', 'Head')} | \
       {f'Bip001 {s} {n}' for s in 'LR' for n in ('Clavicle', 'UpperArm', 'Forearm', 'Hand', 'Thigh', 'Calf', 'Foot', 'Toe0')}
check(need <= set(joints), f'every joint the import needs is there: {sorted(need - set(joints))} missing')
js, skinned, _ = joints_of(glb_path)
check(len(skinned) == 1 and not [n for n in js['nodes'] if 'mesh' in n and n is not skinned[0]], 'one skinned mesh and no other (the man stays out)')
check(not js.get('animations'), 'no animation goes with it')
import numpy
got, want = positions(glb_path), bind_pose(ob)
check(len(got) >= len(want), f'every vertex went out: {len(got)} for {len(want)}')
gap = max(numpy.abs(got.min(0) - want.min(0)).max(), numpy.abs(got.max(0) - want.max(0)).max())
check(gap < 1e-4, f'in the bind pose, not the walk shown (bounds {gap:.6f} m apart)')
check(arm.animation_data.action.name == 'walk' and bpy.context.scene.frame_current == 7, 'the clip and frame shown stay')
check(ob.hide_get() and loose.select_get() and bpy.context.view_layer.objects.active == loose and not ob.select_get(),
      'what was shown, selected and active is put back')
ob.hide_set(False)
plain = own_body('plain', None)
try: race.export_body(plain, arm, os.path.join(work, 'plain.glb')); check(False, 'a body with no colour image is refused')
except ValueError as e: check('base colour image' in str(e), 'a body with no colour image is refused, saying what to give it')

# The built fitter: run with the options in order, in a folder of its own, its answer and the race's records in the text.
out = os.path.join(work, 'MyMod', 'items', 'races')
if os.name != 'nt':
    code, output, written = race.fit(ob, arm, built, root, out, 'mymod_crab', race.options('male', 1, {'headless'}))
    c = called(built_dir)
    check(code == 0 and 'Race body mymod_crab' in output, f'the fitter ran: {code} {output.strip()}')
    check(os.access(built[1], os.X_OK), 'the built fitter is made runnable')
    check(c['args'][1:] == [root, out, 'mymod_crab', 'male', 'headless'], f'the body, the install, the folder, the stem and the options: {c["args"]}')
    check(os.path.basename(os.path.realpath(c['cwd'])).startswith('blendshi-race-'), 'it runs in a folder of its own')
    check(c['args'][0].endswith('mymod_crab.glb') and not os.path.exists(os.path.dirname(c['args'][0])), 'the body\'s .glb is gone after')
    check(joints_of(os.path.join(built_dir, 'got.glb'))[2] == joints, 'the fitter got the body as exported')
    check(written == ['mymod_crab.mesh', 'mymod_crab_d.dds', 'mymod_crab_parts.png'], f'the files written are named: {written}')
    text = bpy.data.texts[race.TEXT].as_string()
    check('Race body mymod_crab' in text and 'Wrote into' in text, 'the text has the fitter\'s answer')
    check('new("crab", "30-MyMod.mod"' in text and 'new RaceBody("MyMod", "mymod_crab", NormalMap: false, HumanHead: true)' in text
          and 'Female: null' in text and 'new RaceCharacter("crab", "31-MyMod.mod", Female: false)' in text,
          'and the race\'s records, its mod folder, normal map and human head as written')

# From a clone: dotnet run on its fitter project.
bin_dir = os.path.join(work, 'bin'); os.makedirs(bin_dir)
fake_dotnet(bin_dir)
code, output, written = race.fit(ob, arm, source, root, out, 'mymod_crab', race.options('male', 1, {'headless'}))
c = called(bin_dir); i = c['args'].index('--')
check(code == 0 and c['args'][:i] == ['run', '--project', source[1], '-c', 'Release'], f'dotnet run on the clone\'s fitter: {c["args"][:i]}')
check(c['args'][i + 2:] == [root, out, 'mymod_crab', 'male', 'headless'], f'then the same arguments: {c["args"][i + 2:]}')
code, output, written = race.fit(ob, arm, source, root, out, 'broken', race.options())
text = bpy.data.texts[race.TEXT].as_string()
check(code == 1 and 'no skinned mesh' in output and 'exit code 1' in text and 'RaceBody' not in text and written == [],
      'a failed fit says so, with no records')
for bad, why in (('my race', 'letters, digits'), ('', 'letters, digits')):
    try: race.fit(ob, arm, source, root, out, bad, race.options()); check(False, f'stem {bad!r} is refused')
    except ValueError as e: check(why in str(e), f'stem {bad!r} is refused')
try: race.fit(ob, arm, race.find_fitter(half), root, out, 'x', race.options()); check(False, 'a clone without its engine stops the fit')
except ValueError as e: check('submodule' in str(e), 'a clone without its engine stops the fit before anything is written')
try: race.fit(ob, arm, None, root, out, 'x', race.options()); check(False, 'no fitter stops the fit')
except ValueError as e: check('download' in str(e), 'no fitter stops the fit')

# The button, as the panel runs it (in the background it waits for the import).
os.environ['KENSHI_PATH'] = root
race.HERE = clone
for o in bpy.context.view_layer.objects: o.select_set(False)
ob.select_set(True); bpy.context.view_layer.objects.active = ob
result = bpy.ops.blendshi.fit_race(directory=out, stem='mymod_crabqueen', rig='female', slim=0.5, palms=True, more='neck=0.7')
c = called(bin_dir); i = c['args'].index('--')
check(result == {'FINISHED'} and c['args'][i + 2:] == [root, out, 'mymod_crabqueen', 'female', '0.5', 'palms', 'neck=0.7'],
      f'the button runs the fitter with its settings: {result} {c["args"][i + 2:]}')
text = bpy.data.texts[race.TEXT].as_string()
check('Male: null, Female: new RaceBody("MyMod", "mymod_crabqueen", NormalMap: false)' in text and 'Female: true' in text,
      'a female body\'s records make a woman')
try: bpy.ops.blendshi.fit_race(directory=out, stem='broken'); check(False, 'the button stops on a failed import')
except RuntimeError as e: check('The race fitter failed' in str(e) and 'no skinned mesh' in str(e), f'the button stops on a failed import: {e}')

# Line up on the man: a loose body of another size, placed anywhere, stands on him, at his height, its soles on his and its chest over his,
# and the man takes the pose nearest its arms.
import numpy
man_body = bpy.data.objects['Body']


def loose_copy(name, pose):
    """The man's body as it shows in a pose, as a loose mesh of its own (no rig, no masks)."""
    arm.animation_data.action = bpy.data.actions[pose]; bpy.context.scene.frame_set(1)
    P = race.points(man_body, bpy.context)
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in P], [], [tuple(f.vertices) for f in man_body.data.polygons])
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    return o


def stands_on_man(o, pose):
    h, _, foot = race.stance(race.points(o, bpy.context))
    arm.animation_data.action = bpy.data.actions[pose]; bpy.context.scene.frame_set(1)
    mh, _, mfoot = race.stance(race.points(man_body, bpy.context))
    return abs(h - mh), float(numpy.linalg.norm(foot - mfoot))


arm.animation_data.action = bpy.data.actions['walk']
tposed = loose_copy('T body', 'T-pose'); tposed.scale = (0.6, 0.6, 0.6); tposed.location = (3, -2, 0.7)
got, s, moved = race.line_up(tposed, arm, bpy.context)
dh, df = stands_on_man(tposed, 'T-pose')
check(got == 'T-pose' and arm.animation_data.action.name == 'T-pose', f'a T-posed body puts the man in the T-pose ({got})')
check(abs(s - 1 / 0.6) < 1e-3 and dh < 1e-4 and df < 1e-4, f'it is scaled to his height and stands on him (scale {s:.4f}, {dh:.1e} m, {df:.1e} m)')
aposed = loose_copy('A body', 'A-pose'); aposed.scale = (1.3, 1.3, 1.3); aposed.location = (-1, 4, -0.2)
got, s, _ = race.line_up(aposed, arm, bpy.context)
dh, df = stands_on_man(aposed, 'A-pose')
check(got == 'A-pose' and dh < 1e-4 and df < 1e-4, f'an A-posed body puts him in the A-pose and stands on him ({got}, {dh:.1e} m, {df:.1e} m)')
kept = loose_copy('kept', 'T-pose'); kept.scale = (2, 2, 2)
got, s, _ = race.line_up(kept, arm, bpy.context, pose='A-pose', scale=False)
check(got == 'A-pose' and s == 1 and tuple(kept.scale) == (2, 2, 2), 'a pose can be picked, and its size kept')

# A body with a rig of its own (an imported .glb's armature, scaled as Meshy's is): the rig moves, the body with it
own_rig = bpy.data.objects.new('Armature', bpy.data.armatures.new('Armature')); bpy.context.collection.objects.link(own_rig)
rigged = loose_copy('rigged', 'T-pose'); rigged.parent = own_rig
own_rig.scale = (0.01, 0.01, 0.01); own_rig.location = (5, 5, 0); rigged.scale = (60, 60, 60)
basis = rigged.matrix_basis.copy()
got, s, _ = race.line_up(rigged, arm, bpy.context)
dh, df = stands_on_man(rigged, 'T-pose')
check(dh < 1e-4 and df < 1e-4 and rigged.matrix_basis == basis and rigged.parent == own_rig, f'its own rig moves it onto him ({dh:.1e} m, {df:.1e} m)')
parented = loose_copy('on the skeleton', 'T-pose'); parented.parent = arm; parented.location = (0.5, 0, 0)
race.line_up(parented, arm, bpy.context)
check(arm.matrix_world == Matrix() and stands_on_man(parented, 'T-pose')[1] < 1e-4, 'a body parented to the man moves, not the man')

check('bound already' in race.line_up_problem(ob, arm), 'a body bound already is refused')
check('game\'s' in race.line_up_problem(man_body, arm) and 'Select your body' in race.line_up_problem(None, arm), 'the game\'s man and nothing are refused')
for o in bpy.context.view_layer.objects: o.select_set(False)
button = loose_copy('button', 'T-pose'); button.location = (2, 0, 1); button.select_set(True); bpy.context.view_layer.objects.active = button
check(bpy.ops.blendshi.line_up() == {'FINISHED'} and stands_on_man(button, 'T-pose')[1] < 1e-4, 'the button lines up the active body')
check(bpy.ops.blendshi.line_up.poll(), 'the button is there while the man shows')

real = REAL_FITTER
if real:
    # The game's own man through the real fitter: what comes back is the man, on his own bones.
    import numpy
    from blendshi.motionlab.ogre.load import load_mesh
    os.environ['PATH'] = os.environ['PATH'].split(os.pathsep, 1)[1]
    if REAL_KENSHI: os.environ['KENSHI_PATH'] = REAL_KENSHI
    else: os.environ.pop('KENSHI_PATH', None)
    kenshi = game.find('')
    check(os.path.isfile(real) and kenshi is not None, f'the built fitter and the install are there: {real}, {kenshi}')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    arm = rig.build(kenshi)
    man = own_body('Man', png(os.path.join(work, 'man.png')))
    out = os.path.join(work, 'real')
    code, output, written = race.fit(man, arm, ('built', real), kenshi, out, 'blendshi_test_man', race.options())
    print('     ' + output.strip().splitlines()[-1] if output.strip() else '')
    check(code == 0 and 'blendshi_test_man.mesh' in written, f'the fitter fitted him: {code}')
    skeleton = game.path(kenshi, game.MALE_SKELETON)
    a, b = load_mesh(game.path(kenshi, game.MALE_MESH), skeleton), load_mesh(os.path.join(out, 'blendshi_test_man.mesh'), skeleton)
    near, dist = numpy.empty(len(b.verts), int), numpy.empty(len(b.verts))
    for s in range(0, len(b.verts), 500):
        D = numpy.linalg.norm(b.verts[s:s + 500, None, :] - a.verts[None, :, :], axis=2); near[s:s + 500] = D.argmin(1); dist[s:s + 500] = D.min(1)
    check(dist.mean() < 0.003 and numpy.percentile(dist, 95) < 0.015,
          f'he comes back where he was: {dist.mean() * 1000:.1f} mm on average, {numpy.percentile(dist, 95) * 1000:.1f} mm at the 95th percentile')
    def heaviest(m, k): return m.skeleton.names[m.joints[k][numpy.argmax(m.weights[k])]].replace('Jaw', 'Head')
    same = sum(heaviest(a, near[k]) == heaviest(b, k) for k in range(len(b.verts))) / len(b.verts)
    check(same > 0.97, f'on his own bones: {same:.1%} of vertices on the bone the nearest of the man\'s is (the jaw rides the head)')

shutil.rmtree(work, ignore_errors=True); shutil.rmtree(root, ignore_errors=True)
print(f'{len(FAIL)} failed' if FAIL else 'all passed')
if FAIL: sys.exit(1)
