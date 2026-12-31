# Part maps: hiding the body under armour by bits

A part map is an image over a body's texture whose colours mark regions; a worn item's `hide parts` bits hide the body where its colour is.
Hiding by region (`hide body`, MeitouClient 0.48.0 or newer) needs no part map and is the way for new armour
([guide](guide.md#hiding-the-body)). This page is for armour that hides the body by bits.

The race fitter's `partmaps` command writes a race's part map with three regions added to the game's:

| Bit | Colour | Region |
| --- | --- | --- |
| 0x100 | purple (`128 0 255`) | *upper*: the trunk above the waist and the arms down to the wrist |
| 0x10 | yellow (`255 255 0`) | *hips*: the pelvis and the trunk below the waist |
| 0x80 | orange (`255 128 0`) | *wrists*: the last 40% of each forearm |

The head, neck, hands, legs and feet stay unmarked: greaves hide the legs by region. A texel the game's map already marks keeps its colour.
These bits are already used by another mod (Chocolate Robotics Expansion), so a part map from this command hides the body under that mod's
armour too; that is what it is for. Don't give the bits a meaning of your own.

## Run it

With the fitter from your download (see [races.md](races.md#run-it) for where it is):

```powershell
& $Fitter partmaps <output folder> "<Kenshi>\data\character\skins\masks\MaleMask_Default.png" "<Kenshi>\data\character\meshes\human\human_male.mesh"
```

Give the female mask with `human_female.mesh`, or a race's own body meshes after the mask: each body mesh gets
`<mesh>_<mask>.png` in the output folder. The skeleton is the one the mesh names, found under the `data` folder the mesh is in. The map is
scaled up from 256 to at most 1024 pixels until nearly every vertex has a texel of its own region; it prints the size and how many vertices
landed in each region.

A region is found by each vertex's heaviest bone. The waist is 95% of the way from `Bip01 Pelvis` to `Bip01 Spine1`, the same line
**Hide body as in game** draws in the Kenshi tab, so a hem just above the pelvis covers the hidden trunk's edge.
