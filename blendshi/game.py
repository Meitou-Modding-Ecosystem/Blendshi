# Finds the Kenshi install whose character files the rig is built from: the folder set in Blendshi's preferences, KENSHI_PATH, then Steam's
# libraries and the usual GOG folders.
import os, re

MALE_MESH = ('data', 'character', 'meshes', 'human', 'human_male.mesh')
MALE_SKELETON = ('data', 'character', 'meshes', 'male_skeleton', 'male_skeleton.skeleton')
FEMALE_MESH = ('data', 'character', 'meshes', 'human', 'human_female.mesh')
FEMALE_SKELETON = ('data', 'character', 'meshes', 'female_skeleton', 'female_skeleton.skeleton')


def is_kenshi(folder):
    return bool(folder) and os.path.isfile(os.path.join(folder, *MALE_MESH))


def steam_roots():
    roots = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as k: roots.append(winreg.QueryValueEx(k, 'SteamPath')[0])
    except Exception: pass
    roots += [r'C:\Program Files (x86)\Steam', r'C:\Program Files\Steam', os.path.expanduser('~/.steam/steam'),
              os.path.expanduser('~/.local/share/Steam')]
    return roots


def candidates():
    if os.environ.get('KENSHI_PATH'): yield os.environ['KENSHI_PATH']
    for root in steam_roots():
        libraries = [root]
        vdf = os.path.join(root, 'steamapps', 'libraryfolders.vdf')
        if os.path.isfile(vdf):
            libraries += [p.replace('\\\\', '\\') for p in re.findall(r'"path"\s+"([^"]+)"', open(vdf, encoding='utf-8', errors='replace').read())]
        for lib in libraries: yield os.path.join(lib, 'steamapps', 'common', 'Kenshi')
    yield from (r'C:\GOG Games\Kenshi', r'C:\Program Files (x86)\GOG Galaxy\Games\Kenshi', r'C:\Program Files\GOG Galaxy\Games\Kenshi')


def find(preferred=''):
    """The Kenshi folder to read, or None: the preferred one if it is an install, else the first install found."""
    if is_kenshi(preferred): return preferred
    return next((c for c in candidates() if is_kenshi(c)), None)


def path(kenshi, parts): return os.path.join(kenshi, *parts)
