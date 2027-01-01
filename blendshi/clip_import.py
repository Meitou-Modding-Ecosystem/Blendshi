# Import clips from a .skeleton: the clips of any Kenshi animation file (a mod's, your own) as actions on the rig, to play, study or edit and
# export again (Export clip to Kenshi). A file that carries its bones (the game's skeletons, Kenshi Animations' files) is read as it is; a file
# of clips alone names its bones by handle, so it is read with the game skeleton of its body: the man's (male_skeleton) or the woman's
# (female_skeleton), whose handles differ. The man's clips go on the Skeleton under their own names, the woman's on her Skeleton as
# `<clip> female` (woman.py). Nothing is copied but into the open file. The files in Blendshi's preferences (Extra clip files) come with each
# rig built.
import bpy, os
from . import bind, clips, game, rig, woman


def sex_of(path, bone_names):
    """'male' or 'female': by the bones (the man's jaw, the woman's own two) when the file has them, else by its name (_f, _female)."""
    if bone_names:
        if any('Boob' in n for n in bone_names): return 'female'
        return 'male'
    stem = os.path.splitext(os.path.basename(path))[0].lower()
    return 'female' if stem.endswith(('_f', '_female', 'female')) and not stem.endswith('_male') else 'male'


def wanted(names, only):
    """The clip names to take: those containing any of the words in `only` (split by commas; none: all)."""
    words = [w.strip().lower() for w in (only or '').split(',') if w.strip()]
    return [n for n in names if not words or any(w in n.lower() for w in words)]


def load(path, kenshi, only='', sex='AUTO', man=None):
    """Adds the file's clips (those `only` names) to the rig as actions. Returns (sex, [action names])."""
    man = man or bind.skeleton()
    if not man: raise ValueError('Build the rig first')
    if not os.path.isfile(path): raise ValueError(f'No file {path}')
    bone_names, clip_names = clips.names(path)
    if not clip_names: raise ValueError(f'{os.path.basename(path)} holds no clips')
    sex = sex_of(path, bone_names) if sex == 'AUTO' else sex.lower()
    take = wanted(clip_names, only)
    if not take: raise ValueError(f'No clip in {os.path.basename(path)} matches "{only}"')
    base = game.path(kenshi, game.FEMALE_SKELETON if sex == 'female' else game.MALE_SKELETON) if kenshi else None
    if not bone_names and not (base and os.path.isfile(base)):
        raise ValueError('The file has no bones of its own: it needs your Kenshi install (set its folder in Blendshi\'s preferences)')
    arm = man
    if sex == 'female':
        arm = bpy.data.objects.get(bind.WOMAN_SKELETON) or (woman.add(kenshi, man) if kenshi else None)
        if not arm: raise ValueError('The woman\'s clips need her on the rig: set your Kenshi folder in Blendshi\'s preferences')
    data = clips.read(path, specs=tuple(take), bones_from=base)
    rest = {b.name for b in arm.data.bones}
    if not rest & set(data['bind']): raise ValueError(f'{os.path.basename(path)}\'s bones are not the rig\'s')
    kept = arm.animation_data.action if arm.animation_data else None
    added = []
    for name in take:
        act, _ = rig.add_clip(arm, name, data['clips'][name], data['bind'], woman.SUFFIX if sex == 'female' else '')
        added.append(act.name)
    arm.animation_data.action = kept
    return sex, added


def extra_files(text):
    """The paths in the preferences' Extra clip files: split by ; or new lines, each expanded (~, %VARIABLES%)."""
    return [os.path.expandvars(os.path.expanduser(p.strip().strip('"'))) for p in text.replace('\n', ';').split(';') if p.strip()]


def load_extra(text, kenshi, man=None, log=print):
    """Loads every file in Extra clip files; a file that can't be read is named in the log and skipped."""
    for path in extra_files(text):
        try:
            sex, added = load(path, kenshi, man=man)
            log(f'{os.path.basename(path)}: {len(added)} clip(s) for the {"woman" if sex == "female" else "man"}')
        except (ValueError, OSError, RuntimeError) as e:
            log(f'{os.path.basename(path)}: skipped ({e})')


class BLENDSHI_OT_import_clips(bpy.types.Operator):
    bl_idname = 'blendshi.import_clips'; bl_label = 'Import clips from a .skeleton'; bl_options = {'REGISTER', 'UNDO'}
    bl_description = ('Adds the clips of a Kenshi animation file (a mod\'s or your own .skeleton) to the rig as actions: the man\'s under their '
                      'own names, the woman\'s as <clip> female. A file of clips alone is read with the game skeleton of its body')
    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob: bpy.props.StringProperty(default='*.skeleton', options={'HIDDEN'})
    only: bpy.props.StringProperty(name='Clips', default='', description='Only the clips whose names contain one of these words (split by '
                                   'commas). Empty: every clip in the file')
    sex: bpy.props.EnumProperty(name='Body', default='AUTO', items=[
        ('AUTO', 'From the file', 'The woman\'s if the file has her bones, or, without bones, if its name ends in _f or _female'),
        ('MALE', 'The man', 'male_skeleton'), ('FEMALE', 'The woman', 'female_skeleton')])

    @classmethod
    def poll(cls, context): return bind.skeleton() is not None

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self); return {'RUNNING_MODAL'}

    def execute(self, context):
        from . import kenshi_folder
        try: sex, added = load(bpy.path.abspath(self.filepath), kenshi_folder(context), self.only, self.sex)
        except (ValueError, OSError, RuntimeError) as e: self.report({'ERROR'}, str(e)); return {'CANCELLED'}
        self.report({'INFO'}, f'{len(added)} clip(s) for the {"woman" if sex == "female" else "man"}: {", ".join(added[:8])}'
                    + (' ...' if len(added) > 8 else ''))
        return {'FINISHED'}


CLASSES = (BLENDSHI_OT_import_clips,)
