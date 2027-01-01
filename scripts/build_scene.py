# Reads the game's man and woman, their skeletons, skins and animations from your Kenshi install and saves them as a ready Blender scene: the same rig the
# Kenshi tab's Build the rig makes, in the A-pose, frames 1 to 30, with the bottom timeline showing the Dope Sheet's Action Editor. Nothing of
# the game's is copied anywhere but into the .blend you name.
#   blender -b --factory-startup --python scripts/build_scene.py -- <out.blend> [<Kenshi folder>] [--clips "<file.skeleton>;<file.skeleton>"]
# Without a Kenshi folder it looks in KENSHI_PATH, Steam's libraries and the usual GOG folders. --clips adds the clips of other animation files
# (a mod's), as Import clips from a .skeleton does.
import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import blendshi
from blendshi import clip_import, game, rig

a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
extra = ''
if '--clips' in a:
    i = a.index('--clips'); extra = a[i + 1] if i + 1 < len(a) else ''; del a[i:i + 2]
if not a: sys.exit('Usage: blender -b --factory-startup --python scripts/build_scene.py -- <out.blend> [<Kenshi folder>]')
bpy.ops.wm.read_factory_settings()
for ob in list(bpy.data.objects): bpy.data.objects.remove(ob)      # the start-up cube, light and camera
blendshi.register()
kenshi = game.find(a[1] if len(a) > 1 else '')
if not kenshi: sys.exit('No Kenshi install found: pass its folder or set KENSHI_PATH')
man = rig.build(kenshi)
if extra: clip_import.load_extra(extra, kenshi, man)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a[0]))
print('saved', a[0])
