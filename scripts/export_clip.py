# Export clip to Kenshi without the window: writes an action of a rig file as the game's animation file, as the Kenshi tab's button does.
#   blender -b <rig.blend> --python <Blendshi>/scripts/export_clip.py -- <out folder> <clip> [--action NAME] [--races human_male,human_female]
#       [--mode keyed|auto] [--weapon katana] [--grip 1h|2h] [--director off|clearance|thrust|slash] [--loop] [--travel keep|remove]
#       [--package] [--mod-name NAME] [--heavy] [--motionlab FOLDER]
# --action: the action (default: the one the Skeleton plays). Each race's file goes to <out>/<race>/<clip>.skeleton; --package also builds a mod
# into <out>/mod. Timeline markers named `hit` are the blows. Motion Lab is --motionlab, else MOTIONLAB / PZA_MOTIONLAB, else the installed add-on;
# the Kenshi folder is KENSHI_PATH, else Steam's or GOG's. Prints one line per file written; exits 1 with the reason when it can't.
import argparse, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main(argv):
    ap = argparse.ArgumentParser(prog='export_clip.py')
    ap.add_argument('out'); ap.add_argument('clip')
    ap.add_argument('--action', default='')
    ap.add_argument('--races', default='human_male')
    ap.add_argument('--mode', choices=('keyed', 'auto'), default='keyed')
    ap.add_argument('--weapon', default='none'); ap.add_argument('--grip', choices=('none', '1h', '2h'), default='none')
    ap.add_argument('--director', choices=('off', 'clearance', 'thrust', 'slash'), default='off')
    ap.add_argument('--loop', action='store_true'); ap.add_argument('--travel', choices=('keep', 'remove'), default='keep')
    ap.add_argument('--package', action='store_true'); ap.add_argument('--mod-name', default=''); ap.add_argument('--heavy', action='store_true')
    ap.add_argument('--motionlab', default='')
    a = ap.parse_args(argv)
    import bpy
    from blendshi import bind, clip_export, game
    if not re.fullmatch(r'\w+', a.clip): return 'clip name: letters, digits and _ only'
    arm = bind.skeleton()
    if not arm: return 'no Skeleton in the file: open a rig file'
    action = bpy.data.actions.get(a.action) if a.action else (arm.animation_data.action if arm.animation_data else None)
    if action is None: return f'no action {a.action!r} in the file' if a.action else 'the Skeleton plays no action: pass --action'
    if a.weapon not in clip_export.WEAPONS: return f'unknown weapon {a.weapon!r} ({", ".join(clip_export.WEAPONS)})'
    kenshi = game.find('')
    if not kenshi: return 'no Kenshi install found: set KENSHI_PATH'
    package = {'mod_name': a.mod_name or a.clip, 'weapon_kind': 'katana' if a.weapon == 'none' else a.weapon, 'heavy': a.heavy} if a.package else None
    try:
        result, lines = clip_export.export(action, a.out, a.clip, clip_export.find(a.motionlab), kenshi,
                                           races=[r.strip() for r in a.races.split(',') if r.strip()], mode=a.mode, weapon=a.weapon,
                                           grip=a.grip, director=a.director, loop=a.loop, travel=a.travel, package=package)
    except (ValueError, RuntimeError, OSError) as e:
        return str(e)
    for line in lines: print(line)
    print(f'{a.clip}: {len(result["races"])} animation file(s), {len(result["hits_s"])} blow(s)')


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    try:
        error = main(argv)
    except SystemExit as e:          # argparse: bad arguments
        error = None if e.code == 0 else 'bad arguments (see the usage above)'
    if error:
        print('export_clip: ' + error, file=sys.stderr); sys.stdout.flush(); sys.stderr.flush(); os._exit(1)
    sys.stdout.flush(); os._exit(0)
