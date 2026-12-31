# Limbs: prosthetic arms from a model

The race fitter's `limb` command turns a `.glb` of a right arm into prosthetic arms for the game's men and women, right and left, skinned to
their skeletons. With the fitter from your download (see [races.md](races.md#run-it) for where it is):

```powershell
& $Fitter limb <spec.json> <arm.glb> <Kenshi folder> <output folder>
```

It reads the game's skeletons and human bodies from the Kenshi folder, and writes `<name>_<R|L>_<male|female>.mesh`, `<name>_d.dds` and
`<name>_n.dds`. The item's records (a limb item and its material) are your mod's.

## The model

One material, Y up, the arm hanging down, its front to +Z, the socket opening towards +X (the body). The size does not matter. A rig in the
file is not used: the game moves a worn limb with the wearer's own bones, so the fitter gives each vertex the upper arm, forearm and hand.
There are no finger bones, so a hand keeps its shape.

The colour texture's metalness says where the arm is metal: the fitter writes it into the colour texture's alpha, which the game reads as
metal above 0.04.

## The spec

```json
{
  "name": "mymod_tentacle_arm",
  "sides": ["R", "L"],
  "shoulder": [-0.117, 1.70, -0.01],
  "elbow": [-0.093, 1.148, -0.02],
  "wrist": [-0.058, 0.495, -0.02],
  "scale": 5.0,
  "sleeve": { "from": 1.55, "below": 1.3, "scale": 6.5, "inwards": 0, "forwards": 0.2, "socketStart": 0.06, "socketLength": 0.14 }
}
```

Points and lengths are in the model's units unless the field says otherwise; an unknown field is an error. Every field is described in
`fitter/RaceImport/Limbs/ArmSpec.cs`.

- `name`: the start of the files' names; prefix it with your mod's, as the game finds files by bare name.
- `shoulder`, `elbow` and `wrist`: the joints in the model. They go to the skeleton's, whatever the model's proportions.
- `scale`: the game units (a tenth of a metre) a model unit becomes across the arm and below the wrist; between the joints the length follows
  the skeleton.
- `sleeve`: the part over the stump. It gets a size of its own, is moved out until it lies over the body's skin, and takes its bones from the
  skin under it, so it moves with the shoulder. Shoulder armour that lies close to the skin shows the sleeve through it.
- `sides`: `R`, and `L` for its mirror image (default `R`). `textureSize`: the textures' largest side (default 1024). `elbowBlend` and
  `wristBlend`: half the stretch, in game units, over which the weight passes from one bone to the next.
