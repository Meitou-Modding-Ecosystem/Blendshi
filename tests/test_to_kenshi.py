# Runs scripts/to_kenshi.py as Blender runs it on a rig file, checks its refusals, and compares what it writes with the same item converted by
# another tool (Chocolate Robotics Expansion's ArmourImport, from that tool's export.py of the same file):
#   python tests/test_to_kenshi.py <blender> <rig.blend> <reference folder> <name> <size> [<piece>,...]
import os, subprocess, sys, tempfile
here = os.path.dirname(os.path.abspath(__file__)); script = os.path.join(os.path.dirname(here), 'scripts', 'to_kenshi.py')
blender, rig, ref, name, size = sys.argv[1:6]; pieces = sys.argv[6] if len(sys.argv) > 6 else ''
FAIL = []


def run(*args):
    r = subprocess.run([blender, '-b', '--factory-startup', rig, '--python-exit-code', '1', '--python', script, '--', *args],
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def check(ok, what):
    print(('ok   ' if ok else 'FAIL ') + what)
    if not ok: FAIL.append(what)


out = tempfile.mkdtemp(prefix='blendshi-to-kenshi-')
code, text = run(out, 'bad-name'); check(code == 1 and 'letters, digits and _' in text, 'refuses an item name with a dash')
code, text = run(out, name, '--pieces', 'NoSuchPiece'); check(code == 1 and "no object named 'NoSuchPiece'" in text, 'refuses a missing piece')
code, text = run(out, name, '--pieces', 'Skeleton'); check(code == 1 and 'is not bound' in text, 'refuses an object that is not bound')
code, text = run(out, name, '--size', '3000'); check(code == 1, 'refuses a size that is not offered')
args = [out, name, '--size', size] + (['--pieces', pieces] if pieces else [])
code, text = run(*args)
wrote = [l for l in text.splitlines() if l.startswith('wrote ')]
check(code == 0 and len(wrote) == 4, f'writes the item: exit {code}, {len(wrote)} files')
if code == 0:
    # compare in Blender's Python, which has numpy and the readers
    r = subprocess.run([blender, '-b', '--factory-startup', '--python-exit-code', '1', '--python-expr',
                        f'import sys; sys.path[:0] = [{os.path.dirname(here)!r}, {here!r}]; from compare import compare; '
                        f'sys.exit(1 if compare({out!r}, {ref!r}, {name!r}) else 0)'], capture_output=True, text=True)
    print('\n'.join(l for l in r.stdout.splitlines() if l.startswith(('ok', 'FAIL'))))
    check(r.returncode == 0, 'matches the reference')
else:
    print(text[-2000:])
sys.exit(1 if FAIL else 0)
