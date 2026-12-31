# Blendshi

A Blender extension for making Kenshi armour. It puts the game's man in your file, binds your armour to his skeleton so it follows every
animation, and exports the pieces for the game.

- **Build the rig** from your own Kenshi install: the man with the game's skin, his 30-bone `Bip01` skeleton, a T-pose, an A-pose and the
  game's walk, jog, run, idle, crouch walk and sitting animations to check the fit with.
- **Bind** pieces worn (weights from the man's skin, kept to each limb, smoothed) or rigid on one bone, then **ease** them where the animations
  stretch them and **keep them out of the body**. Edit Mode tools fix single parts: hold stiff, rigid on a bone, weights from neighbours,
  blend on bones, restore from the source `.glb`.
- **Hide the body** by region, as the game's `hide body` does: the region buttons write each piece's list and mask the man under it.
- **Export to Kenshi**: the item's meshes for men and women on the game's skeletons, and its colour and normal textures as `.dds`, green
  glass made to glow if you like.
- **Fix the model**: copy a front skirt to the back, raise sleeves onto the arm line, paint metal where the colour map is plate, split a
  T-posed cuirass into a chest and rigid arm parts, bake a node-built or multi-material look, or a high poly, into one colour, metal and
  normal map.
- **Import from Kenshi**: a character's worn items from the game (and mods that make theirs in code) on the rig, as Meitou draws them,
  to animate around: armour bending with the bones, a weapon on its bone, the body hidden under them ([guide](docs/guide.md#import-from-kenshi)).
- **Export clip to Kenshi**: an action of the rig as the game's animation file for each race, through PZA's Kenshi Motion Lab, as keyed
  or cleaned up for a weapon and grip; `hit` markers are the blows; optionally a mod that adds it ([guide](docs/guide.md#export-clip-to-kenshi)).
- **Fit as a race**: a body of your own, bound to the rig, handed to Kenshi Races' race import, which fits it to the game's male or female
  skeleton and writes the race's mesh, textures and part map, with its records for your mod ([guide](docs/guide.md#fit-as-a-race)).
- **Tattoos**: drag a PNG onto a mesh (or **Add tattoo image**), slide it over the surface into place, and paint it into the mesh's colour
  texture for good, or export it for [Meitoos](https://github.com/Meitou-Modding-Ecosystem/Meitoos), the mod that lays tattoos on
  characters in the game ([guide](docs/guide.md#tattoos)).
- **Check the armour**: plays a clip and lists the frames where a piece sinks into the body or stretches, or a weapon in hand passes through
  the body, and selects the vertices at fault ([guide](docs/guide.md#check-the-armour)).
- **Without the window**: `scripts/to_kenshi.py` runs Export to Kenshi from a command line ([guide](docs/guide.md#export-to-kenshi-without-the-window)).
- **Fit from a spec**, without the window: `scripts/fit.py` puts a model on the man by numbers ([docs/fit-specs.md](docs/fit-specs.md)).

Blender 4.2 or newer. GPL-3.0-or-later. Nothing of the game ships with Blendshi.

## Install

1. Download `blendshi-<version>.zip` from the [releases](https://github.com/Meitou-Modding-Ecosystem/Blendshi/releases).
2. In Blender: Edit > Preferences > Get Extensions > the menu at the top right (v) > Install from Disk, and pick the zip.
3. Blendshi finds Kenshi in Steam's libraries or the usual GOG folders. If it doesn't, set the folder in its preferences (Edit > Preferences >
   Add-ons > Blendshi).

## Use

[docs/guide.md](docs/guide.md) walks through making a piece. In short: File > New > General, delete the cube, open the 3D view's sidebar (N),
Kenshi tab > **Build the rig**. Import your model, pose the man's arms into it, select it and click a bind button. Play the animations to check
it (Dope Sheet > Action Editor), then **Export to Kenshi**.

## Build from source

```powershell
blender --command extension build --source-dir blendshi --output-dir dist
```

## Tests

They need Blender and a Kenshi install, so they run on your machine, not in CI:

```powershell
blender -b --factory-startup --python tests/build_rig.py -- $env:TEMP\rig.blend
blender -b $env:TEMP\rig.blend --python tests/test_bind.py
```

`tests/test_clips.py` compares the animations read here with a clips file written by Chocolate Robotics Expansion's `ArmourImport clips`, and
`tests/test_convert.py` the meshes and textures of Export to Kenshi with `ArmourImport`'s for the same exported pieces
(`tests/export_pieces.py` exports them from a file). `tests/test_helpers.py` runs the Fix the model buttons, Load fitted piece and glowing
lenses on real models. `tests/test_bake.py` bakes made-up pieces and a high poly onto a low poly, `tests/test_import.py` imports a look on a made-up install
(`tests/fake_kenshi.py`), `tests/test_check.py` checks made-up pieces and a blade through a clip on it, and `tests/test_race.py` sends a bound body to a stand-in race
import, and `tests/test_tattoo.py` lays tattoos on made-up meshes: none needs a Kenshi install, and CI runs them in Blender 4.2 and 5.0. With `BLENDSHI_RACE_IMPORT` set to a Kenshi Races clone and `KENSHI_PATH` to Kenshi,
`tests/test_race.py` also fits the game's man through the real import and checks he comes back where he was. `tests/test_to_kenshi.py` runs `scripts/to_kenshi.py` on a rig file and compares it with ArmourImport's output.

[CREDITS.md](CREDITS.md) lists whose work is in here.
