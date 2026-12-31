# Exports a rig file's bound pieces with Export pieces, without saving the file:
#   blender -b <file.blend> --python tests/export_pieces.py -- <out folder>
import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import blendshi
blendshi.register()
for line in blendshi.export.export(sys.argv[sys.argv.index('--') + 1]): print('exported', line)
