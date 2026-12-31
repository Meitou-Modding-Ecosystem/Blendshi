# Builds the rig in the open file: the game's man (Body), skinned to his 30-bone skeleton (Skeleton), whose rest is the game's bind pose
# (arms hanging), with the game's skin, the T-pose and A-pose as one-frame actions and the game's clips as actions to play. All of it is read
# from the Kenshi install; nothing of the game's ships with Blendshi. Or the body may be a .glb with the same skeleton (the Meshy kit's man).
import bpy, math, os, tempfile
from mathutils import Matrix, Quaternion, Vector
from . import bind, clips, game

APOSE_DOWN, APOSE_FORWARD = 45, 10
"""
The A-pose's upper arms, in degrees below the T-pose's and forward of the sides: the game's clips hold the upper arm 60 to 80 degrees below
the T-pose (walk 62-76, idle 81, sitting 59; jog and run swing 10-70), so a piece made and bound here turns about half as far as from the
T-pose, which is what stretches a shoulder; arms further down fuse a generated model's sleeves to its sides.
"""


def body_glb_from_game(mesh, skeleton):
    """The game's man as a skinned .glb in a temporary folder, read from his .mesh and skeleton with Motion Lab's readers."""
    from .motionlab.ogre.load import load_mesh
    from .motionlab.gltf import write_glb
    glb = os.path.join(tempfile.mkdtemp(prefix='blendshi-'), 'body.glb')
    write_glb(glb, load_mesh(mesh, skeleton))
    return glb


def game_skin(body, mesh):
    """The game's own diffuses on the man (Blender reads .dds), when the install has them: the body's where his UVs' v is below 1, the
    head's above (the game draws the head from its own texture). Their alpha is a mask, not transparency, so it is kept out of the colour."""
    name = os.path.splitext(os.path.basename(mesh))[0]
    skins = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(mesh)))), 'skins', name)
    def image(file):
        path = os.path.join(skins, file)
        if not os.path.exists(path): return None
        im = bpy.data.images.load(path); im.alpha_mode = 'CHANNEL_PACKED'; im.pack(); return im
    body_im, head_im = image(name + '_body_diffuse.dds'), image(name + '_head_diffuse_HI.dds')
    if not body_im: return
    mat = bpy.data.materials.new('skin'); nt = mat.node_tree or (setattr(mat, 'use_nodes', True) or mat.node_tree)
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = body_im; colour = tex.outputs['Color']
    if head_im:
        head = nt.nodes.new('ShaderNodeTexImage'); head.image = head_im           # repeats, so v 1..2 reads it as 0..1
        uv = nt.nodes.new('ShaderNodeUVMap'); xyz = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(uv.outputs['UV'], xyz.inputs[0])
        above = nt.nodes.new('ShaderNodeMath'); above.operation = 'GREATER_THAN'; above.inputs[1].default_value = 1.0
        nt.links.new(xyz.outputs['Y'], above.inputs[0])
        mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
        nt.links.new(above.outputs[0], mix.inputs['Factor']); nt.links.new(tex.outputs['Color'], mix.inputs['A'])
        nt.links.new(head.outputs['Color'], mix.inputs['B']); colour = mix.outputs['Result']
    nt.links.new(colour, nt.nodes['Principled BSDF'].inputs['Base Color'])
    body.data.materials.clear(); body.data.materials.append(mat)


def blender(p): return Vector((p[0] / 10, -p[2] / 10, p[1] / 10))      # the game's units and axes -> Blender's


def matrix(t):
    """A bone's world transform from a clip (game units and axes, quaternion x y z w) in Blender's."""
    q = Quaternion((t[6], t[3], t[4], t[5])).to_matrix()
    C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))                       # game axes -> Blender axes
    return Matrix.Translation(blender(t[:3])) @ (C @ q @ C.transposed()).to_4x4()


