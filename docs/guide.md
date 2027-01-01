# Making armour with Blendshi

Blendshi puts the game's man in a Blender file, binds armour to his skeleton the way the game skins worn items, and exports each piece.
Every button and setting in the Kenshi tab has a tooltip: hover over it.

## Build the rig

1. File > New > General, and delete the cube.
2. Open the 3D view's sidebar (N) and its **Kenshi** tab, then click **Build the rig**. It reads your Kenshi install (Steam or GOG; set the
   folder in Blendshi's preferences if it isn't found) and adds:
   - **Skeleton**: the game's 30-bone `Bip01` skeleton, selected. Its rest (Edit Mode) is the game's bind pose, arms hanging.
   - **Body**: the man, skinned to it, with the game's skin.
   - **Actions**: `A-pose` (showing; the upper arms 45° down from straight out and 10° forward), `T-pose` and the game's jog, run, walk,
     crouch walk, sitting chair and idle_stand_normal.
   - **Skeleton female** and **Body female**: the woman on her own skeleton, hidden, with the same poses and clips as `<name> female`
     ([The man and the woman](#the-man-and-the-woman)).
   - The clips of the **Extra clip files** set in Blendshi's preferences ([Import clips](#import-clips-from-a-skeleton)).

   It also turns the timeline at the bottom into the Dope Sheet's Action Editor and sets the frames to 1 to 30: pick a pose or clip in the
   Action Editor's action menu and press Space to play it.
3. Save the file and keep it as your template: copy it for each new piece or set.

`scripts/build_scene.py` makes the same file from a command line ([README](../README.md#2-build-the-scene)).

## The steps

1. **Import** the model: File > Import > glTF 2.0 (or any format Blender reads). Use the low poly with its textures baked on, or import the high poly too and bake it onto the low
   poly with **Bake from high poly** (Fix the model, below).
2. **Pick the pose** the model was made in: `T-pose` or `A-pose` in the Action Editor (Dope Sheet). Make new pieces in the A-pose: the game's
   animations hold the upper arm 60 to 80° below the T-pose (walk 62 to 76°, idle 81°, sitting 59°), so a piece bound in the A-pose turns
   about half as far, and its shoulders stretch far less.
3. **Fit** it on the man in Object Mode (G, R, S), or pose the man's arms into the sleeves in Pose Mode (R on `Bip01 L UpperArm`,
   `L Forearm`; never G). Pose one side, then use *Mirror pose L to R*. Never edit the skeleton in Edit Mode. The spine poses the same way: a
   piece made for a hunched back fits once `Bip01 Spine` turns forward and `Bip01 Spine2` back (R, about 10° each); the bind takes the bend
   out of its shape, so in the game it fits the unbent man. Spine2 carries the chest, the neck and the arms too, so check the chest and put the
   arms back into the sleeves before binding.
4. **Split** parts that must not bend into their own objects: in Edit Mode, L over the part, then P > Selection. Name every object, because
   its name becomes its file name.
5. **Bind**: select the pieces (not the Body), then click a bind button in the Kenshi tab. The bind uses the pose showing, so don't change frame
   or action between posing and binding. A piece brought from another file with shape keys is bound as its keys show it: set them first.
6. **Fix** stretching in Edit Mode with the vertex buttons (below). Check with the animations: Dope Sheet > Action Editor, pick one, Space.
7. **Export to Kenshi**: select the pieces that make one item and click **Export to Kenshi** in the Kenshi tab. Pick a folder, the item's
   name and the texture size. It writes:
   - `<name>_male.mesh` and `<name>_female.mesh`, skinned to the game's `male_skeleton` and `female_skeleton`. The woman's is the man's moved
     bone by bone onto her skeleton, her trunk then kept as far off her skin as the man's is off his (at least 0.25 units), so her body
     doesn't show through.
   - `<name>_d.dds` (colour; its alpha says where the model is metal, as the game reads a worn plate item's) and `<name>_n.dds` (normal map),
     each model's textures side by side; pieces exported from one model share its place.
   - The `hide body` list of each piece that has one, in the report (Info bar, or the Info editor).
   - **Glowing glass**: *Green lenses* or *Yellow-green vials* make those patches of the colour map glow (60 pixels or more; smaller specks
     are paint). The normal map is then BC3, its alpha lower on the glass (*Glow*: 170 for lenses, 190 for vials; lower glows more, not
     below 128). Give the item's material type 4 (EMISSIVE) in FCS.
   Put the files in your mod and point the item's meshes and material at them in FCS.

   **Export pieces (.json and .glb)** writes the in-between files instead: each piece's triangles and weights in the game's bind pose and
   units, and its material.

## The man and the woman

**Show the woman** (Kenshi tab, Rig and export) hides the man, his pieces and the items imported on him, and shows the game's woman on her
own skeleton (`Skeleton female`, made active). She plays her version of the man's action (`walk` becomes `walk female`; a clip she lacks, the
A-pose). Each bound piece shows on her as Export to Kenshi writes its woman's mesh: moved with its bones from his bind pose to hers, and the
torso out of her skin. **Show the man** brings back just what was shown.

The pieces on her are copies to look at (collection `Kenshi woman`), made again at each switch and dropped when the man shows: bind, edit
and export on the man. While she shows, the Bind panel waits and the tab offers only Import from Kenshi, Check the armour (which then
measures against her), Import clips and Export clip to Kenshi (which then writes her skeleton's action; pick the `human_female` race). Her
body hides the same regions and part-map parts as his. A woman's look from Import from Kenshi goes on her and shows her. A file built before Blendshi had the woman gets her at the first click.

## Import clips from a .skeleton

Adds the clips of any Kenshi animation file to the rig as actions: the game's own, a mod's (Kenshi Animations' `kenshiraces_anims_male.skeleton`,
RTW Extensions' `rtwx_animation*_m.skeleton` and `_f`) or one you made. Click **Import clips from a .skeleton** and pick the file:

| Option | What it does |
| --- | --- |
| *Clips* | Only the clips whose names contain one of these words, split by commas (`wave, bow`). Empty: every clip in the file. |
| *Body* | Whose clips they are. *From the file*: the woman's if the file has her bones (`L Boob`, `R Boob`), or, with no bones, if its name ends in `_f` or `_female`; else the man's. |

The man's clips keep their names; the woman's go on her skeleton as `<clip> female`. A file that carries its bones is read as it is. A file
of clips alone names bones by handle, and the woman's handles differ from the man's, so it is read with the game skeleton of its body: pick
the right body, or a woman's clip plays on the wrong bones. Nothing is copied but into the open .blend.

**Extra clip files** in Blendshi's preferences (paths split by `;`) come with each rig built; a file that can't be read is skipped and named
in the Info bar. `scripts/build_scene.py` takes the same list as `--clips`. Every clip adds about 0.3 MB to the .blend (Kenshi Animations'
234: about 75 MB), so name only the clips you use with *Clips* when you import by hand.

## Import from Kenshi

*Optional: it needs a look file made outside Blendshi.* Everything else in this guide works without it.

Puts a character's worn items from the game on the rig, as Meitou draws them: to animate around a set of armour and a weapon, or to see a new
piece beside the game's. The look comes from a look file, `look.json`, which the Meitou mod template's `tools\Export-Look.ps1` writes
([its options and the file's format](https://github.com/Meitou-Modding-Ecosystem/MeitouModTemplate/blob/beta/docs/look-export.md)): it loads the
game and the mods you name through Meitou, so armour a code mod makes while the game loads is there too, dresses a race and sex with the items
you name, and asks Meitou where each part goes. For example, a Greenlander man in a Holy Redeemer cuirass with a katana in his hand:

```powershell
powershell -ExecutionPolicy Bypass -File tools\Export-Look.ps1 -Race Greenlander -Sex male -Item "Holy Redeemer Cuirass","Katana" -Out look.json
```

Then, with the rig built, click **Import from Kenshi** in the Kenshi tab and pick the file:

- Armour and other items that share the body's skeleton bend with its bones by their own weights, as in the game.
- A weapon in the hand sits on `Bip01 Prop2`, and a sheathed weapon or bow on its bone at the race's attachment point plus the item's offset,
  at the item's own scale.
- Each item has the game's colour and normal textures (and its colour tint, if it has one); the race's own body has its head's too.
- The Body hides what the items hide: their `hide body` regions, and their `hide parts` through the race's part map.
- **Hair and beard** (on by default) brings the race's hair and beard. **The race's own body** brings its body and head and hides the rig's
  man or woman; the items' hidden parts then show on neither.
- **Replace the last look** (on by default) removes what was imported before.

The items go into the **Kenshi look** collection (hide it there). They can't be selected, bound or exported. A man's look (on
`male_skeleton`) goes on the man and a woman's (on `female_skeleton`) on the woman, and the body it is for shows, as **Show the woman** and
**Show the man** show it; her items hide and show with her. A race on another skeleton is refused. A look made on another machine finds its
files in your Kenshi folder; a file that is gone, or a bone the rig lacks, is skipped and named in the report (Info bar).

## Check the armour

Plays the action the Skeleton has (pick one in the Action Editor: a game clip, or one you are making) and lists the frames where something
goes wrong. Click **Check the armour** in the Kenshi tab. It looks at every piece shown in the viewport, your bound pieces and the items
Import from Kenshi brought in, and the weapons in hand:

- A piece **sinks into the body**: a vertex goes more than 3 mm under the skin. Each vertex is measured against where it stands in the
  game's bind pose, so one already under the skin there (a lining) is no fault.
- A piece **stretches**: an edge grows or shrinks past the Limit beside **Ease where the clips stretch** (2 by default) against the bind pose.
- A weapon in hand (on a hand's bone, `Bip01 Prop2` in the game) **passes through the body**: its faces cross the skin anywhere but the hands,
  which hold it. The report names the bones whose skin it crosses. Sheathed weapons are not checked.

The skin is what the game shows: the Body as Hide body's masks leave it (skin they hide is left out, and the report says which masks were on),
or, when the look brought the race's own body, that body. Hair and the look's body parts are not checked.

It selects the vertices at fault (Edit Mode on your piece shows them), goes to the frame where the worst sinking is, and writes the list into
the text **Kenshi check** (Scripting workspace), one line a piece and fault, with its frames and how bad. **Every nth frame** in the Adjust
Last Operation panel checks fewer frames, for a long clip. Nothing else changes. Fix a piece with the binds above (Ease, Keep out of the body,
the marks), or the clip, and check again.

## Export clip to Kenshi

*Optional: it needs PZA's Kenshi Motion Lab, from outside Blendshi.* Everything else in this guide works without it.

Writes an action of the rig (a pose of the Skeleton keyed over frames) as the game's animation file, through PZA's Kenshi Motion Lab, which
Blendshi calls and doesn't copy. Install Motion Lab first: its Blender add-on, or a clone of
<https://github.com/PZA-Mods/PZAKenshiMotionLab> whose folder you set in Blendshi's preferences (*Motion Lab folder*; `MOTIONLAB` works
too). The preferences say which Motion Lab they found.

Animate the Skeleton (the rig's own clips, `walk` and the rest, are a place to start), mark each blow with a timeline marker named `hit`
(M in the timeline, F2 to rename) inside the action's frames, then click **Export clip to Kenshi** in the Kenshi tab and pick a folder:

| Option | What it does |
| --- | --- |
| *Action* | The action to write; the Skeleton's current one by default. Its frames are the clip, starting at 0 s. |
| *Clip name* | The animation's name in the game. Letters, digits and `_`. |
| *Mode* | *As keyed*: exactly as animated. *Cleaned up*: Motion Lab's clean-up for the weapon and grip (knees and elbows on their hinges, the blade clear of the body, balance, a likeness report); the game names it `pza_<clip>`. |
| *Races* | Each race's skeleton it is written onto: `<folder>/<race>/<clip>.skeleton`. The jaw bones, which `female_skeleton` lacks, are left out for women. |
| *Weapon*, *Grip*, *Strike* | For *Cleaned up*: the weapon held, one or two hands, and Motion Lab's Strike Director. |
| *Root motion* | For *As keyed*: keep the travel (the clip then moves the character), or play in place. |
| *Make a mod* | Also a mod that adds the clip (`.mod`, `meitou.json`, the animation files) in `<folder>/mod`, its blows at the `hit` markers. |

It also writes `<clip>.glb` (the saved action) and `<clip>.clip.json` (what was written, the blows in seconds). Motion Lab's errors show in
the Info bar. From a command line, `scripts/export_clip.py` does the same:

```powershell
& $Blender -b $Rig --python "$Blendshi\scripts\export_clip.py" -- $Out my_attack --action my_attack --races human_male,human_female --package
```

## Fit as a race

Makes a race's body for the game from a body of your own: Blendshi hands it, bound to the rig, to its race fitter, which fits it onto the
game's male or female skeleton (slimmed to fit under the game's clothes, the head placed on the neck, the human's weights on the torso) and
writes the race's files. The fitter comes built in your platform's Blendshi download; the preferences say whether it was found.

1. Import your body, select it and click **Line up on the man** in the Kenshi tab: it is scaled to his height, its soles put on his and its
   chest over his, and the man takes the T-pose or the A-pose, whichever is nearer its arms (the redo panel picks the pose, or keeps its
   size). Its own rig, if it came with one, moves with it. It should face -Y, as the man does (a .glb imports so).
2. Bind it (Object Mode, *Worn: automatic weights*). Play the clips to check it bends. It needs one material with a base colour image: Fix the
   model > **Bake textures** makes one.
3. Select it, click **Fit as a race** in the Kenshi tab and pick the folder its files go into: your mod's `<Mod>/items/races`.

| Option | What it does |
| --- | --- |
| *Stem* | The files' name, unique across mods: `<your mod folder in lower case>_<race>`. |
| *Rig* | The skeleton it is fitted to: male, or female (women's animations and voice, the editor's bust sliders). |
| *Slimming* | 1 slims a body bulkier than the human to fit under clothes; 0 leaves it. |
| *Human head* | Its head replaced with the human head, its faces and hair (`headless`). |
| *Skin tone* | The editor's skin tone tints the body, with the human head (`skintone`). |
| *Palms to the thighs* | The hands turned palm to thigh; not for claws or pincers (`palms`). |
| *Rigid* | Its own shape and weights kept, for mechanical bodies (`rigid`). |
| *More options* | Any other fitter option ([races.md](races.md#run-it)), e.g. `neck=0.7 bust=female armfill`; put a path with spaces in quotes. |

The status bar shows it working; Esc stops it. It writes `<stem>.mesh`, `<stem>_d.dds`, `<stem>_n.dds` (when the material has a normal map)
and `<stem>_parts.png`. The text `Kenshi race` (Scripting workspace, Text Editor) holds what the fitter said and a sketch of the race's
records for a code mod's data phase. To dress it, Import from Kenshi puts the game's items on the rig.

The fitter reads a 3ds Max Biped's joints, so the rig's bones go to it named as a Biped's (`Bip01 Pelvis` as `Bip001 Pelvis`). The game's
own man sent through it comes back within 1.4 mm on average, on his own bones. Every option, and how the fit works, is in
[races.md](races.md); it also runs from a command line.

## Tattoos

Lays a PNG on a mesh (the rig's Body, a race's body, a piece of armour) and paints it into the mesh's colour texture, or writes it for
[Meitoos](https://github.com/Meitou-Modding-Ecosystem/Meitoos), the mod that lays tattoos on characters in the game. Draw the tattoo as ink on a
transparent background: what is clear stays skin. The **Tattoos** panel is in the Kenshi tab (Object Mode).

A rig fresh from **Build the rig** has *Hide body as in game*'s *upper* mask on, which hides the chest and arms. Adding a tattoo turns the
mesh's masks off, so you see and reach the skin; the ink also reaches skin a mask hides if you turn one on again.

1. **Drag a PNG** from your file browser onto the mesh in the 3D view (pick *Tattoo (Blendshi)* if Blender asks), or select the mesh and click
   **Add tattoo image**. The tattoo lands where you dropped it, or in the middle of the view, wrapped onto the surface (a Shrinkwrap modifier
   on a fine grid), so it bends round an arm or a chest.
2. **Slide it into place**: it follows the mouse over the mesh, facing out of the surface, its top toward the top of the view. Mouse wheel:
   size. Ctrl+wheel: turn. Alt+wheel: curve. Click to put it down; right click or Esc puts it back. **Place tattoo** picks up a selected
   tattoo again. G, R and S work on it too.
3. **Curve it round the body**: with the tattoo selected, the **Curve** slider bends its width into an arc before it is wrapped onto the
   mesh: 0° lies flat, 180° spans half a circle. A flat tattoo only reaches as far round as the surface faces it, so a wide one, such as
   wings from the side of the ribs to the back and the belly, gets cut off. Curve it until its ends lie on the body. Centre it on the
   middle of the curve you want: drop it on the side for a side-to-back piece. The curve changes only the shape: a PNG's transparent parts
   stay skin.
4. Select the tattoos (one mesh at a time) and:
   - **Apply to texture** paints them in for good. The texture isn't changed in its file: a copy, `<texture>_tattooed`, packed into the
     .blend, takes its place in the material, so Export to Kenshi and Fit as a race take it. A second tattoo goes into the same copy.
     *Blend*: *Multiply* (default) darkens the skin by the ink, so the skin's detail and tone show through it; *Over* lays the colour as it
     is, for marks lighter than the skin. *Strength*: how much of the ink. *Keep the tattoos* (off) leaves the tattoo objects in the file.
   - **Export for Meitoos** leaves the texture as it is and writes `<name>.png`, the ink alone over the mesh's texture layout (clear
     elsewhere, the texture's size), and `<name>.json`: `name`, `image`, `area` (`body` or `head`), `sex` (`male` or `female`), `blend`
     (`multiply` or `over`), `strength` and `size`. *Area* and *For* default to what the texture's name says (`head`, `female`). Men's and
     women's bodies have different texture layouts, so a tattoo for both is made on each body. **Meitoos, the tattoo mod** opens its page.
     To use the tattoo in your game, install Meitoos and copy both files into its tattoo folder: `Meitoos tattoos` in your Documents
     folder, unless you chose another in its settings. The game reads it as it starts.

The ink goes where the tattoo lies: every texel of the texture whose spot on the surface lies under the tattoo, facing it, takes the
tattoo's colour there, by the mesh's own UV map, and the ink spreads 2 texels past the UV islands' edges so no seam shows. A tattoo reaches
only the surface within 4% of its size from it, so the far side of a limb stays bare. The mesh needs a UV map, and Apply to texture an
image texture for its colour (Bake textures makes one).

## Fix the model

The **Fix the model** panel (Kenshi tab, Object Mode) mends generated models before they are bound. Each works on the selected model in place
(Ctrl+Z undoes it), in metres, the man facing -Y:

| Button | What it does |
| --- | --- |
| Copy front skirt to the back | For a model whose back is open below the belt: the faces below *Below* and ahead of *Ahead of* are copied, mirrored front to back. |
| Raise sleeves | Moves a T-posed model's sleeves onto the man's T-posed arm line: what lies farther out than *From* (not at all) to *To* (fully) is raised *Up* and moved *Back*. |
| Paint metal where plate | A model whose metal map is empty or faint is dull in the game: paints metal where the colour map is plate (unsaturated, not dark), keeping what is metal already. Makes a metal map if there is none. |
| Split arms off a T-posed cuirass | Cuts it into *chest*, *upper* and *fore*: the arm parts turned down to the man's hanging arms and centred on his forearm. Bind the chest worn, and each arm part rigid on its bones (`Bip01 L UpperArm` and so on, one side at a time; split each part into its two sides first, P > By loose parts), with the skeleton in its rest pose (Armature tab > Rest Position): that is where the parts were put. Plates on a rigid part can't bend or stretch as the arm moves. |
| Load fitted piece | Brings in a piece fitted from a spec ([fit-specs.md](fit-specs.md)) with its weights and material, to paint its weights by hand. |
| Bake textures | Export to Kenshi reads only image textures wired straight into the material, and only a piece's first material. For a piece whose look is built from nodes (a colour ramp, a procedural texture, bump, a metal mask) or spread over several materials, this bakes it with Cycles into one colour image, one metal map and one normal map (*Size*, 2048 by default), packs them into the file and gives the piece one material with them. Metal keeps its colour: the colour and the metal are baked as each shader's own, not as lit. *UV map*: *New if needed* keeps the piece's UVs unless it has none or they reach outside the square (a texture tiled by its UVs), and then unwraps it again (Smart UV Project). The old materials stay in the file. Save the file afterwards to keep the images. It refuses a piece whose material reads an image file that is gone (find it with File > External Data > Find Missing Files): Blender would bake it as magenta. |
| Bake from high poly | Select the high poly, then the low poly last: bakes the high poly's colour, metal and the shape of its surface (its normals, bump and normal maps) onto the low poly's UVs, as *Bake textures* does, and hides the high poly. *Reach*: how far apart the two surfaces may lie (2 cm by default); larger finds more, but on a thin plate it can take the far side. *New if needed* also unwraps a low poly whose UVs overlap, since each texel can hold only one spot of the high poly. A bound low poly bakes in its own shape, not the pose showing. |

## Export to Kenshi without the window

`scripts/to_kenshi.py` does what the **Export to Kenshi** button does, from a command line. It works on a rig file built by Blendshi:

```powershell
& $Blender -b $Rig --python-exit-code 1 --python "$Blendshi\scripts\to_kenshi.py" -- $Out my_cuirass --size 2048 --pieces cuirass,pauldrons
```

| Argument | What it is |
| --- | --- |
| `<out folder>` | Where the files go; made if missing. |
| `<item>` | The files' name: `<item>_male.mesh`, `<item>_female.mesh`, `<item>_d.dds`, `<item>_n.dds`. Letters, digits and `_`. |
| `--size` | 512, 1024, 2048 (the default) or 4096: the most pixels a side for each piece's texture. |
| `--pieces` | The objects that make the item, by name, split by commas. Without it, every bound piece in the file. |
| `--glow`, `--glow-alpha` | `lenses` or `vials`, and the glass's alpha (170 by default), as *Glowing glass* above. |
| `--bake` | First bakes each piece's own materials at `--size`, as *Bake textures* above. The file is not saved. |

It reads Kenshi from `KENSHI_PATH`, else Steam's or GOG's folder. It prints a line for each piece and each file it writes, and exits 1 with
the reason when there is no bound piece, a named piece is missing or not bound, a bake is refused, or the conversion fails. One run makes one item: run it
once per item.

## Slots

An ARMOUR record's FCS `slot` says where it is worn. Every worn slot is drawn on the man, the same way:

| Slot | Worn as | Notes |
| --- | --- | --- |
| 3 | Hat | Hides the hair unless `hide hair` is false. |
| 5 | Body armour | The default for an ARMOUR with no `slot`. |
| 6 | Legs | |
| 8 | Shirt | |
| 9 | Boots | |
| 14 | Belt | Mods also put masks, goggles and robes here: one more layer that any armour set leaves free. MeitouClient draws them like any other armour (the base game dropped them). |
| 50, 51, 52, 53 | Left arm, right arm, left leg, right leg | LIMB_REPLACEMENT records (prosthetics), not ARMOUR. A worn one hides that limb of the body. |

Code mods add slots of their own (MeitouClient's `AddEquipmentSlot`). An item in one of them is drawn like the game's: ARMOUR as clothing, an
ITEM as carried. It is worn only while the mod that adds the slot is loaded.

To make a slot of your own, pick a number the game doesn't use (4, 10, 11, or 15 and up) and that no mod you play with uses already. Never
change a released slot's number or section name: item records name the number and saves keep the section.

## Hiding the body

Kenshi hides the man under worn armour two ways:

- **By region** (`hide body`): head, neck, chest front and back, belly front, lower back, pelvis, and each arm's and leg's three parts. This
  is a MeitouClient feature (0.48.0 or newer), and the way to hide the body for armour made for it. Set it with the region buttons below; the
  item's `hide body` field takes the list they write.
- **By part map** (`hide parts`): bits of a mask painted over the body's texture. The game's own bits are 0x1, 0x2 and 0x4. Every other bit is
  already used by some mod (0x8 up to 0x200), so a part map painted with one of them clashes with that mod when both are loaded. Use the
  game's bits, or regions. The fitter's `partmaps` command writes the part maps for the *upper*, *hips* and *wrists* bits
  ([part-maps.md](part-maps.md)).

## The Kenshi tab

### Object Mode: select armour meshes

| Button | What it does |
| --- | --- |
| Worn: weights from body | Each vertex takes the weights of the man's nearest skin on its own limb: a sleeve only its arm's, the trunk only the trunk's and legs'. Use it for most pieces. |
| Worn: automatic weights | Blender's bone heat for the pose shown. Smoother on clean, closed meshes; loose parts get no weight (it warns). |
| Head and neck move it | Off by default: both worn binds move all head and neck weight onto `Bip01 Spine2`, so turning the head moves nothing. Tick it for a hood or collar that should turn. |
| Smooth over (cm) | 10 by default: both worn binds even out the weights over about this distance, so plates and cloth bend gradually with the arms instead of tearing where the nearest skin changes bone. Larger is smoother but stiffer; 0 keeps each vertex's own weights. |
| Ease where the clips stretch | After binding, in the pose you bound in: plays the walk, jog, run, idle, crouch walk and sitting clips and evens out the weights with the neighbours' (on the same limb) wherever an edge grows or shrinks past the Limit (2 by default), round after round. Nothing moves in the bind pose. Lower limits ease more and make the piece stiffer; mark stiff parts again afterwards. |
| Keep out of the body | After Ease, in the pose you bound in: plays the same clips and, wherever the piece goes more than 3 mm into the man (the coat beside the armpit as the arm swings, the belly above the groin as the knee comes up), moves those vertices' weights round after round towards the skin they covered where you bound them, and a few rings round them less, so they move with that skin. Only the trunk and legs, and only what lies within 4 cm of the skin where you bound it: a sleeve's underarm is caught between arm and chest whatever its weights, and a skirt hanging off the legs swings on its own. It never stretches a vertex more than Ease left it, nor sinks the piece deeper anywhere: a change that would is taken back, so on many pieces it changes little. Nothing moves in the bind pose; marked vertices are left alone. Running Ease again afterwards undoes part of it. |

Both worn binds keep weights to their limb, and each vertex ends with no other limb's bones, except within about 10 cm of the shoulder joint, where the trunk and the arm share the clavicle and the spine, and the top of the shoulder (from 3 cm over the joint) the upper arm too. The chest and back beside the armpit take none of the arm: split between the two, they were pulled into the body as the arm swung. The sleeve is found along the mesh: what the piece joins to the upper arm, reached round the sleeve before the trunk reaches it through the armhole. So a sleeve hanging against the hips (arms at the sides, the A-pose, a thick coat sleeve) takes no weight from the trunk or the hips though the hips' skin is nearer, and the trunk under it none from the arm. Cloth nearer the trunk's skin than the arm's, and clear of the arm, starts as trunk: the side of a coat under a wide sleeve cut deep into it, kimono-style, stays on the chest. Under the armpit, where a sleeve joins the chest's side, the sleeve shares the chest's spine over its first 5 cm: 40% at the seam, fading to none, so its edge doesn't swing into the chest on the arm alone. Bound with the arms raised (the A-pose, the T-pose), the sleeve's wall round the armpit (the side facing the trunk: front, bottom and back, down to two thirds of the upper arm, fading out by four fifths) also goes 35% on the upper chest (Spine2) and 14% on its clavicle, the arm keeping just over half: on the arm alone a thick sleeve's wall swung into the chest as the arm came down and opened a slit under the shoulder. A sleeve bound hanging keeps none of it. Nowhere else on a sleeve, and never the hips. A loose part the mesh doesn't join to either goes to the nearest bone, by how thick the man is round each.
| Bone + Rigid: on this bone | The whole piece on one bone at full weight: it follows the bone and never bends (pauldrons on `UpperArm` or `Clavicle`, a helmet on `Head`). |
| Mirror pose L to R / R to L | Copies one side's pose to the other. Blender's own X mirror can't pair the game's bone names. |
| Hide body as in game | Masks the Body as the game hides it. By the part map (`hide parts`): *upper* (trunk and arms, under a cuirass) and *hips* (the pelvis and waist, under greaves), each switched by its box (bits 0x100 and 0x10), to look under a cuirass and greaves made that way. By region (`hide body`): whatever the pieces shown in the viewport hide; click again after showing or hiding a piece. |
| *Piece* hides (hide body) | One button per body region the game can hide (head, neck, chest front and back, belly front, lower back, pelvis, and each arm's and leg's upper part, lower part and hand or foot). The buttons write the piece's custom property `hide body` in the game's words (`head, neck`; whole groups as `legs`, `left arm`, `trunk`), which **Export pieces** writes into the piece's `.json`. The Body hides them at once. With no piece active (a fresh template, or the Body selected) the same buttons hide the Body's regions just to look under them; that list is the Body's own and is never exported. A region is found as the engine finds it: by each vertex's heaviest bone, the trunk split at `Bip01 Spine2` into chest and belly and by the spine into front and back. |

Binding a bound piece again redoes it, in the pose showing. To pose the man under a bound piece first, switch off the piece's Armature
modifier in the viewport (the monitor icon) so it stays put; the bind drops that modifier and binds the piece as it shows. A piece with shape keys (brought from a file where it was made to move) is bound as its keys show it: the bind puts their mix into the mesh and deletes the keys, so set them first. Every bind keeps each piece where it shows, trims to the game's four bones a
vertex, and marks the piece for **Export pieces**.

### Edit Mode: select vertices of a piece

| Button | What it does |
| --- | --- |
| Hold stiff (on the chest) | The vertices on `Bip01 Spine2` alone (group `kenshi hold`): they keep their shape and ride the chest. |
| Bone + Rigid: on this bone | The vertices on the bone picked alone (group `kenshi rigid: <bone>`). |
| Unmark | Drops their marks; the weights stay until the next bind. |
| Weights from neighbours | Each takes the mean weights of its nearest unselected neighbours, for stray vertices that stretch. |
| Blend on bones (three bones and weights) + Swap L/R | Every selected vertex on the same mix of up to three bones, so a whole part (a canister and its hose) moves as one and doesn't stretch inside. Swap L/R flips the bones to the other side. |
| Restore selection to .glb | Pick the piece's source `.glb`: the vertices go back to its shape, lined up on the rest of the piece, and are held stiff. |

Marks survive every bind. On a bound piece, every vertex button keeps each vertex where it shows now, so click them in the pose you want the
part to keep (the T-pose, frame 1), not with an arm lowered.

## Pitfalls

- **Back to the T-pose** (or the A-pose): step a frame (← or →) or pick its action in the Action Editor. Alt+R in Pose Mode clears to the rest pose (arms
  down), not the T-pose.
- **Seams**: a `.glb` is split along its UV seams, so one spot can hold several vertices that aren't joined. Weights from neighbours and
  Blend on bones treat them as one; painting by hand doesn't. Mesh > Clean Up > Merge by Distance (0.0001 m) welds them, but check the
  shading after.
- **Select whole parts** with L (and X-ray for the far side). A triangle with some corners on a mark and some not still stretches.
- Don't use Ctrl+P > With Automatic Weights or Ctrl+P > Bone: the first treats the rest pose as the place, the second leaves no weights
  for the export.

