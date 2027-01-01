# Credits

- **PZA's Kenshi Motion Lab** by PZA (GPLv3): `blendshi/motionlab/` holds its readers for Kenshi's `.mesh` and `.skeleton` files and its
  `.glb` writer, copied unchanged. **Export clip to Kenshi** calls an installed Motion Lab (its Kenshi writer, its clean-up and its mod
  builder) and copies none of it. <https://github.com/PZA-Mods/PZAKenshiMotionLab>
- **MeitouClient** (GPL-3.0-or-later), the open reimplementation of Kenshi's engine: the race fitter builds on its `Meitou.Data` (the game's
  file formats), the `engine` submodule. <https://github.com/VlcekM/MeitouClient>
- The race fitter's packages: **SharpGLTF** (MIT, glTF reading), **StbImageSharp** (public domain, PNG and JPEG decoding) and
  **BCnEncoder.Net** (MIT or Unlicense, DDS compression), built into the fitter in each download.
- **Kenshi Races**' race import, where the race fitter began, and **Chocolate Robotics Expansion**'s limb import and part maps.
- **Chocolate Robotics Expansion**'s armour tools, where the Kenshi tab's binds began.
- **Kenshi** by Lo-Fi Games. Blendshi ships none of the game's files: the rig is built from your own install.
