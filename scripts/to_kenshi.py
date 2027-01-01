# Export to Kenshi without the window: writes the bound pieces of a rig file as one worn item for the game, as the Kenshi tab's button does.
#   blender -b <file.blend> --python <Blendshi>/scripts/to_kenshi.py -- <out folder> <item> [--size 512|1024|2048|4096] [--pieces a,b,...]
#       [--glow lenses|vials] [--glow-alpha N] [--bake]
# <item> names the files: <item>_male.mesh, <item>_female.mesh, <item>_d.dds, <item>_n.dds. --pieces names the objects that make the item
# (default: every bound piece in the file). --bake first bakes each piece's materials into one colour, metal and normal map at --size, as the
# Bake textures button does, for pieces whose look is procedural or spread over several materials (the file is not saved). Works on a rig
# file from Blendshi or from Chocolate Robotics Expansion's armour rig. The Kenshi folder is KENSHI_PATH, else Steam's or GOG's.
# Prints one line per file written; exits 1 with the reason when it can't.
import argparse, os, re, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main(argv):
    ap = argparse.ArgumentParser(prog='to_kenshi.py')
    ap.add_argument('out'); ap.add_argument('item')
    ap.add_argument('--size', type=int, default=2048, choices=(512, 1024, 2048, 4096))
    ap.add_argument('--pieces', default='')
    ap.add_argument('--glow', choices=('lenses', 'vials'))
    ap.add_argument('--glow-alpha', type=int, default=170)
    ap.add_argument('--bake', action='store_true')
    a = ap.parse_args(argv)
    import bpy
    from blendshi import convert, export, game
    if not re.fullmatch(r'\w+', a.item): return 'item name: letters, digits and _ only'
    bound = export.pieces()
    if a.pieces:
        chosen = []
        for name in (n.strip() for n in a.pieces.split(',') if n.strip()):
            ob = bpy.data.objects.get(name)
            if ob is None: return f'no object named {name!r} in the file'
            if ob not in bound: return f'{name!r} is not bound: bind it in the Kenshi tab first'
            chosen.append(ob)
    else:
        chosen = bound
    if not chosen: return 'no bound pieces in the file: bind them in the Kenshi tab first'
    if not bpy.data.objects.get('Skeleton'): return 'no Skeleton in the file: open a rig file'
    kenshi = game.find('')
    if not kenshi: return 'no Kenshi install found: set KENSHI_PATH'
    out = os.path.abspath(a.out); os.makedirs(out, exist_ok=True)
    work = tempfile.mkdtemp(prefix='blendshi-')
    try:
        if a.bake:
            from blendshi import bake
            for ob in chosen:
                try: bake.bake(ob, a.size)
                except (ValueError, RuntimeError) as e: return str(e)
                print(f'baked {ob.name}: {a.size} colour, metal and normal map')
        for line in export.export(work, set(chosen)): print(line)
        pairs = [(os.path.join(work, o.name + '.json'), os.path.join(work, o.name + '.glb')) for o in chosen]
        convert.convert(a.item, out, a.size, pairs, kenshi, log=print, glow=a.glow, glow_alpha=a.glow_alpha)
    except (ValueError, OSError, RuntimeError) as e:
        return f'conversion failed: {e}'
    finally:
        shutil.rmtree(work, ignore_errors=True)
    for suffix in ('_male.mesh', '_female.mesh', '_d.dds', '_n.dds'):
        path = os.path.join(out, a.item + suffix)
        if not os.path.isfile(path): return f'conversion failed: {path} was not written'
        print('wrote', path)


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    try:
        error = main(argv)
    except SystemExit as e:          # argparse: bad arguments
        error = None if e.code == 0 else 'bad arguments (see the usage above)'
    if error:
        print('to_kenshi: ' + error, file=sys.stderr); sys.stdout.flush(); sys.stderr.flush(); os._exit(1)
    sys.stdout.flush(); os._exit(0)
