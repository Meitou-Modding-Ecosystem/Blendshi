# Builds the rig into a new file, as the Kenshi tab's Build the rig does, for the tests:
#   blender -b --factory-startup --python tests/build_rig.py -- <out.blend> [<Kenshi folder>]
import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import blendshi
from blendshi import game, rig

a = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
blendshi.register()
kenshi = game.find(a[1] if len(a) > 1 else '')
if not kenshi: sys.exit('No Kenshi install found: pass its folder or set KENSHI_PATH')
rig.build(kenshi)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a[0]))
print('saved', a[0])
