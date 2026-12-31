# Reads the game's man, his skeleton, skin and animations from your Kenshi install and saves them as a ready Blender scene: the same rig the
# Kenshi tab's Build the rig makes, in the A-pose, frames 1 to 30, with the bottom timeline showing the Dope Sheet's Action Editor. Nothing of
# the game's is copied anywhere but into the .blend you name.
#   blender -b --factory-startup --python scripts/build_scene.py -- <out.blend> [<Kenshi folder>]
# Without a Kenshi folder it looks in KENSHI_PATH, Steam's libraries and the usual GOG folders.
import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import blendshi
from blendshi import game, rig

a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if not a: sys.exit('Usage: blender -b --factory-startup --python scripts/build_scene.py -- <out.blend> [<Kenshi folder>]')
bpy.ops.wm.read_factory_settings()
for ob in list(bpy.data.objects): bpy.data.objects.remove(ob)      # the start-up cube, light and camera
blendshi.register()
kenshi = game.find(a[1] if len(a) > 1 else '')
if not kenshi: sys.exit('No Kenshi install found: pass its folder or set KENSHI_PATH')
rig.build(kenshi)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a[0]))
print('saved', a[0])