def add_clip(arm, name, clip, bind_pose):
    """A clip as an action: each frame's bone poses set so the bones stand where the game puts them."""
    rest = {b.name: arm.matrix_world.inverted() @ b.matrix_local for b in arm.data.bones}
    fix = {n: matrix(bind_pose[n]).inverted() @ rest[n] for n in rest if n in bind_pose}
    act = bpy.data.actions.new(name.split('+')[0].replace(' lower', '')); act.use_fake_user = True
    arm.animation_data_create(); arm.animation_data.action = act
    for pb in arm.pose.bones: pb.rotation_mode = 'QUATERNION'
    for f, frame in enumerate(clip['frames']):
        target = {n: matrix(frame[n]) @ fix[n] for n in fix if n in frame}
        for pb in arm.pose.bones:
            if pb.name not in target: continue
            b = pb.bone
            parent = target[b.parent.name] @ rest[b.parent.name].inverted() if b.parent else Matrix()
            pb.matrix_basis = rest[pb.name].inverted() @ parent.inverted() @ target[pb.name] if b.parent else rest[pb.name].inverted() @ target[pb.name]
            pb.keyframe_insert('location', frame=f + 1); pb.keyframe_insert('rotation_quaternion', frame=f + 1)
    return act, len(clip['frames'])


def add_pose(arm, name, down=0, forward=0):
    """Both upper arms raised from the rest's hanging arms to the sides, down from straight out and forward by the angles, as a one-frame
    action: the T-pose and the A-pose."""
    act = bpy.data.actions.new(name); act.use_fake_user = True
    arm.animation_data_create(); arm.animation_data.action = act
    for pb in arm.pose.bones: pb.rotation_mode = 'QUATERNION'; pb.matrix_basis = Matrix()
    dn, fw = math.radians(down), math.radians(forward)
    for side, sign in (('R', -1), ('L', 1)):
        pb = arm.pose.bones[f'Bip01 {side} UpperArm']; b = pb.bone; head = b.head_local.copy()
        way = Vector((sign * math.cos(dn) * math.cos(fw), -math.cos(dn) * math.sin(fw), -math.sin(dn)))   # the man faces -Y
        q = Vector((0, 0, -1)).rotation_difference(way)
        pb.matrix = Matrix.Translation(head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-head) @ b.matrix_local
        bpy.context.view_layer.update()
    for pb in arm.pose.bones:
        pb.keyframe_insert('location', frame=1); pb.keyframe_insert('rotation_quaternion', frame=1)
    return act


def build(kenshi, body_glb=None):
    """Adds the rig to the open file's scene, from the Kenshi folder (and the body .glb, if one is given). Returns the skeleton object."""
    taken = [n for n in (bind.SKELETON, 'Body') if n in bpy.data.objects]
    if taken: raise RuntimeError(f'This file already has {" and ".join(taken)}: build the rig in a new file (File > New > General, delete the cube)')
    mesh, skeleton = game.path(kenshi, game.MALE_MESH), game.path(kenshi, game.MALE_SKELETON)
    data = clips.read(skeleton)
    glb = body_glb or body_glb_from_game(mesh, skeleton)
    if bpy.context.object and bpy.context.object.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb)
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == 'ARMATURE'); arm.name = bind.SKELETON
    meshes = [o for o in new if o.type == 'MESH']
    for o in meshes: o.name = 'Body'; o.hide_select = True
    body = bpy.data.objects['Body']
    if not body_glb:
        game_skin(body, mesh)
        try: os.remove(glb); os.rmdir(os.path.dirname(glb))
        except OSError: pass
    bind.hidden_regions(body)
    add_pose(arm, 'A-pose', APOSE_DOWN, APOSE_FORWARD); first = (add_pose(arm, 'T-pose'), 1)
    for name, clip in data['clips'].items(): add_clip(arm, name, clip, data['bind'])
    arm.animation_data.action = first[0]
    sc = bpy.context.scene; sc.frame_start = 1; sc.frame_end = first[1]; sc.render.fps = 30
    sc.frame_set(1)
    return arm
