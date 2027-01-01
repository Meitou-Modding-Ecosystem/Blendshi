# Blendshi

A Blender extension for making Kenshi armour, animations and tattoos. It reads the game's man, his skeleton, his skin and the game's
animations from your own Kenshi install and builds a scene from them. You bind armour to his skeleton so it follows every animation, then
export the pieces as the game's files. The files work in Kenshi and in Meitou, the open reimplementation of Kenshi's engine.

This page sets up everything: Blender, the add-on and the scene built from your install. To install only the add-on, see
[README-addon.md](README-addon.md). Once you have the scene, [docs/guide.md](docs/guide.md) walks through making a piece.

Blender 4.2 or newer. GPL-3.0-or-later. Nothing of the game ships with Blendshi: everything is read from your install.

## What it does

- **Build the scene** from your Kenshi install: the man with the game's skin, his 30-bone `Bip01` skeleton, an A-pose, a T-pose, and the
  game's walk, jog, run, idle, crouch walk and sitting animations to check a fit with; the woman likewise, on her own skeleton. Use the
  Kenshi tab's button, or `scripts/build_scene.py` from a command line.
- **Show the woman** with one click: she plays the same clip, and each bound piece shows on her as Export to Kenshi writes it for women.
  Click again for the man ([guide](docs/guide.md#the-man-and-the-woman)).
- **Import clips from a .skeleton**: any Kenshi animation file's clips as actions on the man or the woman, a mod's too (Kenshi Animations,
  RTW Extensions), to play a piece through them or to edit a clip ([guide](docs/guide.md#import-clips-from-a-skeleton)).
- **Bind** pieces worn (weights from the man's skin, kept to each limb, smoothed) or rigid on one bone. Then **ease** them where the
  animations stretch them and **keep them out of the body**. Edit Mode tools fix single parts: hold stiff, rigid on a bone, weights from
  neighbours, blend on bones, restore from the source `.glb`.
- **Hide the body** by region, as the game's `hide body` does: the region buttons write each piece's list and mask the man under it.
- **Export to Kenshi**: the item's meshes for men and women on the game's skeletons, and its colour and normal textures as `.dds`. Green
  glass can be made to glow if you like.
- **Fix the model**: copy a front skirt to the back, raise sleeves onto the arm line, paint metal where the colour map is plate, and split a
  T-posed cuirass into a chest and rigid arm parts. It can also bake a node-built or multi-material look, or a high poly, into one colour,
  metal and normal map.
- **Tattoos**: drag a PNG onto a mesh, slide it into place and curve it round the body. Then paint it into the mesh's texture for good, or
  export it for [Meitoos](https://github.com/Meitou-Modding-Ecosystem/Meitoos), a Meitou mod that lays tattoos on characters in the game.
  Meitoos is optional: you need it only to use the exported tattoos in a game.
- **Line up on the man**: stands a body of your own on the man to bind it, scaled to his height, in the T-pose or A-pose nearest its arms
  ([guide](docs/guide.md#fit-as-a-race)).
- **Fit as a race**: fits a body of your own onto the game's male or female skeleton and writes it as a race's body
  ([guide](docs/guide.md#fit-as-a-race), [every option](docs/races.md)). The fitter comes built in the download for your system.
- **Limbs and part maps** (from a command line, with the same fitter): prosthetic arms from a model of an arm ([docs/limbs.md](docs/limbs.md)),
  and part maps for armour that hides the body by bits ([docs/part-maps.md](docs/part-maps.md)).
- **Check the armour**: plays a clip and lists the frames where a piece sinks into the body or stretches, or a weapon in hand passes through
  the body. It selects the vertices at fault.
- **Without the window**: `scripts/to_kenshi.py` runs Export to Kenshi from a command line, and `scripts/fit.py` puts a model on the man by
  numbers ([docs/fit-specs.md](docs/fit-specs.md)).

Two features need a tool from outside this repo. Everything above works without them:

- **Export clip to Kenshi** writes an action as the game's animation file through PZA's Kenshi Motion Lab
  ([guide](docs/guide.md#export-clip-to-kenshi)).
- **Import from Kenshi** puts a character's worn items from the game on the man or the woman, from a look file made with Meitou
  ([guide](docs/guide.md#import-from-kenshi)).

## Set up

You need:

- **Blender 4.2 or newer**, from <https://www.blender.org/download/>.
- **Kenshi**, installed through Steam or GOG. Blendshi reads the character files under its `data` folder.
- **Blendshi's add-on**. [README-addon.md](README-addon.md) says how to get it and install it.

### 1. Install the add-on

Follow [README-addon.md](README-addon.md). Then check that Blendshi found Kenshi: Edit > Preferences > Add-ons > Blendshi. It looks in
`KENSHI_PATH`, Steam's libraries and the usual GOG folders. If it found nothing, set *Kenshi folder* to the folder that holds `kenshi_x64.exe`.

### 2. Build the scene

**In Blender:**

1. File > New > General, and delete the cube.
2. Open the 3D view's sidebar (N), pick the **Kenshi** tab and click **Build the rig**.
3. Save the file and keep it as your template: copy it for each new piece or set.

**From a command line**, without opening Blender's window. This needs a copy of this repo, for the script. In PowerShell, set the three
paths first and use them in each command:

```powershell
$Blender = "C:\Program Files\Blender Foundation\Blender 4.2\blender.exe"
$Blendshi = "C:\Users\me\Blendshi"
$Out = "C:\Users\me\Kenshi models"
git clone https://github.com/Meitou-Modding-Ecosystem/Blendshi $Blendshi
& $Blender -b --factory-startup --python "$Blendshi\scripts\build_scene.py" -- "$Out\kenshi-rig.blend"
```

Add the Kenshi folder after the file name if Blendshi doesn't find it: `-- "$Out\kenshi-rig.blend" "D:\Games\Kenshi"`. Add
`--clips "<file>.skeleton;<file>.skeleton"` to bring other animation files' clips too (Import clips below). The script needs no installed
add-on: it uses the copy in the repo.

### 3. What the scene has

Both ways give the same scene:

- **Skeleton**: the game's 30-bone `Bip01` skeleton. Its rest (Edit Mode) is the game's bind pose, arms hanging. It is selected.
- **Body**: the man, skinned to it, with the game's skin.
- **Actions**: `A-pose` (showing; the upper arms 45° down from straight out and 10° forward), `T-pose`, and the game's jog, run, walk,
  crouch walk, sitting chair and idle_stand_normal.
- **Skeleton female** and **Body female**: the woman, hidden, with the same poses and clips as actions named `<name> female`. The Kenshi
  tab's **Show the woman** shows her in place of the man.
- **The timeline at the bottom is the Dope Sheet's Action Editor**, so the Skeleton's action and its keyframes are in view. Pick a pose
  or clip in its action menu (beside *New*), then press Space or the play button: the frame range is 1 to 30, so it plays at once, at the
  game's 30 frames a second.

### 4. Make something

- Armour: [docs/guide.md](docs/guide.md), from "The steps".
- Tattoos: [docs/guide.md#tattoos](docs/guide.md#tattoos). To use them in a game, export them for Meitoos and put them in the folder its
  page names.

## Build the add-on from source

CI builds a zip for each system, the race fitter inside (`scripts/package.sh`). To build your own on Windows you need the .NET SDK that
`fitter/global.json` names, and the engine submodule the fitter builds on:

```powershell
$Blender = "C:\Program Files\Blender Foundation\Blender 4.2\blender.exe"
$Blendshi = "C:\Users\me\Blendshi"
git clone --recurse-submodules https://github.com/Meitou-Modding-Ecosystem/Blendshi $Blendshi
dotnet publish "$Blendshi\fitter\RaceImport" -c Release -r win-x64 --self-contained -p:PublishSingleFile=true -p:GenerateDocumentationFile=false -o "$Blendshi\blendshi\fitter"
& $Blender --command extension build --source-dir "$Blendshi\blendshi" --output-dir "$Blendshi\dist"
```

The zip is in `$Blendshi\dist`. Without the `dotnet publish` step the add-on has no fitter of its own; run from the clone (the add-on folder
linked into Blender's extensions), Fit as a race then builds the fitter from `fitter/` with `dotnet run`.

## Tests

CI runs these in Blender 4.2 and 5.0. None needs a Kenshi install: `tests/fake_kenshi.py` makes a made-up one.

| Test | What it checks |
| --- | --- |
| `tests/test_scene.py` | `scripts/build_scene.py`'s scene: the A-pose, frames 1 to 30, the Action Editor in the timeline. |
| `tests/test_tattoo.py` | Tattoos on made-up meshes: placing, curving, transparent PNGs, painting in and the Meitoos export. |
| `tests/test_bake.py` | Baking made-up pieces, and a high poly onto a low poly. |
| `tests/test_import.py` | Import from Kenshi on the made-up install, for the man and the woman. |
| `tests/test_check.py` | Check the armour with made-up pieces and a blade. |
| `tests/test_race.py` | Fit as a race against a stand-in fitter, and Line up on the man. |
| `fitter/RaceImport.Tests` | The race fitter, its limb import and part maps (`dotnet test fitter/Fitter.slnx`). |
| `tests/test_export_clip.py` | Export clip to Kenshi through Motion Lab. |
| `tests/test_woman.py` | The woman: her body, poses and clips, and Show the woman with a bound piece against its export. |
| `tests/test_clip_import.py` | Import clips from made-up mod files, with bones and without, for the man and the woman. |

Run one with `& $Blender -b --factory-startup --python-exit-code 1 --python "$Blendshi\tests\test_tattoo.py"`.

The others need a Kenshi install and run on your machine. `tests/test_bind.py` checks the binds on a scene built by
`scripts/build_scene.py`. `tests/test_helpers.py` runs the Fix the model buttons on real models. `tests/test_clips.py`, `tests/test_convert.py`
and `tests/test_to_kenshi.py` compare Blendshi's output with reference files you pass in; each file's first lines say how to run it.

[CREDITS.md](CREDITS.md) lists whose work is in here.
