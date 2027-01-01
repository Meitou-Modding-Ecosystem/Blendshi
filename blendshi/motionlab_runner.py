# Runs PZA's Kenshi Motion Lab on a clip saved from the rig, outside Blender's process (Export clip to Kenshi, clip_export.py). Run with a
# Python that has numpy (Blender's own does):
#   python motionlab_runner.py <job.json>
# The job names Motion Lab's folder (the one holding its `motionlab` package), the clip's .glb, the output folder, the clip's name, the races,
# and the mode: `keyed` writes the clip as keyed with Motion Lab's Kenshi writer (kenshi_export); `auto` runs Motion Lab's whole clean-up
# (`motionlab auto`: hinges, clearance, balance, likeness) for the weapon and grip. Each race's animation file goes to <out>/<race>/<name>.skeleton.
# With `package`, Motion Lab also builds a mod that adds the clip (`motionlab package`), into <out>/mod; blow times from the job's `hits` (the
# timeline's `hit` markers) replace the ones it measures. Prints one line per file written and, last, `RESULT <json>`; exits 1 with the reason.
import json, os, sys


def load(job):
    sys.path.insert(0, job['motionlab'])
    import motionlab  # noqa: F401  (fails here, with its reason, when the folder isn't Motion Lab)
    game_paths_here()
    only_target_bones()


def game_paths_here():
    """Motion Lab's race and weapon presets name the game's files with Windows backslashes: on Linux and macOS they name no file."""
    if os.sep == '\\': return
    from motionlab import auto
    auto.RACE_PRESETS.update({k: tuple(p.replace('\\', os.sep) for p in v) for k, v in auto.RACE_PRESETS.items()})
    auto.WEAPON_PRESETS.update({k: v.replace('\\', os.sep) for k, v in auto.WEAPON_PRESETS.items()})


def only_target_bones():
    """Motion Lab's Kenshi writer refuses a clip with a bone its target skeleton lacks; the rig's male skeleton has the jaw that female_skeleton
    hasn't. So each write keeps the tracks of the bones the target has, and says which it left out."""
    from motionlab import kenshi_export as ke
    build, clip_locals, target = ke.build, ke.clip_locals, {}

    def build_on_target(glb_path, skel_path, *args, **kw):
        target['bones'] = set(ke.bind_pose(skel_path))
        return build(glb_path, skel_path, *args, **kw)

    def target_locals(glb_path, fps=30.0):
        got = clip_locals(glb_path, fps)
        for name, (ts, bones) in got.items():
            gone = sorted(b for b in bones if b not in target.get('bones', bones))
            if gone: print(f'{name}: left out {", ".join(gone)} (not in the target skeleton)')
            got[name] = (ts, {b: v for b, v in bones.items() if b not in gone})
        return got

    ke.build, ke.clip_locals = build_on_target, target_locals


def race_skeleton(race, kenshi):
    from motionlab import auto
    if race not in auto.RACE_PRESETS: raise ValueError(f'unknown race {race!r} (Motion Lab knows {", ".join(sorted(auto.RACE_PRESETS))})')
    return os.path.join(kenshi, auto.RACE_PRESETS[race][1])


def keyed(job, race, out):
    """The clip as keyed, on the race's skeleton: its bones' turns and moves against the skeleton's bind pose, nothing changed."""
    from motionlab import kenshi_export as ke
    with open(race_skeleton(race, job['kenshi']), 'rb') as f: base = f.read()
    anims, info = ke.build(job['glb'], base, prefix='', fps=float(job.get('fps', 30)), travel=job.get('travel', 'keep'))
    (name, length, tracks), clip_info = anims[0], next(iter(info.values()))
    path = os.path.join(out, job['name'] + '.skeleton')
    ke.write_skeleton(base, [(job['name'], length, tracks)], path)
    return path, {'length_s': clip_info['length_s'], 'relocates': clip_info['relocates'], 'travel_m': clip_info['travel_m']}


def cleaned(job, race, out):
    """Motion Lab's clean-up for the race, weapon and grip (motionlab auto); its .skeleton names the clip pza_<name>."""
    from motionlab import auto
    report = auto.run_auto(job['glb'], out, name=job['name'], race=race, kenshi_dir=job['kenshi'], fps=int(job.get('fps', 30)),
                           make_gif=False, weapon=job.get('weapon') or None, grip=job.get('grip') or None,
                           director=job.get('director') or 'off', loop=bool(job.get('loop')))
    path = report['outputs'].get('skeleton')
    if not path: raise RuntimeError(f'Motion Lab wrote no .skeleton for {race}')
    return path, {'length_s': report.get('length_s'), 'passed': report.get('passed'),
                  'likeness': (report.get('likeness') or {}).get('verdict'), 'glb': report['outputs'].get('glb'),
                  'report': report['outputs'].get('report')}


def with_hits(classify, hits, length):
    """Motion Lab's move classifier with the blow times replaced by `hits` (seconds): `hit` and `hit_time_s` from the first, `hits` from all."""
    def classify_with_hits(*args, **kw):
        meta = classify(*args, **kw)
        if not hits or 'error' in meta: return meta
        span = float(meta.get('length') or length or 1.0)
        at = [round(min(0.95, max(0.05, h / span)), 3) for h in hits]
        meta['hit'], meta['hit_time_s'] = at[0], round(hits[0], 3)
        meta['hits'] = [{'limb': int(meta.get('limb', 1)), 'at': a} for a in at] if len(at) > 1 else None
        return meta
    return classify_with_hits


def package(job, glb, length):
    """A mod adding the clip, for the job's races (motionlab package)."""
    from motionlab import combat_eval, modpack
    p = job['package']
    combat_eval.classify_combat_clip = with_hits(combat_eval.classify_combat_clip, job.get('hits') or [], length)
    res = modpack.package_playable_mod(glb, out_dir=os.path.join(job['out'], 'mod'), mod_name=p.get('mod_name') or job['name'],
                                       kind='combat', weapon_kind=p.get('weapon_kind') or 'katana', is_heavy=bool(p.get('heavy')),
                                       is_dodge=bool(p.get('dodge')), races=tuple(job['races']), kenshi_dir=job['kenshi'])
    return res['mod_dir']


def run(job):
    load(job)
    result = {'name': job['name'], 'mode': job['mode'], 'hits_s': job.get('hits') or [], 'races': {}}
    for race in job['races']:
        out = os.path.join(job['out'], race); os.makedirs(out, exist_ok=True)
        path, info = (keyed if job['mode'] == 'keyed' else cleaned)(job, race, out)
        print('wrote', path); result['races'][race] = dict(info, skeleton=path)
    if job.get('package'):
        first = result['races'][job['races'][0]]
        glb = first.get('glb') or job['glb']
        result['mod'] = package(job, glb, first.get('length_s'))
        print('wrote', result['mod'])
    with open(os.path.join(job['out'], job['name'] + '.clip.json'), 'w', encoding='utf-8') as f: json.dump(result, f, indent=2)
    return result


if __name__ == '__main__':
    try:
        with open(sys.argv[1], encoding='utf-8') as f: job = json.load(f)
        print('RESULT ' + json.dumps(run(job)))
    except Exception as e:  # one line for the add-on to show: Motion Lab's own errors are many kinds
        print(f'motionlab_runner: {type(e).__name__}: {e}', file=sys.stderr); sys.stdout.flush(); sys.exit(1)
