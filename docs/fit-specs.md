# Fitting from a spec

`scripts/fit.py` fits a model to the man by numbers instead of by hand: put it on him, weight it from his skin, then pull its trunk and limbs
onto his. It suits sets of generated models that need the same treatment, and agents working without the Blender window. It runs on a rig
file built by Blendshi:

```powershell
blender -b rig.blend --python scripts/fit.py -- my-set.json chest <models folder> <out>\chest.json
blender -b rig.blend --python scripts/view.py -- <out>\chest.json <out>\chest- 2.2 0,0,1.1
```

`view.py` draws the man with the fitted pieces from four sides. Then either convert the pieces straight away (`blendshi.convert.convert`,
the pieces being the fit's `.json` and the model's `.glb`), or load them into the rig with **Load fitted piece** (Kenshi tab, Fix the
model) to paint their weights first, and use **Export to Kenshi**.

## The spec

One JSON file, one entry per piece under `pieces`, each naming its `model` (a `.glb` in the models folder) and its `kind`:

```json
{ "pieces": {
    "chest": { "kind": "worn", "model": "chest.glb", "at": [0, 0, 0], "scale": 1,
               "torso": { "from": 0.95, "to": 1.5, "margin": 0.02, "margin hips": 0.03 },
               "sleeves": { "from": 1.0, "margin": 0.02 } },
    "helmet": { "kind": "rigid", "model": "helmet.glb", "at": [0, 0, 1.62], "scale": 1, "bones": { "Bip01 Head": 1 } }
} }
```

Make new body armour in the A-pose or a T-pose; hard arm plates on a T-pose model (pistons, bracers) are better cut off and worn rigidly
(**Split arms off a T-posed cuirass**). Sleeves modelled hanging lie against the hips, where the fit cannot always tell sleeve from trunk;
raised clear of the trunk (**Raise sleeves**) they are fitted and weighted on the arm alone.

- `worn`: a garment. `at` and `scale` put the model on the body with its arms held out (a T-pose model's arms then lie along the body's; `"arms out": false`
  for a model already on the man with its arms hanging, or a number of degrees for one made with its arms half raised); the weights come from the nearest skin, and the pose is undone. `"arms only"` in `sleeves`, for
  hanging sleeves: what lies out past the trunk's side below the shoulder takes its weights from the arm's skin only, and triangles joining a forearm
  to the trunk are cut, so the sleeve does not stretch from the hip as the arm swings; with `arm line` (`from`, `radius`, `out`) the sleeve is instead what lies within
  `radius` of the line from the shoulder (moved `out` sideways) to the wrist, past `from` of the way along it, and nothing else takes the arm's weights. Trousers and boots keep the arms out, or the hanging hands lend
  them their weights. Then, band by band up the body: `torso` pulls the trunk in to `margin` off the skin (`stiff skirt` gives what hangs below the belt to the pelvis instead of the thighs, so a flap between the legs does not lift with them);
  `sleeves` and `legs` pull each limb onto the body's own, or with `centred` only move it onto the body's limb at the model's own size (`"centred": "whole"` in `sleeves`: the upper arm and the forearm each
  moved as one piece onto its bone, so the sleeve keeps the model's shape when the arm rises; slice by slice, a sleeve sagged under a raised arm) (for armour
  over a hidden body: `torso` without `from` leaves the trunk at its size too; `depth` scales its front-to-back depth about the body's middle; `taper` narrows a flared skirt, side to side, from none at `from` to `least` at `to` and below) (`end at the wrist` leaves the hands bare, as the game's own armour does: a glove
  that does not bend with the fingers shows them through it; `stiffer`, in `sleeves` or `legs`, makes plates bend at the joints rather than stretch along the limb, and with `with the hips` in `legs` counts the pelvis as a joint too, so a piston up the thigh stays straight; `crotch` in `legs` (`below`, `wide`) blends what lies between the legs towards half the pelvis and a quarter each thigh, so the seam spreads as the legs part instead of tearing; `off the arms` keeps the sleeves that far off the arm's skin, which shows through a sleeve resting on it); `lift` stretches trousers whose crotch hangs low between `knee` and the crotch (`crotch`: the model's height, then the height to raise it to), raising all above; `boots` lengthens the toes forward; `off the skin` pushes anything under the skin out.
- `pauldrons`: one model with a ball pauldron (x > 0) and a shoulder plate (x < 0), each placed by `at` and `scale` and moving only with its
  upper arm, so neither bends with the forearm. The plate stands along the arm, strap end up.
- `rigid`: the whole model on `bones` (a helmet on the head, a pauldron on its upper arm). A bone named with `{side}` takes `L` or `R` by the side
  each vertex is on, for a pair of pieces in one model (the rocket shin thrusters).

`object` picks one object of a model with several (the crab cuirass's chest and its two pauldrons).

