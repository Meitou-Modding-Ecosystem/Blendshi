# Converts exported pieces with Blendshi and compares the result with the same pieces converted by another tool (Chocolate Robotics
# Expansion's ArmourImport): the same vertices and triangles, each vertex in the same place with the same bones, and textures alike.
#   blender -b --factory-startup --python tests/test_convert.py -- <reference folder> <name> <size> <piece.json> <model.glb> [...]
import sys, os, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blendshi import convert, game
from compare import compare

a = sys.argv[sys.argv.index('--') + 1:]
ref, name, size = a[0], a[1], int(a[2])
out = tempfile.mkdtemp(prefix='blendshi-convert-')
convert.convert(name, out, size, list(zip(a[3::2], a[4::2])), game.find())
sys.exit(1 if compare(out, ref, name) else 0)
